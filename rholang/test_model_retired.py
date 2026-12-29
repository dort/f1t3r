"""Retire either role after a winning Start. All traffic stays in memory."""
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, gslt, helpers, model_clients, model_resolution_worker,
               model_retired_worker as worker, model_transcript_worker as live)
from .model_retired import RetiringHolder
from .test_model_resolution import ResolutionScenario
from .test_model_return import NOTE, START, STEP, broken_relay_evidence
from .test_model_routes import A, B, Session
from .test_query_start import fresh


class Retired(ResolutionScenario, unittest.TestCase):
    def grant(self, holder, cutoff=1017):
        self.controller = RetiringHolder(holder, cutoff)
        self.provider()
        session = self.propose(self.asked, holder, 1015)
        command = session.signal
        state, verdict = session.submit(self.asked, START, 1016)
        self.assertEqual(session.receive(verdict), ["QueryAttempt"])
        return session, state, command, verdict

    def read_retired(self, state, peer, records=None):
        return dict(self.evidence(state, peer, records or []),
                    client=self.controller.client, cutoff=self.controller.cutoff)

    def test_the_confirming_read_crosses_the_cutoff_including_on_the_alternate_route(self):
        for (holder, peer), height in product(permutations((A, B)), (1017, 1018, 1024)):
            session, state, command, _ = self.grant(holder)
            other = Session(self, peer)
            session.route = other.route
            same, peek = session.submit(state, "after", height)
            self.assertEqual(same, state)
            self.check_stopped(session, peek, "retired holder")
            self.refused(state, peer, command, height)
            self.refused(self.asked, holder, command, height)
            other.stop()
            payload = self.attempt(state, peer, "recover", height)
            proof = fresh(dict(payload, step=STEP, start=START, client=holder, cutoff=1017), worker.__name__)
            self.assertEqual(proof["assignment"][2], [holder, START, 1016])
            self.assertEqual((proof["status"], proof["retirement"], proof["provider"]),
                             ("Unreported", 1017, None))
            for field in ("report", "decision", "late", "command"):
                self.assertEqual(proof[field], [])
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_lost_start_and_owner_verdict_leave_an_identifiable_closed_claim(self):
        for holder, peer in permutations((A, B)):
            self.controller = RetiringHolder(holder, 1017)
            self.provider()
            original = self.propose(self.asked, holder, 1015)
            command = original.signal
            state, lost = original.submit(self.asked, START, 1016, "lost")
            self.check_stopped(original, lost, "missing")
            view = fresh(self.read_retired(state, peer), worker.__name__)
            _, n, (_, store, (_, event, step), _) = view["wait"]
            signer, start, _ = view["assignment"][2]
            decision = ["SupersedeModel", n, event, step, store[1], start, ["Retired", signer], "owner"]
            _, closed, *_ = self.issue(state, "owner", decision, "owner-close", 1021)
            payload = self.attempt(closed, peer, "later", 1022)
            proof = fresh(dict(payload, client=holder, cutoff=1017, step=STEP, start=START), worker.__name__)
            self.assertEqual(proof, dict(view, decision=["owner-close", 1021, decision]))
            self.refused(closed, peer, command, 1023)
            self.refused(closed, holder, ["ReportModel", *command[1:], START, ["NoReply"]], 1023)
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_a_pre_cutoff_confirmation_can_outlive_retirement(self):
        for holder, peer in permutations((A, B)):
            session, state, _, _ = self.grant(holder, cutoff=1018)
            _, read = session.submit(state, "before-cutoff", 1017)
            request = session.receive(read)
            before = self.read_retired(state, peer)
            # The process resumes after seeing the cutoff pass elsewhere.
            # No provider-side revocation in this control.
            helpers.exchange(self.handler, self.log, **request, response_body=live.response(START))
            session.stop()
            rows = helpers.read(self.log)
            after = self.read_retired(state, peer, rows)
            self.assertEqual(before["receipt"]["details"][1:], after["receipt"]["details"][1:])
            proof = fresh(before, worker.__name__)
            self.assertIsNone(proof["provider"])
            self.assertEqual(fresh(after, worker.__name__), dict(proof, provider=200))
            self.assertEqual((self.handler.served, len(rows)), (1, 1))

    def test_only_the_exact_owner_closure_can_win_against_the_unreported_answer(self):
        for holder, peer in permutations((A, B)):
            session, state, command, _ = self.grant(holder)
            session.stop()
            refs = [*command[1:], START]
            decision = ["SupersedeModel", *refs, ["Retired", holder], "owner"]
            answer = ["AnswerModel", *refs, ["Wants", "open_tasks"]]
            self.refused(state, "owner", decision, 1016)
            for role in set(model_clients.KEYS) - {"owner"}:
                self.refused(state, role, decision, 1017)
            for i in range(1, len(decision)):
                self.refused(state, "owner", [*decision[:i], "other", *decision[i + 1:]], 1017)
            self.refused(state, "owner", [*decision[:-2], ["Retired", peer], "owner"], 1017)
            for order in permutations(((holder, answer, NOTE), ("owner", decision, "close"))):
                current = state
                kinds = []
                for actor, cmd, writer in order:
                    kind, current, effect, _ = self.issue(current, actor, cmd, writer, 1017)
                    self.assertEqual(effect, ["Quiet"])
                    kinds.append(kind)
                if order[0][0] == holder:
                    self.assertEqual(kinds, ["Note", "Ignored"])
                    self.assertEqual(current[4][1][4][6:], [NOTE, ["Ids", ["A", "C"]]])
                    self.assertEqual(current[4][3], [])
                else:
                    self.assertEqual(kinds, ["Superseded", "LateAnswer"])
                    self.assertEqual(current[:2], state[:2])
                    self.assertEqual(current[3:], state[3:])
                    payload = self.read_retired(current, peer)
                    proof = fresh(payload, worker.__name__)
                    self.assertEqual(proof["decision"], ["close", 1017, decision])
                    self.assertEqual(proof["late"], [NOTE, 1017, holder, answer])
                    self.assertEqual((proof["report"], proof["command"], proof["provider"]), ([], [], None))
                    self.reject_changed(payload)
                for actor, cmd in (("owner", decision), (holder, answer), (peer, answer), (peer, command)):
                    self.refused(current, actor, cmd, 1021)
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def reject_changed(self, payload):
        for change in (dict(cutoff=1016), dict(start="other"), dict(step="other")):
            with self.assertRaises(ValueError):
                worker.recover(**dict(payload, **change))
        for index, value in ((1, False), (2, []), (3, ["close", 1018, A, []])):
            changed = deepcopy(payload)
            changed["receipt"]["details"][2][0][3][index] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_a_real_report_still_requires_its_own_writer_after_retirement(self):
        for holder in (A, B):
            self.controller = RetiringHolder(holder, 1019)
            held, answer, decision, rows = self.delayed(holder)
            self.refused(held, "owner", [*decision[:-2], ["Retired", holder], "owner"], 1019)
            kind, closed, *_ = self.issue(held, "owner", decision, "close", 1019)
            self.assertEqual(kind, "Superseded")
            kind, late, *_ = self.issue(closed, holder, answer, NOTE, 1020)
            self.assertEqual(kind, "LateAnswer")
            proof = fresh(self.observe(late, rows), model_resolution_worker.__name__)
            self.assertEqual((proof["report"][0], proof["writer"], proof["provider"]), ("report", "close", 200))
            self.assertEqual((proof["offer"], proof["command"]), ([], []))

    def test_late_no_reply_cannot_retarget_an_owner_closure(self):
        for holder, peer in permutations((A, B)):
            session, granted, command, _ = self.grant(holder)
            session.stop()
            refs = [*command[1:], START]
            actions = {
                "close": ("owner", ["SupersedeModel", *refs, ["Retired", holder], "owner"]),
                "report": (holder, ["ReportModel", *refs, ["NoReply"]]),
                "resolve": ("owner", ["SupersedeModel", *refs, "report", "owner"]),
                NOTE: (holder, ["AnswerModel", *refs, ["Wants", "open_tasks"]]),
            }
            for order in permutations(actions):
                # Give the owner the real report ID only after its submission.
                if order.index("resolve") < order.index("report"):
                    continue
                with self.subTest(holder=holder, order=order):
                    state = granted
                    outcomes = {}
                    for writer in order:
                        before = deepcopy(state)
                        kind, state, effect, _ = self.issue(state, *actions[writer], writer, 1017)
                        outcomes[writer] = kind
                        self.assertEqual(effect, ["Quiet"])
                        if kind == "Ignored":
                            self.assertEqual(state, before)
                    reported = order[0] == "report"
                    target = "resolve" if reported else "close"
                    closed = order.index(target) < order.index(NOTE)
                    expected = dict.fromkeys(actions, "Ignored")
                    if reported:
                        expected["report"] = "ModelReported"
                    if closed:
                        expected[target] = "Superseded"
                    expected[NOTE] = "LateAnswer" if closed else "Note"
                    self.assertEqual(outcomes, expected)
                    if not closed:
                        self.assertEqual(state[4][1][4][6:], [NOTE, ["Ids", ["A", "C"]]])
                        continue
                    self.assertEqual(state[:2], granted[:2])
                    self.assertEqual(state[3:], granted[3:])
                    if reported:
                        proof = model_resolution_worker.recover(**self.observe(state, []))
                        self.assertEqual((proof["writer"], proof["report"][0]), ("resolve", "report"))
                    else:
                        proof = worker.recover(**self.read_retired(state, peer))
                        self.assertEqual(proof["decision"], ["close", 1017, actions["close"][1]])
                        self.assertEqual((proof["status"], proof["report"]), ("Unreported", []))
                    self.assertEqual(proof["late"], [NOTE, 1017, holder, actions[NOTE][1]])
                    self.assertEqual((proof["provider"], proof["command"]), (None, []))
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare confirmation reads")
    def test_mm2_cannot_use_a_previous_eligible_peek_with_the_retired_claim(self):
        cases = []
        for holder, height in product((A, B), (1017, 1018)):
            session, state, command, verdict = self.grant(holder, cutoff=1018)
            _, read = session.submit(state, "current", height)
            receipt, = verdict["views"]["observer"]["receipts"]
            start, _, _, step, _, actor, at = receipt["details"]
            peek, = read["views"]["observer"]["receipts"]
            ref, _, (assignment, _, (_, _, context)) = peek["details"]
            who, writer, when = assignment[2]
            facts = [("Live", holder, command[3], START), ("Settled", actor, step, start, str(at)),
                     ("Claim", ref, who, context[2][2], writer, str(when))]
            eligible = ("Eligible", ref, who, context[2][2], writer)
            if len(assignment) == 3:
                request = session.receive(read)
                session.stop()
                cases.append(([*facts, eligible], ("Dispatch", request["payload"]["metadata"]["start"])))
                cases.extend(broken_relay_evidence([*facts, eligible]))
            else:
                self.check_stopped(session, read, "retired holder")
                cases.append(([*facts, ("Retired", *eligible[1:]), ("Eligible", "old", *eligible[2:])], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_retired.mm2", cases)
        self.assertEqual(counts, dict(Dispatch=2, withheld=42))

    def test_public_read_and_internal_archive_use_different_checks(self):
        for client in (A, B):
            source = RetiringHolder(client, 1017).install(self.run_id, model_clients.KEYS, preferred=A)
            self.assertIn(f'["{client}", start, at], ["Retired", 1017, decision, late]', source)
            self.assertIn("queryAttempt!(facts, store, job, decisions, *prior)", source)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            before, contract = source.split("  contract confirmModel(")
            for send in ("out!(record)", "selected!(job, [], [])"):
                with self.assertRaises(ValueError):
                    check_replies.check(before + "  contract confirmModel(" + contract.replace(send, "Nil", 1))
