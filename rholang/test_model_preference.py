"""An unclaimed preference ends at retirement. Existing grants never transfer."""
from itertools import permutations, product
import unittest

from . import check_replies, helpers, model_clients, model_counted as flat, model_debits_worker, model_refusal
from .model_debits import Debits
from .model_preference import Preference
from .test_model_debits import DebitScenario
from .test_model_handover import CUTOFF
from .test_model_return import START
from .test_model_routes import A, B
from .test_query_start import fresh


class Window(DebitScenario, unittest.TestCase):
    controller = Preference(A, CUTOFF)

    def test_open_job_at_the_cutoff_and_a_carried_start(self):
        for cutoff in (1011, 1012, 1014):
            self.controller = Preference(A, cutoff)
            heard, _ = self.apply(self.before, "agent", flat.convert(self.event), "input", 1000)
            asked, _ = self.apply(heard, "agent", ["Step"], "ask", 1010)
            self.assertEqual(asked[2][2:5], [A, 1014, []])
            before = self.client_read(asked, A, "preferred", cutoff - 1)
            cmd = next(flat.live_start(before))
            with self.assertRaisesRegex(ValueError, "no eligible"):
                next(flat.live_start(self.client_read(asked, B, "early", cutoff - 1)))
            self.refused(asked, B, cmd, cutoff - 1)
            self.refused(asked, A, cmd, cutoff)
            ready = self.client_read(asked, B, "eligible", cutoff)
            self.assertEqual(next(flat.live_start(ready)), cmd)
            self.assertEqual(asked[2][2], A)  # a read cannot rewrite the job
            for order in permutations((A, B)):
                state = asked
                for role in order:
                    state, reply = self.apply(state, role, cmd, role + "-start", cutoff)
                    self.assertEqual(reply["kind"], "ModelStarted" if role == B else "Ignored")
                self.assertEqual(state[4][3][1], 1)
                self.assertEqual(state[2][2:5], ["Either", 1014, [B, "clientB-start", cutoff]])
            # A winning claim immediately before retirement survives.
            prior, _ = self.apply(asked, A, cmd, START, cutoff - 1)
            self.refused(prior, B, cmd, cutoff + 100)
            self.assertEqual(prior[2][2], A)
            self.assertEqual(prior[2][4], [A, START, cutoff - 1])
            self.assertEqual(self.handler.served, 0)

    def test_peer_eligible_before_cutoff_can_confirm_without_changing_its_request(self):
        asked = self.ask_flat(A)
        # The original window ended at 1014. B read the job at 1018,
        # won at retirement, and must still confirm with the same metadata.
        claimed, _, _ = self.exchange(asked, B, START, CUTOFF, 402)
        self.assertEqual(claimed[2][2:5], [A, 1014, [B, START, CUTOFF]])
        self.assertEqual(self.handler.served, 1)

    def test_peer_can_use_the_last_unit_in_the_wake_block(self):
        for holder, peer in permutations((A, B)):
            self.provider()
            asked = self.ask_flat(holder)
            claim, _, cmd = self.exchange(asked, holder, START, 1016, 402)
            stop = self.lose_receipt(claim, holder, cmd, "refusal", CUTOFF)
            due = CUTOFF + model_refusal.DELAY
            wake = flat.recover(**self.read_flat(stop, peer, "due", due), limit=2)["command"]
            again, _ = self.apply(stop, "agent", wake, "next-step", due)
            self.assertEqual(again[2][2:4], ["Either" if holder == A else A, due + model_clients.WINDOW])
            # Separate control at exactly the execution height of the wake.
            peek = self.client_read(again, peer, "open", due)
            start = next(flat.live_start(peek))
            self.refused(again, holder, start, due)
            _, reply = self.apply(again, peer, start, "immediate", due)
            self.assertEqual(reply["kind"], "ModelStarted")
            previous = Debits(holder, CUTOFF)
            _, old, *_ = previous.transition(stop, "agent", wake, "next-step", run=self.run_id,
                                             height=due, preferred=A)
            old_kind, *_ = previous.transition(old, peer, flat.convert(start, expand=True), "immediate",
                                               run=self.run_id, height=due, preferred=A)
            self.assertEqual(old_kind, "Ignored" if holder == A else "ModelStarted")

            # A full worker still needs its read, win and confirmation.
            claimed, _, answer = self.exchange(again, peer, "second", due + 1, 200)
            finished = self.lose_receipt(claimed, peer, answer, "result", due + 3)
            last = self.history(finished, [], "head", due + 4)
            link = model_debits_worker.history(**last)["earlier"]
            first = self.history(finished, link, "old", due + 5)
            payload = dict(retiring=holder, cutoff=CUTOFF, earlier=first, latest=last, lapse=True)
            pair = fresh(payload, model_debits_worker.__name__)
            self.assertEqual([(p["spent"], p["client"]) for p in pair], [(1, holder), (2, peer)])
            self.assertEqual(pair[1]["value"], ["Ids", ["A", "C"]])
            for read, proof, row in zip((first, last), pair, helpers.read(self.log), strict=True):
                self.assertEqual(model_debits_worker.history(**read, records=[row]), dict(proof, provider=row["status"]))
            if holder == A:
                with self.assertRaisesRegex(ValueError, "changed input"):
                    model_debits_worker.audit(**dict(payload, lapse=False))

    def test_ask_read_and_start_use_the_same_height_projection(self):
        for role, priority in product((A, B), ("Either", A, B)):
            source = Preference(role, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertEqual(source.count("availableJob!("), 3)
            self.assertIn(f'["ModelJob", question, "{role}", through, [], recipe]', source)
            self.assertIn('available.nth(2) == "Either" or actor == available.nth(2) or height > through', source)
            self.assertIn('available.nth(2), through, [actor, identity, height], recipe', source)
            self.assertIn(f'(actor != "{role}" or height < {CUTOFF}) and', source)
