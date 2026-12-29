"""Recover the model and delivery claims without either client's working directory."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (check_replies, gslt, helpers, learn, learn_probe, model_clients as clients,
               model_transcript, model_transcript_worker as worker, task_package)
from .test_query_start import CHECKOUT, fresh
from .test_task_package import control, ready

A, B = clients.CLIENTS


class TranscriptScenario:
    controller = model_transcript

    @classmethod
    def setUpClass(cls):
        cls.run_id, _, _, cls.actors, cls.rows = control()

    def issue(self, state, actor, command, writer, height):
        gslt.Call(command).term(self.run_id, "rho:id:" + "a" * 54)
        return self.controller.transition(state, actor, command, writer, run=self.run_id, height=height, preferred=A)

    def read(self, state, step, height, records, read="recover"):
        kind, same, effect, details = self.issue(state, "runner", ["ModelTranscript", step], read, height)
        self.assertEqual((kind, same, effect), ("ModelTranscript", state, ["Quiet"]))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, read=read, run=self.run_id, step=step, records=records)

    def attempt(self, state, client, read, height, records=None):
        kind, same, effect, details = self.issue(state, client, ["QueryAttempt"], read, height)
        self.assertEqual((kind, same, effect), ("QueryAttempt", state, ["Quiet"]))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, read=read, run=self.run_id, client=client, records=records or [])

    def refused(self, state, actor, command, height):
        expected = deepcopy(state)
        self.assertEqual(self.issue(state, actor, command, "late", height), ("Ignored", expected, ["Quiet"], []))

    def publish(self, state, height):
        for who in task_package.WORKERS[:2]:
            kind, state, *_ = self.issue(state, who, ready(state, who), who + state[1][1], height)
            self.assertEqual(kind, "Reported")
        return state

    def dispatch(self, asked, client, start, at, log, *directories):
        other = B if client == A else A
        live = worker.live_start(self.attempt(asked, client, start + "-before", at - 1))
        command = next(live)
        kind, claimed, effect, details = self.issue(asked, client, command, start, at)
        self.assertEqual(kind, "ModelStarted")
        reply = dict(run=self.run_id, kind=kind, effect=effect, state=claimed[:3], details=details)
        after = self.attempt(claimed, client, start + "-after", at + 1)
        request = live.send((start, reply, after))
        with self.assertRaises(StopIteration):
            next(live)
        for directory in directories:
            helpers.append(Path(directory) / "claim", reply)
        handler = helpers.provider_handler(CHECKOUT)
        helpers.exchange(handler, log, **request, response_body=worker.response(start))
        rows = helpers.read(log)
        self.assertEqual(len(rows), 1)
        self.assertEqual(worker.answer(**after), [])
        self.assertEqual(worker.answer(**dict(after, client=other, records=rows)), [])
        with self.assertRaises(ValueError):
            next(worker.live_start(after))
        answer = worker.answer(**dict(after, records=rows))
        self.assertEqual(answer, ["AnswerModel", *command[1:], start, ["Wants", "open_tasks"]])
        return claimed, answer, rows, handler

    def call(self, asked, client, start, at, note, height):
        # One external log and two disposable directories. No worker receives
        # any old local file when reconstructing the saved exchange.
        with TemporaryDirectory() as external:
            log = Path(external) / "provider.jsonl"
            with TemporaryDirectory() as first, TemporaryDirectory() as second:
                claimed, answer, rows, handler = self.dispatch(asked, client, start, at, log, first, second)
                self.refused(claimed, B if client == A else A, answer, height)
                kind, noted, effect, details = self.issue(claimed, client, answer, note, height)
                self.assertEqual((kind, effect, details[-2:]), ("Note", ["Quiet"], [start, client]))
                helpers.append(Path(first) / "note", details)
            self.assertFalse(Path(first).exists() or Path(second).exists())
            # Only the Step and the independent log go to the new process with its read.
            payload = self.read(noted, answer[3], height + 1, helpers.read(log))
            proof = fresh(payload, worker.__name__)
            self.assertEqual(proof["assignment"][2], [client, start, at])
            self.assertEqual(proof["delivery"], [])
            self.assertEqual(handler.served, 1)
            self.assertEqual(helpers.read(log), rows)
        return claimed, answer, noted, rows

    def replay(self):
        """Insert a backup's Start between Ask 101 and Note 104. Keep every original deploy ID."""
        state = self.controller.initial()
        checkpoints = {}
        for i, row in enumerate(self.rows[1:178], 2):
            actor, cmd, writer = self.actors[row["signer"]], row["signal"], row["deploy"]
            if i == 96:
                state = self.publish(state, 959)
                checkpoints[95] = state
            if i == 104:
                claimed, answer, state, rows = self.call(state, B, "model-101", 1035, writer, 1040)
                checkpoints["claim"] = claimed
            else:
                kind, state, effect, _ = self.issue(state, actor, cmd, writer, i * 10)
                self.assertEqual(kind, row["receipt"]["kind"], i)
                self.assertEqual(effect, ["Quiet"] if i == 101 else row["receipt"]["effect"], i)
            if 104 <= i < 178 and "state" in row["receipt"]:
                self.assertEqual(state[:3], row["receipt"]["state"], i)
            if i in (101, 104, 110, 114, 123, 134, 143, 178):
                checkpoints[i] = state
        return checkpoints, answer, rows

    def new_question(self, publication, mode):
        decision = ["Decide", *publication[2][2][1:3], mode]
        kind, state, *_ = self.issue(publication, "owner", decision, "adoption", 1800)
        self.assertEqual(kind, "Adopted")
        event = ["Event", state[0][2][1], state[1][1], "query-send"]
        _, state, *_ = self.issue(state, "agent", event, "event", 1810)
        kind, asked, *_ = self.issue(state, "agent", ["Step"], "step", 1820)
        self.assertEqual(kind, "Ask")
        return asked


