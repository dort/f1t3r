"""One owner statement for a held task reply, with a separate synthetic log."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt, gslt_probe, helpers, mm2, task_confirm, task_model, task_probe, task_send, task_worker


class ConfirmationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as root:
            path = Path(root) / "replace"
            cls.result = gslt_probe.drive(path, "Replace", protocol="task-confirm")
            cls.header, *cls.rows = helpers.read(path / "trace.jsonl")
            cls.records = helpers.read(path / "destination.jsonl")
        cls.run_id = cls.header["run"]
        cls.offer = cls.records[0][2]
        cls.command = ["Confirm", "local-76", cls.records]

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def state(self, n):
        return self.receipt(n)["state"]

    def apply(self, state, command, actor="owner", writer="later"):
        return task_confirm.transition(state, actor, command, writer, run=self.run_id)

    def refused(self, state, command, actor="owner"):
        before = deepcopy(state)
        self.assertEqual(self.apply(state, command, actor), ("Ignored", before, ["Quiet"], []))

    def test_separate_local_installation_preserves_the_held_trace(self):
        source = task_confirm.install(self.run_id, evidence.KEYS)
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count("contract govern("), 1)
        self.assertIn('actor == "owner" and signal == ["Confirm", hold, '
                      f'[["Accepted", "{self.run_id}", offer, winner]]]', source)
        self.assertIn(gslt.compile_rule(next(rule for rule in gslt.RULES if rule["name"] == "Note")), source)
        self.assertNotIn("OwnerConfirmed", task_send.install(self.run_id, evidence.KEYS))
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "local only"):
                gslt_probe.drive(Path(root) / "bad", "Replace", protocol="task-confirm", shard=True)
            original = Path(root) / "send"
            gslt_probe.drive(original, "Replace", protocol="task-send")
            header, *rows = helpers.read(original / "trace.jsonl")
            # Only the run changes in the synthetic receipts through the held read.
            for old, new in zip(rows, self.rows[:82], strict=True):
                self.assertEqual(old["signal"], new["signal"])
                self.assertEqual(old["receipt"], dict(new["receipt"], run=header["run"]))

    def bad_records(self):
        row, = self.records
        yield []
        yield [row, row]
        yield [row, [*row[:3], "local-73"]]
        yield [row[:-1]]
        yield [[*row, "extra"]]
        yield [["Pending", *row[1:]]]
        yield [[row[0], "other-run", *row[2:]]]
        yield [[*row[:3], "local-73"]]
        for i, value in enumerate(("send.1", "other", "local-61", "local-64", ["Zero"],
                                   "local-20", "local-27", ["Ids", ["C", "A"]])):
            changed = deepcopy(row)
            changed[2][i] = value
            yield [changed]

    def test_worker_and_controller_both_require_one_exact_record(self):
        held = self.receipt(82)

        def read(records):
            return task_worker.inspect(held, self.run_id, "local-82", records)

        waiting = ["AwaitOutcome", self.offer, "local-72", "local-76"]
        self.assertEqual(read(None), waiting)
        for records in self.bad_records():
            self.assertEqual(read(records), waiting)
            self.refused(held["state"], ["Confirm", "local-76", records])
        self.assertEqual(read(self.records), ["ForOwner", self.command])
        with self.assertRaises(ValueError):
            task_worker.inspect(self.receipt(68), self.run_id, "local-68", self.records)
        self.assertEqual(task_worker.inspect(self.receipt(74), self.run_id, "local-74", self.records),
                         waiting[:-1])

    def test_only_the_owner_at_this_hold_can_record_once_in_either_order(self):
        held = self.state(82)
        for role in ("agent", "runner", "helper"):
            self.refused(held, self.command, role)
        for wrong in ("local-66", "local-72", "local-82"):
            self.refused(held, ["Confirm", wrong, self.records])
        for n in (62, 63, 66, 72, 85, 91, 93, 96, 110):
            self.refused(self.state(n), self.command)
        for first, late in (("left", "right"), ("right", "left")):
            kind, after, effect, detail = self.apply(held, self.command, writer=first)
            self.assertEqual((kind, effect, detail), ("Recorded", ["Quiet"], ["local-72", "local-76", first]))
            self.assertEqual(self.apply(after, self.command, writer=late), ("Ignored", after, ["Quiet"], []))
            self.refused(after, ["Start", self.offer], "helper")
            self.refused(after, ["Unknown", self.offer, "local-72"])
            self.assertEqual(after[0][3][1][1][-1][-1], first)

    def test_same_answer_in_a_later_hold_requires_new_evidence(self):
        state = self.state(93)
        number = state[0][2][1]
        for signal, actor, writer, expected in (
                (["Event", number, self.offer[5], "query-send"], "agent", "input", "Hear"),
                (["Step"], "agent", "ask", "Ask"),
                (["Answer", number, ["Wants", "open_tasks"]], "helper", "note", "Note")):
            kind, state, _, _ = self.apply(state, signal, actor, writer)
            self.assertEqual(kind, expected)
        offer = state[2][1]
        self.assertEqual(offer[-1], self.offer[-1])
        self.refused(state, ["Start", self.offer], "helper")
        _, state, _, _ = self.apply(state, ["Start", offer], "helper", "claim")
        _, held, _, _ = self.apply(state, ["Unknown", offer, "claim"], writer="hold")
        self.refused(held, self.command)
        self.refused(held, ["Confirm", "hold", self.records])
        self.refused(held, ["Confirm", "hold", [["Accepted", self.run_id, self.offer, "claim"]]])
        fresh = ["Confirm", "hold", [["Accepted", self.run_id, offer, "claim"]]]
        kind, after, _, _ = self.apply(held, fresh)
        self.assertEqual(kind, "Recorded")
        self.assertEqual(after[0][3][1][2], held[0][3][1])

    def test_recover_after_losing_recorded_and_continue_through_rollback(self):
        self.assertEqual(self.result["observations"], 110)
        self.assertEqual(self.result["queries"], [[1, ["A"]], [2, ["A", "C"]], [3, ["A", "D"]]])
        self.assertEqual(self.result["final"][2:4], [3, "local-96"])
        statement = ["OwnerConfirmed", self.records[0], "local-76", "local-85"]
        self.assertEqual(self.result["statement"], statement)
        facts, store, _ = self.state(82)
        history = ["Add", ["Did", "send.0", statement], facts[3][1]]
        self.assertEqual(self.state(85), [[*facts[:3], ["Past", history], facts[4]], store, []])
        self.assertEqual(self.receipt(91)["effect"][2][3], history)
        for n in (89, 90):
            self.assertEqual(task_worker.inspect(self.receipt(n), self.run_id, f"local-{n}"),
                             ["Recorded", statement])
        self.assertEqual(self.state(110)[1][-1][-2:], [["C", "waiting"], ["D", "open"]])
        saved = self.state(110)[0][3][1]
        while saved[1][:2] != ["Did", "send.0"]:
            saved = saved[2]
        self.assertEqual(saved, history)
        for kind in ("Started", "Held", "Recorded"):
            self.assertEqual(sum(r["receipt"]["kind"] == kind for r in self.rows), 1)

    def test_a_first_reply_survives_the_bad_draft_repair_second_hold_and_rollback(self):
        # Branch after Extend. Replace the ordinary query with query-send.
        # Keep the original command IDs for the rest of the comparison.
        state = self.state(22)
        original_reply = self.state(27)[0][3][1]
        roles = {key: role for role, key in self.header["keys"].items()}
        for n, row in enumerate(self.rows[22:], 23):
            signal = row["signal"] if n != 23 else [*row["signal"][:3], "query-send"]
            kind, state, effect, details = self.apply(state, signal, roles[row["signer"]], row["deploy"])
            self.assertEqual((kind, details), (row["receipt"]["kind"], row["receipt"]["details"]), n)
            if n == 27:
                offer = state[2][1]
                self.assertEqual(offer[5:], ["local-20", "local-27", ["Ids", ["A"]]])
                first = ["Accepted", self.run_id, offer, "first-start"]
                decision = ["Confirm", "first-hold", [first]]
                for role, command, writer, expected in (
                        ("helper", ["Start", offer], "first-start", "Started"),
                        ("owner", ["Unknown", offer, "first-start"], "first-hold", "Held"),
                        ("owner", decision, "first-confirm", "Recorded")):
                    kind, state, effect, _ = self.apply(state, command, role, writer)
                    self.assertEqual((kind, effect), (expected, ["Quiet"]))
                saved = state[0][3][1]
            if n in (34, 43):
                proposal = task_probe.isolated(task_model, offer=effect)
                draft = proposal[2][3]
                draft[3] = mm2.compile_program(draft[3])
                self.assertEqual(proposal, self.rows[35 if n == 34 else 45]["signal"])
            if n == 82:
                self.refused(state, decision)
                self.refused(state, ["Confirm", "local-76", [first]])
            if n >= 29:
                self.assertEqual(state[1:], row["receipt"]["state"][1:])
                original = row["receipt"]["state"][0][3][1]
                current = state[0][3][1]
                # Only the first reply and its input may differ in Past.
                while original != original_reply:
                    self.assertEqual(current[:2], original[:2])
                    current, original = current[2], original[2]
                self.assertEqual(current, saved)

    def test_recovery_rejects_wrong_note_or_reused_writer(self):
        for i, value in ((0, "Success"), (2, "local-72"), (3, "local-89"), (3, "local-66"), (3, None)):
            receipt = self.receipt(89)
            receipt["state"][0][3][1][1][2][i] = value
            with self.assertRaises(ValueError):
                task_worker.inspect(receipt, self.run_id, "local-89")
        receipt = self.receipt(89)
        receipt["state"][0][3][1][2][1][2][1].reverse()
        with self.assertRaises(ValueError):
            task_worker.inspect(receipt, self.run_id, "local-89")

    def test_other_modes_cannot_credit_the_shadow_answer(self):
        with TemporaryDirectory() as root:
            for mode, count in (("Keep", 94), ("Augment", 110)):
                path = Path(root) / mode
                result = gslt_probe.drive(path, mode, protocol="task-confirm")
                self.assertEqual(result["observations"], count)
                header, *rows = helpers.read(path / "trace.jsonl")
                row, = helpers.read(path / "destination.jsonl")
                self.assertEqual(row[2][-1], ["Ids", ["A"]])
                row[2][-1][1].append("C")
                held = rows[81]["receipt"]
                proposal = task_worker.inspect(held, header["run"], "local-82", [row])
                self.assertEqual(proposal[0], "AwaitOutcome")
                decision = task_confirm.transition(held["state"], "owner", ["Confirm", "local-76", [row]],
                                                   "later", run=header["run"])
                self.assertEqual(decision[0], "Ignored")

    def test_replay_checks_the_separate_log_and_each_settled_receipt(self):
        with TemporaryDirectory() as root:
            path = Path(root)

            def verify(rows):
                return gslt_probe.execute(path, self.header, saved=iter(rows))

            log = path / "destination.jsonl"
            with self.assertRaisesRegex(ValueError, "destination"):
                verify(self.rows)
            log.write_text("incomplete")
            with self.assertRaisesRegex(ValueError, "destination"):
                verify(self.rows)
            for records in self.bad_records():
                log.write_text("".join(json.dumps(r) + "\n" for r in records))
                with self.assertRaisesRegex(ValueError, "ForOwner"):
                    verify(self.rows)
            log.write_text(json.dumps(self.records[0]) + "\n")
            self.assertEqual(verify(self.rows), self.result)
            for n in (82, 85, 86, 89, 91, 96, 110):
                with self.assertRaises(ValueError):
                    verify(self.rows[:n-1])
                changed = deepcopy(self.rows)
                changed[n-1]["status"] = "pending"
                with self.assertRaises(ValueError):
                    verify(changed)
            changed = deepcopy(self.rows)
            changed[88]["receipt"]["state"][0][3][1][1][2][-1] = "local-86"
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(changed)
