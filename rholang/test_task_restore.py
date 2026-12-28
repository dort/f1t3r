"""A worker returning with revision one's cache must use the live writer, even after rollback."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID

from . import evidence, gslt_probe, helpers, task_correction, task_restore, task_worker


class RestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "restored"
        control = Path(tmp.name) / "original"
        with patch.object(gslt_probe.uuid, "uuid4", return_value=UUID(int=1)):
            cls.result = gslt_probe.drive(cls.path, "Replace", protocol="task-restore")
            gslt_probe.drive(control, "Replace", protocol="task-correction")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.original = helpers.read(control / "trace.jsonl")[1:]
        cls.run_id = cls.header["run"]

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def state(self, n):
        return self.receipt(n)["state"]

    def view(self, n, cached=None):
        return task_worker.refresh(self.receipt(n), self.run_id, f"local-{n}", cached)

    def apply(self, state, actor, signal):
        return task_restore.transition(state, actor, signal, "later", run=self.run_id)

    def refused(self, state, actor, signal):
        before = deepcopy(state)
        self.assertEqual(self.apply(state, actor, signal), ("Ignored", before, ["Quiet"], []))

    def test_projection_matches_three_full_inspections_without_changing_the_turns(self):
        source = task_restore.install(self.run_id, evidence.KEYS)
        original = task_correction.install(self.run_id, evidence.KEYS)
        self.assertNotIn('"Refresh"', original)
        self.assertEqual(source.count("cell!("), 2)
        read = source.split('["Refresh"]] =>')[1].split('["Inspect"]] =>')[0]
        self.assertIn("@facts, @store, @job <<- cell", read)
        self.assertNotIn('"state"', read)
        self.assertNotIn("govern!", read)
        for i, previous in enumerate(self.original[1:], 2):
            if i in (22, 99, 138):
                facts, store, job = previous["receipt"]["state"]
                self.assertEqual(job, [])
                self.assertEqual(self.receipt(i), dict(run=self.run_id, kind="Refreshed", effect=["Quiet"],
                                                       details=[f"local-{i}", facts[2][1], store]))
            else:
                self.assertEqual(self.rows[i-1], previous)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", shard=True, protocol="task-restore")

    def test_no_idle_read_during_a_turn_comparison_or_buffered_pause(self):
        for i in (2, 18, 27, 37, 43, 54, 63, 68, 74, 82, 94, 114, 178, 182):
            self.refused(self.state(i), "runner", ["Refresh"])
        for i in (20, 97, 134):
            for actor in ("agent", "helper", "owner"):
                self.refused(self.state(i), actor, ["Refresh"])

    def test_same_manifest_does_not_restore_old_rows_or_the_old_writer(self):
        cached = self.view(22)
        self.assertEqual(self.result["refreshes"], [
            [1, "local-20", "local-20", None], [2, "local-97", "local-97", False],
            [3, "local-134", "local-20", True], [3, "local-134", "local-20", True]])
        repaired, restored = (self.view(n, cached) for n in (99, 138))
        self.assertEqual(repaired["fallback"], cached["manifest"])
        self.assertEqual(restored["manifest"], cached["manifest"])
        self.assertEqual(restored["fallback"], [])
        self.assertEqual(restored["rows"], cached["rows"] + [["C", "waiting"], ["D", "open"]])
        cached.update(counter=["Zero"], base="obsolete", revision=99, rows=[])
        self.assertEqual(self.view(138, cached), restored)
        self.assertEqual(self.receipt(143)["details"], ["local-134", ["Ids", ["A", "D"]], []])

    def test_current_number_cannot_rescue_an_old_writer(self):
        for i, old in ((99, ["local-20"]), (138, ["local-20", "local-97"])):
            before = self.state(i-1)
            view = self.view(i)
            for event in ("query", "query-send"):
                for writer in old:
                    self.refused(before, "agent", ["Event", view["counter"], writer, event])
                self.refused(before, "agent", ["Event", self.view(22)["counter"], view["base"], event])
                signal = ["Event", view["counter"], view["base"], event]
                self.assertEqual(self.apply(before, "agent", signal)[0], "Hear")
            for decision in self.result["decisions"]:
                self.refused(before, "owner", decision)
        self.refused(self.state(98), "agent", ["AddD", "local-20"])
        self.refused(self.state(98), "owner", ["Rollback", "local-20"])

    def test_add_d_can_change_rows_between_refresh_and_hear(self):
        # A revision describes code. A question cannot freeze the input rows.
        kind, _, effect, details = self.apply(self.state(131), "runner", ["Refresh"])
        read = dict(run=self.run_id, kind=kind, effect=effect, details=details)
        view = task_worker.refresh(read, self.run_id, "later", self.view(22))
        signal = ["Event", view["counter"], view["base"], "query"]
        self.assertEqual(view["rows"][-1], ["C", "waiting"])
        for i, want in ((131, ["A", "C"]), (132, ["A", "C", "D"])):
            kind, heard, *_ = self.apply(self.state(i), "agent", signal)
            self.assertEqual(kind, "Hear")
            _, asked, offer, _ = self.apply(heard, "agent", ["Step"])
            self.assertEqual(offer[2][1], self.state(i)[1])
            result = self.apply(asked, "helper", ["Answer", view["counter"], ["Wants", "open_tasks"]])
            self.assertEqual(result[3], ["local-97", ["Ids", want], []])
        self.refused(self.state(134), "agent", signal)

    def test_fresh_lesson_requires_the_new_base_and_rejection_even_for_identical_clauses(self):
        self.assertEqual(self.result["observations"], 182)
        for i, target in ((150, 152), (155, 157), (166, 169)):
            fresh = self.rows[target-1]["signal"]
            for j, old in enumerate(("local-20", "local-97"), i):
                stale = deepcopy(fresh)
                if target == 152:
                    stale[2] = old
                else:
                    stale[2][1] = old
                self.assertEqual(self.rows[j-1]["signal"], stale)
                self.assertEqual(self.receipt(j)["kind"], "Ignored")
        self.assertEqual(self.receipt(161)["details"][-1], ["Witness", "done", "No", "Yes"])
        _, number, (_, base, prior, draft) = self.rows[168]["signal"]
        self.assertEqual((base, prior, draft), ("local-134", "local-157", self.rows[83]["signal"][2][3]))
        self.refused(self.state(165), "helper", ["Answer", number, ["Define", base, "local-74", draft]])
        ad, acd = ["Ids", ["A", "D"]], ["Ids", ["A", "C", "D"]]
        facts, store, pending = self.state(182)
        self.assertEqual(store, self.state(134)[1])
        self.assertEqual(pending[-1], [["Keep", ad, []], ["Augment", ad, acd], ["Replace", acd, []]])
        self.assertEqual(self.result["final"], ["AwaitOwner", "local-169", "local-173"])
        history = self.state(148)[0][3][1]
        for entry in (["User", "include-waiting"], ["Did", "propose", self.receipt(161)["details"]],
                      ["Did", "propose", pending], ["Rested"]):
            history = ["Add", entry, history]
        self.assertEqual(facts[3][1], history)
        for kind in ("Adopted", "Started", "Recorded"):
            self.assertEqual(sum(r["receipt"]["kind"] == kind for r in self.rows), 2)

    def test_keep_also_needs_fresh_rows_and_augment_keeps_the_shadow_separate(self):
        for choice, size in (("Keep", 160), ("Augment", 182)):
            path = self.path.parent / choice
            result = gslt_probe.drive(path, choice, protocol="task-restore")
            rows = helpers.read(path / "trace.jsonl")
            self.assertEqual(result["observations"], size)
            self.assertEqual(result["final"][0], "AwaitOwner")
            self.assertEqual(result["queries"][1][1], ["A"])
            _, _, store = rows[99]["receipt"]["details"]
            self.assertEqual(store[4][-1], ["C", "waiting"])
            if choice == "Keep":
                self.assertEqual(result["refreshes"][1], [1, "local-20", "local-20", True])
            else:
                self.assertEqual(rows[104]["receipt"]["details"][2], ["Ids", ["A", "C"]])
                self.assertEqual(result["refreshes"], self.result["refreshes"])

    def test_reader_checks_the_run_read_and_consistency_of_writers(self):
        original = self.view(22)
        for run, read in (("other", "local-138"), (self.run_id, "local-22")):
            with self.assertRaisesRegex(ValueError, "matching settled refresh"):
                task_worker.refresh(self.receipt(138), run, read, original)
        for n, field, value in ((22, 0, True), (99, 1, "local-20"), (99, 3, []),
                                (138, 0, 1), (138, 1, "local-20"), (138, 1, "local-138")):
            changed = self.receipt(n)
            changed["details"][2][field] = value
            with self.assertRaises(ValueError):
                task_worker.refresh(changed, self.run_id, f"local-{n}", original)
        with self.assertRaisesRegex(ValueError, "matching settled refresh"):
            task_worker.refresh(self.receipt(181), self.run_id, "local-181", original)

    def test_replay_binds_a_plausible_rollback_writer_to_its_actual_receipt(self):
        def verify(rows):
            return gslt_probe.execute(self.path, self.header, saved=iter(rows))

        # The read alone cannot tell which of two plausible writers restored it.
        changed = deepcopy(self.rows)
        read = changed[137]["receipt"]
        read["details"][2][1] = "local-135"
        view = task_worker.refresh(read, self.run_id, "local-138", self.view(22))
        self.assertEqual(view["base"], "local-135")
        self.refused(self.state(137), "agent", ["Event", view["counter"], view["base"], "query"])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            verify(changed)
        for i in (22, 99, 134, 138, 149, 169, 173, 182):
            with self.assertRaises(ValueError):
                verify(self.rows[:i-1])
            unsettled = self.rows.copy()
            unsettled[i-1] = dict(unsettled[i-1], status="pending")
            with self.assertRaises(ValueError):
                verify(unsettled)
