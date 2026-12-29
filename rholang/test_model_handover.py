"""Move the original report across a planned retirement. No outside calls."""
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, gslt, helpers, model_body, model_clients, model_encoding_worker as live,
               model_outage, model_refusal, model_refusal_worker as worker, model_transcript_worker)
from .model_handover import Handover
from .test_model_refusal import RefusalScenario
from .test_model_return import START, STEP, broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh

CUTOFF = 1019


class Planned(RefusalScenario, unittest.TestCase):
    controller = Handover(A, CUTOFF)

    def test_retirement_stops_the_confirming_read_but_preserves_the_claim(self):
        for (holder, peer), when in product(permutations((A, B)), (1017, 1018, 1030)):
            self.controller = Handover(holder, 1017)
            self.provider()
            session, before, claimed, (own, won, _) = self.claim(self.asked, holder, START, 1016)
            after = self.attempt(claimed, holder, "confirm", when)
            with self.assertRaisesRegex(ValueError, "retired role"):
                session.send((own, won, after))
            cmd = next(live.live_start(before))
            self.refused(self.asked, holder, cmd, when)
            self.refused(claimed, peer, cmd, when)
            payload = self.peer_read(claimed, peer, when)
            proof = self.controller.unreported(**payload, client=peer)
            self.assertEqual((proof["status"], proof["key"], proof["client"], proof["provider"]),
                             ("Unreported", [STEP, START], holder, None))
            self.assertEqual(proof["retirement"], 1017)
            self.assertTrue(proof["request_body"])
            self.assertNotIn("command", proof)
            for i, wrong in ((0, "Other"), (1, peer), (2, 1018), (2, 1017.0)):
                bad = deepcopy(payload)
                bad["receipt"]["details"][2][0][-1][i] = wrong
                with self.assertRaises(ValueError):
                    self.controller.unreported(**bad, client=peer)
            self.assertEqual((helpers.read(self.log), self.handler.served), ([], 0))

    def follow(self, holder, peer, height):
        self.controller = Handover(holder, CUTOFF)
        self.provider()
        claimed, cmd, fields = self.exchange(self.asked, holder)
        # The live session already confirmed at 1017. Retiring the signer
        # does not erase the in-flight report or transfer the old grant.
        # Separate branch with the report withheld through the cutoff.
        prior = self.controller.unreported(**self.peer_read(claimed, peer, CUTOFF), client=peer)
        self.assertEqual(bytes.fromhex(prior["request_body"]), fields["request"]["payload"])
        self.refused(claimed, peer, cmd, height)
        state = self.record(claimed, cmd, height=height)
        due = height + model_refusal.DELAY
        payload = self.peer_read(state, peer, max(height + 1, CUTOFF))
        proof = fresh(payload, worker.__name__)
        self.assertEqual((proof["report"], proof["key"], proof["client"]),
                         (["report", height, model_outage.REFUSED], prior["key"], holder))
        wake = worker.wake(**self.peer_read(state, "runner", due))
        self.refused(state, "agent", wake, due - 1)
        kind, asked, effect, _ = self.issue(state, "agent", wake, "next-step", due)
        self.assertEqual((kind, effect, asked[0][3]), ("Ask", ["Quiet"], self.asked[0][3]))
        self.assertEqual(asked[2][-1], "Compact1")
        self.refused(asked, "agent", wake, due + 1)
        through = asked[2][3]
        start = ["StartModel", asked[0][4][1], *asked[2][1][1:], [asked[1][1], asked[2][-1]]]
        for at in (due, through, through + 1, through + 100):
            with self.assertRaisesRegex(ValueError, "retired role"):
                next(live.live_start(self.attempt(asked, holder, "retired", at)))
            self.refused(asked, holder, start, at)
            kind, *_ = self.issue(asked, peer, start, "probe", at)
            self.assertEqual(kind, "ModelStarted" if peer == A or at > through else "Ignored")

        for order in permutations((holder, peer)):
            state = asked
            for i, who in enumerate(order):
                kind, state, *_ = self.issue(state, who, start, who + "-start", through + 1 + i)
                self.assertEqual(kind, "Ignored" if who == holder else "ModelStarted")
            self.assertEqual(state[2][4][:2], [peer, peer + "-start"])
        self.assertEqual(self.handler.served, 1)

        self.handler.status = 200
        noted, won = self.complete(asked, peer, "next-start", through + 2, "next-note", through + 4,
                                   model_transcript_worker.response("next-start"))
        self.refused(noted, holder, start, through + 5)
        self.refused(noted, holder, cmd, through + 5)
        offer = noted[2][1]
        self.assertEqual(offer, ["send.0", "fixture", cmd[2], "next-step", asked[0][4][1],
                                 proof["repair"], "next-note", ["Ids", ["A", "C"]]])
        self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", offer[-1]], self.asked[0][3][1]])
        for at, (role, signal, writer, expected) in enumerate((
            ("helper", ["Start", offer], "delivery", "Started"),
            ("helper", ["Start", offer], "duplicate", "Ignored"),
            ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
            ("agent", ["Step"], "pause", "Ask"),
            ("helper", ["Answer", noted[0][2][1], ["Rests"]], "rest", "Pause"),
            ("owner", ["Rollback", proof["repair"]], "rollback", "Restored"),
        ), through + 5):
            kind, noted, *_ = self.issue(noted, role, signal, writer, at)
            self.assertEqual(kind, expected)

        old, new = helpers.read(self.log)
        self.assertEqual((self.handler.served, old["status"], new["status"]), (2, 402, 200))
        current = self.history(noted, [], through + 12)
        latest = fresh(current, live.__name__)
        self.assertEqual(latest["delivery"], ["helper", "delivery", through + 5])
        self.assertEqual(latest["previous"], proof["key"])
        original = self.history(noted, latest["previous"], through + 13)
        self.assertEqual(fresh(original, worker.__name__), proof)
        self.assertEqual(live.recover(**current, records=[new]), dict(latest, provider=200))
        self.assertEqual(worker.recover(**original, records=[old]), dict(proof, provider=402))
        return [
            ("Retires", self.controller.client),
            ("Report", proof["client"], proof["event"], *proof["key"], proof["report"][0],
             proof["repair"], "Credit402" if proof["status"] == "Refused" else "NoReply"),
            ("Wake", *wake[1:], asked[2][1][2]),
            ("Won", won["details"][5], *won["details"][2:4], won["details"][0], won["details"][4][0]),
            ("Noted", latest["client"], *latest["key"], latest["repair"], latest["note"], *latest["previous"]),
            ("Offer", *offer[2:4], *offer[5:7], *offer[-1][1]),
        ]

    def test_only_the_peer_can_finish_before_at_or_after_retirement_of_the_reporter(self):
        cases = []
        for (holder, peer), at in product(permutations((A, B)), (1018, 1019, 1020)):
            with self.subTest(holder=holder, at=at):
                facts = self.follow(holder, peer, at)
                cases.append((facts, ("Continued", holder, peer, "next-note")))
                cases.extend(broken_relay_evidence(facts))
                # Even a consistent relabeling of the new winner is wrong.
                cases.append(([tuple(holder if x == peer else x for x in row) for row in facts], None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_handover.mm2", cases)
            self.assertEqual(counts, dict(Continued=6, withheld=228))

    def test_no_reply_before_at_or_after_retirement_never_transfers_a_grant(self):
        for (holder, peer), height in product(permutations((A, B)), (1018, 1019, 1020)):
            self.controller = Handover(holder, CUTOFF)
            observations = []
            for status in (None, 402, 200):
                self.provider()
                claimed, cmd, _ = self.exchange(self.asked, holder, code=status, lost=True)
                state = self.record(claimed, cmd, height=height)
                payload = self.peer_read(state, peer, 100000)
                observations.append(worker.recover(**payload))
                self.assertEqual(observations[-1]["status"], "NoReply")
                self.assertEqual(worker.recover(**payload, records=helpers.read(self.log))["provider"], status)
                self.assertEqual(worker.wake(**payload), [])
                self.assertEqual(state[0], claimed[0])
                self.refused(state, "agent", ["ResumeModel", *state[2][1:5]], 100000)
                self.refused(state, peer, ["StartModel", *cmd[1:5]], 100000)
                self.refused(state, holder, [*cmd[:-1], model_outage.REFUSED], 100000)
                self.assertEqual(self.handler.served, int(status is not None))
            self.assertEqual(observations, [observations[0]] * 3)

    def test_answer_already_in_flight_can_still_win_once(self):
        for holder, peer in permutations((A, B)):
            self.controller = Handover(holder, CUTOFF)
            self.provider()
            state, won = self.complete(self.asked, holder, START, 1016, "note", CUTOFF + 1,
                                       model_transcript_worker.response(START))
            self.assertEqual(live.recover(**self.history(state, [], 1022), records=helpers.read(self.log))["client"],
                             holder)
            cmd = ["AnswerModel", *won["details"][1:5], START, ["Wants", "open_tasks"], model_body.reports(START)[0]]
            self.refused(state, peer, cmd, 1023)
            self.assertEqual(self.handler.served, 1)

    def test_rendered_cutoff_and_confirm_paths(self):
        for client, preferred in product((A, B), ("Either", A, B)):
            source = Handover(client, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            self.assertIn(f'(actor != "{client}" or height < {CUTOFF}) and', source)
            self.assertIn("confirmModel!(actor, facts, store, job, decisions, height, *result)", source)
            self.assertIn(f'["Retired", "{client}", {CUTOFF}]', source)
            with self.assertRaisesRegex(ValueError, "silent arm"):
                check_replies.check(source.replace("out!(record)", "Nil", 1))
