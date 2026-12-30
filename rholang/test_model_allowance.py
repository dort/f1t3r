"""Bound repeated Starts and retain the bytes behind a short refusal summary."""
from copy import deepcopy
from itertools import permutations
import unittest

from . import (activation_race, check_replies, gslt, helpers, model_clients, model_allowance_worker as worker,
               model_encoding_worker as live, model_refusal, model_transcript_worker)
from .model_allowance import Allowance
from .test_model_history import size
from .test_model_refusal import RefusalScenario
from .test_model_return import START, STEP, URI
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


class Bounded(RefusalScenario, unittest.TestCase):
    controller = Allowance(3)

    def issue(self, state, actor, command, writer, height):
        if command[:1] == ["ModelHistory"]:
            return self.controller.transition(state, actor, command, writer, run=self.run_id, height=height, preferred=A)
        return super().issue(state, actor, command, writer, height)

    def history(self, state, target, height):
        term = worker.history_term(self.run_id, URI, target)
        read = f"read-{height}"
        same, result = Queue(self).submit(state, "runner", ["ModelHistory", target], read, term, height, None)
        self.assertEqual(same, state)
        receipt = activation_race.agreed(result, model_clients.KEYS["runner"], term, self.run_id)
        return dict(receipt=receipt, run=self.run_id, read=read, target=target)

    def current(self, state, at, role="runner"):
        return dict(self.peer_read(state, role, at), limit=self.controller.limit)

    def outage(self, length, limit):
        self.controller = Allowance(limit)
        self.provider()
        asked, at = self.asked, 1016
        writes = []
        for number in range(1, length + 1):
            holder, peer = (A, B) if number % 2 else (B, A)
            start, report = f"start-{number:03}", f"report-{number:03}"
            claim, cmd, _ = self.exchange(asked, holder, start=start, at=at)
            self.assertEqual(claim[4][3][:4], [cmd[2], number, limit, [cmd[3], start]])
            state = self.record(claim, cmd, report, at + 2)
            self.assertEqual(state[0][3], self.asked[0][3])
            self.assertEqual(state[4][:3], [number, [cmd[3], start], {}])
            self.assertEqual(len(state[5]), number)
            if number > 1:
                self.assertIs(state[5][1], first_slot)
                self.assertIs(state[5][number - 1], asked[5][number - 1])
            else:
                first_slot = state[5][1]
            writes.append((size(claim[4]), size(state[4]), size(state[5][number])))
            due = at + 2 + model_refusal.DELAY
            proof = worker.current(**self.current(state, due, peer))
            self.assertEqual(proof["summary"], [number, [[STEP, "start-001"], "report-001", 1018],
                                                [[cmd[3], start], report, at + 2]])
            self.assertEqual(proof["remaining"], limit - number)
            self.assertEqual(proof["reason"], "Exhausted" if number == limit else "Due")
            if number < length:
                kind, asked, *_ = self.issue(state, "agent", proof["command"], f"step-{number + 1:04}", due)
                self.assertEqual(kind, "Ask")
                self.assertEqual(asked[4], state[4])
                at = due + 6
        return state, due, writes

    def test_one_input_exhausts_the_shared_allowance(self):
        state, due, _ = self.outage(3, 3)
        payload = self.current(state, due + 100000)
        stop = fresh(payload, worker.__name__)
        self.assertEqual((stop["reason"], stop["remaining"], stop["command"]), ("Exhausted", 0, []))
        for actor in ("owner", "agent", A, B):
            for signal in (["ResumeModel", *state[2][1:5]], ["Step"], self.event, ["Rollback", state[1][1]]):
                self.refused(state, actor, signal, due + 100000)
        self.assertEqual((self.handler.served, state[0][1], state[0][4]), (3, ["Turn", ["Rest"]], ["Ready"]))
        self.assertEqual(state[0][3], self.asked[0][3])

    def test_only_one_debit_on_a_lost_start_and_no_credit_for_a_missing_reply(self):
        for holder, peer in permutations((A, B)):
            self.provider()
            before = self.attempt(self.asked, holder, "peek", 1015)
            cmd = next(live.live_start(before))
            term = gslt.Call(cmd).term(self.run_id, URI)
            state, lost = Queue(self).submit(self.asked, holder, cmd, START, term, 1016, "lost")
            self.assertIsNone(lost)
            self.assertEqual(state[4][3], ["local-100", 1, 3, [STEP, START], []])
            self.refused(state, peer, cmd, 1017)
            self.refused(state, holder, cmd, 1017)
            self.assertEqual((self.handler.served, len(state[5])), (0, 0))
            # Independent guard on Start even if a wake mistakenly opened another job.
            bad = deepcopy(self.asked)
            bad[4][3] = ["local-100", 3, 3, ["previous", "start"], []]
            self.refused(bad, peer, cmd, 1020)

        for prior in (0, 1):
            if prior:
                state, due, _ = self.outage(1, 3)
                proposal = worker.current(**self.current(state, due))["command"]
                _, asked, *_ = self.issue(state, "agent", proposal, "second-step", due)
            else:
                self.provider()
                asked, due = self.asked, 1010
            grant, command, _ = self.exchange(asked, A, start="lost", at=due + 6, code=402, lost=True)
            held = self.record(grant, command, "lost-report", due + 8)
            proof = worker.current(**self.current(held, 100000))
            self.assertEqual((proof["reason"], proof["command"], proof["remaining"]), ("NoReply", [], 2 - prior))
            self.assertEqual(proof["summary"], asked[4][3][4] if prior else [])
            self.refused(held, "agent", ["ResumeModel", *held[2][1:5]], 100000)
            self.assertEqual(self.handler.served, prior + 1)

    def test_last_unit_success_and_every_exchange_survives(self):
        state, due, writes = self.outage(32, 33)
        early = worker.current(**self.current(state, due - 1))
        self.assertEqual((early["reason"], early["command"]), ("Delay", []))
        view = fresh(self.current(state, due), worker.__name__)
        self.assertEqual((view["reason"], view["remaining"]), ("Due", 1))
        _, asked, *_ = self.issue(state, "agent", view["command"], "step-0033", due)
        self.handler.status = 200
        noted, _ = self.complete(asked, B, "start-033", due + 6, "note", due + 8,
                                 model_transcript_worker.response("start-033"))
        self.assertEqual(noted[4][3][1:3], [33, 33])
        self.assertEqual(noted[4][3][4], view["summary"])
        offer = noted[2][1]
        self.assertEqual(offer[-1], ["Ids", ["A", "C"]])
        kind, sent, *_ = self.issue(noted, "helper", ["Start", offer], "send", due + 9)
        self.assertEqual(kind, "Started")
        self.refused(sent, "helper", ["Start", offer], due + 10)
        self.assertEqual(sent[4][2], {"step-0033": ["helper", "send", due + 9]})
        rows = helpers.read(self.log)
        self.assertEqual((len(rows), self.handler.served, len(sent[5])), (33, 33, 33))
        target = []
        for i, row in enumerate(reversed(rows)):
            payload = self.history(sent, target, due + 11 + i)
            proof = worker.history(**payload, records=[row])
            self.assertEqual(proof["key"][0], row["request_deploy_id"])
            self.assertEqual(proof["provider"], 402 if i else 200)
            self.assertEqual(proof["position"], len(rows) - i)
            if i in (0, 1, 32):
                self.assertEqual(fresh(payload, worker.__name__), dict(proof, provider=None))
            target = proof["earlier"]
        self.assertEqual(target, [])
        # Include the extra archive update on each admission in this comparison.
        self.assertEqual(tuple(map(sum, zip(*writes))), (5487, 5605, 62840))
        self.assertLess(sum(start + report for start, report, _ in writes), 16240)
        self.assertEqual(writes[10][:2], writes[-1][:2])
        self.assertGreater(writes[-1][2], writes[0][2])  # unary question numbers still grow

    def test_next_input_gets_its_own_units_and_the_old_delivery_survives(self):
        self.controller = Allowance(1)
        self.provider()
        state, _ = self.complete(self.asked, B, START, 1016, "note", 1018, model_transcript_worker.response(START))
        offer = state[2][1]
        for at, (actor, command, writer, expected) in enumerate((
            ("helper", ["Start", offer], "send", "Started"),
            ("owner", ["Unknown", offer, "send"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "send"]]], "ok", "Recorded"),
            ("agent", ["Step"], "pause", "Ask"),
            ("helper", ["Answer", state[0][2][1], ["Rests"]], "rest", "Pause"),
        ), 1019):
            kind, state, *_ = self.issue(state, actor, command, writer, at)
            self.assertEqual(kind, expected)
        event = ["Event", state[0][2][1], state[1][1], "query-send"]
        kind, heard, *_ = self.issue(state, "agent", event, "new-input", 1024)
        self.assertEqual(kind, "Hear")
        _, asked, *_ = self.issue(heard, "agent", ["Step"], "new-step", 1025)
        claim, cmd, _ = self.exchange(asked, A, start="new-start", at=1031)
        stopped = self.record(claim, cmd, height=1033)
        self.assertEqual(stopped[4][3][:3], ["new-input", 1, 1])
        head = worker.current(**self.current(stopped, 1041))
        self.assertEqual((head["reason"], head["earlier"]), ("Exhausted", [1, STEP, START]))
        old, new = helpers.read(self.log)
        prior = worker.history(**self.history(stopped, head["earlier"], 1042), records=[old])
        self.assertEqual(prior["delivery"], ["helper", "send", 1019])
        self.assertEqual(worker.history(**self.history(stopped, [], 1043), records=[new])["key"], head["key"])

    def test_changed_budget_summary_and_position_do_not_certify_a_wake_or_a_history(self):
        state, due, _ = self.outage(2, 3)
        payload = self.current(state, due)
        for index, wrong in ((0, "other"), (1, 1), (1, 2.0), (2, 4), (3, ["ask", "start"]), (4, [])):
            bad = deepcopy(payload)
            bad["receipt"]["details"][2][3][index] = wrong
            with self.assertRaises(ValueError):
                worker.current(**bad)
        for index, wrong in ((0, 1), (1, [["a", "b"], "c", 1018]), (2, [[STEP, "start-001"], "report-001", 1018])):
            bad = deepcopy(payload)
            bad["receipt"]["details"][2][3][4][index] = wrong
            with self.assertRaises(ValueError):
                worker.current(**bad)
        for target in ([1, "step-0002", "start-002"], [2, STEP, "start-001"], [3, STEP, "start-001"],
                       [1, STEP, "start-002"]):
            missing = self.history(state, target, due)
            self.assertEqual(missing["receipt"]["details"][1], [])
            with self.assertRaises(ValueError):
                worker.history(**missing)
        for target in ([0, STEP, "x"], [True, STEP, "x"], [STEP, "x"], ["1", STEP, "x"], [2**63, STEP, "x"]):
            with self.assertRaises(ValueError):
                worker.history_term(self.run_id, URI, target)
            self.assertEqual(self.issue(state, "runner", ["ModelHistory", target], "bad", due)[3], ["bad", []])
        first = self.history(state, [1, STEP, "start-001"], due + 1)
        with self.assertRaises(ValueError):
            worker.history(**dict(first, target=[]))
        first["receipt"]["details"][1][3] = ["other", "old"]
        with self.assertRaises(ValueError):
            worker.history(**first)

    def test_rendered_private_writes_and_joined_snapshot(self):
        for wrong in (False, -1, 0, 1.0, 2**63):
            with self.assertRaises(ValueError):
                Allowance(wrong)
        for priority in ("Either", A, B):
            source = self.controller.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("@decisions <<- cell & @index <<- archive", source)
            self.assertIn("if (spent < 3)", source)
            self.assertIn("grant == [ask, start] and used < cap", source)
            self.assertIn("position > 0 and not (position > index.nth(0))", source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for good, bad in (("spent + 1", "spent + 2"), ("peekNote!([position]", "peekNote!(key"),
                              ("out!(budget)", "Nil"), ("@entry <<- @[*notes, pair]", "@entry <- @[*notes, pair]")):
                self.assertEqual(source.count(good), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(source.replace(good, bad))

    def test_a_peek_requires_a_position_allocated_by_the_same_index(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        bound = "position > 0 and not (position > index.nth(0))"
        peek = "peekNote!([position], key, index.nth(2), *out)"
        producers = ("slot!([index.nth(0) + 1]) |\n"
                     "        summarize!(index.nth(3), key, record, body, *counted)")
        for good, bad in (
            ("slot!([index.nth(0) + 1])", "slot!([index.nth(0) + 2])"),
            (producers, producers.replace("slot!", "counted!").replace("*counted", "*slot")),
            ("@pair <- slot; @budget <- counted", "@budget <- slot; @pair <- counted"),
            ("[Int, String, String] => selected!", "[_, String, String] => selected!"),
            ("@position, @key <- selected", "@key, @position <- selected"),
            (bound, "position > 0"),
            (bound, "not (position > index.nth(0))"),
            (bound, "position > 0 and position > index.nth(0)"),
            (f"{peek}\n        }} else {{ out!([])", f"out!([])\n        }} else {{ {peek}"),
            ("peekNote(@pair, @key,", "peekNote(@key, @pair,"),
            ("lookupNote!(index, target,", "lookupNote!([index.nth(0) + 1, [], {}, []], target,"),
        ):
            with self.subTest(change=bad):
                self.assertEqual(source.count(good), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(source.replace(good, bad))
