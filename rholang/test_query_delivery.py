"""F5. Replace the worker after Note and race for one synthetic delivery."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from . import (gslt, helpers, query_confirmation, query_confirmation_worker,
               query_delivery, query_delivery_worker, query_result_worker,
               query_start_worker, task_package, task_worker)
from .test_query_result import ResultScenario, without_adoption
from .test_query_start import fresh


def send_arities(body, channel):
    """Count values in this fixture's sends, ignoring commas inside terms."""
    for send in re.finditer(rf"\b{channel}\s*!\s*\(\s*", body):
        depth = commas = 0
        for index in range(send.end(), len(body)):
            char = body[index]
            if char == ")" and not depth:
                yield 0 if index == send.end() else commas + 1
                break
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
            elif char == "," and not depth:
                commas += 1
        else:
            raise AssertionError(f"unterminated {channel} send")


class DeliveryTests(ResultScenario, unittest.TestCase):
    controller = query_delivery

    def observe(self, state, read):
        kind, same, effect, details = self.issue(state, "runner", ["Inspect"], read)
        self.assertEqual((kind, same, effect, details), ("Observed", state, ["Quiet"], [read]))
        return dict(run=self.run_id, kind=kind, state=deepcopy(same[:3]), effect=effect, details=details)

    def start(self, state, command, writer):
        kind, after, effect, details = self.issue(state, "helper", command, writer)
        expected = [*state[:2], ["Started", command[1], writer], *state[3:]]
        self.assertEqual((kind, after, effect, details), ("Started", expected, ["Quiet"], [writer]))
        return after, dict(run=self.run_id, kind=kind, state=after[:3], effect=effect, details=details)

    def sender(self, state, payload, read="offer"):
        return query_delivery_worker.live_start(self.observe(state, read), read, payload["receipt"],
                                                payload["read"], self.run_id, payload["records"], [])

    def test_recover_after_note_and_after_destination_acceptance(self):
        for initial in (self.first, self.second):
            for mode in ("Augment", "Replace"):
                noted, payload = self.complete(initial, mode)
                # Separate processes have only the verified observations and fixture rows.
                original = fresh(payload, query_result_worker.__name__)
                seen = dict(receipt=self.observe(noted, "first"), read="first", run=self.run_id)
                stale = fresh(seen, task_worker.__name__)
                live = self.sender(noted, payload)
                command = next(live)
                self.assertEqual(command, stale)
                self.assertEqual(command, ["Start", original["offer"]])
                started, reply = self.start(noted, command, "send")
                self.refuse(started, "helper", stale)
                follow = self.observe(started, "after")
                offer, writer = live.send(("send", reply, follow, "after", []))
                with self.assertRaises(StopIteration):
                    next(live)
                self.assertEqual((offer, writer), (original["offer"], "send"))
                self.assertNotEqual(offer[-1], original["prediction"])
                with TemporaryDirectory() as root:
                    log = Path(root) / "destination.jsonl"
                    helpers.append(log, ["Accepted", self.run_id, offer, writer])
                    # The worker disappears before reporting acceptance.
                    kind, held, *_ = self.issue(started, "owner", ["Unknown", offer, writer], "hold")
                    self.assertEqual(kind, "Held")
                    receipt = self.observe(held, "replacement")
                    view = dict(run=self.run_id, read="replacement", receipt=receipt)
                    self.assertEqual(fresh(view, task_worker.__name__), ["AwaitOutcome", offer, writer, "hold"])
                    rows = helpers.read(log)
                    proposal = fresh(dict(view, records=rows), task_worker.__name__)
                    self.assertEqual(proposal, ["ForOwner", ["Confirm", "hold", rows]])
                    self.refuse(held, "helper", proposal[1])
                    kind, done, *_ = self.issue(held, "owner", proposal[1], "confirmed")
                    self.assertEqual(kind, "Recorded")
                    self.refuse(done, "helper", command)
                    self.assertEqual(done[0][3][1][2], noted[0][3][1])
                    self.assertEqual(helpers.read(log), [["Accepted", self.run_id, original["offer"], "send"]])
                kind, _, effect, details = self.issue(done, "runner", ["QueryConfirmation", payload["step"]], "end")
                receipt = dict(run=self.run_id, kind=kind, effect=effect, details=details)
                proof = fresh(dict(payload, receipt=receipt, read="end", destination=rows),
                              query_confirmation_worker.__name__)
                self.assertEqual(proof, dict(original, send="send", hold="hold", confirmation="confirmed"))

    def test_no_send_from_a_lost_or_overturned_start(self):
        noted, payload = self.complete(self.second, "Augment")
        command = ["Start", noted[2][1]]
        started, reply = self.start(noted, command, "send")
        other, sibling = self.start(noted, command, "other")
        follow = self.observe(started, "after")
        _, held, *_ = self.issue(started, "owner", ["Unknown", command[1], "send"], "hold")
        for current in (started, held):
            with self.assertRaisesRegex(ValueError, "unclaimed"):
                next(self.sender(current, payload))
            self.refuse(current, "helper", command)
            self.refuse(current, "owner", ["Rollback", "new-owner"])
        for own, received, state, read, rows in (
                ("send", None, follow, "after", []), ("send", sibling, follow, "after", []),
                ("other", sibling, follow, "after", []), ("send", reply, self.observe(other, "after"), "after", []),
                ("send", reply, self.observe(held, "after"), "after", []),
                ("send", reply, follow, "after", [["Accepted", self.run_id, command[1], "send"]]),
                ("send", reply, self.observe(started, "recover"), "recover", []),
                ("send", reply, self.observe(started, "winner"), "winner", [])):
            live = self.sender(noted, payload)
            self.assertEqual(next(live), command)
            with self.assertRaises(ValueError):
                live.send((own, received, state, read, rows))

    def test_a_reused_observation_or_changed_offer_never_proposes_start(self):
        noted, payload = self.complete(self.second, "Replace")
        for read in ("recover", "winner", "local-134"):
            with self.assertRaisesRegex(ValueError, "writer"):
                next(self.sender(noted, payload, read))
        # Same Step and IDs in two simulated executions, but another Note writer.
        changed = deepcopy(noted)
        changed[2][1][6] = "other-note"
        with self.assertRaisesRegex(ValueError, "match"):
            next(self.sender(changed, payload))
        self.refuse(noted, "helper", ["Start", changed[2][1]])
        self.start(noted, ["Start", noted[2][1]], "correct")

    def test_missing_adoption_on_either_side_of_note(self):
        for mode in ("Augment", "Replace"):
            asked, _ = self.ask(self.second, mode)
            cmd = query_start_worker.recover(**self.peek(asked, "before"))["command"]
            claimed = self.claim(asked, cmd, "winner")[0]
            answer = ["AnswerModel", *cmd[1:], "winner", ["Wants", "open_tasks"]]
            for early in (True, False):
                state = without_adoption(claimed) if early else claimed
                kind, noted, *_ = self.issue(state, "helper", answer, "note")
                if not early:
                    noted = without_adoption(noted)
                self.assertEqual((kind, noted[4][1][0]), ("Note", "Incomplete" if early else "Complete"))
                start = ["Start", noted[2][1]]
                old = query_confirmation.transition(noted, "helper", start, "send", run=self.run_id)
                self.assertEqual(old[0], "Started")
                self.refuse(noted, "helper", start)

    def test_mutually_consistent_receipts_still_need_the_local_computation(self):
        noted, payload = self.complete(self.second, "Augment")
        offer = noted[2][1]
        prediction = noted[4][1][-1]
        self.assertEqual((offer[-1], prediction), (["Ids", ["A", "D"]], ["Ids", ["A", "C", "D"]]))
        for fault in ("value", "prediction", "history", "base", "question", "writer", "empty"):
            state = deepcopy(noted)
            saved = state[4][1]
            if fault == "value":
                state[0][3][1][1][-1] = prediction
                state[2][1][-1] = saved[4][-1] = prediction
            elif fault == "prediction":
                saved[-1] = offer[-1]
            elif fault == "history":
                state[0][3][1][2] = ["Nil"]
            elif fault == "base":
                saved[2] = "local-20"
            elif fault == "question":
                saved[3][2][2] = "old-ask"
            elif fault == "writer":
                state[1][1] = "old-owner"
            else:
                state[4] = []
            old = query_confirmation.transition(state, "helper", ["Start", state[2][1]], "send", run=self.run_id)
            self.assertEqual(old[0], "Started")
            self.refuse(state, "helper", ["Start", state[2][1]])
        # The controller cannot reconstruct the original provider receipt.
        # Identical offers can come from different model Starts.
        other, alternate = self.complete(self.second, "Augment", "other")
        self.assertEqual(noted[:4], other[:4])
        self.start(other, ["Start", offer], "send")
        for records in ([], payload["records"] * 2, alternate["records"]):
            with self.assertRaisesRegex(ValueError, "provider"):
                next(self.sender(noted, dict(payload, records=records)))

    def test_racing_claims_reads_and_a_late_note(self):
        for mode in ("Augment", "Replace"):
            noted, payload = self.complete(self.second, mode)
            offer = noted[2][1]
            command = ["Start", offer]
            late = ["AnswerModel", offer[4], *offer[2:4], offer[5], "winner", ["Wants", "open_tasks"]]
            wins = []
            for order in permutations(("left", "right", "read", "history", "late")):
                state, winner = noted, None
                for item in order:
                    if item == "read":
                        seen = self.observe(state, item)
                        expected = ["AwaitOutcome", offer, winner] if winner else command
                        self.assertEqual(task_worker.inspect(seen, self.run_id, item), expected)
                    elif item == "history":
                        self.assertEqual(self.result(state), payload["receipt"])
                    elif item == "late" or winner:
                        signal = late if item == "late" else command
                        self.assertEqual(self.issue(state, "helper", signal, item), ("Ignored", state, ["Quiet"], []))
                    else:
                        winner = item
                        state, _ = self.start(state, command, winner)
                wins.append(winner)
            self.assertEqual([wins.count(name) for name in ("left", "right")], [60, 60])

    def test_rendered_replay_replies_while_start_holds_the_cell(self):
        source = self.controller.install(self.run_id, task_package.KEYS)
        # Mask strings and line comments before looking for channels or delimiters.
        source = re.sub(r'"(?:\\.|[^"\\\n])*"', "STRING", source)
        source = re.sub(r"//[^\n]*", "", source)
        parts = re.split(r"\bcontract\s+(\w+)\s*\(", source)
        contracts = dict(zip(parts[1::2], parts[2::2], strict=True))
        replay = contracts["replayDelivery"]
        self.assertIn("queryAttempt!(before, store, claim, decisions, *checked)", replay)
        self.assertIn("for (@attempt <- checked)", replay)
        self.assertIn("note, before, store, claim, *replay)", replay)
        self.assertIn("for (@kind, @after, @chosen, @waiting, @effect, @details <- replay)", replay)
        # A missing adoption skips the private replay. Its refusal goes directly
        # to the command waiting to put the cell back.
        self.assertEqual(replay.count("decline!(facts, store, job, *out)"), 4)
        self.assertIn("startDelivery!(signal, *actual.toString(), facts, store, job, decisions, *result)",
                      contracts["entry"])
        self.assertIn("for (@kind, @after, @chosen, @waiting, @effect, @details <- result)", contracts["entry"])

        # An absent reply also strands the cell. Pin the number of send sites,
        # including the incomplete and empty records in the embedded reader.
        attempt = contracts["queryAttempt"]
        self.assertIn("for (@job, @start <- unpack)", attempt)
        self.assertIn("for (@record <- result)", attempt)
        self.assertEqual(list(send_arities(attempt, "unpack")), [2, 2])
        self.assertEqual(list(send_arities(attempt, "result")), [1] * 5)
        self.assertEqual(list(send_arities(attempt, "out")), [1, 1])
        # govern also delegates with *out. Check those replies on the installed
        # copy, where the successive wrappers have renamed earlier contracts.
        for name, count in (("govern", 3), ("decline", 1), ("packageStep", 4),
                            ("lessonStep", 1), ("bufferStep", 2), ("confirmStep", 1),
                            ("sendStep", 3), ("taskStep", 9), ("hear", 1), ("finishCheck", 2)):
            with self.subTest(contract=name):
                self.assertEqual(list(send_arities(contracts[name], "out")), [6] * count)

    def test_render_and_ordinary_start(self):
        asked, request = self.ask(self.second, "Keep")
        answer = ["Answer", request[1], ["Wants", "open_tasks"]]
        _, noted, *_ = self.issue(asked, "helper", answer, "ordinary")
        start = ["Start", noted[2][1]]
        self.start(noted, start, "send")
        repaired = self.checkpoints[104]
        signal = ["Start", repaired[2][1]]
        gslt.Call(signal).term(self.run_id, "rho:id:" + "a" * 54)
        for actor in task_package.KEYS.keys() - {"helper"}:
            self.refuse(repaired, actor, signal)
        self.refuse(repaired, "helper", start)
        source = self.controller.install(self.run_id, task_package.KEYS)
        previous = query_confirmation.install(self.run_id, task_package.KEYS)
        for op in ("cell!(", "archive!(", " <- cell)", " <- archive)", "saveQuery!("):
            self.assertEqual(source.count(op), previous.count(op))
        for rule in gslt.RULES:
            self.assertIn(gslt.compile_rule(rule), source)
        self.assertEqual(source.count("startDelivery!("), 1)
        self.assertIn("for (@saved <<- archive)", source)
        guard = source.split("contract replayDelivery(")[1].split("contract entry(")[0]
        self.assertIn("queryAttempt!(", guard)
        self.assertIn('govern!("helper", ["AnswerModel"', guard)
        self.assertNotRegex(guard, r"cell!|archive!|saveQuery!|entry!")
