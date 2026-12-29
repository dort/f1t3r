"""Both returns settle without receipts. Recover the two debits on a fresh reader."""
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_clients, model_counted as flat,
               model_debits_worker as worker, model_outage, model_refusal, model_transcript_worker)
from .model_debits import Debits
from .test_model_counted import FlatScenario
from .test_model_handover import CUTOFF
from .test_model_refusal import ERROR
from .test_model_return import START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


class DebitScenario(FlatScenario):
    controller = Debits(A, CUTOFF)
    client = flat
    limit = 2

    def ask_flat(self, holder):
        self.controller = type(self.controller)(holder, CUTOFF)
        heard, _ = self.apply(self.before, "agent", flat.convert(self.event), "local-100", 1000)
        asked, _ = self.apply(heard, "agent", ["Step"], STEP, 1010)
        return asked

    def client_read(self, state, client, read, at):
        return dict(self.read_flat(state, client, read, at), client=client, records=[])

    def start(self, state, holder, writer, at):
        before = self.client_read(state, holder, writer + "-before", at - 1)
        session = self.client.live_start(before)
        cmd = next(session)
        claimed, won = self.apply(state, holder, cmd, writer, at)
        self.assertEqual(won["kind"], "ModelStarted")
        previous = state[4][3]
        spent = previous[1] if previous and previous[0] == cmd[2] else 0
        self.assertEqual(claimed[4][3][:4], [cmd[2], spent + 1, self.limit, [cmd[3], writer]])
        self.refused(claimed, holder, cmd, at + 1)
        return session, cmd, claimed, won

    def exchange(self, state, holder, writer, at, code, lost=False):
        session, start, claimed, won = self.start(state, holder, writer, at)
        after = self.read_flat(claimed, holder, writer + "-after", at + 1)
        request = session.send((writer, won, dict(after, client=holder, records=[])))
        with self.assertRaises(StopIteration):
            next(session)
        self.handler.status = code
        body = ERROR if code == 402 else model_transcript_worker.response(writer)
        if lost:
            method = "do_POST" if code is None else "send_response"
            with patch.object(self.handler, method, side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            status, data = None, None
        else:
            status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
        fields = dict(after, client=holder, status=status, data=data)
        cmd = self.client.answer(**fields) if status == 200 else self.client.report(**fields, request=request)
        return claimed, start, cmd

    def lose_receipt(self, state, who, cmd, writer, at):
        term = flat.command_term(self.run_id, URI, cmd)
        after, missing = Queue(self).submit(state, who, cmd, writer, term, at, "lost")
        self.assertIsNone(missing)
        self.refused(after, who, cmd, at + 1)
        return after

    def history(self, state, target, read, at):
        same, receipt = self.apply(state, "runner", ["ModelHistory", target], read, at)
        self.assertEqual(same, state)
        return dict(receipt=receipt, read=read, run=self.run_id, target=target)


class HandoverDebits(DebitScenario, unittest.TestCase):
    def handover(self, holder, peer, at):
        self.provider()
        asked = self.ask_flat(holder)
        claimed, start, cmd = self.exchange(asked, holder, START, 1016, 402)
        self.refused(claimed, peer, start, CUTOFF)
        self.refused(claimed, peer, cmd, CUTOFF)
        stopped = self.lose_receipt(claimed, holder, cmd, "report", at)
        due = at + model_refusal.DELAY
        proof = fresh(dict(self.read_flat(stopped, peer, "wake-read", due), limit=2), flat.__name__)
        self.assertEqual((proof["reason"], proof["spent"], proof["remaining"]), ("Due", 1, 1))
        wake = proof["command"]
        self.refused(stopped, "agent", wake, due - 1)
        again, receipt = self.apply(stopped, "agent", wake, "next-step", due)
        self.assertEqual((receipt["kind"], again[0][3], again[4]), ("Ask", asked[0][3], stopped[4]))
        self.refused(again, "agent", wake, due + 1)
        self.refused(again, holder, cmd, due + 1)
        through = again[2][3]
        next_start = ["StartModel", flat.convert(again[0][4][1]), *again[2][1][1:], [again[1][1], again[2][5]]]
        for height in (due, through, through + 1):
            with self.assertRaisesRegex(ValueError, "retired role"):
                next(flat.live_start(self.client_read(again, holder, "retired", height)))
            self.refused(again, holder, next_start, height)
            if peer == B and height <= through:
                self.refused(again, peer, next_start, height)
        return again, through + 2, wake

    def follow(self, holder, peer, at, code, lost):
        again, win, wake = self.handover(holder, peer, at)
        claimed, start, cmd = self.exchange(again, peer, "next-start", win, code, lost)
        self.refused(claimed, holder, start, win + 1)
        self.refused(claimed, holder, cmd, win + 2)
        final = self.lose_receipt(claimed, peer, cmd, "return", win + 2)
        self.assertEqual(final[4][3][1:4], [2, 2, ["next-step", "next-start"]])
        self.assertIs(final[5][1], again[5][1])
        self.refused(final, peer, start, 100000)
        self.refused(final, "agent", wake, 100000)
        self.refused(final, "agent", ["ResumeModel", "local-100", "next-step", "next-start", "return"], 100000)
        result = "NoReply" if lost else "Answered" if code == 200 else "Exhausted"
        if result == "Answered":
            offer = flat.convert(final[2][1])
            self.assertEqual(offer[-1], ["Ids", ["A", "C"]])
            self.assertEqual(final[0][3][1], ["Add", ["Did", "open_tasks", offer[-1]], again[0][3][1]])
            observation = ("Offer", *offer[2:4], *offer[5:7], *offer[-1][1])
            final, sent = self.apply(final, "helper", ["Start", offer], "delivery", win + 3)
            self.assertEqual(sent["kind"], "Started")
            self.refused(final, "helper", ["Start", offer], win + 4)
        else:
            self.assertEqual(final[0][3], again[0][3])
            current = fresh(dict(self.read_flat(final, "runner", "balance", 100000), limit=2), flat.__name__)
            self.assertEqual((current["reason"], current["remaining"], current["command"]), (result, 0, []))
            self.assertEqual(current["summary"][0], 1 if lost else 2)
            self.assertEqual(final[0][4], claimed[0][4] if lost else ["Ready"])
            self.refused(final, "agent", ["Step"], 100000)
            observation = ("Balance", current["event"], *current["key"], current["report"][0],
                           str(current["remaining"]), str(current["summary"][0]), final[0][4][0])
            if lost:
                self.refused(final, peer, [*cmd[:-1], model_outage.REFUSED], 100000)

        latest = self.history(final, [], "last", 100001)
        link = fresh(latest, worker.__name__)["earlier"]
        earlier = self.history(final, link, "first", 100002)
        payload = dict(retiring=holder, cutoff=CUTOFF, latest=latest, earlier=earlier)
        pair = fresh(payload, worker.__name__)
        first, second = pair
        self.assertEqual([(p["client"], p["spent"], p["cap"], p["recipe"], p["provider"]) for p in pair],
                         [(holder, 1, 2, "Spaced1", None), (peer, 2, 2, "Compact1", None)])
        self.assertEqual(first["report"], ["report", at, model_outage.REFUSED])
        self.assertEqual(second["status"], "Refused" if result == "Exhausted" else result)
        if result == "Answered":
            self.assertEqual((second["value"], second["delivery"]), (offer[-1], ["helper", "delivery", win + 3]))
        rows = helpers.read(self.log)
        self.assertEqual(self.handler.served, 1 + int(code is not None))
        self.assertEqual([r["status"] for r in rows], [402] if code is None else [402, code])
        checked = worker.audit(holder, CUTOFF, dict(latest, records=rows[1:]), dict(earlier, records=rows[:1]))
        self.assertEqual(checked, [dict(first, provider=402), dict(second, provider=code)])
        with self.assertRaises(ValueError):
            worker.history(**latest, records=rows[:1])
        facts = [
            ("Retires", self.controller.client),
            ("Debit", first["event"], *first["key"], str(first["spent"]), str(first["cap"])),
            ("First", first["client"], first["event"], *first["key"], first["writer"],
             first["repair"], first["status"]),
            ("Wake", *wake[1:], start[3]),
            ("Debit", second["event"], *second["key"], str(second["spent"]), str(second["cap"])),
            ("Prior", *second["key"], *second["prior"][1][0], second["prior"][1][1]),
            ("Last", second["client"], second["event"], *second["key"], second["writer"],
             second["repair"], second["status"]),
            observation,
        ]
        return payload, pair, facts

    def test_both_debits_and_outcomes_survive_the_loss_of_both_return_receipts(self):
        cases = []
        for (holder, peer), at in product(permutations((A, B)), (CUTOFF, CUTOFF + 1)):
            unknowns = []
            for code, lost in ((200, False), (402, False), (None, True), (402, True), (200, True)):
                with self.subTest(holder=holder, at=at, code=code, lost=lost):
                    _, pair, facts = self.follow(holder, peer, at, code, lost)
                    if lost:
                        unknowns.append(pair)
                    decision = "Held" if lost else "Offered" if code == 200 else "Exhausted"
                    cases.append((facts, (decision, "next-step", "next-start")))
                    cases.extend(broken_relay_evidence(facts))
                    cases.append(([tuple(holder if v == peer else v for v in row) for row in facts], None))
            self.assertEqual(unknowns, [unknowns[0]] * 3)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_debits.mm2", cases)
            self.assertEqual(counts, dict(Offered=4, Exhausted=4, Held=12, withheld=1016))

    def test_uncharged_retired_start_and_lost_second_winning_receipt(self):
        for holder, peer in permutations((A, B)):
            self.provider()
            asked = self.ask_flat(holder)
            session, cmd, claimed, won = self.start(asked, holder, START, 1016)
            self.refused(asked, holder, cmd, CUTOFF)
            with self.assertRaisesRegex(ValueError, "retired role"):
                session.send((START, won, self.client_read(claimed, holder, "late", CUTOFF)))
            self.assertEqual(self.handler.served, 0)
            self.assertEqual(claimed[4][3][1], 1)
            self.refused(claimed, peer, cmd, CUTOFF + 1)

            again, win, _ = self.handover(holder, peer, CUTOFF)
            before = self.client_read(again, peer, "ready", win - 1)
            cmd = next(flat.live_start(before))
            stranded = self.lose_receipt(again, peer, cmd, "second", win)
            self.refused(stranded, holder, cmd, win + 1)
            self.assertEqual(stranded[4][3][1:4], [2, 2, ["next-step", "second"]])
            self.assertEqual(self.handler.served, 1)
            self.assertEqual(worker.history(**self.history(stranded, [], "head", win + 2))["spent"], 1)
            for who in (holder, peer):
                with self.assertRaises(ValueError):
                    next(flat.live_start(self.client_read(stranded, who, "replacement", win + 3)))
            self.assertEqual(self.handler.served, 1)

    def test_edited_debit_or_different_pair_cannot_explain_the_handover(self):
        payload, _, _ = self.follow(A, B, CUTOFF, 200, False)
        for side in ("earlier", "latest"):
            for index, wrong in ((0, "wrong"), (1, 2.0), (1, 0), (2, True), (2, 3), (3, ["x", "y"]), (4, [1])):
                bad = deepcopy(payload)
                bad[side]["receipt"]["details"][1][4][3][1][index] = wrong
                with self.assertRaises(ValueError):
                    worker.audit(**bad)
        for key, value in (("retiring", B), ("cutoff", 1016), ("cutoff", 2000), ("latest", payload["earlier"])):
            with self.assertRaises(ValueError):
                worker.audit(**dict(payload, **{key: value}))
        for i, value in ((0, ["other", START]), (1, "other"), (2, CUTOFF - 1)):
            bad = deepcopy(payload)
            prior = bad["latest"]["receipt"]["details"][1][4][3][1][4]
            prior[1][i] = prior[2][i] = value
            with self.assertRaises(ValueError):
                worker.audit(**bad)

    def test_joint_snapshot_and_private_debit_in_each_rendering(self):
        for role, priority in product((A, B), ("Either", A, B)):
            source = Debits(role, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("@decisions <<- cell & @index <<- archive", source)
            self.assertIn("confirmModel!(actor, facts, store, job, decisions, index, height, *result)", source)
            self.assertIn("readAttempt!(facts, store, job, decisions, index, *found)", source)
            self.assertIn(f'(actor != "{role}" or height < {CUTOFF}) and', source)
            self.assertIn("if (spent < 2)", source)
            self.assertIn("@[*notes, pair]!([key, index.nth(1), record, [body, index.nth(3)]])", source)
            self.assertNotRegex(source, '"(Next|Zero)"')
