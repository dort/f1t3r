"""F8 after both signers report NoReply. Only the original reached the in-memory handler."""
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, gslt, helpers, model_clients, model_second_report,
               model_successor, model_successor_worker as worker, model_transcript_worker as live)
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_model_successor import LATE, OWNER, WINNER, SuccessorScenario
from .test_query_start import fresh

SECOND = "second-report"


def missing(command):
    return ["ReportSuccessor", command, WINNER, ["NoReply"]]


class SecondReports(SuccessorScenario, unittest.TestCase):
    controller = model_second_report

    def test_losing_the_reports_and_receiving_the_earlier_read_last(self):
        for original, client in product((A, B), repeat=2):
            _, closed, old, start, rows = self.close(original)
            active, _ = self.claim(closed, client, start)
            report = missing(start)
            queue = Queue(self)
            for order in permutations(("old", "report", "read")):
                state = active
                for action in order:
                    if action == "read":
                        racing = self.pair(state, [], 1040, "racing")
                        continue
                    actor, signal, writer = ((original, old, LATE) if action == "old"
                                             else (client, report, SECOND))
                    term = gslt.Call(signal).term(self.run_id, URI)
                    state, lost = queue.submit(state, actor, signal, writer, term, 1040, "lost")
                    self.assertIsNone(lost)
                    self.assertEqual(state[:5], active[:5])  # Includes Past, job and delivery archive.

                # Two replacements with no files or provider log. The older
                # observation can explain what it saw, never authorize a send.
                now = fresh(self.pair(state, []), worker.__name__)
                before = fresh(racing, worker.__name__)
                seen = order[:order.index("read")]
                for proof, events in ((before, seen), (now, order)):
                    first = proof["original"]
                    self.assertEqual(first["assignment"][2], [original, START, 1016])
                    self.assertEqual(first["wait"][2], self.context)
                    self.assertEqual(first["report"], ["report", 1018, ["NoReply"]])
                    self.assertEqual((first["status"], first["writer"]), ("Superseded", OWNER))
                    self.assertEqual(proof["decision"], closed[2][2])
                    self.assertEqual(proof["successor"], [client, WINNER, 1020, start])
                    self.assertEqual(first["late"], [LATE, 1040, original, old] if "old" in events else [])
                    self.assertEqual(proof["status"], "NoReply" if "report" in events else "Pending")
                    self.assertEqual(proof["report"], [SECOND, 1040, client, report] if "report" in events else [])
                    self.assertEqual((first["provider"], proof["note"]), (None, None))
                    self.assertEqual((first["command"], proof["command"], proof["offer"], proof["application"]),
                                     ([], [], [], []))
                logged = worker.recover(**self.pair(state, rows))
                self.assertEqual(logged, dict(now, original=dict(now["original"], provider=200)))
                for actor, cmd in ((original, old), (client, report),
                                   ("owner", closed[2][2][2]), ("owner", ["Rollback", state[1][1]]),
                                   ("owner", ["Decide", "local-169", "local-173", "Replace"]),
                                   ("agent", ["Step"]), ("helper", ["Start", self.rows[103]["receipt"]["state"][2][1]])):
                    self.refused(state, actor, cmd, 1042)
                for who in (A, B):
                    self.refused(state, who, start, 1042)
                    self.refused(state, who, ["StartModel", *old[1:5]], 1042)
                    self.refused(state, who, ["StartSuccessor", *old[1:5], WINNER, SECOND, OWNER], 1042)
                    with self.assertRaises(ValueError):
                        next(live.live_start(self.attempt(state, who, "check", 1042)))
                self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def test_both_late_answers_survive_in_either_order_without_a_note(self):
        for original, client in product((A, B), repeat=2):
            _, closed, old, start, rows = self.close(original)
            active, answer = self.claim(closed, client, start)
            _, held, *_ = self.issue(active, client, missing(start), SECOND, 1040)
            self.refused(held, client, answer, 1039)
            for who in model_clients.KEYS.keys() - {client}:
                self.refused(held, who, answer, 1041)
            for i in range(1, len(answer)):
                self.refused(held, client, [*answer[:i], "wrong", *answer[i+1:]], 1041)
            for order in permutations(("old", "second", "read")):
                state = held
                for item in order:
                    if item == "read":
                        racing = self.pair(state, [], 1042, "racing")
                        continue
                    actor, signal, writer = ((original, old, LATE) if item == "old"
                                             else (client, answer, NOTE))
                    _, state, *_ = self.issue(state, actor, signal, writer, 1042)
                    self.assertEqual(state[:5], active[:5])
                now = fresh(self.pair(state, [], 1043), worker.__name__)
                earlier = worker.recover(**racing)
                for proof, events in ((now, order), (earlier, order[:order.index("read")])):
                    self.assertEqual(proof["original"]["late"], [LATE, 1042, original, old] if "old" in events else [])
                    self.assertEqual(proof["late"], [NOTE, 1042, client, answer] if "second" in events else [])
                    self.assertEqual(proof["report"], [SECOND, 1040, client, missing(start)])
                    self.assertEqual((proof["status"], proof["original"]["writer"]), ("NoReply", OWNER))
                    self.assertEqual((proof["note"], proof["offer"], proof["command"]), (None, [], []))
                self.refused(state, client, answer, 1044)
                self.refused(state, original, old, 1044)
                self.refused(state, client, start, 1044)
                self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def test_one_slot_for_the_report_or_the_scripted_note(self):
        _, closed, old, start, rows = self.close(B)
        active, answer = self.claim(closed, B, start)
        report = missing(start)
        commands = [(report, SECOND), (answer, NOTE), (report, "duplicate")]
        for order in permutations(commands):
            (signal, writer), *others = order
            kind, state, effect, details = self.issue(active, B, signal, writer, 1020)
            self.assertEqual(effect, ["Quiet"])
            for cmd, ref in others:
                result = self.issue(state, B, cmd, ref, 1021)
                if ref == NOTE:
                    outcome, state, effect, evidence = result
                    self.assertEqual((outcome, effect, evidence),
                                     ("LateSuccessor", ["Quiet"], [writer, NOTE, 1021, B, answer]))
                else:
                    self.assertEqual(result, ("Ignored", state, ["Quiet"], []))
            self.assertEqual(self.issue(state, B, old, LATE, 1022)[0], "LateAnswer")
            proof = worker.recover(**self.pair(state, rows))
            if writer == NOTE:
                self.assertEqual((kind, proof["status"], proof["note"], proof["report"]), ("Note", "Applied", NOTE, []))
                self.assertEqual(proof["offer"][7], ["Ids", ["A", "C"]])
            else:
                self.assertEqual((kind, proof["status"], proof["report"]), ("SuccessorReported", "NoReply", details))
                self.assertEqual(details, [writer, 1020, B, report])
                self.assertEqual(proof["late"], [NOTE, 1021, B, answer])
                self.assertEqual(state[:5], active[:5])
        # The earlier copy still accepts only the scripted answer.
        self.assertEqual(model_successor.transition(active, B, report, SECOND, run=self.run_id,
                                                     height=1040, preferred=A), ("Ignored", active, ["Quiet"], []))

    def test_only_the_claimant_can_report_on_that_exact_successor(self):
        held, closed, old, start, rows = self.close(A)
        active, _ = self.claim(closed, B, start)
        report = missing(start)
        for state in (held, closed):
            self.refused(state, B, report, 1020)
        for actor in model_clients.KEYS.keys() - {B}:
            self.refused(active, actor, report, 1020)
        self.refused(active, B, report, 1019)
        for writer in (START, "report", OWNER, WINNER):
            self.assertEqual(self.issue(active, B, report, writer, 1020), ("Ignored", active, ["Quiet"], []))
        for i in range(len(start)):
            self.refused(active, B, missing([*start[:i], "other", *start[i+1:]]), 1020)
        for wrong in (report[:-1], [*report, "extra"], [*report[:2], START, report[-1]],
                      [*report[:3], ["HTTP", "402"]], ["ReportModel", *old[1:5], WINNER, report[-1]]):
            self.refused(active, B, wrong, 1020)
        _, held, *_ = self.issue(active, B, report, SECOND, 1030)
        _, after, *_ = self.issue(held, A, old, LATE, 1040)
        view = self.pair(after, rows)
        # Replace fields independently, even when the fixture used the same
        # command object in the claim and in the report.
        for index, value in ([(0, name) for name in (START, "report", OWNER, WINNER, LATE, "read", STEP)]
                             + [(1, 1019), (1, 1042), (1, 1030.0), (2, A), (3, old),
                                (3, [*report[:2], START, report[-1]]), (3, [*report[:3], old[-1]])]
                             + [(3, missing([*start[:i], "other", *start[i+1:]])) for i in range(len(start))]):
            changed = deepcopy(view)
            changed["receipt"]["details"][1][1][4][index] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_a_finalized_report_is_independent_of_its_missing_receipts(self):
        _, closed, _, start, rows = self.close(A)
        state = closed
        inclusions = []
        for signal, writer, height in ((start, WINNER, 1020), (missing(start), SECOND, 1030)):
            term = gslt.Call(signal).term(self.run_id, URI)
            state, block = Queue(self).submit(state, B, signal, writer, term, height, "block-only")
            with self.assertRaisesRegex(ValueError, "missing receipt observations"):
                activation_race.agreed(block, model_clients.KEYS[B], term, self.run_id)
            inclusions.append(block)
        view = self.pair(state, rows)
        proof = fresh(dict(view, uri=URI, inclusions=inclusions), worker.__name__)
        self.assertEqual((proof["status"], proof["checked_inclusions"]), ("NoReply", [WINNER, SECOND]))
        self.assertEqual(worker.recover(**view), dict(proof, checked_inclusions=[]))
        wrong = deepcopy(view)
        pair = wrong["receipt"]["details"][1][1]
        pair[3][0] = pair[4][2] = A
        self.assertEqual(worker.recover(**wrong)["successor"][0], A)
        with self.assertRaisesRegex(ValueError, "signed term"):
            worker.recover(**wrong, uri=URI, inclusions=inclusions)
        for field in ("block", "term_sha256", "signer"):
            partial = deepcopy(inclusions)
            del partial[1]["views"]["observer"][field]
            with self.assertRaises(ValueError):
                worker.recover(**view, uri=URI, inclusions=partial)

        answer = ["AnswerSuccessor", start, WINNER, ["Wants", "open_tasks"]]
        term = gslt.Call(answer).term(self.run_id, URI)
        after, observed = Queue(self).submit(state, B, answer, NOTE, term, 1040, "block-only")
        late = self.pair(after, rows)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            worker.recover(**late, uri=URI, inclusions=inclusions)
        verified = worker.recover(**late, uri=URI, inclusions=[*inclusions, observed])
        self.assertEqual(verified["checked_inclusions"], [WINNER, SECOND, NOTE])
        for index, value in ((0, SECOND), (0, START), (1, 1029), (1, 1042), (1, 1040.0), (2, A),
                             (3, missing(start)), (3, ["AnswerSuccessor", start, START, answer[-1]])):
            changed = deepcopy(late)
            changed["receipt"]["details"][1][1][4][4][index] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both reports")
    def test_mm2_requires_both_claims_reports_and_the_closure(self):
        cases = []
        for original, client in product((A, B), repeat=2):
            held, closed, _, start, rows = self.close(original)
            active, answer = self.claim(closed, client, start)
            _, state, *_ = self.issue(active, client, missing(start), SECOND, 1030)
            proof = worker.recover(**self.pair(state, rows))
            who, first, _ = held[2][1][4]
            owner, _, decision = closed[2][2]
            signer, winner, _, command = active[5][3]
            writer, _, actor, (_, bound, claimed, _) = state[5][4]
            facts = [("Claim", who, held[2][1][1][2], first),
                     ("NoReply", original, STEP, START, held[2][2][0]),
                     ("Closed", decision[3], decision[5], decision[6], owner),
                     ("Successor", command[3], *command[5:], signer, winner),
                     ("ReportSuccessor", actor, bound[3], bound[7], claimed, writer),
                     ("NoReply", client, STEP, WINNER, SECOND)]
            cases.append((facts, (proof["status"], proof["report"][0])))
            cases.extend(broken_relay_evidence(facts))
            # Both fields name the earlier attempt, even with a matching
            # NoReply fact and the same client. It cannot fill the new slot.
            cases.append(([*facts[:4], ("ReportSuccessor", original, STEP, owner, START, "report")], None))
            kind, after, _, evidence = self.issue(state, client, answer, NOTE, 1040)
            proof = worker.recover(**self.pair(after, []))
            archived, late, _, actor, (_, bound, ref, _) = evidence
            returns = [*facts[2:5], ("ArchivedSuccessor", STEP, archived, late),
                       ("Answer", actor, bound[3], bound[7], ref, NOTE)]
            cases.append((returns, (kind, proof["late"][0])))
            cases.extend(broken_relay_evidence(returns))
            cases.append(([*returns[:-1], ("Answer", original, STEP, owner, START, NOTE)], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_successor.mm2", cases)
        self.assertEqual(counts, dict(NoReply=4, LateSuccessor=4, withheld=248))

    def test_rendered_report_replies_and_restores_the_pair(self):
        for priority in (A, B, "Either"):
            source = self.controller.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("_, _, _, _ <<- cell & @pair <<- links", source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for kind in ("SuccessorReported", "LateSuccessor"):
                reply = source.index(f'out!("{kind}",')
                put = source.rindex("links!(", 0, reply)
                with self.assertRaisesRegex(ValueError, "linkStep: unmatched"):
                    check_replies.check(source[:put] + source[source.index("|", put) + 1:])
                with self.assertRaisesRegex(ValueError, "linkStep: silent arm"):
                    check_replies.check(source[:reply] + "Nil" + source[source.index("\n", reply):])
