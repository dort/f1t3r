"""One cold read across the two Notes, the next question, adoption and rollback."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID

from . import batch_worker, evidence, gslt_probe, helpers, last_batch, task_batch
from .test_task_tool import definition, programs


class LastBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "run"
        with patch.object(gslt_probe.uuid, "uuid4", return_value=UUID(int=1)):
            cls.result = gslt_probe.drive(cls.path, "Replace", protocol="last-batch")
            gslt_probe.drive(cls.path.parent / "control", "Replace", protocol="task-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.run_id = cls.header["run"]
        roles = {key: role for role, key in evidence.KEYS.items()}
        cls.states = {1: last_batch.initial()}
        for n, row in enumerate(cls.rows[1:], 2):
            _, cls.states[n], _, _ = last_batch.transition(
                cls.states[n-1], roles[row["signer"]], row["signal"], row["deploy"], run=cls.run_id)

    def step(self, state, signal, writer, actor="runner"):
        return last_batch.transition(state, actor, signal, writer, run=self.run_id)

    def signal(self, n):
        return self.rows[n-1]["signal"]

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def read(self, state):
        kind, same, effect, details = self.step(state, ["LastBatch"], "reader")
        self.assertEqual(same, state)
        receipt = dict(kind=kind, run=self.run_id, effect=effect, details=details)
        return batch_worker.recover(receipt, self.run_id, "reader")

    def test_one_private_slot_and_unchanged_effects(self):
        source = last_batch.install(self.run_id, evidence.KEYS)
        self.assertNotIn('"LastBatch"', task_batch.install(self.run_id, evidence.KEYS))
        self.assertNotRegex(source, r'RUN_ID|EXTENSION_|[A-Z]+_PK')
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertEqual(source.count(" <<- cell)"), 4)
        self.assertIn("cell!(after, chosen, waiting, records, last)", source)
        self.assertIn("findBatch!(tail, saved, *out)", source)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="last-batch", shard=True)
        control = helpers.read(self.path.parent / "control" / "trace.jsonl")
        self.assertEqual(self.result["observations"], 206)
        for n, old in enumerate(control[2:], 2):
            current = self.receipt(n)
            self.assertEqual(current["effect"], old["receipt"]["effect"], n)
            if current["kind"] == "LastBatch":
                self.assertNotIn("state", current)
                self.assertEqual(self.states[n], self.states[n-1])
            elif n in (102, 103):
                self.assertEqual(current["kind"], "Ignored")
            else:
                self.assertEqual(self.rows[n-1], old, n)

    def test_read_is_runner_only_and_needs_no_id_or_previous_receipt(self):
        for n in (1, 20, 70, 73):
            self.assertIsNone(self.read(self.states[n]))
        for n in (74, 78, 86, 92, 96, 104, 150):
            state = self.states[n]
            for role in ("owner", "agent", "helper"):
                self.assertEqual(self.step(state, ["LastBatch"], "read", role), ("Ignored", state, ["Quiet"], []))
            self.assertEqual(self.step(state, ["LastBatch", "local-74"], "read"), ("Ignored", state, ["Quiet"], []))

    def test_complete_offer_and_both_results_from_one_read(self):
        for ask, draft, check, note, next_ask in ((72, 74, 78, 86, 89), (89, 92, 96, 104, 107)):
            for n in range(draft, next_ask + 2):
                view = self.read(self.states[n])
                self.assertEqual(view["offer"], self.receipt(ask)["effect"])
                self.assertEqual(view["answer"], self.signal(draft))
                if n < check:
                    self.assertEqual(view["first"], self.states[draft][2][2])
                    self.assertEqual(view["action"], self.signal(check))
                else:
                    self.assertEqual(view["first"], self.receipt(check)["details"])
                    self.assertEqual(view["action"], self.signal(note) if n < note else None)
                self.assertEqual(view["second"], [] if n < note else [f"local-{note}", ["Ids", ["A"]]])
        self.assertEqual(self.read(self.states[91])["first"][-1], ["Witness", "done", "No", "Yes"])
        self.assertEqual(self.read(self.states[94])["first"][2], "local-74")

    def test_delayed_answer_result_and_continuation_cannot_advance_the_repair(self):
        self.assertEqual(self.signal(102), ["Result", self.signal(74)[1], "open_tasks", ["Ids", ["A"]]])
        self.assertEqual(self.signal(103), self.signal(86))
        for n in (89, 92, 96, 104, 107, 150, 205):
            state = self.states[n]
            for role, signal in (("helper", self.signal(74)), ("helper", self.signal(102)),
                                 ("runner", self.signal(78)), ("runner", self.signal(103)),
                                 ("helper", ["Result", self.signal(92)[1], "open_tasks", ["Ids", ["A"]]])):
                self.assertEqual(self.step(state, signal, "late", role), ("Ignored", state, ["Quiet"], []))

    def test_read_racing_two_workers_has_a_single_position(self):
        for before, command, expected in ((92, 96, "Compared"), (96, 104, "Note")):
            for order in permutations(("one", "two", "read")):
                state = self.states[before]
                winners = []
                for writer in order:
                    if writer == "read":
                        view = self.read(state)
                        if not winners:
                            self.assertEqual(view["action"], self.signal(command))
                        elif expected == "Compared":
                            self.assertEqual(view["action"], [*self.signal(104)[:3], winners[0]])
                        else:
                            self.assertEqual(view["second"], [winners[0], ["Ids", ["A"]]])
                            self.assertIsNone(view["action"])
                    else:
                        kind, state, *_ = self.step(state, self.signal(command), writer)
                        self.assertEqual(kind, "Ignored" if winners else expected)
                        if kind == expected:
                            winners.append(writer)
                self.assertEqual(len(winners), 1)

    def test_inspect_cannot_distinguish_two_winners_even_after_rollback(self):
        for n in (104, 107, 113, 120, 150, 159, 205):
            states = []
            for winner in ("one", "two"):
                _, state, *_ = self.step(self.states[96], self.signal(104), winner)
                for row in self.rows[104:n]:
                    actor = next(a for a, k in evidence.KEYS.items() if k == row["signer"])
                    _, state, *_ = self.step(state, row["signal"], row["deploy"], actor)
                self.assertEqual(self.read(state)["second"], [winner, ["Ids", ["A"]]])
                states.append(state)
            self.assertEqual(states[0][:4], states[1][:4])
            self.assertEqual(states[0][:3], self.states[n][:3])

    def test_ordinary_queries_and_rollback_preserve_the_three_row_offer(self):
        view = self.read(self.states[104])
        self.assertEqual(view["offer"][2][1][:2], [1, "local-20"])
        self.assertEqual(len(view["offer"][2][1][-1]), 3)
        for n in (107, 113, 120, 139, 148, 150, 159, 185, 206):
            self.assertEqual(self.read(self.states[n]), view)
        self.assertEqual(self.states[150][1][:2], [3, "local-150"])
        self.assertEqual(self.receipt(159)["details"][1], ["Ids", ["A", "D"]])
        self.assertEqual(self.result["last_batch"], ["local-92", "local-96", "local-104", ["Ids", ["A"]]])

    def test_new_batch_after_rollback_displaces_the_old_one_only_on_note(self):
        original = self.states[184]
        _, number, change = self.signal(185)
        answer = ["Answer", number, ["Batch", change, ["Wants", "open_tasks"]]]
        _, testing, *_ = self.step(original, answer, "proposal", "helper")
        _, pending, *_ = self.step(testing, self.read(testing)["action"], "check")
        self.assertEqual(pending[-1], self.states[104][-1])
        view = self.read(pending)
        self.assertEqual(view["offer"], self.receipt(180)["effect"])
        self.assertEqual(view["action"], ["Continue", "local-150", "proposal", "check"])
        for stale in (self.signal(104), ["Continue", "local-20", "proposal", "check"]):
            self.assertEqual(self.step(pending, stale, "late"), ("Ignored", pending, ["Quiet"], []))
        _, complete, *_ = self.step(pending, view["action"], "writer")
        self.assertEqual(self.read(complete), dict(view, action=None, second=["writer", ["Ids", ["A", "D"]]]))

    def test_all_admitted_definitions_recover_the_same_offered_program(self):
        for statuses, _ in programs():
            command = deepcopy(self.signal(74))
            command[2][1][3] = definition(*statuses)
            _, state, *_ = self.step(self.states[73], command, "proposal", "helper")
            for writer in ("check", "note"):
                view = self.read(state)
                self.assertEqual(view["answer"], command)
                _, state, *_ = self.step(state, view["action"], writer)
            self.assertEqual(self.read(state)["second"], ["note", ["Ids", ["A"]]])

    def test_missing_or_mismatched_history_stops_instead_of_reviving_a_batch(self):
        for n in (78, 96, 104):
            state = deepcopy(self.states[n])
            state[0][3][1] = state[0][3][1][2]
            with self.assertRaisesRegex(ValueError, "incomplete"):
                self.read(state)
        for n in (78, 96):
            state = deepcopy(self.states[n])
            state[2][4] = []
            with self.assertRaisesRegex(ValueError, "incomplete"):
                self.read(state)
        # The earlier pair is still present behind the repair.
        state = deepcopy(self.states[150])
        state[-1] = self.states[86][-1]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.read(state)

    def test_worker_refuses_wrong_question_program_phase_or_colliding_writer(self):
        def recover(receipt):
            return batch_worker.recover(receipt, self.run_id, "local-105")
        for field, value in (("run", "other"), ("kind", "Observed"), ("effect", ["Start"])):
            with self.assertRaises(ValueError):
                recover(dict(self.receipt(105), **{field: value}))
        for field, value in ((0, "Continue"), (1, ["Zero"]), (2, self.states[113][1]),
                             (3, ["Nil"]), (5, []), (5, ["local-96", ["Ids", ["A"]]]),
                             (5, ["local-104", ["Ids", ["A", "C"]]])):
            receipt = self.receipt(105)
            receipt["details"][1][field] = value
            with self.assertRaises(ValueError):
                recover(receipt)
        receipt = self.receipt(105)
        receipt["details"][1][2][2][-1] = definition("open", "waiting")
        with self.assertRaises(ValueError):
            recover(receipt)

    def test_replay_pins_the_writer_and_each_observation(self):
        def verify(rows):
            gslt_probe.execute(self.path, self.header, saved=iter(rows))
        for n in (76, 78, 80, 86, 87, 91, 94, 96, 98, 104, 105, 109, 151, 206):
            with self.assertRaises(ValueError):
                verify(self.rows[:n-1])
            rows = self.rows.copy()
            rows[n-1] = dict(rows[n-1], status="pending")
            with self.assertRaises(ValueError):
                verify(rows)
        for n in (105, 109, 151, 206):
            # Substitute the refused, delayed Continue. A plausible fresh ID
            # passes structural validation but disagrees with the settled writer.
            rows = self.rows.copy()
            receipt = self.receipt(n)
            receipt["details"][1][5][0] = "local-103"
            rows[n-1] = dict(rows[n-1], receipt=receipt)
            view = batch_worker.recover(receipt, self.run_id, f"local-{n}")
            self.assertEqual(view["second"][0], "local-103")
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(rows)
