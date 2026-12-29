"""Compare the flat GSLT counter with the original wire bytes on the refusal schedule."""
from copy import deepcopy
import unittest

from . import (activation_race, gslt, helpers, model_clients, model_counted as flat,
               model_encoding_worker, model_refusal, model_transcript_worker)
from .flat_cost import depth
from .model_allowance import Allowance
from .test_gslt import emitted
from .test_model_history import size
from .test_model_refusal import ERROR, RefusalScenario
from .test_model_return import URI
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


class FlatScenario(RefusalScenario):
    def issue(self, state, actor, command, writer, height):
        # Keep the independent table in its original representation. The
        # queue carries a flat command and the worker sees only flat replies.
        old = flat.convert(command, expand=True)
        return self.controller.transition(
            state, actor, old, writer, run=self.run_id, height=height, preferred=A)

    def setUp(self):
        self.provider()

    def apply(self, state, role, signal, writer, height):
        term = flat.command_term(self.run_id, URI, signal)
        after, reply = Queue(self).submit(state, role, signal, writer, term, height, None)
        receipt = activation_race.agreed(reply, model_clients.KEYS[role], term, self.run_id)
        return after, flat.convert(receipt)

    def read_flat(self, state, client, writer, height):
        same, receipt = self.apply(state, client, ["QueryAttempt"], writer, height)
        self.assertEqual(state, same)
        return dict(receipt=receipt, read=writer, run=self.run_id)


