"""Verify direct reads across a worker loss, a live Step and a competing Note."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import batch_worker, direct_batch, direct_cost, evidence, gslt_probe, helpers, index_cost, page_cost, task_probe


class DirectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base, cls.path = Path(tmp.name) / "paged", Path(tmp.name) / "direct"
        gslt_probe.drive(cls.base, "Replace", protocol="paged-batch")
        seed, cls.run_id, command, cls.draft = index_cost.fixture(cls.base, 100)
        cls.first, _ = cls.step(seed[:5], command, "note", "Note")
        pending, cls.resume, cls.repair = page_cost.prepare([*cls.first, []], cls.run_id, repair=True)
        cls.pending = pending[:5]
        cls.second, _ = cls.step(cls.pending, cls.resume, "next", "Note")
        cls.pages = [cls.page(cls.first, "note", i) for i in range(20)]
        cls.new = [cls.page(cls.second, "next", i) for i in range(20)]
        cls.report = gslt_probe.drive(cls.path, "Replace", protocol="direct-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")

    @classmethod
    def step(cls, state, signal, deploy, kind):
        return direct_cost.step(state, cls.run_id, "runner", signal, deploy, kind)

    @classmethod
    def page(cls, state, writer, i):
        read = f"page-{writer}-{i}"
        same, receipt = cls.step(state, ["BatchPage", writer, str(i)], read, "BatchPage")
        if same != state:
            raise AssertionError("read changed the live cell")
        return [read, receipt]

    def recover(self, pages, writer="note"):
        return batch_worker.recover_pages(pages, self.run_id, writer)

    def test_no_archive_or_new_write_path(self):
        term = direct_batch.install(self.run_id, evidence.KEYS)
        self.assertNotRegex(term, r"archive|IndexBatch|PAGE_WIDTH|PEEK|COMPLETED_BATCH|RUN_ID|\w+_PK")
        self.assertEqual(term.count("cell!("), 2)
        self.assertEqual(term.count(" <- cell)"), 1)
        self.assertEqual(term.count("@saved <<- cell)"), 2)
        self.assertIn("skipped + 1 == 16", term)
        self.assertIn("items.length() == 16", term)
        self.assertIn("directPage!(facts.nth(3).nth(1), saved, [writer], key, *result)", term)
        self.assertEqual(self.report["observations"], 206)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="direct-batch", shard=True)

    def test_page_zero_survives_step_and_every_page_matches_the_deferred_index(self):
        costs = direct_cost.compare(self.base)
        self.assertEqual(costs["delayed"], ["Displaced", "note", "19", "next"])
        for name, count, depth, writes, size in (("first", 318, 209, 207962, 15446),
                                                  ("repair", 320, 210, 214703, 16038)):
            branch = costs[name]
            self.assertEqual((branch["pages"], branch["avoided_writes"], branch["note_cell"]), (20, writes, size))
            self.assertEqual(branch["total"], dict(newer=0, skipped=3040, taken=count, nexts=depth))
            self.assertEqual(branch["last"], dict(newer=0, skipped=304, taken=count-304, nexts=0))

    def test_pinned_reread_after_total_prefix_loss_while_another_call_is_due(self):
        same, receipt = self.step(self.pending, ["LastBatch"], "live", "LastBatch")
        self.assertEqual(same, self.pending)
        self.assertEqual(batch_worker.recover(receipt, self.run_id, "live")["action"], self.resume)
        self.assertFalse(any(direct_batch.read(same, ["LastBatch"])[1].values()))
        renewed = [self.page(self.pending, "note", i) for i in range(20)]
        view = task_probe.isolated(batch_worker, run=self.run_id, writer="note", pages=renewed)
        self.assertEqual(view, dict(self.draft, second=["note", ["Ids", ["A", "D"]]]))
        self.assertEqual(renewed, self.pages)
        self.assertEqual(self.recover(self.new, "next"), dict(self.repair, second=["next", ["Ids", ["A", "D"]]]))

    def test_reread_after_305_newer_entries_skips_the_same_prefix_again(self):
        run = self.header["run"]
        roles = {key: role for role, key in self.header["keys"].items()}
        state = direct_batch.initial()
        for row in self.rows[1:150]:
            _, state, _, _ = direct_batch.transition(
                state, roles[row["signer"]], row["signal"], row["deploy"], run=run)
        for n in range(100):
            for i, (actor, signal, kind) in enumerate(page_cost.query(state[0][2][1])):
                state, _ = direct_cost.step(state, run, actor, signal, f"query-{n}-{i}", kind)
        for signal in (["LastBatch"], ["BatchPage", "local-104", "0"]):
            result, work = direct_batch.read(state, signal)
            self.assertEqual(result, self.rows[104]["receipt"]["details"][1])
            self.assertEqual(work["newer"], 305)
            self.assertEqual(work["taken"], 10)

    def test_two_continuations_against_each_page_and_late_delivery(self):
        for i, (_, original) in enumerate(self.pages):
            for order in permutations(("left", "right", "read")):
                state, winner = self.pending, None
                for action in order:
                    if action == "read":
                        page = self.page(state, "note", i)
                        if winner:
                            self.assertEqual(page[1]["details"][1], ["Displaced", "note", str(i), winner])
                            with self.assertRaisesRegex(ValueError, "displaced"):
                                self.recover(self.pages[:i] + [page])
                        else:
                            self.assertEqual(page[1], original)
                    else:
                        state, _ = self.step(state, self.resume, action, "Ignored" if winner else "Note")
                        winner = winner or action
                self.assertEqual(state[:4], self.second[:4])
                self.assertEqual(state[4][-1], winner)
                # Delay delivery until both competing commands have finished.
                if order[0] == "read":
                    view = self.recover(self.pages[:i] + [page])
                    if i == 19:
                        self.assertIsNone(view["action"])
                        self.assertEqual(view["offer"], self.draft["offer"])
                    else:
                        self.assertEqual(view, dict(next_page=["BatchPage", "note", str(i+1)]))

    def test_exact_full_end_missing_page_wrong_format_or_premature_end(self):
        for pages, writer, last in ((self.pages, "note", 14), (self.new, "next", 16)):
            self.assertEqual([part[1]["details"][1][3] for part in pages], ["More"]*19 + ["End"])
            self.assertEqual(len(pages[-1][1]["details"][1][-1]), last)
            for bad in (pages[:1] + pages[2:], pages + pages[:1], pages[:2] + pages[1:]):
                with self.assertRaises(ValueError):
                    self.recover(bad, writer)
            for i in range(19):
                cut = deepcopy(pages[:i+1])
                cut[-1][1]["details"][1][3] = "End"
                with self.assertRaises(ValueError):
                    self.recover(cut, writer)
        for i in range(20):
            with self.assertRaises(ValueError):
                self.recover(self.pages[:i] + [self.new[i]] + self.pages[i+1:])
        for form, flag in (("Page", 20), ("Slice", 20), ("Slice", "unknown")):
            pages = deepcopy(self.pages)
            pages[1][1]["details"][1][0:4] = [form, "note", "1", flag]
            with self.assertRaises(ValueError):
                self.recover(pages)

    def test_broken_tail_fails_when_reached_and_does_not_revive_the_call(self):
        broken = deepcopy(self.second)
        tail = broken[0][3][1][2][2]
        for _ in range(17):
            tail = tail[2]
        tail[:] = []
        self.assertEqual(self.page(broken, "next", 0), self.new[0])
        failed = self.page(broken, "next", 1)
        self.assertEqual(failed[1]["details"][1], ["Incomplete"])
        with self.assertRaises(ValueError):
            self.recover([self.new[0], failed], "next")
        self.assertEqual(self.step(broken, self.resume, "retry", "Ignored")[0], broken)
        for index in (0, 2, 3):
            broken = deepcopy(self.first)
            broken[4][index] = ["Broken"]
            self.assertEqual(self.page(broken, "note", 0)[1]["details"][1], ["Incomplete"])
        broken[0][3][1] = []
        self.assertEqual(self.page(broken, "note", 0)[1]["details"][1], ["Incomplete"])

    def test_no_other_reader_or_caller_supplied_offset_can_select_the_answer(self):
        self.assertEqual(direct_batch.read(direct_batch.initial(), ["LastBatch"])[0], [])
        for role in ("owner", "agent", "helper"):
            for signal in (["LastBatch"], ["BatchPage", "note", "0"]):
                self.assertEqual(direct_batch.transition(self.first, role, signal, "x", run=self.run_id),
                                 ("Ignored", self.first, ["Quiet"], []))
        for key in ("20", "-1", "00", 0, [], "9"*5000):
            self.assertEqual(direct_batch.read(self.first, ["BatchPage", "note", key])[0], ["Incomplete"])
        for signal in (["BatchPage", "note", "0", [["User", "other"]]], ["IndexBatch", "note", "0"]):
            self.assertEqual(self.step(self.first, signal, "x", "Ignored")[0], self.first)

    def test_replay_requires_the_settled_slice_from_this_installation(self):
        for n in (87, 105, 151, 206):
            for fault in ("missing", "pending", "changed"):
                rows = self.rows.copy()
                rows[n-1] = deepcopy(rows[n-1])
                if fault == "missing":
                    del rows[n-1]
                elif fault == "pending":
                    rows[n-1]["status"] = "pending"
                else:
                    rows[n-1]["receipt"]["details"][1][3] = "More"
                with self.assertRaises(ValueError):
                    gslt_probe.execute(self.path, self.header, saved=iter(rows))
        with self.assertRaisesRegex(ValueError, "wrong deploy term"):
            gslt_probe.execute(self.path, dict(self.header, protocol="paged-batch"), saved=iter(self.rows))
