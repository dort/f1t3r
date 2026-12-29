"""A client that can still submit after it loses eligibility. No keys or network."""
from itertools import permutations, product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, gslt, helpers, model_clients, model_outage, model_outage_worker
from .model_retirement import Retirement
from .test_model_outage import OutageScenario
from .test_model_return import START, STEP
from .test_model_routes import A, B, Session
from .test_query_start import fresh


class Retirements(OutageScenario, unittest.TestCase):
    def test_carried_start_reaches_the_boundary_after_an_apparent_win(self):
        for retired, peer in permutations((A, B)):
            self.controller = Retirement(retired, 1017)
            self.provider()
            stale = self.propose(self.asked, retired, 1015)
            # At 1016 the execution could have won. Its carrier was discarded.
            same, carrier = stale.submit(self.asked, "carried", 1016, "carrier")
            self.assertEqual(same, self.asked)
            self.assertTrue(all(view["state"] == "DEPLOY_STATE_PENDING" for view in carrier["views"].values()))
            prepared = helpers.read(stale.journal)[-1]
            # Same signer, ID and term when executed again. No new proposal.
            baseline = model_outage.transition(same, retired, stale.signal, "carried",
                                               run=self.run_id, height=1017, preferred=A)
            self.assertEqual(baseline[0], "ModelStarted")
            same, verdict = stale.route.submit(same, retired, stale.signal, "carried", prepared["term"], 1017, None)
            self.assertEqual(same, self.asked)
            self.check_stopped(stale, verdict, "did not win")
            self.assertEqual(helpers.read(self.log), [])
            live = self.propose(same, peer, 1018)
            claimed, won = live.submit(same, "survivor", 1019)
            self.finish(live, claimed, won, 1020)

    def test_losing_a_settled_start_just_before_retirement_leaves_the_peer_on_hold(self):
        for retired, peer in permutations((A, B)):
            self.controller = Retirement(retired, 1017)
            self.provider()
            original = self.propose(self.asked, retired, 1015)
            command = original.signal
            claimed, lost = original.submit(self.asked, START, 1016, "lost")
            self.check_stopped(original, lost, "missing")
            self.assertEqual(claimed[2][4], [retired, START, 1016])
            for role in (retired, peer):
                self.refused(claimed, role, command, 1017)
                other = Session(self, role)
                _, read = other.submit(claimed, role + "-check", 1018)
                self.check_stopped(other, read, "eligible")
            view = fresh(self.evidence(claimed, peer, []), model_outage_worker.__name__)
            self.assertEqual((view["status"], view["command"], view["provider"]), ("Unreported", [], None))
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_a_start_guard_alone_cannot_recall_a_grant_the_client_still_holds(self):
        for retired, peer in permutations((A, B)):
            self.controller = Retirement(retired, 1017)
            self.provider()
            original = self.propose(self.asked, retired, 1015)
            command = original.signal
            claimed, verdict = original.submit(self.asked, START, 1016)
            self.assertEqual(original.receive(verdict), ["QueryAttempt"])
            same, read = original.submit(claimed, "after", 1018)
            self.assertEqual(same, claimed)
            # The session survived. Its original grant is still verifiable
            # after the cutoff. Stop at request construction.
            request = original.receive(read)
            self.assertEqual(request["payload"]["metadata"]["start"], START)
            original.stop()
            self.refused(claimed, peer, command, 1019)
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_retirement_before_input_does_not_override_preference_or_gateway_failure(self):
        for retired, peer in permutations((A, B)):
            self.controller = Retirement(retired, 999)
            self.asked = self.ask()
            # The preference still runs through 1014. If A has retired,
            # neither client can start in that interval.
            command = ["StartModel", self.asked[0][4][1], *self.asked[2][1][1:], self.asked[1][1]]
            self.refused(self.asked, retired, command, 1014)
            self.refused(self.asked, retired, command, 1016)
            kind, *_ = self.issue(self.asked, peer, command, "early", 1014)
            self.assertEqual(kind, "ModelStarted" if peer == A else "Ignored")
            self.provider()
            survivor = self.propose(self.asked, peer, 1015)
            active, won = survivor.submit(self.asked, START, 1016)
            self.finish(survivor, active, won, 1017)
            # Replay the same question on a separate copy. This time the
            # gateway fails before the handler records any request.
            session, claimed, _, report = self.exchange(peer, None, True)
            held = self.record(session, claimed, report)
            proof = fresh(self.evidence(held, retired, []), model_outage_worker.__name__)
            self.assertEqual(proof["assignment"][2], [peer, START, 1016])
            self.assertEqual((proof["status"], proof["command"], proof["provider"]), ("NoReply", [], None))
            for actor in (retired, peer):
                self.refused(held, actor, command, 2000)
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare claim evidence")
    def test_mm2_requires_the_survivors_own_grant_even_for_identical_proposals(self):
        cases = []
        for retired, peer in permutations((A, B)):
            self.controller = Retirement(retired, 1017)
            for order in permutations((retired, peer)):
                sessions = {role: self.propose(self.asked, role, 1015) for role in order}
                self.assertEqual(sessions[retired].signal, sessions[peer].signal)
                state = self.asked
                for role in order:
                    session = sessions[role]
                    state, verdict = session.submit(state, role + "-start", 1017)
                    if role == retired:
                        self.check_stopped(session, verdict, "did not win")
                    else:
                        self.assertEqual(session.receive(verdict), ["QueryAttempt"])
                        receipt, = verdict["views"]["observer"]["receipts"]
                        writer, _, _, step, _, who, at = receipt["details"]
                survivor = sessions[peer]
                _, read = survivor.submit(state, "after", 1018)
                request = survivor.receive(read)
                survivor.stop()
                peek, = read["views"]["observer"]["receipts"]
                actor, start, height = peek["details"][2][0][2]
                facts = [("Settled", who, step, writer, str(at)), ("Claim", actor, STEP, start, str(height))]
                for role, proposal in product((retired, peer), repeat=2):
                    live = ("Live", role, STEP, proposal + "-start")
                    result = ("Dispatch", request["payload"]["metadata"]["start"]) if role == proposal == peer else None
                    cases.append(([live, *facts], result))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_routes.mm2", cases)
        self.assertEqual(counts, dict(Dispatch=4, withheld=12))

    def test_only_the_native_start_guard_changes(self):
        for role, height in (("helper", 0), (A, -1), (A, True), (B, 1.5), (A, 2**63)):
            with self.assertRaises(ValueError):
                Retirement(role, height)
        for retired, preferred in product((A, B), (A, B, "Either")):
            source = Retirement(retired, 1017).install(self.run_id, model_clients.KEYS, preferred=preferred)
            guard = f'(actor != "{retired}" or height < 1017) and\n                '
            self.assertEqual(source.count(guard), 1)
            self.assertIn(guard + 'signal == ["StartModel",', source)
            original = model_outage.install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(source.replace(guard, ""), original)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
