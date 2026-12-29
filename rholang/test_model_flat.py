"""Pin the list depth of the rendered GSLT history, reported job and both archived outcomes."""
from copy import deepcopy
from itertools import permutations, product
import sys
import unittest

from . import (flat_batch, gslt, helpers, model_clients, model_counted, model_debits_worker,
               model_flat, model_refusal)
from .flat_cost import depth
from .model_flat import Flat, pack, restore
from .test_gslt import emitted
from .test_model_debits import DebitScenario
from .test_model_handover import CUTOFF
from .test_model_return import START
from .test_model_routes import A, B
from .test_query_start import fresh


class FlatHistory(DebitScenario, unittest.TestCase):
    controller = Flat(A, CUTOFF)
    client = model_flat

    def apply(self, state, role, signal, writer, height):
        after, receipt = super().apply(state, role, signal, writer, height)
        shallow = flat_batch.encode(receipt, counters=False)
        self.assertEqual(restore(shallow), receipt)
        self.assertLessEqual(depth(shallow), 16, (writer, receipt["kind"]))
        return after, shallow

    def test_six_emitted_arms_and_all_consumers_of_the_history(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        self.assertNotRegex(source, '"(Next|Zero|Add|Nil)"')
        self.assertIn('[["User", "query-send"] ...prior]', source)
        self.assertIn('[["Did", "open_tasks", want]] ++ ask.nth(2).nth(2)', source)
        self.assertIn('[["Did", "open_tasks", value]] ++ past', source)
        arms = source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        past = self.before[0][3][1]
        for rule, arm in zip(gslt.RULES, arms, strict=True):
            env = {"?n": ["Zero"], "?k": ["Next", ["Zero"]], "?m": ["Think"], "?e": "query-send",
                   "?h": past, "?c": "open_tasks", "?o": ["Ids", ["A", "C"]], "?t": "fixture"}
            before = gslt.substitute(rule["before"], env)
            signal = gslt.substitute(rule["input"], env)
            result = emitted(arm.strip(), rule["actor"], pack(before), pack(signal))
            expected = gslt.reduce(rule["actor"], before, signal)
            self.assertEqual(result, pack(expected))
            self.assertEqual(restore(result), model_counted.convert(expected))

    def test_rendered_peer_receipt_keeps_the_measured_wrapping(self):
        # Pin each constructor on the longest path to Past. Measuring a
        # Python projection alone would miss a wrapper added in the renderer.
        source = " ".join(self.controller.install(self.run_id, model_clients.KEYS, preferred=A).split())
        for shape in (
            'result!([base, ["AwaitAnswer", n, ["Context", store, job, facts.nth(3).nth(1)]]])',
            'writeNote!([ask, start], ["ModelReport", attempt, identity, height], observation, decisions, *saved)',
            'out!([job, [previous, [step, record, delivery, body]], index.nth(0), index.nth(3)])',
            '"kind": "QueryAttempt", "effect": ["Quiet"], "details": [*actual.toString(), height, record]}',
        ):
            self.assertEqual(source.count(shape), 1, shape)

    def test_peer_read_and_history_match_the_two_original_wire_recipes(self):
        for (holder, peer), (code, lost) in product(permutations((A, B)), ((200, False), (402, False), (200, True))):
            self.provider()
            asked = self.ask_flat(holder)
            claim, _, report = self.exchange(asked, holder, START, 1016, 402)
            stop = self.lose_receipt(claim, holder, report, "refusal", CUTOFF)
            due = CUTOFF + model_refusal.DELAY
            view = dict(self.read_flat(stop, peer, "wake", due), limit=2)
            self.assertEqual((depth(restore(view["receipt"])), depth(view["receipt"])), (26, 16))
            wake = fresh(view, model_flat.__name__)["command"]
            again, _ = self.apply(stop, "agent", wake, "next-step", due)
            grant, _, result = self.exchange(again, peer, "last", due + 1, code, lost)
            end = self.lose_receipt(grant, peer, result, "return", due + 3)
            if lost or code == 402:
                balance = model_flat.recover(**self.read_flat(end, peer, "stop", due + 4), limit=2)
                self.assertEqual(balance["reason"], "NoReply" if lost else "Exhausted")
            else:
                offer = pack(end[2][1])
                end, receipt = self.apply(end, "helper", ["Start", offer], "delivery", due + 4)
                self.assertEqual(receipt["kind"], "Started")
            last = self.history(end, [], "second", due + 5)
            first = self.history(end, fresh(last, model_flat.__name__)["earlier"], "first", due + 6)
            self.assertEqual(depth(first["receipt"]), 15)
            pair = fresh(dict(retiring=holder, cutoff=CUTOFF, earlier=first, latest=last), model_flat.__name__)
            self.assertEqual([p["status"] for p in pair],
                             ["Refused", "NoReply" if lost else "Answered" if code == 200 else "Refused"])
            for read, proof, row in zip((first, last), pair, helpers.read(self.log), strict=True):
                checked = model_debits_worker.history(**model_flat.original(read), records=[row])
                self.assertEqual(checked, dict(proof, provider=row["status"]))

    def test_older_history_no_longer_deepens_the_peer_read(self):
        self.before = deepcopy(self.before)
        for _ in range(300):
            self.before[0][3][1] = ["Add", ["Rested"], self.before[0][3][1]]
        asked = self.ask_flat(A)
        claim, _, report = self.exchange(asked, A, START, 1016, 402)
        stop = self.lose_receipt(claim, A, report, "refusal", CUTOFF)
        view = self.read_flat(stop, B, "wake", CUTOFF + model_refusal.DELAY)
        self.assertEqual((depth(restore(view["receipt"])), depth(view["receipt"])), (326, 16))
        proof = fresh(dict(view, limit=2), model_flat.__name__)
        old = self.history(stop, [], "recover", CUTOFF + 10)
        checked = model_flat.recover(**old, records=helpers.read(self.log))
        self.assertEqual(checked["request_body"], proof["request_body"])
        self.assertEqual(checked["provider"], 402)

    def test_wrong_representation_and_reordering_before_confirmation(self):
        for bad in (["Past", ["Nil"]], ["Past", [["Other"]]], ["Context", [], [], ["Add", [], []]]):
            with self.assertRaises(ValueError):
                restore(bad)
        asked = self.ask_flat(A)
        session, _, claimed, won = self.start(asked, A, START, 1016)
        after = self.client_read(claimed, A, "confirm", 1017)
        rows = after["receipt"]["details"][2][2][2][3]
        rows[1], rows[2] = rows[2], rows[1]
        with self.assertRaisesRegex(ValueError, "changed assignment"):
            session.send((START, won, after))
        self.assertEqual(self.handler.served, 0)

    def test_unexpandable_history_stops_this_reader_before_start(self):
        asked = self.ask_flat(A)
        before = self.client_read(asked, A, "read", 1015)
        rows = before["receipt"]["details"][2][2][2][3]
        rows.extend([["Rested"]] * sys.getrecursionlimit())
        self.assertLessEqual(depth(before["receipt"]), 16)
        with self.assertRaisesRegex(ValueError, "cannot expand"):
            next(model_flat.live_start(before))
        self.assertEqual((asked[2][4], asked[4][3], self.handler.served), ([], [], 0))
