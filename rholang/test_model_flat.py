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
from .test_model_refusal import ERROR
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
        with self.assertRaisesRegex(ValueError, "cannot audit"):
            next(model_flat.live_start(before))
        self.assertEqual((asked[2][4], asked[4][3], self.handler.served), ([], [], 0))

    def test_last_supported_start_can_still_reconstruct_the_archived_bytes(self):
        # Extend the same four observations with identical older entries.
        # The closed fixture's original delivery includes a question number.
        asked = self.ask_flat(A)
        before = self.client_read(asked, A, "initial", 1015)
        claim, _, report = self.exchange(asked, A, START, 1016, 402)
        confirmed = self.client_read(claim, A, "confirmed", 1017)
        stopped = self.lose_receipt(claim, A, report, "refusal", CUTOFF)
        slot = self.history(stopped, [], "slot", 1020)
        start = next(model_flat.live_start(before))
        _, win = self.apply(asked, A, start, START, 1016)
        initial_rows = before["receipt"]["details"][2][2][2][3]
        for rows in (initial_rows, confirmed["receipt"]["details"][2][2][2][3],
                     win["state"][0][3][1], slot["receipt"]["details"][1][4][1][1][2][2][3]):
            delivery = deepcopy(next(row for row in rows if row[:2] == ["Did", "send.0"]))
            delivery[2][1][2][4] = ["Number", model_counted.MAX_EXPANSION]
            rows.extend([["Rested"]] * (model_flat.MAX_START_ROWS - len(rows) - 1))
            rows.append(delivery)

        session = model_flat.live_start(before)
        self.assertEqual(next(session), start)
        request = session.send((START, win, confirmed))
        self.assertEqual(model_flat.report(**{k: v for k, v in confirmed.items() if k != "records"},
                                           request=request, status=402, data=ERROR), report)
        proof = fresh(slot, model_flat.__name__)
        self.assertEqual(bytes.fromhex(proof["request_body"]), request["payload"])
        initial_rows.append(["Rested"])
        with self.assertRaisesRegex(ValueError, "cannot audit"):
            next(model_flat.live_start(before))

    def test_new_input_spends_its_own_unit_without_changing_either_debit(self):
        asked = self.ask_flat(A)
        claimed, _, refusal = self.exchange(asked, A, START, 1016, 402)
        stop = self.lose_receipt(claimed, A, refusal, "refusal", CUTOFF)
        wake = model_flat.recover(**self.read_flat(stop, B, "wake", 1027), limit=2)["command"]
        again, _ = self.apply(stop, "agent", wake, "next-step", 1027)
        grant, _, answer = self.exchange(again, B, "last", 1028, 200)
        state = self.lose_receipt(grant, B, answer, "return", 1030)
        offer, number = pack(state[2][1]), pack(state[0][2][1])
        for at, (actor, command, writer, kind) in enumerate((
            ("helper", ["Start", offer], "delivery", "Started"),
            ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
            ("agent", ["Step"], "pause", "Ask"),
            ("helper", ["Answer", number, ["Rests"]], "rest", "Pause"),
        ), 1031):
            state, receipt = self.apply(state, actor, command, writer, at)
            self.assertEqual(receipt["kind"], kind)
        event = ["Event", pack(state[0][2][1]), state[1][1], "query-send"]
        heard, _ = self.apply(state, "agent", event, "new-input", 1036)
        other, _ = self.apply(heard, "agent", ["Step"], "new-step", 1037)
        claim, _, cmd = self.exchange(other, B, "new-start", 1038, 402)
        latest = self.lose_receipt(claim, B, cmd, "new-report", 1040)
        head = model_flat.recover(**self.history(latest, [], "current", 1041))
        self.assertEqual((head["spent"], head["event"], head["position"]), (1, "new-input", 3))
        second = self.history(latest, head["earlier"], "second", 1042)
        first = self.history(latest, model_flat.recover(**second)["earlier"], "first", 1043)
        pair = fresh(dict(retiring=A, cutoff=CUTOFF, earlier=first, latest=second), model_flat.__name__)
        self.assertEqual([(p["event"], p["spent"]) for p in pair], [("local-100", 1), ("local-100", 2)])
        self.assertEqual(pair[1]["delivery"], ["helper", "delivery", 1031])
        with self.assertRaises(ValueError):
            model_flat.recover(retiring=A, cutoff=CUTOFF, earlier=second,
                               latest=self.history(latest, [], "other", 1044))
