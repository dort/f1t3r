"""Loss at ReportModel and a new turn after a known credit refusal. Offline only."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, gslt, helpers, model_body, model_clients, model_encoding_worker as live,
               model_outage, model_refusal, model_refusal_worker as worker, model_transcript_worker)
from .test_model_encoding import EncodingScenario
from .test_model_history import size
from .test_model_return import START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh

ERROR = b'{"error": "insufficient credit"}'
DUE = 1018 + model_refusal.DELAY


class RefusalScenario(EncodingScenario):
    controller = model_refusal

    def exchange(self, asked, client, *, start=START, at=1016, code=402, lost=False):
        session, _, claimed, settled = self.claim(asked, client, start, at)
        request = session.send(settled)
        with self.assertRaises(StopIteration):
            next(session)
        self.handler.status = code
        body = ERROR if code == 402 else model_transcript_worker.response(start)
        if lost:
            # Drop before the handler, or after it flushed its own row.
            method = "do_POST" if code is None else "send_response"
            with patch.object(self.handler, method, side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            status, data = None, None
        else:
            status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            self.assertEqual((status, data), (402, ERROR))
        _, _, after = settled
        fields = dict(receipt=after["receipt"], run=self.run_id, read=after["read"], client=client, request=request)
        return claimed, worker.report(**fields, status=status, data=data), fields

    def record(self, claimed, cmd, writer="report", height=1018):
        term = gslt.Call(cmd).term(self.run_id, URI)
        client = claimed[2][4][0]
        state, missing = Queue(self).submit(claimed, client, cmd, writer, term, height, "lost")
        self.assertIsNone(missing)
        self.assertEqual(state[2], ["Reported", cmd[2], cmd[3], cmd[5], writer, height, cmd[6]])
        return state

    def peer_read(self, state, peer, height=1019):
        read = f"peer-{height}"
        same, receipt = self.submit(state, peer, ["QueryAttempt"], read, height)
        self.assertEqual(state, same)
        return dict(receipt=receipt, run=self.run_id, read=read)


class Refusals(RefusalScenario, unittest.TestCase):
    def test_one_peer_read_after_loss_with_both_recipes_and_both_holders(self):
        _, heard, *_ = self.issue(self.before, "agent", self.event, "local-100", 1000)
        for (holder, peer), height in product(permutations((A, B)), (1010, 1015)):
            _, asked, *_ = self.issue(heard, "agent", ["Step"], STEP, height)
            unknown = []
            for code, lost in ((402, False), (None, True), (200, True), (402, True)):
                self.provider()
                claimed, cmd, _ = self.exchange(asked, holder, at=1021, code=code, lost=lost)
                state = self.record(claimed, cmd, height=1023)
                payload = self.peer_read(state, peer, 1024)
                recovered = fresh(payload, worker.__name__)
                self.assertEqual(recovered, worker.recover(**self.history(state, [], 1025)))
                self.assertEqual((recovered["key"], recovered["client"], recovered["recipe"]),
                                 ([STEP, START], holder, asked[2][-1]))
                self.assertEqual(recovered["report"], ["report", 1023, ["NoReply"] if lost else model_outage.REFUSED])
                self.assertFalse({"command", "offer", "wait"} & recovered.keys())
                self.assertIsNone(recovered["provider"])
                self.assertEqual(state[0][2:4], asked[0][2:4])
                with self.assertRaises(ValueError):
                    next(live.live_start(dict(payload, client=peer, records=[])))
                rows = helpers.read(self.log)
                self.assertEqual(worker.recover(**payload, records=rows), dict(recovered, provider=code))
                if lost:
                    unknown.append(payload)
                    self.assertEqual((recovered["status"], state[0]), ("NoReply", claimed[0]))
                    self.assertEqual(worker.wake(**self.peer_read(state, peer, 100000)), [])
                    self.refused(state, "agent", ["ResumeModel", *state[2][1:5]], 100000)
                else:
                    self.assertEqual((recovered["status"], state[0][1], state[0][4]),
                                     ("Refused", ["Turn", ["Rest"]], ["Ready"]))
                    self.assertEqual(bytes.fromhex(recovered["report"][2][2]), ERROR)
                for actor, signal in ((holder, cmd), (peer, ["StartModel", *cmd[1:5]]), ("agent", ["Step"]),
                                      ("agent", ["Event", state[0][2][1], state[1][1], "query-send"]),
                                      ("owner", ["Rollback", state[1][1]])):
                    self.refused(state, actor, signal, 100000)
                self.assertEqual((len(rows), self.handler.served), (int(code is not None),) * 2)
                if rows:
                    self.assertEqual(bytes.fromhex(recovered["request_body"]), base64.b64decode(rows[0]["body"]))
            self.assertEqual(unknown, [unknown[0]] * 3)

    def test_refusal_then_a_new_question_with_one_input_and_one_tool_result(self):
        for first, second in product((A, B), repeat=2):
            self.provider()
            claimed, cmd, _ = self.exchange(self.asked, first)
            state = self.record(claimed, cmd)
            payload = self.peer_read(state, B if first == A else A)
            proof = worker.recover(**payload)
            wake = ["ResumeModel", proof["event"], *proof["key"], proof["report"][0]]
            self.assertEqual(worker.wake(**self.peer_read(state, "runner", DUE - 1)), [])
            proposal = fresh(dict(self.peer_read(state, "runner", DUE), wake=True), worker.__name__)
            self.assertEqual(proposal, wake)
            self.refused(state, "agent", wake, DUE - 1)
            for role in model_clients.KEYS.keys() - {"agent"}:
                self.refused(state, role, wake, DUE)
            for i in range(1, len(wake)):
                self.refused(state, "agent", [*wake[:i], "other", *wake[i+1:]], DUE)
            kind, asked, effect, _ = self.issue(state, "agent", proposal, "next-step", DUE)
            self.assertEqual((kind, effect), ("Ask", ["Quiet"]))
            self.assertEqual(asked[0][3], self.asked[0][3])
            self.assertEqual(asked[0][4], ["Model", self.asked[0][2][1]])
            self.assertEqual(asked[2], ["ModelJob", ["Question", proof["event"], "next-step"],
                                        A, DUE + model_clients.WINDOW, [], "Compact1"])
            self.refused(asked, "agent", wake, DUE + 1)
            self.refused(asked, first, cmd, DUE + 1)
            self.refused(asked, first, ["StartModel", *cmd[1:5]], DUE + 1)
            self.assertEqual(self.handler.served, 1)
            self.handler.status = 200
            noted, _ = self.complete(asked, second, "next-start", DUE + 6, "note", DUE + 8,
                                     model_transcript_worker.response("next-start"))
            offer = noted[2][1]
            self.assertEqual(offer, ["send.0", "fixture", proof["event"], "next-step", asked[0][4][1],
                                     proof["repair"], "note", ["Ids", ["A", "C"]]])
            self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", offer[-1]], self.asked[0][3][1]])
            for at, (role, signal, name, expected) in enumerate((
                ("helper", ["Start", offer], "delivery", "Started"),
                ("helper", ["Start", offer], "duplicate", "Ignored"),
                ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
                ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
                ("agent", ["Step"], "pause", "Ask"),
                ("helper", ["Answer", noted[0][2][1], ["Rests"]], "rest", "Pause"),
                ("owner", ["Rollback", proof["repair"]], "rollback", "Restored"),
            ), DUE + 9):
                kind, noted, *_ = self.issue(noted, role, signal, name, at)
                self.assertEqual(kind, expected)
            self.refused(noted, first, cmd, DUE + 16)
            self.refused(noted, "agent", wake, DUE + 17)
            old, new = helpers.read(self.log)
            self.assertEqual((self.handler.served, old["status"], new["status"]), (2, 402, 200))
            self.assertEqual(int(new["attempt"]), int(old["attempt"]) + 1)
            latest = live.recover(**self.history(noted, [], DUE + 18), records=[new])
            self.assertEqual((latest["key"], latest["previous"]), (["next-step", "next-start"], proof["key"]))
            self.assertEqual(latest["delivery"], ["helper", "delivery", DUE + 9])
            archived = self.history(noted, latest["previous"], DUE + 19)
            self.assertEqual(fresh(archived, worker.__name__), proof)
            with self.assertRaises(ValueError):
                worker.wake(archived["receipt"], self.run_id, archived["read"])
            self.assertEqual(worker.recover(**archived, records=[old]), dict(proof, provider=402))
            self.assertEqual(len(noted[5]), 2)

    def test_no_relabel_on_a_second_refusal_or_hold(self):
        for lost in (False, True):
            self.provider()
            claimed, cmd, first = self.exchange(self.asked, B)
            state = self.record(claimed, cmd)
            wake = ["ResumeModel", *state[2][1:5]]
            _, asked, *_ = self.issue(state, "agent", wake, "later", DUE)
            active, new, second = self.exchange(asked, B, start="another", at=DUE + 6, lost=lost)
            with self.assertRaisesRegex(ValueError, "different attempted request"):
                worker.report(**dict(second, request=first["request"]), status=402, data=ERROR)
            for stale in (cmd, [*new[:5], START, new[-1]], [*cmd[:5], "another", cmd[-1]]):
                self.refused(active, B, stale, DUE + 8)
            stopped = self.record(active, new, "again", DUE + 9)
            for stale in (wake, [*wake[:2], "later", "another", "report"]):
                self.refused(stopped, "agent", stale, DUE + 100)
            latest = worker.recover(**self.peer_read(stopped, A, DUE + 11))
            self.assertEqual(latest["previous"], [STEP, START])
            self.assertEqual(latest["status"], "NoReply" if lost else "Refused")
            self.assertEqual(stopped[5][STEP, START], state[5][STEP, START])
            kind, after, *_ = self.issue(stopped, "agent", ["ResumeModel", *stopped[2][1:5]], "third", DUE + 100)
            self.assertEqual(kind, "Ignored" if lost else "Ask")
            self.assertEqual(after[0][3], self.asked[0][3])
            self.assertEqual(self.handler.served, 2)

    def test_two_wakes_without_verdicts_and_competing_new_starts(self):
        self.provider()
        claimed, cmd, _ = self.exchange(self.asked, A)
        stopped = self.record(claimed, cmd)
        wake = worker.wake(**self.peer_read(stopped, "runner", DUE))
        term = gslt.Call(wake).term(self.run_id, URI)
        for first, late in permutations(("one-wake", "other-wake")):
            state = stopped
            for writer in (first, late):
                state, missing = Queue(self).submit(state, "agent", wake, writer, term, DUE + 1, "lost")
                self.assertIsNone(missing)
            self.assertEqual(state[2][1], ["Question", cmd[2], first])
            self.assertEqual(state[0][4], ["Model", stopped[0][2][1]])
            for holder, peer in permutations((A, B)):
                sessions = {c: live.live_start(self.attempt(state, c, c + "-read", DUE + 6)) for c in (A, B)}
                signals = {c: next(sessions[c]) for c in (A, B)}
                self.assertEqual(signals[A], signals[B])
                self.assertEqual(signals[A][3], first)
                active, won = self.submit(state, holder, signals[holder], "winner", DUE + 7)
                same, lost = self.submit(active, peer, signals[peer], "loser", DUE + 8)
                self.assertEqual((same, lost["kind"]), (active, "Ignored"))
                with self.assertRaises(ValueError):
                    sessions[peer].send(("loser", lost, self.attempt(same, peer, "lost", DUE + 9)))
                request = sessions[holder].send(("winner", won, self.attempt(same, holder, "won", DUE + 9)))
                self.assertEqual(request["request_id"], first)
                with self.assertRaises(StopIteration):
                    next(sessions[holder])
                self.refused(active, A, cmd, DUE + 10)
        # No dispatch in these races. Only the original refusal reached the handler.
        self.assertEqual(self.handler.served, 1)

    def test_credit_returns_after_32_refusals(self):
        self.provider()
        asked, at = self.asked, 1016
        wakes, sizes = [], []
        for number in range(1, 33):
            holder, peer = (A, B) if number % 2 else (B, A)
            claimed, cmd, _ = self.exchange(asked, holder, start=f"start-{number:03}", at=at)
            state = self.record(claimed, cmd, f"report-{number:03}", at + 2)
            self.assertEqual(state[0][3], self.asked[0][3])
            sizes.append(size(state[4]))
            due = at + 2 + model_refusal.DELAY
            for old in wakes:
                self.refused(state, "agent", old, due)
            wakes.append(worker.wake(**self.peer_read(state, peer, due)))
            kind, asked, *_ = self.issue(state, "agent", wakes[-1], f"step-{number+1:04}", due)
            self.assertEqual(kind, "Ask")
            at = due + 6

        self.handler.status = 200
        noted, _ = self.complete(asked, B, "start-033", at, "note", at + 2,
                                 model_transcript_worker.response("start-033"))
        self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], self.asked[0][3][1]])
        rows = helpers.read(self.log)
        self.assertEqual((self.handler.served, len(rows), len(noted[5])), (33, 33, 33))
        proof = live.recover(**self.history(noted, [], at + 3), records=rows[-1:])
        for height, row in enumerate(reversed(rows[:-1]), at + 4):
            self.assertTrue(proof["previous"])
            proof = worker.recover(**self.history(noted, proof["previous"], height), records=[row])
            self.assertEqual((proof["key"][0], proof["provider"]), (row["request_deploy_id"], 402))
        self.assertEqual(proof["previous"], [])
        # Compact JSON projection of the rewritten index with fixed-width fixture IDs.
        self.assertEqual((sizes[0], sizes[-1], sum(sizes)), (58, 957, 16240))

    def test_closed_vocabulary_and_one_outcome_per_start(self):
        self.provider()
        claimed, cmd, fields = self.exchange(self.asked, B)
        for role in model_clients.KEYS.keys() - {B}:
            self.refused(claimed, role, cmd, 1018)
        self.refused(self.asked, B, cmd, 1018)
        self.refused(claimed, B, cmd, 1015)
        for i in range(1, len(cmd)):
            self.refused(claimed, B, [*cmd[:i], "wrong", *cmd[i+1:]], 1018)
        for status, data in ((402, ERROR + b" "), (400, ERROR), (429, ERROR), (500, ERROR),
                             (402.0, ERROR), (None, b""), (402, None)):
            with self.assertRaises(ValueError):
                worker.report(**fields, status=status, data=data)
            if isinstance(data, bytes):
                self.refused(claimed, B, [*cmd[:-1], ["HTTP", str(status), data.hex() or "empty"]], 1018)
        with self.assertRaises(ValueError):
            worker.report(**dict(fields, client=A), status=402, data=ERROR)
        for recipe in ("Compact1", "Unknown"):
            forged = [*cmd[:4], [claimed[1][1], recipe], *cmd[5:]]
            self.refused(claimed, B, forged, 1018)
            corrupt = deepcopy(claimed)
            corrupt[2][-1] = recipe
            self.refused(corrupt, B, forged, 1018)
        broken = deepcopy(claimed)
        broken[3].clear()
        self.refused(broken, B, cmd, 1018)
        answer = ["AnswerModel", *cmd[1:6], ["Wants", "open_tasks"], model_body.reports(START)[0]]
        for first, second, third in permutations((cmd, [*cmd[:-1], ["NoReply"]], answer)):
            kind, state, effect, _ = self.issue(claimed, B, first, "first", 1018)
            self.assertEqual((kind, effect), ("Note" if first == answer else "ModelReported", ["Quiet"]))
            self.assertEqual(len(state[5]), 1)
            self.refused(state, B, second, 1019)
            self.refused(state, B, third, 1020)
            self.assertEqual(state[5][STEP, START][-1], first[-1])

    def test_unmatched_recovery_evidence(self):
        self.provider()
        claimed, cmd, _ = self.exchange(self.asked, A)
        state = self.record(claimed, cmd)
        view = self.peer_read(state, B)
        row, = helpers.read(self.log)
        answer = json.dumps(model_transcript_worker.response(START)).encode()
        for rows in ([row, row], [dict(row, body="")], [dict(row, response_body="")],
                     [dict(row, status=402.0)], [dict(row, status=200, response_body=base64.b64encode(answer).decode())]):
            with self.assertRaisesRegex(ValueError, "provider evidence"):
                worker.recover(**view, records=rows)
        for i in range(len(state[2])):
            changed = deepcopy(view)
            changed["receipt"]["details"][2][0][i] = "wrong"
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        target = [STEP, START]
        old = self.history(state, target, 1020)
        for i, value in ((0, "other"), (2, ["helper", "delivery", 1020]), (3, ["HTTP", "402", "00"])):
            changed = deepcopy(old)
            changed["receipt"]["details"][1][3][i] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        for i, value in ((2, START), (2, "read-1020"), (3, 1015), (3, 1021), (3, 1018.0)):
            changed = deepcopy(old)
            changed["receipt"]["details"][1][3][1][i] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        for other in ([STEP, "different"], ["other", START]):
            with self.assertRaises(ValueError):
                worker.recover(**self.history(state, other, 1021))
            with self.assertRaises(ValueError):
                worker.recover(**dict(old, target=other))

    def test_rendered_report_read_and_wake_restore_the_cell(self):
        for priority in ("Either", A, B):
            source = model_refusal.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            self.assertIn('signal == ["ReportModel", n, input, ask, [store.nth(1), recipe], start, observation]', source)
            self.assertIn(f'not (height < (at + {model_refusal.DELAY}))', source)
            hold = '["Reported" ...rest] => '
            for arm, broken in (("outcome!(facts)", "Nil"), ("out!([job, entry])", "Nil"),
                                (hold + "decline!(facts, store, job, *out)", hold + "Nil")):
                self.assertEqual(source.count(arm), 1)
                with self.assertRaisesRegex(ValueError, "silent arm"):
                    check_replies.check(source.replace(arm, broken))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check refusal evidence")
    def test_mm2_checks_the_report_and_reconstructed_request_against_the_winner(self):
        cases, bodies = [], {}

        def atom(data):
            return bodies.setdefault(data, "b" + str(len(bodies)))

        _, heard, *_ = self.issue(self.before, "agent", self.event, "local-100", 1000)
        for (client, peer), height, lost in product(permutations((A, B)), (1010, 1015), (False, True)):
            self.provider()
            _, asked, *_ = self.issue(heard, "agent", ["Step"], STEP, height)
            claimed, cmd, fields = self.exchange(asked, client, at=1021, lost=lost)
            state = self.record(claimed, cmd, height=1023)
            proof = worker.recover(**self.peer_read(state, peer, 1024))
            _, (_, event, step), _, _, _, version = asked[2]
            _, (_, source, ref), _, _, (holder, start, _), recipe = claimed[2]
            _, _, reported, key, (repair, spelling), winner, observation = cmd
            _, original, old, grant, writer, _, _ = state[2]
            facts = [
                ("Ask", event, step, asked[1][1], version),
                ("Won", source, ref, claimed[1][1], recipe, holder, start, atom(fields["request"]["payload"])),
                ("Report", reported, key, repair, spelling, client, winner, "report",
                 "Credit402" if observation == model_outage.REFUSED else "NoReply"),
                ("Read", proof["event"], proof["key"][0], proof["repair"], proof["recipe"], proof["client"],
                 proof["key"][1], proof["report"][0], "Credit402" if proof["status"] == "Refused" else "NoReply",
                 atom(bytes.fromhex(proof["request_body"]))),
                ("Wait", original, old, grant, writer, "Model" if state[0][4][0] == "Model" else state[0][1][1][0]),
            ]
            cases.append((facts, ("Held" if lost else "Refused", step, start)))
            cases.extend(broken_relay_evidence(facts))
            unknown = [tuple("Future" if field == version else field for field in fact) for fact in facts]
            cases.append((unknown, None))
            cases.append(([*facts[:-1], (*facts[-1][:-1], "Rest" if lost else "Model")], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_refusal.mm2", cases)
        self.assertEqual(counts, dict(Refused=4, Held=4, withheld=320))