class Transcripts(TranscriptScenario, unittest.TestCase):
    def test_one_peek_after_loss_before_and_after_the_delivery_start(self):
        states, answer, rows = self.replay()
        step = "local-101"
        for point in (101, "claim"):
            self.assertEqual(self.read(states[point], step, 1039, rows)["receipt"]["details"][1], [])
        for point in (104, 110, 114, 123, 134, 143, 178):
            state = states[point]
            payload = self.read(state, step, point * 10 + 1, rows, f"read-{point}")
            proof = fresh(payload, worker.__name__)
            self.assertEqual(proof["context"], self.rows[100]["receipt"]["effect"][2])
            self.assertEqual(proof["assignment"], [A, 1014, [B, "model-101", 1035]])
            self.assertEqual(proof["noted"], 1040)
            self.assertEqual(proof["offer"], states[104][2][1])
            self.assertEqual(proof["offer"][6:], ["local-104", ["Ids", ["A", "C"]]])
            self.assertEqual(proof["delivery"], [] if point == 104 else ["helper", "local-110", 1100])
            self.assertFalse({"command", "wait"} & proof.keys())
            self.refused(state, B, answer, 2000)
            if point >= 110:
                self.refused(state, "helper", ["Start", proof["offer"]], 2000)
            for client in clients.CLIENTS:
                closed = self.attempt(state, client, "closed", 2000)
                with self.assertRaises(ValueError):
                    next(worker.live_start(closed))
        self.assertEqual(self.read(states[143], "local-140", 1431, rows)["receipt"]["details"][1], [])

    def test_both_programs_in_both_modes_and_both_signers(self):
        states, _, _ = self.replay()
        for publication, old, new in ((states[95], ["A"], ["A", "C"]),
                                      (self.publish(states[178], 1790), ["A", "D"], ["A", "C", "D"])):
            for mode in ("Replace", "Augment"):
                asked = self.new_question(publication, mode)
                for who in clients.CLIENTS:
                    _, _, noted, rows = self.call(asked, who, "winner", 1830, "note", 1840)
                    proof = fresh(self.read(noted, "step", 1841, rows), worker.__name__)
                    self.assertEqual(proof["assignment"], [A, 1824, [who, "winner", 1830]])
                    self.assertEqual(proof["offer"][-1], ["Ids", old if mode == "Augment" else new])
                    self.assertEqual(proof["prediction"], ["Ids", new] if mode == "Augment" else [])
                    self.assertEqual(proof["candidate"][1], [publication[1][1], *publication[2][2][1:3]])
                    if os.getenv("MORK_BIN"):
                        cases = [(key, status, "NA") for key, status in proof["context"][1][4]]
                        with patch.object(learn, "CASES", cases):
                            for program in (proof["candidate"][2][3], proof["rollback"][1][4][3]):
                                learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)

    def test_exchange_just_the_signer_or_response_between_repairs(self):
        states, old, rows = self.replay()
        first = self.read(states[178], "local-101", 1781, rows)
        asked = self.new_question(self.publish(states[178], 1790), "Replace")
        claimed, answer, noted, later = self.call(asked, A, "model-2", 1830, "note", 1840)
        self.refused(claimed, B, old, 1839)
        self.refused(noted, B, old, 1841)
        second = self.read(noted, "step", 1841, later)
        self.assertEqual(self.read(noted, "local-101", 1842, rows)["receipt"]["details"][1], [])
        self.assertNotEqual(rows[0]["response_body"], later[0]["response_body"])
        for observed, peer in ((first, second), (second, first)):
            proof = worker.verify(**observed)
            other = worker.verify(**peer)
            # Both roles were eligible at both heights. Only the log distinguishes a relabeling.
            changed = deepcopy(observed)
            changed["receipt"]["details"][1][1][1][2][0] = other["assignment"][2][0]
            with self.assertRaisesRegex(ValueError, "provider evidence"):
                worker.verify(**changed)
            row, = observed["records"]
            other_row, = peer["records"]
            for bad in ([], [row, row], peer["records"], [dict(row, response_body=other_row["response_body"])],
                        [dict(row, body=other_row["body"])], [dict(row, status=402)]):
                with self.assertRaisesRegex(ValueError, "provider evidence"):
                    worker.verify(**dict(observed, records=bad))
            self.assertNotIn("command", proof)
        pending = self.attempt(claimed, A, "pending", 1838)
        self.assertEqual(worker.answer(**dict(pending, records=later)), answer)
        swapped = [dict(later[0], response_body=rows[0]["response_body"])]
        rejected = dict(pending, records=swapped)
        self.assertEqual(worker.answer(**rejected), [])
        with self.assertRaisesRegex(ValueError, "eligible"):
            next(worker.live_start(rejected))
        for client in clients.CLIENTS:
            stale = dict(rejected, receipt=second["receipt"], read=second["read"], client=client)
            with self.assertRaisesRegex(ValueError, "missing model job"):
                next(worker.live_start(stale))

    def test_invalid_writers_heights_and_missing_decision(self):
        states, answer, rows = self.replay()
        started = states[110]
        for index, invalid in ((0, 1099), (0, True), (2, ["helper", "model-101", 1100]),
                               (2, ["helper", "local-104", 1100]), (2, ["helper", "local-110", 1039]),
                               (2, [B, "local-110", 1100])):
            payload = self.read(started, "local-101", 1101, rows)
            payload["receipt"]["details"][1][index] = invalid
            with self.assertRaises(ValueError):
                worker.verify(**payload)
        for index, invalid in ((1, [A, 1014, [B, "model-101", 1014]]), (1, [A, 1014, [B, "model-101", 1036]]),
                               (1, [A, 1014, []]), (5, ["Ids", ["A", "C"]]), (6, 1034)):
            payload = self.read(started, "local-101", 1101, rows)
            payload["receipt"]["details"][1][1][index] = invalid
            with self.assertRaises(ValueError):
                worker.verify(**payload)
        for role in clients.KEYS.keys() - {"runner"}:
            self.refused(started, role, ["ModelTranscript", "local-101"], 1101)
        broken = deepcopy(states["claim"])
        broken[3].clear()
        kind, noted, *_ = self.issue(broken, B, answer, "local-104", 1040)
        self.assertEqual((kind, noted[4][1]), ("Note", ["Incomplete"]))
        with self.assertRaisesRegex(ValueError, "no completed"):
            worker.verify(**self.read(noted, "local-101", 1041, rows))
        for saved in ([], noted[4], started[4], ["local-99", states[104][4][1], []]):
            state = [*states[104][:4], saved]
            self.refused(state, "helper", ["Start", state[2][1]], 1100)

    def test_race_two_starts_a_read_and_a_duplicate_answer(self):
        states, answer, rows = self.replay()
        for order in permutations(("left", "right", "read", "answer")):
            state, winner = states[104], []
            for item in order:
                if item == "read":
                    payload = self.read(state, "local-101", 1100, rows)
                    self.assertEqual(worker.verify(**payload)["delivery"], winner)
                elif item == "answer":
                    self.refused(state, B, answer, 1100)
                elif winner:
                    self.refused(state, "helper", ["Start", state[2][1]], 1100)
                else:
                    kind, state, *_ = self.issue(state, "helper", ["Start", state[2][1]], item, 1100)
                    self.assertEqual(kind, "Started")
                    winner = ["helper", item, 1100]
            self.assertEqual(state[4], [*states[104][4][:2], winner])

    def test_rendered_mutations_and_one_private_peek(self):
        for priority in ("Either", A, B):
            source = self.controller.install(self.run_id, clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            arm = source.split('["ModelTranscript", step]] =>')[1].split('["QueryAttempt"]] =>')[0]
            self.assertEqual(arm.count("<<- archive"), 1)
            self.assertNotRegex(arm, "cell|archive!|govern!")
            self.assertIn('["helper", identity, height]', source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for write in ("archive!([job.nth(1).nth(2), record, []]) |",
                          'archive!([step, saved.nth(1), ["helper", identity, height]]) |',
                          "archive!(saved) |"):
                with self.assertRaisesRegex(ValueError, "unmatched"):
                    check_replies.check(source.replace(write, "", 1))
