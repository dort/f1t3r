"""Lost acknowledgements, competing owner choices and reuse of the same MM2 draft."""
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID

from . import evidence, gslt_probe, helpers, task_decision, task_restore, task_worker


class DecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "decisions"
        with patch.object(gslt_probe.uuid, "uuid4", return_value=UUID(int=1)):
            cls.result = gslt_probe.drive(cls.path, "Replace", protocol="task-decision")
            gslt_probe.drive(cls.path.parent / "control", "Replace", protocol="task-restore")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.run_id = cls.header["run"]
        cls.first, cls.second = cls.result["decisions"]
        # Branch from the cell itself. It includes a fourth, private field absent from Inspect.
        state = task_decision.initial()
        cls.states = {1: state}
        for i, row in enumerate(cls.rows[1:], 2):
            actor = next(role for role, key in evidence.KEYS.items() if row["signer"] == key)
            _, state, _, _ = task_decision.transition(state, actor, row["signal"], row["deploy"], run=cls.run_id)
            cls.states[i] = state

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def apply(self, state, cmd, writer="later", actor="owner"):
        return task_decision.transition(state, actor, cmd, writer, run=self.run_id)

    def read(self, state, decision):
        _, ticket, check, _ = decision
        kind, same, effect, details = self.apply(state, ["Decision", ticket], "read", "runner")
        self.assertEqual(same, state)
        receipt = dict(kind=kind, run=self.run_id, effect=effect, details=details)
        return task_worker.decision(receipt, self.run_id, "read", [ticket, check])

    def test_one_private_map_and_unchanged_live_turns(self):
        source = task_decision.install(self.run_id, evidence.KEYS)
        self.assertNotIn('"Decision"', task_restore.install(self.run_id, evidence.KEYS))
        self.assertNotIn("RUN_ID", source)
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertEqual(source.count(" <<- cell)"), 3)
        self.assertIn("cell!(after, chosen, waiting, records)", source)
        self.assertIn("decisions.set(signal.nth(1)", source)
        self.assertIn("decisions.get(ticket).nth(0) == signal", source)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="task-decision", shard=True)
        control = helpers.read(self.path.parent / "control" / "trace.jsonl")
        for n, old in enumerate(control[2:], 2):
            new = deepcopy(self.rows[n-1])
            if n in (21, 98, 136, 137, 179, 180):
                self.assertEqual(new["receipt"]["kind"], "Recalled")
                new["receipt"].update(kind="Ignored", details=[])
            self.assertEqual(new, old, n)

    def test_recovery_across_rollback_and_identical_new_proposal(self):
        previous = [self.second, "local-97", "Adopted", [1, "local-20"], [2, "local-97"]]
        for n in (98, 137, 180):
            self.assertEqual(self.receipt(n)["details"], previous)
        for n in (97, 114, 134, 173, 189):
            self.assertEqual(self.read(self.states[n], self.second), ["Decided", previous])
        self.assertEqual(self.receipt(138)["details"][2][:2], [3, "local-134"])
        self.assertEqual(self.receipt(88)["details"][4], self.receipt(173)["details"][4])
        self.assertNotEqual(self.receipt(88)["details"][5], self.receipt(173)["details"][5])
        self.assertEqual(self.result["observations"], 189)
        self.assertEqual(self.result["outcomes"][1:], [["Decided", previous], ["Unknown", "local-169", "local-173"]])
        self.assertEqual(self.result["final"], ["AwaitOwner", "local-169", "local-173"])
        self.assertEqual(self.states[178], self.states[189])
        for n in (185, 186, 187):
            self.assertEqual(self.receipt(n)["kind"], "Ignored")
        for kind in ("Adopted", "Started", "Recorded"):
            self.assertEqual(sum(r["receipt"]["kind"] == kind for r in self.rows), 2)
        # Even after another adoption and rollback, the earlier decision still names 97.
        new = ["Decide", "local-169", "local-173", "Replace"]
        kind, adopted, *_ = self.apply(self.states[189], new, "new")
        self.assertEqual((kind, adopted[1][:2]), ("Adopted", [4, "new"]))
        kind, restored, *_ = self.apply(adopted, ["Rollback", "new"], "again")
        self.assertEqual((kind, restored[1][:2]), ("Restored", [5, "again"]))
        self.assertEqual(self.read(restored, new)[1][1], "new")
        self.assertEqual(self.read(restored, self.second), ["Decided", previous])

    def test_either_order_including_two_submissions_of_the_same_choice(self):
        start = self.states[95]
        for a, b in product(("Keep", "Augment", "Replace"), repeat=2):
            win, lose = ([*self.second[:3], mode] for mode in (a, b))
            kind, after, *_ = self.apply(start, win, "first")
            self.assertEqual(kind, "Kept" if a == "Keep" else "Adopted")
            expected = [win, "first", kind, [1, "local-20"], [1, "local-20"] if a == "Keep" else [2, "first"]]
            self.assertEqual(self.read(after, lose), ["Decided", expected])
            self.assertEqual(self.apply(after, lose, "second"),
                             ("Recalled" if a == b else "Ignored", after, ["Quiet"], expected if a == b else []))
            self.assertEqual(self.apply(after, win), ("Recalled", after, ["Quiet"], expected))
            self.assertEqual(after[2], [])
            if a != "Keep":
                kind, restored, *_ = self.apply(after, ["Rollback", "first"], "rollback")
                self.assertEqual(kind, "Restored")
                self.assertEqual(self.apply(restored, win), ("Recalled", restored, ["Quiet"], expected))
                self.assertEqual(self.read(restored, lose), ["Decided", expected])

    def test_no_entry_for_an_early_refused_or_superseded_choice(self):
        for n in (88, 93, 95, 96):
            self.assertEqual(self.read(self.states[n], self.second), ["Unknown", "local-84", "local-88"])
        # A new lesson at Rest can displace a comparison before either choice lands.
        state = self.states[95]
        event = ["Event", state[0][2][1], "local-20", "include-waiting"]
        kind, heard, *_ = self.apply(state, event, "input", "agent")
        self.assertEqual(kind, "Hear")
        _, asked, offer, _ = self.apply(heard, ["Step"], "step", "agent")
        draft = ["Define", "local-20", [], state[2][4]]
        _, proposed, *_ = self.apply(asked, ["Answer", offer[1], draft], "draft", "helper")
        _, tested, *_ = self.apply(proposed, ["Check", "draft"], "test", "runner")
        _, asked, offer, _ = self.apply(tested, ["Step"], "next", "agent")
        _, ready, *_ = self.apply(asked, ["Answer", offer[1], ["Rests"]], "pause", "helper")
        self.assertEqual((ready[1], ready[2][4:]), (state[1], state[2][4:]))
        self.assertEqual(self.apply(ready, self.second), ("Ignored", ready, ["Quiet"], []))
        fresh = ["Decide", "draft", "test", "Replace"]
        kind, done, *_ = self.apply(ready, fresh, "fresh")
        self.assertEqual(kind, "Adopted")
        self.assertEqual(self.read(done, fresh)[1][1], "fresh")
        self.assertEqual(self.read(done, self.second), ["Unknown", "local-84", "local-88"])

    def test_keep_and_a_new_turn_in_either_order_give_identical_inspect_results(self):
        start = self.states[95]
        keep = [*self.second[:3], "Keep"]
        event = ["Event", start[0][2][1], start[1][1], "query"]
        kind, kept, *_ = self.apply(start, keep, "choice")
        self.assertEqual(kind, "Kept")
        _, left, *_ = self.apply(kept, event, "input", "agent")
        _, right, *_ = self.apply(start, event, "input", "agent")
        self.assertEqual(self.apply(right, keep, "choice"), ("Ignored", right, ["Quiet"], []))
        self.assertEqual(left[:3], right[:3])
        self.assertEqual(self.read(left, keep), ["Decided", [keep, "choice", "Kept", *([start[1][:2]] * 2)]])
        self.assertEqual(self.read(right, keep), ["Unknown", *keep[1:3]])

    def test_only_runner_reads_and_only_owner_can_recall_without_disturbing_work(self):
        for n in (43, 95, 114, 134, 173, 182):
            state = self.states[n]
            decision = self.first if n < 97 else self.second
            self.assertEqual(self.apply(state, decision), ("Recalled", state, ["Quiet"], self.read(state, decision)[1]))
            for actor in ("agent", "runner", "helper"):
                self.assertEqual(self.apply(state, decision, actor=actor), ("Ignored", state, ["Quiet"], []))
            for actor in ("agent", "owner", "helper"):
                cmd = ["Decision", decision[1]]
                self.assertEqual(self.apply(state, cmd, actor=actor), ("Ignored", state, ["Quiet"], []))

    def test_unchanged_writer_does_not_mean_no_choice(self):
        for mode, total in (("Keep", 167), ("Augment", 189)):
            summary = gslt_probe.drive(self.path.parent / mode, mode, protocol="task-decision")
            self.assertEqual(summary["observations"], total)
            _, record = summary["outcomes"][1]
            self.assertEqual(record[0][-1], mode)
            self.assertEqual(record[1], "local-97")
            self.assertEqual(record[3] == record[4], mode == "Keep")
            self.assertEqual(summary["queries"][1][1], ["A"])
            self.assertEqual(summary["outcomes"][2][0], "Unknown")

    def test_one_read_can_check_ids_and_versions_but_cannot_prove_the_writer(self):
        def decode(receipt, read="local-184", run=self.run_id):
            return task_worker.decision(receipt, run, read, self.second[1:3])

        for read, run in (("wrong", self.run_id), ("local-184", "wrong")):
            with self.assertRaises(ValueError):
                decode(self.receipt(184), read, run)
        for n in (98, 183, 188):
            with self.assertRaises(ValueError):
                decode(self.receipt(n))
        for malformed in (None, [self.second], [None, "local-97", "Adopted", [], []]):
            receipt = self.receipt(184)
            receipt["details"][2] = malformed
            with self.assertRaises(ValueError):
                decode(receipt)
        for index, value in ((0, self.first), (1, "local-184"), (2, "Kept"), (3, [True, "local-20"]),
                             (3, [1, "local-88"]), (4, [1, "local-20"]), (4, [2, "local-98"])):
            receipt = self.receipt(184)
            receipt["details"][2][index] = value
            with self.assertRaises(ValueError):
                decode(receipt)
        # Naming the retry consistently can fool one reader. The trace retains both replies.
        rows = deepcopy(self.rows)
        changed = rows[183]["receipt"]
        record = changed["details"][2]
        record[1] = record[4][1] = "local-98"
        self.assertEqual(decode(changed), ["Decided", record])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            gslt_probe.execute(self.path, self.header, saved=iter(rows))

    def test_a_read_is_no_substitute_for_a_missing_deploy_verdict(self):
        def verify(rows):
            return gslt_probe.execute(self.path, self.header, saved=iter(rows))
        for n in (20, 95, 97, 98, 134, 137, 173, 180, 184, 188, 189):
            with self.assertRaises(ValueError):
                verify(self.rows[:n-1])
            rows = self.rows.copy()
            rows[n-1] = dict(rows[n-1], status="pending")
            with self.assertRaises(ValueError):
                verify(rows)
        for n in (98, 137, 180):
            rows = deepcopy(self.rows)
            rows[n-1]["receipt"].update(kind="Ignored", details=[])
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(rows)
