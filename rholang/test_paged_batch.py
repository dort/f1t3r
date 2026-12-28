"""Recover one completed question across interruptions and a competing second Note."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from . import batch_worker, deferred_batch, direct_batch, evidence, gslt_probe, helpers, page_cost, paged_batch, task_probe
from . import flat_batch, window_batch
from .deploy import digest


class PageKeyTests(unittest.TestCase):
    def test_rendered_terms_interpolate_numbers_and_only_stringify_names(self):
        # Integer toString aborts the deploy on this node. Check the rendered
        # routes, including the index status branches the Note fixture skips.
        for kernel, counts in ((paged_batch, {"index": 4}), (deferred_batch, {"step": 2, "page": 2}),
                               (direct_batch, {"page": 1}), (window_batch, {"page": 2}), (flat_batch, {"page": 1})):
            source = kernel.install("0" * 32, evidence.KEYS)
            self.assertIn("*actual.toString()", source)
            self.assertNotIn(".toString(", re.sub(r"\*\w+\.toString\(\)", "", source))
            self.assertNotIn('"${n}" % {', source)
            for field, count in counts.items():
                self.assertEqual(source.count('"${n}" %% {"n": ' + field + '}'), count)

    def test_exact_single_percent_terms_replay_without_mixing_versions(self):
        # Rendered at 68ee6d2. Window and Flat never had integer toString.
        for kernel, old in (
            (paged_batch, "d73c120d1e6e2ec9990b9ef75cf1a800eeaf0935c2388bb59684603d984de817"),
            (deferred_batch, "b4b8c8fa720efb93771a9b91852d33c70a94cb4590db85980036e520eec52fec"),
            (direct_batch, "930ed8f1fd855b0524aa3bb2eb85bbae68a59746080745bbc2c717969138f28a"),
            (window_batch, "99b2b456d522074fc22d3ef1cee87849d81244dad7a379414c2809276139a5e9"),
            (flat_batch, "67d298bfa35277e2f1aabde79923870e14bb9b45471dfe2758988bfa20d43735"),
        ):
            source = kernel.install("0" * 32, evidence.KEYS)
            self.assertNotEqual(digest(source), old)
            self.assertEqual(digest(gslt_probe.replay_page_source(source, old)), old)
            if kernel in (window_batch, flat_batch):
                never_used = source.replace('("${n}" %% {"n": page})', "page.toString()")
                with self.assertRaisesRegex(ValueError, "wrong deploy term"):
                    gslt_probe.replay_page_source(source, digest(never_used), had_to_string=False)
            if source.count("%%") > 1:
                with self.assertRaisesRegex(ValueError, "wrong deploy term"):
                    gslt_probe.replay_page_source(source, digest(source.replace("%%", "%", 1)))

    def test_only_exact_pre_fix_installations_can_replay(self):
        # Simulated terms from 4ae9095, rendered with the same run and roles.
        for kernel, original in (
            (paged_batch, "b7fbde3f19859ad2df2801fd10be655828d83bccfdd6020d7c1ac864b8f3e3bc"),
            (deferred_batch, "383a26a326e6b8b870063f449474732fae601742e84145579df68c622d5de72d"),
            (direct_batch, "e407bc3f772ae7558f50b8540f95b38aa246a9eaba7cca651362ff6ec662e195"),
        ):
            source = kernel.install("0" * 32, evidence.KEYS)
            self.assertNotEqual(digest(source), original)
            self.assertEqual(digest(gslt_probe.replay_page_source(source, original)), original)
            with self.assertRaisesRegex(ValueError, "wrong deploy term"):
                gslt_probe.replay_page_source(kernel.install("1" * 32, evidence.KEYS), original)


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.directory = Path(tmp.name) / "paged"
        cls.result = gslt_probe.drive(cls.directory, "Replace", protocol="paged-batch")
        state, run = page_cost.long_history(cls.directory)
        cls.run_id = run
        state, signal, expected = page_cost.prepare(state, run)
        cls.first, cls.pages, cls.cost = page_cost.measure(state, run, signal, "note", expected)
        cls.pending, cls.resume, expected = page_cost.prepare(cls.first, run, repair=True)
        cls.second, cls.new, cls.repair = page_cost.measure(cls.pending, run, cls.resume, "next", expected)

    def recover(self, pages, writer="note"):
        return batch_worker.recover_pages(pages, self.run_id, writer)

    def read(self, state, signal, name="reader"):
        return page_cost.read(state, self.run_id, signal, name)

    def test_separate_installation_and_joined_read_routes(self):
        term = paged_batch.install(self.run_id, evidence.KEYS)
        self.assertNotRegex(term, r"PAGE_WIDTH|PEEK|READ_CALL|READ_KIND|PAGE_SIGNAL|RUN_ID|EXTENSION_|[A-Z]+_PK")
        self.assertEqual(term.count("cell!("), 2)
        self.assertEqual(term.count("archive!("), 2)
        self.assertEqual(term.count(" <- archive)"), 1)
        self.assertEqual(term.count("@latest <<- cell & @previous <<- archive)"), 2)
        self.assertIn("for (@record <- indexed; _ <- archive)", term)
        self.assertIn("if (items.length() == 16)", term)
        self.assertIn("readPage!(latest, previous, [writer], key, *result)", term)
        self.assertEqual(self.result["observations"], 206)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.directory, "Replace", protocol="paged-batch", shard=True)
        header, *rows = helpers.read(self.directory / "trace.jsonl")
        with self.assertRaisesRegex(ValueError, "wrong deploy term"):
            gslt_probe.execute(self.directory, dict(header, protocol="archived-batch"), saved=iter(rows))

    def test_smaller_replies_more_requests_and_the_cost_of_the_note(self):
        self.assertEqual(self.cost, dict(entries=318, pages=20, cell_write=13357, archive_write=13016,
                                         index_write=8974, archive_read=13119, largest_page=1236, total_reads=11175,
                                         archive_request=260, page_requests=5457))
        self.assertEqual(self.repair, dict(entries=320, pages=20, cell_write=13938, archive_write=13357,
                                           index_write=9290, archive_read=13460, largest_page=1554, total_reads=11491,
                                           archive_request=260, page_requests=5457))
        self.assertEqual([len(p[-1]["details"][1][-1]) for p in self.pages], [16]*19 + [14])
        self.assertEqual([len(p[-1]["details"][1][-1]) for p in self.new], [16]*20)
        old, new = self.recover(self.pages), self.recover(self.new, "next")
        self.assertEqual(old["first"][0], "Revise")
        self.assertEqual(new["first"][0], "Compared")
        self.assertEqual(old["second"][1], new["second"][1])
        self.assertEqual(old["offer"][2][1], new["offer"][2][1])
        self.assertNotEqual(old["offer"], new["offer"])
        self.assertIsNone(old["action"])
        self.assertIsNone(new["action"])

    def test_lose_prefix_and_read_it_again_during_a_pending_repair(self):
        # Unpinned discovery must still report the live obligation.
        read, receipt = self.read(self.pending, ["LastBatch"])
        current = batch_worker.recover(receipt, self.run_id, read)
        self.assertEqual(current["action"], self.resume)
        # A replacement has just the earlier Note ID and no cached history.
        fresh = [self.read(self.pending, ["BatchPage", "note", str(i)], f"fresh-{i}") for i in range(20)]
        view = task_probe.isolated(batch_worker, pages=fresh, run=self.run_id, writer="note")
        self.assertEqual(view, self.recover(self.pages))
        self.assertNotEqual(view["offer"], current["offer"])
        self.assertIsNone(view["action"])
        self.assertEqual(self.recover(self.pages[:1] + fresh[1:]), view)
        for actor in ("owner", "agent", "helper"):
            for signal in (["LastBatch"], ["BatchPage", "note", "0"]):
                self.assertEqual(paged_batch.transition(self.pending, actor, signal, "wrong", run=self.run_id),
                                 ("Ignored", self.pending, ["Quiet"], []))

    def test_displacement_at_every_cut_and_a_late_reply_after_completion(self):
        for i in range(20):
            signal = ["BatchPage", "note", str(i)]
            if i:
                self.assertEqual(self.recover(self.pages[:i]), dict(next_page=signal))
            stale = self.read(self.second, signal)
            self.assertEqual(stale[1]["details"][1], ["Displaced", "note", str(i), "next"])
            with self.assertRaisesRegex(ValueError, "displaced"):
                self.recover(self.pages[:i] + [stale])
        # A reply read before replacement may arrive late. It finishes
        # the historical question and makes no claim about the live job.
        late = self.read(self.pending, ["BatchPage", "note", "19"])
        self.assertEqual(self.recover(self.pages[:-1] + [late]), self.recover(self.pages))
        self.assertEqual(self.read(self.second, ["LastBatch"])[1]["details"][1][1], "next")

    def test_two_competing_continuations_against_each_page(self):
        for i in range(20):
            for order in permutations(("left", "right", "read")):
                state, winner = self.pending, None
                for actor in order:
                    if actor == "read":
                        part = self.read(state, ["BatchPage", "note", str(i)])[1]["details"][1]
                        expected = ["Displaced", "note", str(i), winner] if winner else self.pages[i][1]["details"][1]
                        self.assertEqual(part, expected)
                    else:
                        state, _, _ = page_cost.step(state, self.run_id, "runner", self.resume, actor,
                                                     "Ignored" if winner else "Note")
                        winner = winner or actor
                self.assertEqual(state[:4], self.second[:4])
                self.assertEqual(state[4], [winner])
                self.assertEqual(state[5][0][3], [winner, ["Ids", ["A", "D"]]])

    def test_no_mixed_questions_even_with_equal_page_counts_and_answers(self):
        for a, b, writer in ((self.pages, self.new, "note"), (self.new, self.pages, "next")):
            for i in range(20):
                with self.assertRaisesRegex(ValueError, "wrong batch page"):
                    self.recover(a[:i] + [b[i]] + a[i+1:], writer)
                # Inject just the other page's payload, retaining every ID.
                pages = deepcopy(a)
                pages[i][1]["details"][1][-1] = b[i][1]["details"][1][-1]
                with self.assertRaisesRegex(ValueError, "turn boundary|wrong offered"):
                    self.recover(pages, writer)

    def test_missing_reordered_duplicated_or_inconsistent_pages(self):
        for pages in ([], [None], [["r", None]], self.pages[1:], self.pages + self.pages[-1:],
                      self.pages[:1] + self.pages[2:], self.pages[:2] + self.pages[1:],
                      self.pages[:1] + self.pages[2:3] + self.pages[1:2] + self.pages[3:]):
            with self.assertRaises(ValueError):
                self.recover(pages)
        for path, value in (
            ((0, 0), "another"), ((0, 1, "run"), "other"), ((1, 1, "effect"), ["RunTool"]),
            ((1, 1, "kind"), "LastBatch"), ((0, 1, "details", 1, 4, 0), 10**12),
            ((0, 1, "details", 1, 4, 3, 0), "next"), ((1, 1, "details", 1, 3), 21),
            ((1, 1, "details", 1, 4), ["again"]), ((1, 1, "details", 1, 5), [["Rested"]]),
            ((19, 1, "details", 1, 5), []), ((19, 1, "details", 1, 5), [["Rested"]]*17),
        ):
            pages = deepcopy(self.pages)
            field = pages
            for key in path[:-1]:
                field = field[key]
            field[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.recover(pages)
        pages = deepcopy(self.pages)
        pages[1][0] = pages[1][1]["details"][0] = pages[0][0]
        with self.assertRaisesRegex(ValueError, "repeated"):
            self.recover(pages)

    def test_damaged_index_cannot_hide_a_pending_call_or_reuse_an_old_page(self):
        for state in (self.first, self.pending):
            for archive in ([], ["Incomplete"], self.second[5]):
                broken = [*state[:5], archive]
                result = self.read(broken, ["LastBatch"])[1]["details"][1]
                self.assertEqual(result[0], "Continue" if state is self.pending else "Incomplete")
                self.assertEqual(self.read(broken, ["BatchPage", "note", "1"])[1]["details"][1], ["Incomplete"])
        for wrong in (self.second[5][2]["1"], self.first[5][2]["2"], []):
            index = deepcopy(self.first[5])
            index[2]["1"] = wrong
            self.assertEqual(paged_batch.read_page(["note"], index, ["note"], "1"), ["Incomplete"])
        for key in ("-1", "20", "01", []):
            self.assertEqual(self.read(self.first, ["BatchPage", "note", key])[1]["details"][1], ["Incomplete"])

    def test_an_unindexable_completion_replaces_the_old_record_without_permitting_a_retry(self):
        # Inject a broken tail below the two Did entries of the new pair.
        # The live Note can finish even though the original prompt is lost.
        state = deepcopy(self.pending)
        state[0][3][1][2] = ["Broken"]
        after, _, _ = page_cost.step(state, self.run_id, "runner", self.resume, "gap", "Note")
        self.assertEqual(after[4:], [["gap"], ["Incomplete"]])
        for signal in (["LastBatch"], ["BatchPage", "note", "1"]):
            self.assertEqual(self.read(after, signal)[1]["details"][1], ["Incomplete"])
        self.assertEqual(paged_batch.transition(after, "runner", self.resume, "retry", run=self.run_id),
                         ("Ignored", after, ["Quiet"], []))

    def test_a_plausible_change_inside_a_page_still_needs_a_verified_receipt(self):
        header, *rows = helpers.read(self.directory / "trace.jsonl")
        receipt = rows[150]["receipt"]
        page = receipt["details"][1]
        self.assertEqual(page[:4], ["Page", "local-104", "0", 1])
        # Change a past input, keeping every writer, turn boundary and count.
        item = next(entry for entry in page[-1] if entry[0] == "User")
        item[1] = "query.2"
        view = self.recover([["local-151", receipt]], "local-104")
        self.assertNotEqual(view["offer"], rows[88]["receipt"]["effect"])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            gslt_probe.execute(self.directory, header, saved=iter(rows))
