"""F5 after Note. Lose the live worker, its files and the answer receipt."""
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (gslt, helpers, learn, learn_probe, query_result, query_result_worker as worker,
               query_start, query_start_worker as live, task_package)
from .test_query_start import CHECKOUT, QueryScenario, fresh


def without_adoption(claimed):
    """Remove only the active adoption after Start. The old Note is intact."""
    broken = deepcopy(claimed)
    ticket = broken[1][2][0]
    del broken[3][ticket]
    return broken


class ResultScenario(QueryScenario):
    controller = query_result

    def result(self, state, step="new-ask", read="recover"):
        signal = ["QueryResult", step]
        kind, same, effect, details = self.issue(state, "runner", signal, read)
        self.assertEqual((kind, same, effect, details[0]), ("QueryResult", state, ["Quiet"], read))
        return dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))

    def complete(self, initial, mode, start="winner"):
        asked, original = self.ask(initial, mode)
        noted, payload = self.answer(asked, start)
        self.assertEqual(payload["receipt"]["details"][1][3], original[2])
        return noted, payload

    def answer(self, asked, start, prefix=""):
        proposal = live.live_start(self.peek(asked, prefix + "before"))
        claimed, reply = self.claim(asked, next(proposal), start)
        request = proposal.send((start, reply, self.peek(claimed, prefix + "after")))
        with TemporaryDirectory() as root:
            log = Path(root) / "provider.jsonl"
            helpers.exchange(helpers.provider_handler(CHECKOUT), log, **request, response_body=live.ANSWER)
            records = helpers.read(log)
        self.assertEqual(len(records), 1)
        command = live.recover(**self.peek(claimed, prefix + "recovered", records))["command"]
        kind, noted, effect, details = self.issue(claimed, "helper", command, prefix + "note")
        expected = query_start.transition(claimed[:4], "helper", command, prefix + "note", run=self.run_id)
        self.assertEqual((kind, noted[:4], effect, details), expected)
        self.assertEqual(kind, "Note")
        # The replacement has no Start, Note or QueryAttempt receipts.
        step = records[0]["request_deploy_id"]
        payload = dict(run=self.run_id, step=step, read=prefix + "recover",
                       receipt=self.result(noted, step, prefix + "recover"), records=records)
        self.assertEqual(self.peek(noted, prefix + "closed")["receipt"]["details"][1], [])
        return noted, payload

    def pause(self, noted):
        with TemporaryDirectory() as root:
            confirmed = self.finish_offer(noted, Path(root) / "destination.jsonl")
        kind, thinking, question, _ = self.issue(confirmed, "agent", ["Step"], "next")
        self.assertEqual(kind, "Ask")
        kind, idle, *_ = self.issue(thinking, "helper", ["Answer", question[1], ["Rests"]], "pause")
        self.assertEqual(kind, "Pause")
        return idle


