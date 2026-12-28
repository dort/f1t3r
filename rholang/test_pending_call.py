"""Recover only the live Continue and distinguish it from historical evidence."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import evidence, flat_adapter, flat_batch, flat_probe, flat_worker, gslt_probe, index_cost
from . import pending_call, pending_worker, task_probe
from .protocol import check_receipt


class PendingCallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name) / "paged"
        gslt_probe.drive(cls.base, "Replace", protocol="paged-batch")
        cls.report, cls.rows = flat_probe.compare(cls.base, compact=True)
        cls.run_id = cls.rows[0]["receipt"]["run"]
        seed, _, cls.rejected, _ = index_cost.fixture(cls.base, 100)
        cls.seed = state = flat_batch.encode(seed[:5])
        cls.states = {}
        for row in cls.rows:
            _, state, _, _ = pending_call.transition(
                state, row["actor"], row["signal"], row["deploy"], run=cls.run_id)
            cls.states[row["deploy"]] = state
        cls.pending = cls.states["retest"]
        cls.command = cls.report["action"]
        cls.read = cls.rows[7]["receipt"]

    def apply(self, state, signal, writer, role="runner"):
        return pending_call.transition(state, role, signal, writer, run=self.run_id)

    def test_one_new_runner_peek_and_no_change_to_live_or_historical_routes(self):
        before = flat_batch.install(self.run_id, evidence.KEYS)
        source = pending_call.install(self.run_id, evidence.KEYS)
        start = source.index(f'            ["{self.run_id}", ["PendingCall"]]')
        end = source.index(f'            ["{self.run_id}", ["LastBatch"]]')
        self.assertEqual(source[:start] + source[end:], before)
        reader = source[start:end]
        self.assertIn('if (actor == "runner")', reader)
        self.assertEqual(reader.count(" <<- cell"), 1)
        self.assertNotRegex(reader, r" <- cell|cell!|readBatch|findBatch|directPage|selectIds|RUN_ID|READ_CALL")
        self.assertIn('result!([number, ["Continue", base, ticket, check]])', reader)
        for role in ("owner", "helper", "agent"):
            self.assertEqual(self.apply(self.pending, ["PendingCall"], "peek", role),
                             ("Ignored", self.pending, ["Quiet"], []))

    def test_same_results_as_the_full_read_at_every_length_and_replay(self):
        for turns, size in ((0, 151), (1, 151), (10, 151), (100, 152)):
            full, original = flat_probe.compare(self.base, turns)
            small, rows = flat_probe.compare(self.base, turns, compact=True)
            self.assertEqual(small, dict(full, read_bytes=size, observations=19))
            self.assertEqual(flat_probe.compare(self.base, turns, compact=True, saved=rows), (small, rows))
            self.assertNotEqual(rows[0]["installation_sha256"], original[0]["installation_sha256"])
            for current, earlier in zip(rows[1:12] + rows[13:], original[1:], strict=True):
                if current["deploy"] != "resume":
                    check_receipt(current, earlier)
            self.assertEqual(rows[7]["receipt"]["details"], ["resume", [full["question"], full["action"]]])
            self.assertEqual(rows[12]["receipt"]["details"], ["no-call", []])
            self.assertEqual(rows[13]["receipt"]["details"][1][4][3], ["next", ["Ids", ["A", "D"]]])
            self.assertEqual(small["pending"], ["AwaitOwner", "repair", "retest"])
        self.assertEqual(self.states["decision"][3], self.seed[3])

    def test_fresh_worker_receives_no_previous_prompt_or_result(self):
        with patch.object(task_probe, "isolated", wraps=task_probe.isolated) as isolated:
            flat_probe.compare(self.base, compact=True, saved=self.rows)
        worker, = [c for c in isolated.call_args_list if c.args[0] in (flat_worker, pending_worker)]
        self.assertIs(worker.args[0], pending_worker)
        self.assertEqual(worker.kwargs, dict(receipt=self.read, run=self.run_id, read="resume"))
        self.assertEqual(self.read["details"], ["resume", [210, ["Continue", "local-150", "repair", "retest"]]])
        self.assertEqual(pending_call.read(self.seed), [209, self.rejected])  # Revise also owes its query.
        self.assertEqual(self.apply(self.pending, self.rejected, "old"), ("Ignored", self.pending, ["Quiet"], []))

    def test_an_empty_read_cannot_distinguish_check_owed_from_completion_or_identify_the_winner(self):
        before = self.states["repair"]
        after = self.states["next"]
        self.assertEqual(self.apply(before, ["PendingCall"], "peek")[3], ["peek", []])
        self.assertEqual(self.apply(after, ["PendingCall"], "peek")[3], ["peek", []])
        self.assertEqual(flat_adapter.read(before, ["LastBatch"])[0], "Check")
        self.assertEqual(flat_adapter.read(after, ["LastBatch"])[:3], ["Slice", "next", "0"])
        for reply in (None, self.rows[12]["receipt"], self.rows[13]["receipt"], self.rows[6]["receipt"]):
            with self.assertRaises(ValueError):
                pending_worker.resume(reply, self.run_id, "no-call")

    def test_two_continuations_and_two_reads_can_see_different_sides_of_note(self):
        observed = set()
        for order in permutations(("one", "two", "peek", "full")):
            state, winner, readings = self.pending, None, {}
            for writer in order:
                signal = {"peek": ["PendingCall"], "full": ["LastBatch"]}.get(writer, self.command)
                kind, state, effect, details = self.apply(state, signal, writer)
                self.assertEqual(effect, ["Quiet"])
                if writer == "peek":
                    self.assertEqual(details, [writer, [] if winner else [210, self.command]])
                    readings[writer] = winner is None
                elif writer == "full":
                    self.assertEqual(details[1][:2], ["Slice", winner] if winner else ["Continue", 210])
                    readings[writer] = winner is None
                elif winner is None:
                    self.assertEqual((kind, details), ("Note", ["local-150", ["Ids", ["A", "D"]], []]))
                    winner = writer
                else:
                    self.assertEqual(kind, "Ignored")
            observed.add((readings["peek"], readings["full"]))
            self.assertEqual(state[:4], self.states["next"][:4])
            self.assertEqual(state[4][-1], winner)
            # The worker could receive the earlier observation only after the other runner won.
            self.assertEqual(self.apply(state, self.command, "late"), ("Ignored", state, ["Quiet"], []))
        self.assertEqual(len(observed), 4)

    def test_reject_disagreement_with_live_wait_store_and_result(self):
        for path, value in (
            ((0, 1), ["Turn", ["Think"]]), ((0, 2, 1), 210), ((0, 4, 2), "propose"),
            ((1, 1), "previous"), ((2, 2), "old"), ((2, 3), "check"), ((2, 4), ["Lesson", "repair"]),
            ((0, 3, 1, 0), ["Rested"]), ((0, 3, 1, 0, 2, 2), "old"), ((2,), ["NextCall"]),
        ):
            broken = deepcopy(self.pending)
            target = broken
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            self.assertEqual(pending_call.read(broken), ["Incomplete"], path)
            self.assertEqual(flat_adapter.read(broken, ["LastBatch"]), ["Incomplete"], path)

    def test_worker_rejects_malformed_data_but_cannot_authenticate_a_plausible_writer(self):
        for change in (dict(kind="LastBatch"), dict(run="1"*32), dict(state=[]), dict(effect=["Dispatch"]),
                       dict(details=["resume", ["Incomplete"]]), dict(details=["other", [210, self.command]])):
            with self.assertRaises(ValueError):
                pending_worker.resume(dict(self.read, **change), self.run_id, "resume")
        for number, command in (
            (True, self.command), (210.0, self.command), (-1, self.command), (2**63, self.command),
            (210, ["Continue", "", "repair", "retest"]), (210, ["Continue", "base", "repair", "resume"]),
            (210, ["Continue", "base", "repair", "repair"]), (210, ["Start", *self.command[1:]]),
        ):
            with self.assertRaises(ValueError):
                pending_worker.resume(dict(self.read, details=["resume", [number, command]]), self.run_id, "resume")
        altered = deepcopy(self.rows)
        receipt = altered[7]["receipt"]
        receipt["details"][1][1][-1] = "other"
        command = pending_worker.resume(receipt, self.run_id, "resume")
        self.assertEqual(self.apply(self.pending, command, "late"), ("Ignored", self.pending, ["Quiet"], []))
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, compact=True, saved=altered)

    def test_prior_history_can_differ_while_the_remaining_command_matches(self):
        altered = deepcopy(self.pending)
        send = next(e for e in altered[0][3][1] if e[:2] == ["Did", "send.0"])
        send[2][1][2][4] += 1
        self.assertEqual(pending_call.read(self.pending), pending_call.read(altered))
        details = ["resume", flat_adapter.read(altered, ["LastBatch"])]
        receipt = dict(self.read, kind="LastBatch", details=details)
        with self.assertRaisesRegex(ValueError, "confirmed question"):
            flat_worker.resume(receipt, self.run_id, "resume")

    def test_replay_stops_on_a_missing_or_unsettled_row_and_wrong_installation(self):
        for i in (6, 7, 10, 12, 13, 18):
            for rows in (self.rows[:i], [*self.rows[:i], dict(self.rows[i], status="pending"), *self.rows[i+1:]]):
                with self.assertRaises(ValueError):
                    flat_probe.compare(self.base, compact=True, saved=rows)
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, saved=self.rows)
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, compact=True, saved=[*self.rows, None])
