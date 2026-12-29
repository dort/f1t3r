"""Lose either model client after an HTTP refusal or a lost reply. No sockets or keys."""
import base64
from copy import deepcopy
from itertools import permutations
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, gslt, helpers, model_clients, model_outage,
               model_outage_worker as worker, model_transcript_worker as live)
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue, RouteScenario
from .test_query_start import fresh


class OutageScenario(RouteScenario):
    controller = model_outage

    def exchange(self, client, status, lose):
        self.provider()
        session = self.propose(self.asked, client, 1015)
        command = session.signal
        claimed, verdict = session.submit(self.asked, START, 1016)
        self.assertEqual(session.receive(verdict), ["QueryAttempt"])
        same, read = session.submit(claimed, "after", 1017)
        self.assertEqual(same, claimed)
        request = session.receive(read)
        with self.assertRaises(StopIteration):
            next(session.live)
        helpers.append(session.journal, dict(intent=STEP, start=START))
        self.handler.status = status
        body = model_outage.REFUSAL if status == 402 else live.response(START)

        def drop(code):
            # The handler has already flushed its independent log, but
            # has yet to send the status line or any response bytes.
            self.assertEqual(helpers.read(self.log)[0]["status"], code)
            raise ConnectionResetError("reply lost")

        if lose:
            failure = (patch.object(self.handler, "do_POST", side_effect=ConnectionResetError("before log"))
                       if status is None else patch.object(self.handler, "send_response", side_effect=drop))
            with failure:
                with self.assertRaisesRegex(ConnectionResetError, "before log" if status is None else "reply lost"):
                    helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            observation = ["NoReply"]
        else:
            code, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            self.assertEqual((code, data), (402, b'{"error": "insufficient credit"}'))
            observation = ["HTTP", str(code), data.hex()]
        count = int(status is not None)
        self.assertEqual((self.handler.served, len(helpers.read(self.log))), (count, count))
        report = ["ReportModel", *command[1:], START, observation]
        helpers.append(session.journal, dict(report=report))
        return session, claimed, command, report

    def record(self, session, claimed, report):
        # Lose the receipt for the report too. Recovery must use a new read.
        session.signal = report
        state, result = session.submit(claimed, "report", 1018, "lost")
        self.assertIsNone(result)
        expected = ["ModelReport", claimed[2], ["report", 1018, report[-1]]]
        self.assertEqual(state, [*claimed[:2], expected, *claimed[3:]])
        session.stop()
        return state

    def evidence(self, state, peer, rows):
        signal = ["QueryAttempt"]
        term = gslt.Call(signal).term(self.run_id, URI)
        same, result = Queue(self).submit(state, peer, signal, "recover", term, 1020, None)
        self.assertEqual(same, state)
        receipt = activation_race.agreed(result, model_clients.KEYS[peer], term, self.run_id)
        return dict(receipt=receipt, run=self.run_id, step=STEP, start=START, read="recover", records=rows)


