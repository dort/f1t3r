"""Offline delivery claims after an MM2 tool change. No transport or destination."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt, gslt_probe, helpers, task_send, task_tool, task_worker


class TaskSendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as root:
            path = Path(root) / "replace"
            cls.result = gslt_probe.drive(path, "Replace", protocol="task-send")
            cls.header, *cls.rows = helpers.read(path / "trace.jsonl")

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def state(self, n):
        return self.receipt(n)["state"]

    def refused(self, state, role, *signals):
        before = deepcopy(state)
        for signal in signals:
            self.assertEqual(task_send.transition(state, role, signal, "late"),
                             ("Ignored", before, ["Quiet"], []), (role, signal))

    def test_installation_uses_one_cell_and_the_original_private_trials(self):
        run = self.header["run"]
        old = task_tool.install(run, evidence.KEYS)
        source = task_send.install(run, evidence.KEYS)
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count("contract govern("), 1)
        self.assertIn("@pending <<- cell", source)
        self.assertIn(old[old.index("contract derive("):old.index("contract govern(")], source)
        self.assertNotIn("send.0", old)
        self.assertIn('signal == ["Start", offer]', source)
        self.assertIn('signal == ["Unknown", offer, winner]', source)
        for rule in gslt.RULES:
            self.assertIn(gslt.compile_rule(rule), source)
        with TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(Path(root) / "forbidden", "Replace", protocol="task-send", shard=True)

    def test_only_explicit_intake_can_offer_the_accepted_note(self):
        self.assertEqual(self.state(27)[2], [])
        self.assertEqual(self.state(50)[2][0], "Compared")
        self.assertEqual(self.state(62)[2], ["Request", "local-62"])
        self.assertEqual(self.receipt(63)["effect"][2][2], ["Question", "local-62", "local-63"])
        n = self.receipt(63)["effect"][1]
        offer = ["send.0", "fixture", "local-62", "local-63", n, "local-59", "local-66", ["Ids", ["A", "C"]]]
        self.assertEqual(self.state(66)[2], ["Offered", offer])
        self.assertEqual(self.state(66)[0][3][1], ["Add", ["Did", "open_tasks", offer[-1]], self.state(63)[0][3][1]])
        self.assertEqual(self.result["final"], ["AwaitOutcome", offer, "local-72", "local-76"])
        for i in range(66, 83):
            self.assertEqual(self.state(i)[:2], self.state(66)[:2])
            self.assertEqual(self.receipt(i)["effect"], ["Quiet"])

    def test_no_owner_or_model_substitution(self):
        event = self.rows[61]["signal"]
        for role in ("owner", "runner", "helper"):
            self.refused(self.state(61), role, event)
        self.refused(self.state(61), "agent", ["Event", event[1], "local-20", "query-send"],
                     ["Event", ["Zero"], *event[2:]], [*event, "other"])
        answer = self.rows[65]["signal"]
        self.refused(self.state(63), "helper", ["Answer", ["Zero"], answer[2]],
                     ["Answer", answer[1], ["Rests"]], [*answer, ["Ids", ["B"]]])
        self.refused(self.state(63), "agent", answer)
        # The failed answers must preserve the exact pending question.
        self.assertEqual(self.state(63), self.state(65))

    def test_every_field_and_order_binds_start_and_unknown(self):
        offer = self.state(66)[2][1]
        for i, other in enumerate(("send.1", "other", "old-input", "old-ask", ["Zero"], "local-20",
                                   "local-27", ["Ids", ["C", "A"]])):
            changed = deepcopy(offer)
            changed[i] = other
            self.refused(self.state(66), "helper", ["Start", changed])
            self.refused(self.state(72), "owner", ["Unknown", changed, "local-72"])
        for role in ("owner", "agent", "runner"):
            self.refused(self.state(66), role, ["Start", offer])
        for role in ("helper", "agent", "runner"):
            self.refused(self.state(72), role, ["Unknown", offer, "local-72"])

    def test_either_start_can_win_and_silence_never_allows_another(self):
        offer = self.state(66)[2][1]
        cmd = ["Start", offer]
        for first, second in (("left", "right"), ("right", "left")):
            kind, started, _, detail = task_send.transition(self.state(66), "helper", cmd, first)
            self.assertEqual((kind, detail), ("Started", [first]))
            self.refused(started, "owner", ["Unknown", offer, second])
            kind, held, _, _ = task_send.transition(started, "owner", ["Unknown", offer, first], "hold")
            self.assertEqual((kind, held[2]), ("Held", ["Held", offer, first, "hold"]))
            for state in (started, held):
                self.refused(state, "helper", cmd, ["Finish", offer, first, "SUCCESS"], self.rows[65]["signal"])
                self.refused(state, "agent", ["Step"], ["AddD", offer[5]], self.rows[61]["signal"])
                self.refused(state, "owner", ["Rollback", offer[5]], *self.result["decisions"])
            self.refused(held, "owner", ["Unknown", offer, first])

    def test_a_new_reader_cannot_treat_a_winner_as_a_grant(self):
        run = self.header["run"]
        for n, action in ((68, "Start"), (69, "Start"), (74, "AwaitOutcome"), (81, "AwaitOutcome"),
                          (82, "AwaitOutcome")):
            receipt = self.receipt(n)
            _, offer, *writers = receipt["state"][2]
            self.assertEqual(task_worker.inspect(receipt, run, f"local-{n}"), [action, offer, *writers])
            for bad in (self.receipt(72), self.receipt(76)):
                with self.assertRaises(ValueError):
                    task_worker.inspect(bad, run, f"local-{n}")
        for index, value in ((3, "local-62"), (4, ["Zero"]), (5, "local-20"), (6, "local-68"),
                             (7, ["Ids", ["C", "A"]])):
            receipt = self.receipt(68)
            receipt["state"][2][1][index] = value
            with self.assertRaises(ValueError):
                task_worker.inspect(receipt, run, "local-68")

    def test_augment_never_offers_the_shadow(self):
        with TemporaryDirectory() as root:
            for choice, base in (("Keep", "local-20"), ("Augment", "local-59")):
                path = Path(root) / choice
                result = gslt_probe.drive(path, choice, protocol="task-send")
                offer = result["final"][1]
                self.assertEqual(offer[5:], [base, "local-66", ["Ids", ["A"]]])
                note = helpers.read(path / "trace.jsonl")[66]["receipt"]
                self.assertEqual(note["details"][2], ["Ids", ["A", "C"]] if choice == "Augment" else [])
                self.refused(note["state"], "helper", ["Start", [*offer[:-1], ["Ids", ["A", "C"]]]])

    def test_replay_stops_at_a_gap_or_an_altered_claim(self):
        def replay(rows):
            return gslt_probe.execute(None, self.header, saved=iter(rows))
        self.assertEqual(replay(self.rows), self.result)
        for n in (62, 63, 66, 68, 72, 73, 74, 76, 77, 82):
            with self.assertRaises(ValueError):
                replay(self.rows[:n-1])
            edited = deepcopy(self.rows)
            edited[n-1]["status"] = "pending"
            with self.assertRaises(ValueError):
                replay(edited)
        for n in (66, 72, 74, 76, 82):
            edited = deepcopy(self.rows)
            edited[n-1]["receipt"]["state"][2][1][-1][1].reverse()
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                replay(edited)
        edited = deepcopy(self.rows)
        edited[73]["receipt"]["state"][2][2] = "local-73"
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            replay(edited)
