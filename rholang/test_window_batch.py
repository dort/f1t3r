"""Reader loss, missing prefixes and stale writers in the one-page MM2 experiment."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import batch_worker, direct_batch, evidence, gslt_probe, helpers, index_cost, page_cost, task_probe
from . import window_batch, window_cost


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base, cls.path = Path(tmp.name) / "paged", Path(tmp.name) / "window"
        gslt_probe.drive(cls.base, "Replace", protocol="paged-batch")
        seed, cls.run_id, cls.command, cls.draft = index_cost.fixture(cls.base, 100)
        cls.first, _ = cls.step(seed, cls.command, "note", "Note")
        cls.pending, cls.resume, cls.repair = page_cost.prepare(cls.first, cls.run_id, repair=True)
        cls.second, _ = cls.step(cls.pending, cls.resume, "next", "Note")
        cls.report = gslt_probe.drive(cls.path, "Replace", protocol="window-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")

    @classmethod
    def step(cls, state, signal, deploy="reader", kind=None):
        return window_cost.step(state, cls.run_id, "runner", signal, deploy, kind or signal[0])

    def test_only_save_takes_the_window_and_it_never_takes_the_live_cell(self):
        source = window_batch.install(self.run_id, evidence.KEYS)
        self.assertNotRegex(source, r"PAGE_WIDTH|RUN_ID|PEEK|COMPLETED_BATCH|\w+_PK|page.toString")
        self.assertEqual(source.count(" <- archive)"), 1)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertEqual(source.count("cell!("), 2)
        self.assertIn("@saved <<- cell & @previous <<- archive", source)
        self.assertIn("for (@facts, _, _, _, @saved <<- cell)", source)
        self.assertIn('("${n}" %% {"n": page}) == key', source)
        live = '["' + self.run_id + '", signal] =>'
        self.assertEqual(source.split(live)[1], direct_batch.install(self.run_id, evidence.KEYS).split(live)[1])
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="window-batch", shard=True)

    def test_first_and_final_replies_lost_no_repeated_walk(self):
        result = window_cost.compare(self.base)
        for key, size, total, largest, last, count, depth in (
            ("first", 15446, 120332, 11025, 1150, 318, 209),
            ("repair", 16038, 122074, 11357, 1468, 320, 210),
        ):
            self.assertEqual(result[key], dict(entries=count, note_cell=size, saves=20, total_writes=total,
                                               largest_write=largest, last_write=last, direct_skips=3040,
                                               work=dict(newer=0, skipped=0, taken=count, nexts=depth)))

    def test_each_lost_reply_and_duplicate_retains_exactly_one_page(self):
        for state, writer, expected in ((self.first, "note", self.draft), (self.second, "next", self.repair)):
            pages = []
            for i in range(20):
                save, read = ["SavePage", writer, str(i)], ["BatchPage", writer, str(i)]
                state, receipt = self.step(state, save, "write")
                part = receipt["details"][1]
                self.assertEqual(state[5][2], part)
                self.assertEqual(part, direct_batch.read(state[:5], read)[0])
                self.assertEqual(page_cost.entries(state[5][1]), max(0, page_cost.entries(expected["offer"][2][3])-16*(i+1)))
                self.assertEqual(part[3], "End" if i == 19 else "More")
                for request in (read, save):
                    same, answer, work = window_batch.page(state, request)
                    self.assertEqual((same, answer), (state[5], part))
                    self.assertFalse(any(work.values()))
                ident = f"reread-{i}"
                pages.append([ident, self.step(state, read, ident)[1]])
            self.assertEqual(batch_worker.recover_pages(pages, self.run_id, writer),
                             dict(expected, second=[writer, ["Ids", ["A", "D"]]]))
            after, reply = self.step(state, ["SavePage", writer, "20"])
            self.assertEqual((after, reply["details"][1]), (state, ["Incomplete"]))

    def test_lost_prefix_while_repair_pending_and_another_reader_ahead(self):
        state = self.pending
        for i in range(20):
            state, _ = self.step(state, ["SavePage", "note", str(i)])
        _, live = self.step(state, ["LastBatch"])
        self.assertEqual(batch_worker.recover(live, self.run_id, "reader")["action"], self.resume)
        pages, skipped = [], 0
        for i in range(20):
            name, signal = f"read-{i}", ["BatchPage", "note", str(i)]
            _, _, work = window_batch.page(state, signal)
            skipped += work["skipped"]
            self.assertEqual(work["newer"], int(i != 19))
            same, receipt = self.step(state, signal, name)
            self.assertEqual(same, state)
            pages.append([name, receipt])
        self.assertEqual(skipped, 2736)
        result = task_probe.isolated(batch_worker, pages=pages, run=self.run_id, writer="note")
        self.assertEqual(result, dict(self.draft, second=["note", ["Ids", ["A", "D"]]]))
        self.assertEqual(self.step(state, ["SavePage", "note", "0"])[0], state)

    def test_next_save_against_repair_and_a_second_reader_at_every_position(self):
        current = self.pending
        for i in range(20):
            save = ["SavePage", "note", str(i)]
            expected = direct_batch.read(current[:5], ["BatchPage", "note", str(i)])[0]
            for order in permutations(("save", "repair", "new", "read")):
                state = current
                for action in order:
                    replaced = state[4][-1] == "next"
                    old = state[5]
                    if action == "repair":
                        state, _ = self.step(state, self.resume, "next", "Note")
                        self.assertEqual(state[5], old)
                    elif action == "new":
                        state, reply = self.step(state, ["SavePage", "next", "0"])
                        if replaced:
                            self.assertEqual(reply["details"][1][:3], ["Slice", "next", "0"])
                        else:
                            self.assertEqual(state[5], old)
                    else:
                        signal = save if action == "save" else ["BatchPage", "note", str(i)]
                        state, reply = self.step(state, signal)
                        want = ["Displaced", "note", str(i), "next"] if replaced else expected
                        self.assertEqual(reply["details"][1], want)
                        if replaced or action == "read":
                            self.assertEqual(state[5], old)
                self.assertEqual(state[:5], self.second[:5])
                if order.index("new") > order.index("repair"):
                    self.assertEqual(state[5][2][1:3], ["next", "0"])
            current, _ = self.step(current, save)
            # The old write may publish after Note, but no new writer can
            # take the archive in the gap. A joined read first checks the cell.
            late = [*self.second[:5], current[5]]
            displaced = self.step(late, ["BatchPage", "note", str(i)])[1]
            self.assertEqual(displaced["details"][1], ["Displaced", "note", str(i), "next"])
            self.assertEqual(self.step(late, ["SavePage", "next", "0"]),
                             self.step(self.second, ["SavePage", "next", "0"]))

    def test_no_caller_tail_wrong_role_or_noncanonical_position(self):
        for role in ("agent", "helper", "owner"):
            for signal in (["SavePage", "note", "0"], ["BatchPage", "note", "0"], ["LastBatch"]):
                self.assertEqual(window_batch.transition(self.first, role, signal, "x", run=self.run_id),
                                 ("Ignored", self.first, ["Quiet"], []))
        self.assertEqual(self.step(self.first, ["SavePage", "note", "0", ["Nil"]], kind="Ignored")[0], self.first)
        for key in ("1", 0, [], "00", "-1", "9"*5000):
            state, reply = self.step(self.first, ["SavePage", "note", key])
            self.assertEqual((state, reply["details"][1]), (self.first, ["Incomplete"]))
        self.assertEqual(self.step(window_batch.initial(), ["SavePage", "other", "0"])[1]["details"][1], [])

    def test_broken_tail_cannot_reopen_or_roll_back_the_live_call(self):
        state, _ = self.step(self.first, ["SavePage", "note", "0"])
        broken = deepcopy(state)
        broken[5][1] = ["Broken"]
        same, reply = self.step(broken, ["SavePage", "note", "1"])
        self.assertEqual((same, reply["details"][1]), (broken, ["Incomplete"]))
        self.assertEqual(self.step(same, self.command, kind="Ignored")[0], broken)
        self.assertEqual(self.step(same, ["BatchPage", "note", "1"])[1]["details"][1],
                         direct_batch.read(state[:5], ["BatchPage", "note", "1"])[0])
        window_cost.step(same, self.run_id, "agent", ["Step"], "go", "Ask")

    def test_replay_refuses_missing_or_altered_save_even_if_a_later_read_succeeds(self):
        self.assertEqual(self.report["observations"], 218)
        for n in (88, 110, 160, 217):
            self.assertEqual(self.rows[n-1]["signal"][0], "SavePage")
            for fault in ("pending", "changed", "missing"):
                rows = self.rows.copy()
                rows[n-1] = deepcopy(rows[n-1])
                if fault == "missing":
                    del rows[n-1]
                elif fault == "pending":
                    rows[n-1]["status"] = "pending"
                else:
                    rows[n-1]["receipt"]["details"][1][1] = "other"
                with self.assertRaises(ValueError):
                    gslt_probe.execute(self.path, self.header, saved=iter(rows))


if __name__ == "__main__":
    unittest.main()