class QueryResultTests(ResultScenario, unittest.TestCase):
    def test_step_101_after_note_rollback_and_an_ordinary_note(self):
        step = "local-101"
        asked = self.checkpoints[101]
        self.assertEqual(self.result(asked, step, "before")["details"][1], [])
        # Construct the independent row from the original wait, before looking
        # at the archive. All three replacements must use that same row.
        wait = live.recover(**self.peek(asked, "ask-read"))["wait"]
        request = live.request(self.run_id, wait, "old")
        with TemporaryDirectory() as root:
            log = Path(root) / "provider.jsonl"
            helpers.exchange(helpers.provider_handler(CHECKOUT), log, **request, response_body=live.ANSWER)
            records = helpers.read(log)
        offer = self.checkpoints[104][2][1]
        self.assertEqual(offer[3:], [step, wait[1], "local-97", "local-104", ["Ids", ["A", "C"]]])
        expected = ["Complete", "old", "local-20", wait[2], offer, []]
        for point in (104, 134, 143):
            read = f"after-{point}"
            receipt = self.result(self.checkpoints[point], step, read)
            self.assertEqual(receipt["details"][1], expected)
            proof = fresh(dict(run=self.run_id, read=read, step=step, receipt=receipt, records=records),
                          worker.__name__)
            self.assertEqual((proof["start"], proof["offer"], proof["prediction"]), ("old", offer, []))
        self.assertEqual(self.result(self.checkpoints[143], "local-140")["details"][1], [])

    def test_empty_worker_after_note_confirmation_and_rollback(self):
        for initial, base, old, new in ((self.first, "local-20", ["A"], ["A", "C"]),
                                        (self.second, "local-134", ["A", "D"], ["A", "C", "D"])):
            for mode in ("Replace", "Augment"):
                noted, payload = self.complete(initial, mode)
                proof = fresh(payload, worker.__name__)
                self.assertEqual(proof["start"], "winner")
                self.assertEqual(proof["offer"], noted[2][1])
                self.assertEqual(proof["offer"][6:], ["note", ["Ids", new if mode == "Replace" else old]])
                self.assertEqual(proof["prediction"], [] if mode == "Replace" else ["Ids", new])
                self.assertEqual(proof["candidate"][1], [base, *initial[2][2][1:3]])
                self.assertEqual(proof["rollback"], [self.run_id, initial[1][2]])
                self.assertNotIn("command", proof)
                self.assertNotIn("wait", proof)

                idle = self.pause(noted)
                kind, rolled, *_ = self.issue(idle, "owner", ["Rollback", "new-owner"], "rollback")
                self.assertEqual(kind, "Restored")
                self.assertEqual(rolled[1][0], noted[1][0] + 1)
                later = dict(payload, receipt=self.result(rolled, read="later"), read="later")
                self.assertEqual(fresh(later, worker.__name__), proof)
                self.refuse(rolled, "helper", ["Start", proof["offer"]])
                self.refuse(rolled, "helper", self.old)

    def test_delayed_read_after_an_identical_answer_on_the_same_repair(self):
        noted, delayed = self.complete(self.second, "Augment")
        idle = self.pause(noted)
        event = ["Event", idle[0][2][1], idle[1][1], "query-send"]
        kind, heard, *_ = self.issue(idle, "agent", event, "again-event")
        self.assertEqual(kind, "Hear")
        kind, asked, *_ = self.issue(heard, "agent", ["Step"], "again-ask")
        self.assertEqual(kind, "Ask")
        self.assertEqual(self.result(asked, read="prior")["details"][1], delayed["receipt"]["details"][1])

        latest, current = self.answer(asked, "second", "again-")
        self.assertEqual(self.result(latest, read="displaced")["details"][1], [])
        old, new = worker.verify(**delayed), worker.verify(**current)
        self.assertEqual(old["candidate"], new["candidate"])
        self.assertEqual(old["offer"][-1], new["offer"][-1])
        self.assertNotEqual(old["offer"], new["offer"])
        self.refuse(latest, "helper", ["Start", old["offer"]])
        for field in ("step", "records", "receipt"):
            with self.assertRaises(ValueError):
                worker.verify(**{**current, field: delayed[field]})

    def test_same_offer_and_history_cannot_identify_the_start(self):
        left, a = self.complete(self.second, "Augment", "left")
        right, b = self.complete(self.second, "Augment", "right")
        # Same synthetic Note ID for the two hypothetical executions.
        self.assertEqual(left[:4], right[:4])
        self.assertNotEqual(left[4], right[4])
        for original, other in ((a, b), (b, a)):
            self.assertEqual(worker.verify(**original)["offer"], left[2][1])
            for rows in ([], original["records"] * 2, other["records"]):
                with self.assertRaisesRegex(ValueError, "provider evidence"):
                    worker.verify(**dict(original, records=rows))

    def test_no_confusion_with_an_open_attempt_or_an_altered_observation(self):
        noted, payload = self.complete(self.second, "Augment")
        with self.assertRaises(ValueError):
            live.recover(**{k: v for k, v in payload.items() if k != "step"})
        for changed in (dict(read="other"), dict(run="other"), dict(step="other"),
                        dict(receipt=self.result(noted, "old-ask"))):
            with self.assertRaises(ValueError):
                worker.verify(**dict(payload, **changed))
        offer = noted[2][1]
        prediction = ["Ids", ["A", "C", "D"]]
        for key, replacement in ((1, "send"), (1, "note"), (2, "local-20"), (5, offer[-1]),
                                 (4, [*offer[:-1], prediction]), (4, [*offer[:6], "winner", offer[-1]])):
            altered = deepcopy(payload)
            altered["receipt"]["details"][1][key] = replacement
            with self.assertRaises(ValueError):
                worker.verify(**altered)

    def test_two_replies_racing_both_lookups_and_a_late_answer(self):
        # The first result survived a confirmation, rollback, a local Note
        # at revision 3 and a new publication of the same candidate.
        previous = self.result(self.second, "local-101")["details"][1]
        self.assertEqual((previous[1], previous[4][6]), ("old", "local-104"))
        for mode, incomplete in product(("Augment", "Replace"), (False, True)):
            asked, _ = self.ask(self.second, mode)
            start = live.recover(**self.peek(asked, "before"))["command"]
            claimed, _ = self.claim(asked, start, "winner")
            if incomplete:
                claimed = without_adoption(claimed)
            reply = ["AnswerModel", *start[1:], "winner", ["Wants", "open_tasks"]]
            winners = []
            for order in permutations(("a", "b", "late", "past", "current")):
                state, winner = claimed, None
                for action in order:
                    if action == "past":
                        observed = self.result(state, "local-101", action)["details"][1]
                        self.assertEqual(observed, [] if winner else previous)
                    elif action == "current":
                        observed = self.result(state, "new-ask", action)["details"][1]
                        if winner and incomplete:
                            self.assertEqual(observed, ["Incomplete"])
                        elif winner:
                            self.assertEqual((observed[1], observed[4][6]), ("winner", winner))
                        else:
                            self.assertEqual(observed, [])
                    elif action == "late" or winner:
                        cmd = self.old if action == "late" else reply
                        self.assertEqual(self.issue(state, "helper", cmd, action), ("Ignored", state, ["Quiet"], []))
                    else:
                        kind, state, *_ = self.issue(state, "helper", reply, action)
                        self.assertEqual(kind, "Note")
                        winner = action
                self.assertEqual(state[2][1][6], winner)
                if incomplete:
                    self.assertEqual(state[4], ["new-ask", ["Incomplete"]])
                else:
                    self.assertEqual(state[4][1][4], state[2][1])
                winners.append(winner)
            self.assertEqual([winners.count(name) for name in "ab"], [60, 60])

    def test_ordinary_note_preserves_the_record(self):
        asked, request = self.ask(self.second, "Keep")
        answer = ["Answer", request[1], ["Wants", "open_tasks"]]
        kind, kept, *_ = self.issue(asked, "helper", answer, "plain")
        self.assertEqual((kind, kept[4]), ("Note", self.second[4]))
        self.assertEqual(self.result(kept)["details"][1], [])

    def test_provider_row_cannot_complete_an_incomplete_record(self):
        asked, _ = self.ask(self.second, "Replace")
        intact, payload = self.answer(asked, "winner")
        start = live.recover(**self.peek(asked, "before"))["command"]
        claimed, _ = self.claim(asked, start, "winner")
        broken = without_adoption(claimed)
        reply = ["AnswerModel", *start[1:], "winner", ["Wants", "open_tasks"]]
        kind, noted, *_ = self.issue(broken, "helper", reply, "note")
        self.assertEqual((kind, noted[:3]), ("Note", intact[:3]))
        receipt = self.result(noted)
        self.assertEqual(receipt["details"][1], ["Incomplete"])
        with self.assertRaisesRegex(ValueError, "no completed query"):
            worker.verify(**dict(payload, receipt=receipt))
        self.assertEqual(self.result(noted, "local-101")["details"][1], [])

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_recovered_programs_match_mork(self):
        for initial in (self.first, self.second):
            for mode in ("Augment", "Replace"):
                noted, payload = self.complete(initial, mode)
                proof = worker.verify(**payload)
                rows = noted[1][4]
                with patch.object(learn, "CASES", [(key, status, "NA") for key, status in rows]):
                    for program in (proof["candidate"][2][3], proof["rollback"][1][4][3]):
                        learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)

    def test_only_runner_peeks_at_the_private_record(self):
        signal = ["QueryResult", "local-101"]
        gslt.Call(signal).term(self.run_id, "rho:id:" + "a" * 54)
        for actor in task_package.KEYS.keys() - {"runner"}:
            self.refuse(self.second, actor, signal)
        term = query_result.install(self.run_id, task_package.KEYS)
        self.assertEqual(term.count("archive!("), 2)
        self.assertEqual(term.count(" <- archive)"), 1)
        self.assertEqual(term.count(" <<- archive)"), 1)
        self.assertEqual(term.count("cell!("), 2)
        read = term.split('["QueryResult", step]] =>')[1].split('["QueryAttempt"]] =>')[0]
        self.assertIn('if (actor == "runner")', read)
        self.assertIn("if (ref == step)", read)
        self.assertNotRegex(read, r"cell|govern!|archive!|saveQuery!")
        self.assertIn('["Note", ["ModelStarted", ["Question", _, _], _]] =>', term)
        self.assertIn("for (@result <- checked; _ <- archive)", term)
