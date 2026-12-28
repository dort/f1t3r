"""One input arrives while a send is held. No delivery is attempted."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt, gslt_probe, helpers, task_buffer, task_confirm, task_worker


class BufferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as root:
            path = Path(root) / "replace"
            cls.result = gslt_probe.drive(path, "Replace", protocol="task-buffer")
            cls.header, *cls.rows = helpers.read(path / "trace.jsonl")
            cls.records = helpers.read(path / "destination.jsonl")
        cls.run_id = cls.header["run"]
        cls.offer = cls.records[0][2]
        cls.saved = ["local-76", "local-82", "query.1"]
        cls.incoming = ["Buffer", "local-76", "query.1"]
        cls.confirm = ["Confirm", "local-76", cls.records]
        cls.resume = ["Resume", cls.saved]

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def state(self, n):
        return self.receipt(n)["state"]

    def apply(self, state, command, actor="agent", writer="later"):
        return task_buffer.transition(state, actor, command, writer, run=self.run_id)

    def refused(self, state, command, actor="agent"):
        before = deepcopy(state)
        self.assertEqual(self.apply(state, command, actor), ("Ignored", before, ["Quiet"], []))

    def read(self, n, records=None):
        return task_worker.inspect(self.receipt(n), self.run_id, f"local-{n}", records)

    def test_separate_local_installation_uses_the_existing_hear(self):
        source = task_buffer.install(self.run_id, evidence.KEYS)
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count("contract govern("), 1)
        self.assertIn('actor == "agent" and signal == ["Resume", saved]', source)
        self.assertIn("hear!(facts, store, [], saved.nth(2), *out)", source)
        self.assertIn(gslt.compile_rule(next(rule for rule in gslt.RULES if rule["name"] == "Hear")), source)
        self.assertNotIn("Buffered", task_confirm.install(self.run_id, evidence.KEYS))
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ValueError, "local only"):
                gslt_probe.drive(Path(root) / "bad", "Replace", protocol="task-buffer", shard=True)

    def test_only_the_agent_at_this_hold_can_fill_the_slot(self):
        for n in (62, 63, 66, 72, 82, 93, 99, 102, 107, 118, 121, 135):
            self.refused(self.state(n), self.incoming)
        held = self.state(76)
        for role in ("owner", "runner", "helper"):
            self.refused(held, self.incoming, role)
        for ref in ("local-66", "local-72", "other"):
            self.refused(held, ["Buffer", ref, "query.1"])
        for event in ("query-send", "create", "include-waiting", [], ["query.1"]):
            self.refused(held, ["Buffer", "local-76", event])
        facts, store, waiting = held
        self.assertEqual(self.state(82), [facts, store, ["Buffered", self.saved, waiting]])
        for n in range(82, 93):
            self.assertEqual(self.state(n), self.state(82))
            self.assertEqual(self.receipt(n)["effect"], ["Quiet"])
        self.assertEqual(self.receipt(82)["details"], self.saved)

    def test_two_inputs_and_confirmation_in_every_order(self):
        other = ["Buffer", "local-76", "query.2"]
        for order in permutations((("first", self.incoming), ("duplicate", self.incoming),
                                   ("second", other), ("owner", self.confirm))):
            state = self.state(76)
            for i, (writer, cmd) in enumerate(order):
                actor = "owner" if writer == "owner" else "agent"
                kind, state, effect, _ = self.apply(state, cmd, actor, writer)
                want = "Recorded" if writer == "owner" else "Buffered" if i == 0 else "Ignored"
                self.assertEqual((kind, effect), (want, ["Quiet"]))
            first, message = order[0]
            expected = [] if first == "owner" else ["Buffered", ["local-76", first, message[2]], []]
            self.assertEqual(state[2], expected)
            self.assertEqual(state[0][3][1][1][2], ["OwnerConfirmed", self.records[0], "local-76", "owner"])
            self.refused(state, self.confirm, "owner")

    def test_silence_and_wrong_evidence_never_restart_or_release(self):
        held = self.state(82)
        waiting = ["Buffered", self.saved, ["AwaitOutcome", self.offer, "local-72", "local-76"]]
        self.assertEqual(self.read(83), waiting)
        self.assertEqual(self.read(89), waiting)
        for records in ([], self.records * 2, [["did-not-run", *self.records[0][1:]]],
                        [[*self.records[0][:3], "local-73"]]):
            self.assertEqual(self.read(90, records), waiting)
            self.refused(held, ["Confirm", "local-76", records], "owner")
        self.assertEqual(self.read(90, self.records), ["Buffered", self.saved, ["ForOwner", self.confirm]])
        for actor, cmd in (("agent", ["Step"]), ("helper", ["Start", self.offer]),
                           ("owner", ["Rollback", "local-59"]), ("agent", self.resume),
                           ("helper", self.confirm), ("owner", ["Confirm", "local-72", self.records])):
            self.refused(held, cmd, actor)

    def test_prompt_stays_fixed_and_only_the_saved_question_can_follow_pause(self):
        plain = self.state(76)
        # Withhold intake on a parallel branch. Compare the old turn through Pause.
        for n, role in ((93, "owner"), (99, "agent"), (102, "helper")):
            row = self.rows[n-1]
            kind, plain, effect, details = task_confirm.transition(
                plain, role, row["signal"], row["deploy"], run=self.run_id)
            receipt = self.receipt(n)
            self.assertEqual((kind, effect, details), (receipt["kind"], receipt["effect"], receipt["details"]))
            self.assertEqual(receipt["state"], [*plain[:2], ["Buffered", self.saved, plain[2]]])
        self.assertEqual(self.read(97), ["Buffered", self.saved, ["Recorded", self.result["statement"]]])
        self.assertEqual(self.read(100), ["Buffered", self.saved, ["AwaitAnswer", *self.receipt(99)["effect"][1:]]])
        self.assertEqual(self.read(103), self.read(106))
        self.assertEqual(self.read(103), ["Buffered", self.saved, self.resume])
        for n in (76, 82, 93, 99, 107, 118, 121):
            self.refused(self.state(n), self.resume)
        paused = self.state(102)
        for actor in ("owner", "runner", "helper"):
            self.refused(paused, self.resume, actor)
        for i, value in enumerate(("local-72", "local-84", "query.2")):
            changed = self.saved.copy()
            changed[i] = value
            self.refused(paused, ["Resume", changed])
        for cmd in (["Event", paused[0][2][1], "local-59", "query"], ["AddD", "local-59"], ["Step"]):
            self.refused(paused, cmd)
        self.refused(paused, ["Rollback", "local-59"], "owner")

    def test_both_resume_orders_have_one_hear_and_one_copy_through_rollback(self):
        paused = self.state(102)
        facts, store, _ = paused
        history = ["Add", ["User", "query.1"], facts[3][1]]
        expected = [["State", ["Turn", ["Think"]], facts[2], ["Past", history], ["Ready"]], store, []]
        for first, late in (("left", "right"), ("right", "left")):
            self.assertEqual(self.apply(paused, self.resume, writer=first), ("Hear", expected, ["Quiet"], []))
            self.assertEqual(self.apply(expected, self.resume, writer=late), ("Ignored", expected, ["Quiet"], []))
        self.assertEqual(self.state(107), expected)
        self.assertEqual(self.read(108), ["Step"])
        self.assertEqual(self.receipt(111)["effect"][2], ["Context", store, [], history])
        self.assertEqual(self.result["queries"], [[1, ["A"]], [2, ["A", "C"]], [2, ["A", "C"]], [3, ["A", "D"]]])
        self.assertEqual(self.result["final"][2:4], [3, "local-121"])
        entries = []
        remaining = self.state(135)[0][3][1]
        while remaining != ["Nil"]:
            _, entry, remaining = remaining
            entries.append(entry)
        self.assertEqual(entries.count(["User", "query.1"]), 1)
        self.assertNotIn(["User", "query.2"], entries)
        self.assertEqual(entries.count(["Did", "send.0", self.result["statement"]]), 1)
        for kind in ("Started", "Held", "Buffered", "Recorded"):
            self.assertEqual(sum(row["receipt"]["kind"] == kind for row in self.rows), 1)

    def test_additional_local_tool_call_before_pause_preserves_the_input(self):
        state = self.state(99)

        def observe(state):
            kind, same, effect, details = self.apply(state, ["Inspect"], "runner", "reader")
            receipt = dict(kind=kind, state=same, effect=effect, details=details, run=self.run_id)
            tag, saved, action = task_worker.inspect(receipt, self.run_id, "reader")
            self.assertEqual((tag, saved), ("Buffered", self.saved))
            return action

        for i in range(2):
            number = state[0][4][1]
            kind, state, _, _ = self.apply(state, ["Answer", number, ["Wants", "open_tasks"]], "helper", f"note{i}")
            self.assertEqual((kind, observe(state)), ("Note", ["Step"]))
            kind, state, effect, _ = self.apply(state, ["Step"], writer=f"question{i}")
            self.assertEqual((kind, observe(state)), ("Ask", ["AwaitAnswer", *effect[1:]]))
            self.assertEqual(effect[2][2], [])
        kind, state, _, _ = self.apply(state, ["Answer", state[0][4][1], ["Rests"]], "helper")
        self.assertEqual((kind, observe(state)), ("Pause", self.resume))

    def test_delayed_input_and_resume_cannot_cross_holds(self):
        state = self.state(118)
        number = state[0][2][1]
        for actor, cmd, writer, expected in (
                ("agent", ["Event", number, "local-59", "query-send"], "event", "Hear"),
                ("agent", ["Step"], "ask", "Ask"),
                ("helper", ["Answer", number, ["Wants", "open_tasks"]], "note", "Note")):
            kind, state, _, _ = self.apply(state, cmd, actor, writer)
            self.assertEqual(kind, expected)
        offer = state[2][1]
        self.assertEqual(offer[-1], self.offer[-1])
        _, state, _, _ = self.apply(state, ["Start", offer], "helper", "start")
        _, held, _, _ = self.apply(state, ["Unknown", offer, "start"], "owner", "hold")
        self.refused(held, self.incoming)
        self.refused(held, self.confirm, "owner")
        # The same label under another hold is a new fixture input.
        _, saved, _, _ = self.apply(held, ["Buffer", "hold", "query.1"], writer="intake")
        records = [["Accepted", self.run_id, offer, "start"]]
        _, confirmed, _, _ = self.apply(saved, ["Confirm", "hold", records], "owner", "decision")
        _, asking, effect, _ = self.apply(confirmed, ["Step"], writer="again")
        _, paused, _, _ = self.apply(asking, ["Answer", effect[1], ["Rests"]], "helper", "pause")
        self.refused(paused, self.resume)
        self.refused(paused, ["Resume", ["hold", "local-82", "query.1"]])
        fresh = ["Resume", ["hold", "intake", "query.1"]]
        self.assertEqual(self.apply(paused, fresh)[0], "Hear")

    def test_read_checks_bindings_and_replay_checks_writer_and_settlement(self):
        for n in (83, 97, 100, 103):
            for i, value in ((0, "local-72"), (1, "local-66"), (1, f"local-{n}"), (2, "query-send")):
                receipt = self.receipt(n)
                receipt["state"][2][1][i] = value
                with self.assertRaises(ValueError):
                    task_worker.inspect(receipt, self.run_id, f"local-{n}")
        with TemporaryDirectory() as root:
            path = Path(root)

            def verify(rows):
                return gslt_probe.execute(path, self.header, saved=iter(rows))

            with self.assertRaisesRegex(ValueError, "destination"):
                verify(self.rows)
            (path / "destination.jsonl").write_text(json.dumps(self.records[0]) + "\n")
            self.assertEqual(verify(self.rows), self.result)
            for n in (82, 83, 93, 99, 102, 107, 108, 111, 121):
                with self.assertRaises(ValueError):
                    verify(self.rows[:n-1])
                changed = deepcopy(self.rows)
                changed[n-1]["status"] = "pending"
                with self.assertRaises(ValueError):
                    verify(changed)
            changed = deepcopy(self.rows)
            receipt = changed[102]["receipt"]
            receipt["state"][2][1][1] = "local-84"
            # Plausible in isolation. The controller and full replay have more evidence.
            resume = task_worker.inspect(receipt, self.run_id, "local-103")[2]
            self.refused(self.state(102), resume)
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(changed)

    def test_keep_and_augment_answer_the_new_input_from_the_active_selector(self):
        with TemporaryDirectory() as root:
            for mode, count in (("Keep", 119), ("Augment", 135)):
                path = Path(root) / mode
                result = gslt_probe.drive(path, mode, protocol="task-buffer")
                self.assertEqual(result["observations"], count)
                self.assertEqual(result["queries"][1:3], [[1 if mode == "Keep" else 2, ["A"]]] * 2)
                _, *rows = helpers.read(path / "trace.jsonl")
                shadow = ["Ids", ["A", "C"]] if mode == "Augment" else []
                for n in (66, 114):
                    self.assertEqual(rows[n-1]["receipt"]["details"][1:], [["Ids", ["A"]], shadow])
