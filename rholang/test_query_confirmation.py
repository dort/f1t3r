"""Lose both replies. Recover the accepted answer and both claims without a live grant."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import (gslt, helpers, query_confirmation, query_confirmation_worker as worker,
               query_result, query_result_worker, task_package)
from .test_query_result import ResultScenario
from .test_query_start import fresh


class ConfirmationTests(ResultScenario, unittest.TestCase):
    controller = query_confirmation

    def lookup(self, state, step="new-ask", read="lookup"):
        kind, same, effect, details = self.issue(state, "runner", ["QueryConfirmation", step], read)
        self.assertEqual((kind, same, effect, details[0]), ("QueryConfirmation", state, ["Quiet"], read))
        return dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))

    def confirmed(self, initial, mode):
        noted, payload = self.complete(initial, mode)
        with TemporaryDirectory() as root:
            log = Path(root) / "accepted.jsonl"
            done = self.finish_offer(noted, log)
            destination = helpers.read(log)
        return done, dict(payload, read="lookup", receipt=self.lookup(done), destination=destination)

    def test_the_two_writers_survive_rollback_and_an_unrelated_note(self):
        step = "local-101"
        for index in (101, 104):
            self.assertEqual(self.lookup(self.checkpoints[index], step)["details"][1], [])
        saved = self.result(self.checkpoints[104], step)["details"][1]
        self.assertEqual((saved[1], saved[4][6]), ("old", "local-104"))
        for index in (134, 143):
            state = self.checkpoints[index]
            self.assertEqual(state[1][:2], [3, "local-134"])
            self.assertEqual(self.lookup(state, step)["details"][1],
                             [saved, "local-110", "local-114", "local-123"])
            self.assertEqual(self.lookup(state, "local-140")["details"][1], [])

    def test_empty_worker_recovers_only_the_confirmed_offer(self):
        for initial in (self.first, self.second):
            for mode in ("Augment", "Replace"):
                state, payload = self.confirmed(initial, mode)
                proof = fresh(payload, worker.__name__)
                self.assertEqual((proof["start"], proof["send"], proof["hold"], proof["confirmation"]),
                                 ("winner", "send", "hold", "confirmed"))
                self.assertEqual(proof["offer"], payload["destination"][0][2])
                self.assertEqual(bool(proof["prediction"]), mode == "Augment")
                self.assertNotIn("command", proof)
                self.assertNotIn("wait", proof)
                self.refuse(state, "helper", ["Start", proof["offer"]])
                with self.assertRaises(ValueError):
                    query_result_worker.verify(**{k: v for k, v in payload.items() if k != "destination"})

    def test_skip_a_later_ordinary_confirmation_with_the_same_answer(self):
        done, payload = self.confirmed(self.first, "Augment")
        _, thinking, question, _ = self.issue(done, "agent", ["Step"], "next")
        _, idle, *_ = self.issue(thinking, "helper", ["Answer", question[1], ["Rests"]], "pause")
        kind, rolled, *_ = self.issue(idle, "owner", ["Rollback", "new-owner"], "rollback")
        self.assertEqual(kind, "Restored")
        event = ["Event", rolled[0][2][1], rolled[1][1], "query-send"]
        _, heard, *_ = self.issue(rolled, "agent", event, "plain-event")
        _, asked, request, _ = self.issue(heard, "agent", ["Step"], "plain-ask")
        answer = ["Answer", request[1], ["Wants", "open_tasks"]]
        _, noted, *_ = self.issue(asked, "helper", answer, "plain-note")
        offer = noted[2][1]
        self.assertEqual(offer[-1], payload["destination"][0][2][-1])
        _, started, *_ = self.issue(noted, "helper", ["Start", offer], "plain-send")
        _, held, *_ = self.issue(started, "owner", ["Unknown", offer, "plain-send"], "plain-hold")
        later = [["Accepted", self.run_id, offer, "plain-send"]]
        kind, state, *_ = self.issue(held, "owner", ["Confirm", "plain-hold", later], "plain-owner")
        self.assertEqual(kind, "Recorded")
        self.assertEqual(self.lookup(state, "plain-ask")["details"][1], [])
        proof = dict(payload, read="later", receipt=self.lookup(state, read="later"))
        self.assertEqual(fresh(proof, worker.__name__), worker.verify(**payload))
        with self.assertRaisesRegex(ValueError, "destination"):
            worker.verify(**dict(proof, destination=later))

    def test_read_racing_two_owner_statements_and_a_buffered_input(self):
        for mode in ("Augment", "Replace"):
            noted, _ = self.complete(self.second, mode)
            offer = noted[2][1]
            _, started, *_ = self.issue(noted, "helper", ["Start", offer], "send")
            kind, held, *_ = self.issue(started, "owner", ["Unknown", offer, "send"], "hold")
            self.assertEqual(kind, "Held")
            for state in (noted, started, held):
                self.assertEqual(self.lookup(state)["details"][1], [])
            confirm = ["Confirm", "hold", [["Accepted", self.run_id, offer, "send"]]]
            for order in permutations(("left", "right", "lookup", "buffer")):
                state, winner = held, None
                for op in order:
                    if op == "lookup":
                        expected = [noted[4][1], "send", "hold", winner] if winner else []
                        self.assertEqual(self.lookup(state)["details"][1], expected)
                    elif op == "buffer":
                        cmd = ["Buffer", "hold", "query.1"]
                        kind, state, *_ = self.issue(state, "agent", cmd, op)
                        self.assertEqual(kind, "Ignored" if winner else "Buffered")
                    else:
                        kind, state, *_ = self.issue(state, "owner", confirm, op)
                        self.assertEqual(kind, "Ignored" if winner else "Recorded")
                        winner = winner or op
                self.assertEqual(self.lookup(state, read="end")["details"][1],
                                 [noted[4][1], "send", "hold", winner])

    def test_new_note_displaces_the_record_even_with_the_same_ids(self):
        noted, first = self.complete(self.second, "Augment")
        idle = self.pause(noted)
        old = self.lookup(idle)
        event = ["Event", idle[0][2][1], idle[1][1], "query-send"]
        _, heard, *_ = self.issue(idle, "agent", event, "again-event")
        _, asked, *_ = self.issue(heard, "agent", ["Step"], "again-ask")
        self.assertEqual(self.lookup(asked, read="pending")["details"][1], old["details"][1])
        latest, second = self.answer(asked, "second", "again-")
        for step in ("new-ask", "again-ask"):
            self.assertEqual(self.lookup(latest, step)["details"][1], [])
        prior = noted[2][1]
        rows = [["Accepted", self.run_id, prior, "send"]]
        delayed = dict(first, receipt=old, read="lookup", destination=rows)
        proof = fresh(delayed, worker.__name__)
        self.assertEqual(proof["offer"][-1], latest[2][1][-1])
        self.refuse(latest, "helper", ["Start", proof["offer"]])
        with self.assertRaises(ValueError):
            worker.verify(**dict(delayed, records=second["records"]))
        with self.assertRaises(ValueError):
            worker.verify(**dict(delayed, destination=[["Accepted", self.run_id, latest[2][1], "send"]]))

    def test_incomplete_history_or_mismatched_rows_do_not_establish_a_pair(self):
        done, payload = self.confirmed(self.second, "Augment")
        row, = payload["destination"]
        shadow = done[4][1][5]
        self.assertNotEqual(row[2][-1], shadow)
        for rows in ([], [row, row], [[*row[:3], "winner"]], [[row[0], "elsewhere", *row[2:]]],
                     [[*row[:2], [*row[2][:-1], shadow], "send"]]):
            with self.assertRaisesRegex(ValueError, "destination"):
                worker.verify(**dict(payload, destination=rows))
        for key, value in (("step", "other"), ("read", "hold"), ("run", "elsewhere"), ("records", [])):
            with self.assertRaises(ValueError):
                worker.verify(**dict(payload, **{key: value}))
        for index in (1, 2, 3):
            altered = deepcopy(payload)
            altered["receipt"]["details"][1][index] = "winner"
            with self.assertRaisesRegex(ValueError, "writer"):
                worker.verify(**altered)
        for part in ("archive", "answer", "past", "route"):
            changed = deepcopy(done)
            _, entry, tail = changed[0][3][1]
            if part == "archive":
                changed[4][1] = ["Incomplete"]
            elif part == "answer":
                tail[1][2] = shadow
            elif part == "past":
                tail[2] = ["Nil"]
            else:
                entry[2][1][1] = "elsewhere"
            self.assertEqual(self.lookup(changed)["details"][1], [])

    def test_runner_peeks_at_both_records_together(self):
        signal = ["QueryConfirmation", "local-101"]
        gslt.Call(signal).term(self.run_id, "rho:id:" + "a" * 54)
        for actor in task_package.KEYS.keys() - {"runner"}:
            self.refuse(self.second, actor, signal)
        source = self.controller.install(self.run_id, task_package.KEYS)
        original = query_result.install(self.run_id, task_package.KEYS)
        self.assertNotIn("RUN_ID", source)
        self.assertEqual(source.count("contract findConfirmation("), 1)
        self.assertIn('["Accepted", "' + self.run_id + '", offer, send]', source)
        route = source.split('["QueryConfirmation", step]] =>')[1].split('["QueryResult", step]] =>')[0]
        self.assertIn('if (actor == "runner")', route)
        self.assertIn("for (@facts, _, _, _ <<- cell & @saved <<- archive)", route)
        self.assertNotRegex(route, r"cell!|archive!|govern!|saveQuery!")
        for operation in ("cell!(", "archive!(", " <- cell)", " <- archive)"):
            self.assertEqual(source.count(operation), original.count(operation))
