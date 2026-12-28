"""A correction arriving during the first reply must wait for its own turn."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt_probe, helpers, task_buffer, task_correction, task_model, task_worker


class CorrectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as root:
            path = Path(root) / "replace"
            cls.result = gslt_probe.drive(path, "Replace", protocol="task-correction")
            cls.header, *cls.rows = helpers.read(path / "trace.jsonl")
            cls.first, = helpers.read(path / "first-destination.jsonl")
            cls.second, = helpers.read(path / "destination.jsonl")
        cls.run_id = cls.header["run"]
        cls.saved = ["local-37", "local-43", "include-waiting"]
        cls.incoming = ["Buffer", "local-37", "include-waiting"]
        cls.resume = ["Resume", cls.saved]

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def state(self, n):
        return self.receipt(n)["state"]

    def read(self, n):
        return task_worker.inspect(self.receipt(n), self.run_id, f"local-{n}", correction=True)

    def apply(self, state, cmd, actor="agent", writer="later"):
        return task_correction.transition(state, actor, cmd, writer, run=self.run_id)

    def refused(self, state, cmd, actor="agent"):
        before = deepcopy(state)
        self.assertEqual(self.apply(state, cmd, actor), ("Ignored", before, ["Quiet"], []))

    def test_only_the_new_offline_installation_accepts_the_correction(self):
        source = task_correction.install(self.run_id, evidence.KEYS)
        self.assertEqual(source.count("contract govern("), 1)
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count('rows ++ [["C", "waiting"]]'), 1)
        self.assertIn('taskStep!(actor, ["Event", facts.nth(2).nth(1), store.nth(1), "include-waiting"]', source)
        self.assertNotIn("bufferStep", task_buffer.install(self.run_id, evidence.KEYS))
        held = self.state(37)
        self.assertEqual(task_buffer.transition(held, "agent", self.incoming, "old", run=self.run_id)[0],
                         "Ignored")
        with self.assertRaisesRegex(ValueError, "saved input"):
            task_worker.inspect(self.receipt(44), self.run_id, "local-44")
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "local only"):
                gslt_probe.drive(Path(root) / "bad", "Replace", protocol="task-correction", shard=True)

    def test_hold_and_old_prompt_match_a_run_without_the_correction(self):
        held = self.state(37)
        self.assertEqual(self.first[2][-1], ["Ids", ["A"]])
        self.assertEqual(held[2], ["Held", self.first[2], "local-33", "local-37"])
        self.assertEqual(self.state(43), [*held[:2], ["Buffered", self.saved, held[2]]])
        self.assertEqual(self.read(44), ["Buffered", self.saved, ["AwaitOutcome", *held[2][1:]]])
        for n in range(43, 54):
            self.assertEqual(self.state(n), self.state(43))
            self.assertEqual(self.receipt(n)["effect"], ["Quiet"])
        plain = held
        for n, role in ((54, "owner"), (60, "agent"), (63, "helper")):
            row = self.rows[n-1]
            kind, plain, effect, details = task_buffer.transition(
                plain, role, row["signal"], row["deploy"], run=self.run_id)
            rc = row["receipt"]
            self.assertEqual((kind, effect, details), (rc["kind"], rc["effect"], rc["details"]))
            self.assertEqual(rc["state"], [*plain[:2], ["Buffered", self.saved, []]])
        self.assertEqual(self.read(61)[2], ["AwaitAnswer", *self.receipt(60)["effect"][1:]])
        self.assertEqual(plain[1][4], [["A", "open"], ["B", "done"]])

    def test_only_a_matching_resume_after_pause_can_start_the_lesson(self):
        for role in ("helper", "runner", "owner"):
            self.refused(self.state(37), self.incoming, role)
            self.refused(self.state(63), self.resume, role)
        self.refused(self.state(37), ["Buffer", "local-33", "include-waiting"])
        for n in (37, 43, 54, 60, 68, 78, 88, 94, 114, 148):
            self.refused(self.state(n), self.resume)
        for field, value in enumerate(("local-33", "local-45", "query.1")):
            changed = self.saved.copy()
            changed[field] = value
            self.refused(self.state(63), ["Resume", changed])
        self.assertEqual(self.read(64), ["Buffered", self.saved, self.resume])
        self.assertEqual(self.read(69), ["Step"])
        facts, store, job = self.state(68)
        self.assertEqual(job, ["Lesson", []])
        self.assertEqual(store, [*self.state(63)[1][:4], [["A", "open"], ["B", "done"], ["C", "waiting"]]])
        self.assertEqual(facts[3][1], ["Add", ["User", "include-waiting"], self.state(63)[0][3][1]])
        self.assertEqual(self.receipt(72)["effect"][2], ["Context", store, job, facts[3][1]])

    def test_both_early_resumes_need_a_retry_otherwise_one_wins(self):
        before = self.state(60)
        ordinary = ["Event", before[0][2][1], "local-20", "include-waiting"]
        pause = self.rows[62]["signal"]
        for order in permutations(("left", "right", "pause", "ordinary")):
            state = before
            for name in order:
                if name == "pause":
                    kind, state, _, _ = self.apply(state, pause, "helper", name)
                    self.assertEqual((kind, state), ("Pause", self.state(63)))
                elif name == "ordinary":
                    self.refused(state, ordinary)
                else:
                    expected = "Hear" if state == self.state(63) else "Ignored"
                    kind, state, effect, _ = self.apply(state, self.resume, writer=name)
                    self.assertEqual((kind, effect), (expected, ["Quiet"]))
            if order.index("pause") > max(order.index("left"), order.index("right")):
                self.assertEqual(state, self.state(63))
                kind, state, _, _ = self.apply(state, self.resume)
                self.assertEqual(kind, "Hear")
            self.assertEqual(state, self.state(68))

    def test_replacement_gets_the_witness_and_only_the_owner_can_adopt(self):
        rejection = self.receipt(78)["details"]
        self.assertEqual(rejection[:4], ["Revise", "local-74", "local-78", []])
        self.assertEqual(rejection[-1], ["Witness", "done", "No", "Yes"])
        self.assertEqual(self.read(80), ["Step"])
        _, number, context = self.read(82)
        self.assertEqual(context[2:], [["Lesson", "local-74"],
                                      ["Add", ["Did", "propose", rejection], self.state(68)[0][3][1]]])
        offer = ["AskModel", number, context]
        self.assertEqual(task_model.propose(offer)[2][:3], ["Define", "local-20", "local-74"])
        for field, value in ((1, "local-75"), (-1, ["Witness", "waiting", "Yes", "No"])):
            broken = deepcopy(offer)
            broken[2][3][1][2][field] = value
            with self.assertRaisesRegex(ValueError, "counterexample"):
                task_model.propose(broken)
        repair = self.rows[83]["signal"]
        self.refused(self.state(82), ["Answer", number, ["Define", "local-20", "local-75", repair[2][3]]], "helper")
        self.assertEqual(self.read(95), ["AwaitOwner", "local-84", "local-88"])
        decision = ["Decide", "local-84", "local-88", "Replace"]
        for n in (78, 88, 91, 97, 134):
            self.refused(self.state(n), decision, "owner")
        for role in ("runner", "helper", "agent"):
            self.refused(self.state(95), decision, role)
        self.refused(self.state(95), ["Decide", "local-84", "local-78", "Replace"], "owner")
        for n in (74, 78, 82, 84, 88, 95, 96):
            self.assertEqual(self.state(n)[1], self.state(68)[1])
        self.assertEqual(self.state(97)[1][2][:4], ["local-84", "local-88", "local-97", "Replace"])

    def test_second_hold_and_rollback_retain_both_statements_and_one_correction(self):
        self.assertEqual(self.result["queries"], [[1, ["A"]], [2, ["A", "C"]], [3, ["A", "D"]]])
        self.assertEqual(self.second[2][-1], ["Ids", ["A", "C"]])
        held = self.state(114)
        self.refused(held, ["Confirm", "local-114", [self.first]], "owner")
        # With a fallback installed the plain Event would refuse this lesson.
        self.refused(held, ["Buffer", "local-114", "include-waiting"])
        self.assertEqual(self.apply(held, ["Buffer", "local-114", "query.1"])[0], "Buffered")
        self.assertEqual(self.result["observations"], 148)
        facts, store, _ = self.state(148)
        self.assertEqual(store[:4], [3, "local-134", self.state(20)[1][2], []])
        self.assertEqual(store[4], [*self.state(68)[1][4], ["D", "open"]])
        entries = []
        history = facts[3][1]
        while history != ["Nil"]:
            _, entry, history = history
            entries.append(entry)
        self.assertEqual(entries.count(["User", "include-waiting"]), 1)
        self.assertEqual([e[2] for e in reversed(entries) if e[:2] == ["Did", "send.0"]],
                         [["OwnerConfirmed", self.first, "local-37", "local-54"],
                          ["OwnerConfirmed", self.second, "local-114", "local-123"]])
        for kind in ("Started", "Held", "Recorded"):
            self.assertEqual(sum(r["receipt"]["kind"] == kind for r in self.rows), 2)

    def test_both_other_choices_offer_a_and_keep_can_learn_again_without_duplicating_c(self):
        with TemporaryDirectory() as root:
            for mode, count in (("Augment", 148), ("Keep", 132)):
                path = Path(root) / mode
                result = gslt_probe.drive(path, mode, protocol="task-correction")
                self.assertEqual(result["observations"], count)
                header, *rows = helpers.read(path / "trace.jsonl")
                for key in ("first_statement", "statement"):
                    self.assertEqual(result[key][1][2][-1], ["Ids", ["A"]])
                shadow = ["Ids", ["A", "C"]] if mode == "Augment" else []
                self.assertEqual(rows[103]["receipt"]["details"][2], shadow)
                if mode == "Keep":
                    self.check_second_correction(header["run"], rows)

    def check_second_correction(self, run, rows):
        # Keep retains the first selector and the waiting row. Buffer
        # another correction in the second hold, even with the same answer.
        state = rows[113]["receipt"]["state"]
        before = deepcopy(state[1])
        saved = ["local-114", "new-input", "include-waiting"]
        for role, command, writer, expected in (
                ("agent", self.incoming, "old", "Ignored"),
                ("agent", ["Buffer", "local-114", "include-waiting"], "new-input", "Buffered"),
                ("owner", rows[122]["signal"], "local-123", "Recorded"),
                ("agent", ["Step"], "ask", "Ask"),
                ("helper", rows[130]["signal"], "pause", "Pause"),
                ("agent", self.resume, "stale", "Ignored"),
                ("agent", ["Resume", saved], "fresh", "Hear")):
            kind, state, _, _ = task_correction.transition(state, role, command, writer, run=run)
            self.assertEqual((kind, state[1]), (expected, before))
        self.assertEqual(state[2], ["Lesson", []])
        self.assertEqual(before[4].count(["C", "waiting"]), 1)

    def test_replay_needs_both_files_and_the_exact_history(self):
        with TemporaryDirectory() as root:
            path = Path(root)

            def verify(rows):
                return gslt_probe.execute(path, self.header, saved=iter(rows))

            for name, record, other in (("first-destination", self.first, self.second),
                                        ("destination", self.second, self.first)):
                with self.assertRaisesRegex(ValueError, "destination"):
                    verify(self.rows)
                log = path / (name + ".jsonl")
                for records in ([other], [record, record]):
                    log.write_text("".join(json.dumps(row) + "\n" for row in records))
                    with self.assertRaisesRegex(ValueError, "ForOwner"):
                        verify(self.rows)
                log.write_text(json.dumps(record) + "\n")
            self.assertEqual(verify(self.rows), self.result)
            for n in (43, 54, 63, 68, 78, 82, 88, 97, 123, 134):
                with self.assertRaises(ValueError):
                    verify(self.rows[:n-1])
                changed = deepcopy(self.rows)
                changed[n-1]["status"] = "pending"
                with self.assertRaises(ValueError):
                    verify(changed)
            changed = deepcopy(self.rows)
            changed[81]["receipt"]["state"][0][3][1][1][2][-1][1] = "waiting"
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(changed)