class Outages(OutageScenario, unittest.TestCase):
    def test_lost_verdict_and_client_files_with_and_without_the_provider_log(self):
        for client, peer in permutations((A, B)):
            for code, lose in ((402, False), (402, True), (200, True)):
                with self.subTest(client=client, code=code, lost=lose):
                    session, claimed, command, report = self.exchange(client, code, lose)
                    state = self.record(session, claimed, report)
                    rows = helpers.read(self.log)
                    self.assertEqual(rows[0]["status"], code)
                    for records in ([], rows):
                        proof = fresh(self.evidence(state, peer, records), worker.__name__)
                        self.assertEqual(proof, dict(assignment=[A, 1014, [client, START, 1016]],
                            wait=["AwaitAnswer", command[1], self.context], report=["report", 1018, report[-1]],
                            status="NoReply" if lose else "Refused", provider=code if records else None, command=[]))
                    for who in (client, peer):
                        with self.assertRaises(ValueError):
                            next(live.live_start(self.attempt(state, who, "new", 1021)))
                        self.refused(state, who, command, 1022)
                        self.refused(state, who, report, 1023)
                        self.refused(state, who, ["AnswerModel", *command[1:], START, ["Wants", "open_tasks"]], 1024)
                    self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def test_loss_before_publication_leaves_the_same_claim_for_all_three_exchanges(self):
        for client, peer in permutations((A, B)):
            views = []
            for status, lose in ((402, False), (402, True), (200, True)):
                session, claimed, command, report = self.exchange(client, status, lose)
                session.stop()
                view = self.evidence(claimed, peer, [])
                views.append(view)
                for records in ([], helpers.read(self.log)):
                    proof = fresh(dict(view, records=records), worker.__name__)
                    self.assertEqual((proof["status"], proof["report"], proof["provider"], proof["command"]),
                                     ("Unreported", [], status if records else None, []))
                self.refused(claimed, peer, report, 1021)
                self.refused(claimed, peer, command, 1022)
                self.assertEqual(self.handler.served, 1)
            self.assertEqual(views, [views[0]] * 3)

    def test_no_reply_cannot_count_acceptances_or_establish_the_status(self):
        for client, peer in permutations((A, B)):
            views, logged = [], []
            for status in (None, 402, 200):
                session, claimed, command, report = self.exchange(client, status, True)
                state = self.record(session, claimed, report)
                view = self.evidence(state, peer, [])
                views.append(view)
                rows = helpers.read(self.log)
                proof = fresh(dict(view, records=rows), worker.__name__)
                self.assertEqual((proof["status"], proof["provider"], proof["command"]), ("NoReply", status, []))
                self.refused(state, peer, command, 1021)
                logged.append((self.handler.served, sum(row["status"] == 200 for row in rows)))
            self.assertEqual(views, [views[0]] * 3)
            self.assertEqual(logged, [(0, 0), (1, 0), (1, 1)])

    def test_only_the_winner_can_record_one_closed_observation_for_the_current_question(self):
        session, claimed, command, report = self.exchange(B, 402, False)
        session.stop()
        self.refused(self.asked, B, report, 1018)
        for role in model_clients.KEYS.keys() - {B}:
            self.refused(claimed, role, report, 1018)
        for position in range(1, len(report)):
            changed = deepcopy(report)
            changed[position] = "other"
            self.refused(claimed, B, changed, 1018)
        for invalid in (["HTTP", "402", "00"], ["HTTP", "200", report[-1][2]], ["NoReply", "402"], []):
            self.refused(claimed, B, [*report[:-1], invalid], 1018)
        self.refused(claimed, B, report, 1015)
        answer = ["AnswerModel", *command[1:], START, ["Wants", "open_tasks"]]
        # Conflicting submissions by the winner. Whichever settles first,
        # both late reports and a late Note must leave its state intact.
        commands = [report, [*report[:-1], ["NoReply"]], answer]
        for first, second, third in permutations(commands):
            kind, state, effect, details = self.issue(claimed, B, first, NOTE, 1018)
            self.assertEqual(effect, ["Quiet"])
            if first == answer:
                self.assertEqual((kind, state[2][1][-1]), ("Note", ["Ids", ["A", "C"]]))
            else:
                self.assertEqual((kind, details), ("ModelReported", [NOTE, 1018, B, START, STEP, first[-1]]))
            self.refused(state, B, second, 1019)
            self.refused(state, B, third, 1020)

    def test_inconsistent_evidence_stops_recovery(self):
        session, claimed, _, report = self.exchange(B, 402, False)
        state = self.record(session, claimed, report)
        row, = helpers.read(self.log)
        view = self.evidence(state, A, [row])
        self.assertEqual(worker.recover(**view)["status"], "Refused")
        reply = base64.b64encode(json.dumps(live.response(START)).encode()).decode()
        with self.assertRaisesRegex(ValueError, "conflicting"):
            worker.recover(**dict(view, records=[dict(row, status=200, response_body=reply)]))
        for key in ("path", "session", "attempt", "request_deploy_id", "body", "response_body", "status",
                    "has_authorization"):
            with self.assertRaisesRegex(ValueError, "unmatched"):
                worker.recover(**dict(view, records=[dict(row, **{key: "changed"})]))
        for change in (dict(records=[row, row]), dict(records=[dict(row, status=402.0)]),
                       dict(start="other"), dict(step="other"), dict(read="report")):
            with self.assertRaises(ValueError):
                worker.recover(**dict(view, **change))
        for index, value in ((0, START), (0, "recover"), (1, 1015), (1, 1021), (2, ["HTTP", "402", "00"])):
            changed = deepcopy(view)
            changed["receipt"]["details"][2][0][3][index] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        broken = deepcopy(state)
        broken[3].clear()
        with self.assertRaises(ValueError):
            worker.recover(**self.evidence(broken, A, [row]))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare outage evidence")
    def test_mm2_distinguishes_the_report_from_the_provider_log(self):
        cases = []
        for client, peer in permutations((A, B)):
            for code, lose in ((402, False), (402, True), (200, True)):
                session, claimed, _, report = self.exchange(client, code, lose)
                state = self.record(session, claimed, report)
                row, = helpers.read(self.log)
                view = self.evidence(state, peer, [row])
                proof = worker.recover(**view)
                _, _, ((_, _, (who, start, at), saved), _, (_, _, context)) = view["receipt"]["details"]
                claim = ("Claim", who, context[2][2], start, str(at))
                observation = "NoReply" if saved[2] == ["NoReply"] else "HTTP402"
                recorded = ("Report", client, report[3], report[5], str(at), observation)
                metadata = json.loads(base64.b64decode(row["body"]))["metadata"]
                signer, ref, height = metadata["assignment"][2]
                logged = ("Logged", signer, row["request_deploy_id"], ref, str(height), "HTTP" + str(row["status"]))
                # Keep the other source even when removing a required fact.
                # The log cannot say what reached the client or vice versa.
                for query, evidence, other, result in (
                        ("Client", recorded, logged, proof["status"]),
                        ("Provider", logged, recorded, "Logged" + str(proof["provider"]))):
                    required = [("Check", query), claim, evidence]
                    cases.append(([*required, other], (result, start)))
                    cases.extend(([*broken, other], None) for broken, _ in broken_relay_evidence(required))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_outage.mm2", cases)
        self.assertEqual(counts, dict(Refused=2, NoReply=4, Logged402=4, Logged200=2, withheld=156))

    def test_rendered_arms_restore_the_store_and_preserve_the_six_rules(self):
        for priority in (A, B, "Either"):
            source = self.controller.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn(json.dumps(model_outage.REFUSED), source)
            self.assertIn("unpack!(question, [preferred, through, claim, report])", source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            with self.assertRaisesRegex(ValueError, "silent arm"):
                check_replies.check(source.replace('["ModelReport", _, _], _, _] => decline!(facts, store, job, *out)',
                                                   '["ModelReport", _, _], _, _] => Nil'))