class Counted(FlatScenario, unittest.TestCase):
    controller = Allowance(216)

    def test_numeric_ask_and_all_six_rules(self):
        for preferred in ("Either", A, B):
            source = flat.install(self.run_id, model_clients.KEYS, preferred=preferred, limit=216)
            self.assertNotIn('"Next"', source)
            self.assertNotIn('"Zero"', source)
            self.assertIn('nextNumber == (n.nth(1) + 1)', source)
            arms = source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
            self.assertEqual(len(arms), 6)
            for rule, arm in zip(gslt.RULES, arms):
                for value in (0, 1, 9, 100, 224):
                    env = dict(n=flat.convert(["Number", value], expand=True), k=["Zero"], m=["Think"],
                               e="query-send", h=["Nil"], c="open_tasks", o="reply", t="text")
                    terms = {"?" + k: v for k, v in env.items()}
                    facts = gslt.substitute(rule["before"], terms)
                    signal = gslt.substitute(rule["input"], terms)
                    result = emitted(arm.strip(), rule["actor"], flat.convert(facts), flat.convert(signal))
                    self.assertEqual(result, flat.convert(gslt.reduce(rule["actor"], facts, signal)))
                    if signal[0] in ("Answer", "Result"):
                        wrong = [signal[0], ["Number", value + 1], *signal[2:]]
                        self.assertEqual(emitted(arm.strip(), rule["actor"], flat.convert(facts), wrong)[0], "Ignored")

    def exchange_flat(self, state, i, at, success):
        client = A if i % 2 else B
        start = f"start-{i:03}"
        before = self.read_flat(state, client, start + "-before", at - 1)
        session = flat.live_start(dict(before, client=client, records=[]))
        signal = next(session)
        self.assertEqual(signal[1][0], "Number")
        self.assertEqual(signal[1][1], self.first + i - 1)
        claimed, won = self.apply(state, client, signal, start, at)
        self.assertEqual(won["kind"], "ModelStarted")
        after = self.read_flat(claimed, client, start + "-after", at + 1)
        request = session.send((start, won, dict(after, client=client, records=[])))
        with self.assertRaises(StopIteration):
            next(session)
        self.assertEqual(request["attempt"], self.first + i)
        self.handler.status = 200 if success else 402
        body = model_transcript_worker.response(start) if success else ERROR
        status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
        fields = dict(after, client=client, status=status, data=data)
        cmd = flat.answer(**fields) if success else flat.report(**fields, request=request)
        self.assertEqual(cmd[1], signal[1])
        writer = "note" if success else f"report-{i:03}"
        stored, receipt = self.apply(claimed, client, cmd, writer, at + 2)
        self.assertEqual(receipt["kind"], "Note" if success else "ModelReported")
        return stored, len(request["payload"]), size(claimed[4])

    def schedule(self, refusals):
        self.controller = Allowance(refusals + 1)
        heard, _ = self.apply(self.before, "agent", flat.convert(self.event), "local-100", 1000)
        asked, reply = self.apply(heard, "agent", ["Step"], "local-101", 1010)
        self.first = reply["state"][0][4][1][1]
        writes, indices = [], []
        at = 1016
        for i in range(1, refusals + 1):
            stopped, wire, admission = self.exchange_flat(asked, i, at, False)
            indices.append((admission, size(stopped[4])))
            slot = stopped[5][i]
            packed = flat.convert(slot)
            self.assertEqual(flat.convert(packed, expand=True), slot)
            writes.append((size(slot), size(packed), wire))
            due = at + 2 + model_refusal.DELAY
            payload = dict(self.read_flat(stopped, "runner", f"peer-{i}", due), limit=self.controller.limit)
            proof = flat.recover(**payload)
            self.assertEqual(depth(payload["receipt"]), 26)
            if i == 215:
                self.assertEqual(depth(flat.convert(payload["receipt"], expand=True)), 229)
            self.assertEqual((proof["reason"], proof["spent"]), ("Due", i))
            if i in (1, refusals):
                self.assertEqual(fresh(payload, flat.__name__), proof)
            asked, reply = self.apply(stopped, "agent", proof["command"], f"step-{i+1:04}", due)
            self.assertEqual((reply["kind"], asked[0][3]), ("Ask", heard[0][3]))
            at = due + 6

        state, _, _ = self.exchange_flat(asked, refusals + 1, at, True)
        self.assertEqual(state[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], heard[0][3][1]])
        self.assertEqual(state[4][3][1:3], [refusals + 1] * 2)
        self.assertEqual(self.handler.served, refusals + 1)
        target = []
        rows = helpers.read(self.log)
        self.assertEqual([row["status"] for row in rows], [402] * refusals + [200])
        for i, row in enumerate(reversed(rows)):
            read = f"recover-{i}"
            _, receipt = self.apply(state, "runner", ["ModelHistory", target], read, at + 3 + i)
            payload = dict(receipt=receipt, run=self.run_id, read=read, target=target)
            proof = flat.recover(**payload, records=[row])
            self.assertEqual((proof["position"], proof["provider"]), (refusals + 1 - i, row["status"]))
            if i in (0, 1, refusals):
                self.assertEqual(fresh(payload, flat.__name__), dict(proof, provider=None))
            target = proof["earlier"]
        self.assertEqual(target, [])
        return writes, indices

    def test_recover_both_recipes_and_every_number(self):
        writes, indices = self.schedule(215)
        self.assertEqual(tuple(map(sum, zip(*indices))), (38256, 38376))
        self.assertEqual(tuple(map(sum, zip(*writes[:32]))), (62840, 56069, 75306))
        self.assertEqual(tuple(map(sum, zip(*writes))), (599396, 376990, 682866))
        # The first slot has no predecessor. With these fixed-width IDs
        # all subsequent variation in the flat slots is decimal width.
        for i, (old, packed, wire) in enumerate(writes[1:], 1):
            self.assertEqual(packed, 1751 + len(str(self.first + i)))
            self.assertEqual(old - writes[1][0], (i - 1) * 9)
            self.assertEqual(wire - writes[1][2], (i - 1) * 9)

    def test_the_worker_must_be_able_to_read_the_successor_before_it_claims(self):
        limit = flat.MAX_EXPANSION
        for n in (limit - 1, limit):
            # An input can arrive after many other turns, with its allowance
            # still intact but the agent's question number already high.
            state, event = deepcopy(self.before), flat.convert(self.event)
            event[1] = ["Number", n]
            state[0][2][1] = flat.convert(event[1], expand=True)
            heard, _ = self.apply(state, "agent", event, "input", 1000)
            asked, _ = self.apply(heard, "agent", ["Step"], "step", 1010)
            before = dict(self.read_flat(asked, A, "before", 1015), client=A, records=[])
            session = flat.live_start(before)
            if n == limit:
                with self.assertRaisesRegex(ValueError, "winning counter"):
                    next(session)
                self.assertEqual((asked[2][4], asked[4][3]), ([], []))
            else:
                claimed, won = self.apply(asked, A, next(session), "start", 1016)
                after = dict(self.read_flat(claimed, A, "after", 1017), client=A, records=[])
                self.assertEqual(session.send(("start", won, after))["attempt"], limit)
        self.assertEqual(self.handler.served, 0)

    def test_bad_numbers_and_a_different_confirmation(self):
        for value in (-1, True, 1.0, "1", flat.MAX_EXPANSION + 1):
            with self.assertRaises(ValueError):
                flat.convert(["Number", value], expand=True)
        for value in (["Next", []], ["Next"], ["Number", 1]):
            with self.assertRaises(ValueError):
                flat.convert(value)
        heard, _ = self.apply(self.before, "agent", flat.convert(self.event), "local-100", 1000)
        asked, _ = self.apply(heard, "agent", ["Step"], "local-101", 1010)
        payload = dict(self.read_flat(asked, A, "before", 1015), client=A, records=[])
        session = flat.live_start(payload)
        cmd = next(session)
        state, won = self.apply(asked, A, cmd, "start", 1016)
        after = dict(self.read_flat(state, A, "after", 1017), client=A, records=[])
        with self.assertRaises(ValueError):
            next(model_encoding_worker.live_start(payload))
        broken = deepcopy(after)
        broken["receipt"]["details"][2][2][1][1] += 1
        with self.assertRaises(ValueError):
            session.send(("start", won, broken))
        self.assertEqual(self.handler.served, 0)
