"""An edit and a call in one answer retain the offered task tool through worker loss."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt_probe, helpers, task_batch, task_decision, task_model, task_worker


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "Replace"
        cls.result = gslt_probe.drive(cls.path, "Replace", protocol="task-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.run_id = cls.header["run"]
        cls.states = {1: task_batch.initial()}
        roles = {key: role for role, key in evidence.KEYS.items()}
        for i, row in enumerate(cls.rows[1:], 2):
            _, cls.states[i], _, _ = task_batch.transition(
                cls.states[i-1], roles[row["signer"]], row["signal"], row["deploy"], run=cls.run_id)

    def apply(self, state, actor, signal, writer="late"):
        return task_batch.transition(state, actor, signal, writer, run=self.run_id)

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def signal(self, n):
        return deepcopy(self.rows[n-1]["signal"])

    def refuse(self, state, actor, *signals):
        before = deepcopy(state)
        for signal in signals:
            self.assertEqual(self.apply(state, actor, signal), ("Ignored", before, ["Quiet"], []))

    def test_separate_installation_no_general_batch_or_external_call(self):
        source = task_batch.install(self.run_id, evidence.KEYS)
        self.assertNotIn('"NextCall"', task_decision.install(self.run_id, evidence.KEYS))
        self.assertNotRegex(source, r'RUN_ID|EXTENSION_|[A-Z]+_PK|"Pair"')
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertIn('["Tool", number, "open_tasks"]', source)
        self.assertIn('selectIds!(store.nth(2).nth(4).nth(3)', source)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="task-batch", shard=True)
        _, n, (_, change, use) = self.signal(74)
        state = self.states[73]
        for actor in ("agent", "runner", "owner"):
            self.refuse(state, actor, self.signal(74))
        for calls in ([use, change], [change], [change, use, use], [change, ["Wants", "send.0"]],
                      [change, ["Rests"]], [["Rests"], use], [["Define", "other", *change[2:]], use]):
            self.refuse(state, "helper", ["Answer", n, ["Batch", *calls]])
        _, n, create = self.signal(7)
        self.refuse(self.states[6], "helper", ["Answer", n, ["Batch", create, use]])

    def test_one_question_and_two_results_in_order_through_both_checks(self):
        for ask, draft, check, note, following in ((72, 74, 78, 86, 89), (89, 92, 96, 104, 107)):
            _, n, (_, store, _, history) = self.receipt(ask)["effect"]
            result = self.receipt(check)["details"]
            self.assertEqual(result[1:3], [f"local-{draft}", f"local-{check}"])
            self.assertEqual(self.states[draft][0][4], ["Tool", n, "propose"])
            self.assertEqual(self.states[check][0][4], ["Tool", n, "open_tasks"])
            first = ["Add", ["Did", "propose", result], history]
            self.assertEqual(self.states[check][0][3][1], first)
            value = ["Ids", ["A"]]
            self.assertEqual(self.receipt(note)["details"], ["local-20", value, []])
            second = ["Add", ["Did", "open_tasks", value], first]
            self.assertEqual(self.receipt(following)["effect"],
                             ["AskModel", ["Next", n], ["Context", store, self.states[note][2], second]])
            for i in range(draft, following):
                self.assertEqual(self.states[i][1], store)
                self.assertEqual(self.receipt(i)["effect"], ["Quiet"])
        self.assertEqual(self.receipt(78)["details"][-1], ["Witness", "done", "No", "Yes"])
        self.assertEqual(self.signal(92)[2][1][2], "local-74")
        self.assertEqual(self.receipt(96)["details"][-1][-1], ["Replace", ["Ids", ["A", "C"]], []])
        for field in (1, -1):
            ask = self.receipt(89)["effect"]
            ask[2][3][2][1][2][field] = "other"
            with self.assertRaisesRegex(ValueError, "counterexample"):
                task_model.propose(ask, batch=True)

    def test_check_and_continue_each_have_one_winner(self):
        for before, index in ((76, 78), (80, 86), (94, 96), (98, 104)):
            state = self.states[before]
            signal = self.signal(index)
            for actor in ("owner", "agent", "helper"):
                self.refuse(state, actor, signal)
            for field in range(1, len(signal)):
                changed = signal.copy()
                changed[field] = "other"
                self.refuse(state, "runner", changed)
            for a, b in permutations(("left", "right")):
                kind, result, *_ = self.apply(state, "runner", signal, a)
                self.assertEqual(kind, self.receipt(index)["kind"])
                if signal[0] == "Check":
                    self.assertEqual(result[2][3], a)
                else:
                    self.assertEqual(result, self.states[index])
                self.assertEqual(self.apply(result, "runner", signal, b), ("Ignored", result, ["Quiet"], []))

    def test_no_step_hear_choice_or_fabricated_result_between_calls(self):
        for n in (74, 78, 92, 96):
            state = self.states[n]
            number = state[0][4][1]
            self.refuse(state, "owner", self.signal(113), ["Rollback", "local-20"])
            self.refuse(state, "agent", ["Step"], ["Event", state[0][2][1], "local-20", "query"])
            self.refuse(state, "helper", ["Answer", number, ["Rests"]],
                        ["Result", number, "open_tasks", ["Ids", ["A", "C"]]])
            self.refuse(state, "runner", ["Refresh"])
        self.refuse(self.states[96], "runner", self.signal(86))
        for n in (104, 113, 150, 205):
            self.refuse(self.states[n], "runner", self.signal(86), self.signal(104))

    def test_duplicate_continuations_racing_step(self):
        for order in permutations(("a", "b", "ask")):
            state = self.states[98]
            kinds = []
            for name in order:
                role, command = ("agent", ["Step"]) if name == "ask" else ("runner", self.signal(104))
                kind, state, *_ = self.apply(state, role, command, name)
                kinds.append(kind)
            self.assertEqual(kinds.count("Note"), 1)
            self.assertEqual(kinds.count("Ask"), int(order[0] != "ask"))
            self.assertEqual(state, self.states[104 if order[0] == "ask" else 107])

    def test_reader_checks_question_and_both_writers(self):
        for n, command in ((76, 78), (80, 86), (94, 96), (99, 104)):
            def read(receipt):
                return task_worker.inspect(receipt, self.run_id, f"local-{n}")
            self.assertEqual(read(self.receipt(n)), self.signal(command))
            for field in ("base", "counter", "ticket"):
                receipt = self.receipt(n)
                facts, _, job = receipt["state"]
                if field == "base":
                    job[1] = "other"
                elif field == "counter":
                    facts[2] = ["At", ["Zero"]]
                elif job[0] == "Batch":
                    job[2][1] = job[1]
                else:
                    job[2] = "other"
                with self.assertRaises(ValueError):
                    read(receipt)

    def test_use_only_after_owner_choice_and_rollback(self):
        self.assertEqual(self.result["observations"], 205)
        self.assertEqual(self.states[112][1][:2], [1, "local-20"])
        self.assertEqual(self.states[113][1][:2], [2, "local-113"])
        self.assertEqual(self.receipt(117)["effect"][2][1], self.states[113][1])
        self.assertEqual(self.receipt(120)["details"], ["local-113", ["Ids", ["A", "C"]], []])
        self.assertEqual(self.receipt(159)["details"], ["local-150", ["Ids", ["A", "D"]], []])
        for mode, count in (("Keep", 183), ("Augment", 205)):
            path = self.path.parent / mode
            result = gslt_probe.drive(path, mode, protocol="task-batch")
            self.assertEqual(result["observations"], count)
            rows = helpers.read(path / "trace.jsonl")
            for pos in (86, 104):
                self.assertEqual(rows[pos]["receipt"]["details"], ["local-20", ["Ids", ["A"]], []])
            base, prediction = ("local-20", []) if mode == "Keep" else ("local-113", ["Ids", ["A", "C"]])
            self.assertEqual(rows[120]["receipt"]["details"], [base, ["Ids", ["A"]], prediction])

    def test_replay_rejects_a_swapped_result_or_an_incomplete_batch(self):
        def verify(rows):
            gslt_probe.execute(self.path, self.header, saved=iter(rows))
        for n in (74, 78, 86, 92, 96, 104, 107, 113, 120):
            with self.assertRaises(ValueError):
                verify(self.rows[:n-1])
            rows = self.rows.copy()
            rows[n-1] = dict(rows[n-1], status="pending")
            with self.assertRaises(ValueError):
                verify(rows)
        for n in (86, 104, 120):
            rows = deepcopy(self.rows)
            rows[n-1]["receipt"]["details"][1][1] = ["A"] if n == 120 else ["A", "C"]
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(rows)
