"""Stop after the second Start. The runner sees one snapshot, the handler counts exchanges."""
import base64
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, flat_batch, helpers, model_clients, model_flat,
               model_refusal, model_transcript_worker, model_unreported as audit)
from .flat_cost import depth
from .test_model_debits import DebitScenario
from .test_model_handover import CUTOFF
from .test_model_history import size
from .test_model_refusal import ERROR
from .test_model_return import START, broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


class UnreportedScenario(DebitScenario):
    controller = audit.Unreported(A, CUTOFF)
    client = model_flat

    def apply(self, state, role, signal, writer, height):
        after, receipt = super().apply(state, role, signal, writer, height)
        shallow = flat_batch.encode(receipt, counters=False)
        self.assertLessEqual(depth(shallow), 16)
        return after, shallow

    def snapshot(self, state, height, role="runner"):
        return dict(self.read_flat(state, role, "audit", height),
                    retiring=self.controller.client, cutoff=CUTOFF, preferred=A)

    def wake(self, holder, peer, at):
        self.provider()
        asked = self.ask_flat(holder)
        claimed, _, report = self.exchange(asked, holder, START, 1016, 402)
        stopped = self.lose_receipt(claimed, holder, report, "refusal", at)
        due = at + model_refusal.DELAY
        view = self.read_flat(stopped, peer, "wake", due)
        wake = model_flat.recover(**view, limit=self.limit)["command"]
        again, receipt = self.apply(stopped, "agent", wake, "next-step", due)
        self.assertEqual(receipt["kind"], "Ask")
        return again, wake, due + 1


class Unreported(UnreportedScenario, unittest.TestCase):
    def interrupt(self, holder, peer, at, stop):
        again, wake, win = self.wake(holder, peer, at)
        if stop == "verdict":
            session = model_flat.live_start(self.client_read(again, peer, "before", win - 1))
            start = next(session)
            claimed = self.lose_receipt(again, peer, start, "last", win)
            session.close()
        else:
            session, start, claimed, won = self.start(again, peer, "last", win)
            after = self.client_read(claimed, peer, "confirmed", win + 1)
            request = session.send(("last", won, after))
            session.close()
            if stop != "confirmed":
                # The handler has flushed its row. The client receives no bytes
                # and disappears before even a NoReply report can be made.
                self.handler.status = stop
                body = ERROR if stop == 402 else model_transcript_worker.response("last")
                with patch.object(self.handler, "send_response", side_effect=ConnectionResetError), \
                        self.assertRaises(ConnectionResetError):
                    helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)

        payload = self.snapshot(claimed, win + 2)
        self.assertEqual(depth(payload["receipt"]), 16)
        pair = fresh(payload, audit.__name__)
        first, second = pair
        self.assertEqual([(p["client"], p["status"], p["spent"], p["cap"], p["recipe"], p["provider"])
                          for p in pair], [(holder, "Refused", 1, 2, "Spaced1", None),
                                           (peer, "Unreported", 2, 2, "Compact1", None)])
        self.assertEqual(first, model_flat.recover(**self.history(claimed, [], "history", win + 2)))
        self.assertEqual(second["key"], ["next-step", "last"])
        self.assertFalse({"report", "writer", "command", "offer", "client_response"} & second.keys())
        self.assertEqual(claimed[0], again[0])
        self.assertEqual(claimed[4][:3], again[4][:3])
        self.assertEqual(claimed[5], again[5])
        self.assertEqual(claimed[4][3][1:4], [2, 2, second["key"]])
        if stop != "verdict":
            self.assertEqual(bytes.fromhex(second["request_body"]), request["payload"])
        for who in (holder, peer):
            self.refused(claimed, who, start, 100000)
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(claimed, who, "restart", 100000)))
            with self.assertRaises(ValueError):
                next(model_flat.live_start(dict(receipt=payload["receipt"], run=self.run_id,
                                                read=payload["read"], client=who, records=[])))
        self.refused(claimed, "agent", wake, 100000)
        self.refused(claimed, "agent", ["Step"], 100000)
        rows = helpers.read(self.log)
        status = stop if stop in (200, 402) else None
        self.assertEqual([r["status"] for r in rows], [402, status] if status else [402])
        self.assertEqual(self.handler.served, len(rows))
        checked = audit.recover(**payload, records=rows)
        self.assertEqual(checked, [dict(first, provider=402), dict(second, provider=status)])

        # Extract facts from this one validated read and the installation.
        # Neither the lost verdict nor the original wake command is needed.
        _, live, _, debit, _ = payload["receipt"]["details"][2]
        _, _, (_, _, (_, _, step), _) = live[2]
        prior, writer, _ = debit[4][1]
        facts = [
            ("Retires", payload["retiring"]),
            ("Debit", first["event"], *first["key"], str(first["spent"]), str(first["cap"])),
            ("First", first["client"], first["event"], *first["key"], first["writer"],
             first["repair"], first["status"]),
            ("Wake", first["event"], *first["key"], first["writer"], step),
            ("Debit", debit[0], *debit[3], str(debit[1]), str(debit[2])),
            ("Prior", *debit[3], *prior, writer),
            ("Live", second["client"], second["event"], *second["key"], second["repair"], second["status"]),
        ]
        return payload, pair, facts

    def test_same_read_before_and_after_acceptance(self):
        cases = []
        for (holder, peer), at in product(permutations((A, B)), (CUTOFF, CUTOFF + 1)):
            views = []
            for stop in ("verdict", "confirmed", 200, 402):
                with self.subTest(holder=holder, at=at, stop=stop):
                    payload, pair, facts = self.interrupt(holder, peer, at, stop)
                    views.append((payload, pair))
                    cases.append((facts, ("Hold", "next-step", "last")))
                    cases.extend(broken_relay_evidence(facts))
                    cases.append(([tuple(holder if v == peer else v for v in row) for row in facts], None))
            self.assertEqual(views, [views[0]] * 4)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_unreported.mm2", cases)
            # Seven omissions, 34 changed fields and one role substitution per view.
            self.assertEqual(counts, dict(Hold=16, withheld=672))

    def test_longer_history_in_both_halves_keeps_depth_but_costs_bytes(self):
        short, _, _ = self.interrupt(A, B, CUTOFF, 200)
        self.before = deepcopy(self.before)
        for _ in range(300):
            self.before[0][3][1] = ["Add", ["Rested"], self.before[0][3][1]]
        long, _, _ = self.interrupt(A, B, CUTOFF, 200)
        self.assertEqual(size(long["receipt"]) - size(short["receipt"]), 600 * len('["Rested"],'))

    def test_only_the_runner_gets_the_join_and_only_while_unreported(self):
        for code, lost in ((200, False), (402, False), (200, True)):
            again, _, win = self.wake(A, B, CUTOFF)
            with self.assertRaises(ValueError):
                audit.recover(**self.snapshot(again, win))
            claimed, _, cmd = self.exchange(again, B, "last", win, code, lost)
            for client in (A, B):
                with self.assertRaises(ValueError):
                    audit.recover(**self.snapshot(claimed, win + 1, client))
            before = self.snapshot(claimed, win + 2)
            self.refused(claimed, A, cmd, win + 2)
            final = self.lose_receipt(claimed, B, cmd, "return", win + 2)
            with self.assertRaises(ValueError):
                audit.recover(**self.snapshot(final, win + 2))
            # Even if the old read arrives last, it carries no command.
            second = audit.recover(**before)[1]
            head = model_flat.recover(**self.history(final, [], "history", win + 3))
            self.assertEqual(second["key"], head["key"])
            self.assertEqual(second["request_body"], head["request_body"])
            self.assertEqual(second["status"], "Unreported")
            self.assertEqual(head["status"], "NoReply" if lost else "Answered" if code == 200 else "Refused")
            self.assertEqual(self.handler.served, 2)

    def test_same_holder_and_early_change_keep_the_ordinary_read(self):
        # Before retirement a read can suggest B only after height 1031.
        for retiring, cutoff, second, win in ((B, CUTOFF, A, 1028), (A, 1034, B, 1033)):
            self.provider()
            self.controller = audit.Unreported(retiring, cutoff)
            heard, _ = self.apply(self.before, "agent", model_flat.pack(self.event), "input", 1000)
            asked, _ = self.apply(heard, "agent", ["Step"], "first", 1010)
            initial, _, refusal = self.exchange(asked, A, START, 1016, 402)
            stopped = self.lose_receipt(initial, A, refusal, "refusal", CUTOFF)
            wake = model_flat.recover(**self.read_flat(stopped, second, "wake", 1027), limit=2)["command"]
            again, _ = self.apply(stopped, "agent", wake, "next-step", 1027)
            session, _, claimed, _ = self.start(again, second, "last", win)
            session.close()
            ordinary = self.read_flat(claimed, second, "client", 1040)
            runner = self.read_flat(claimed, "runner", "runner", 1040)
            self.assertEqual(runner["receipt"]["details"][2], ordinary["receipt"]["details"][2])
            with self.assertRaisesRegex(ValueError, "no unreported debit"):
                audit.recover(**runner, retiring=retiring, cutoff=cutoff, preferred=A)

    def test_swapped_claim_debit_context_or_refusal_is_not_a_snapshot(self):
        payload, _, _ = self.interrupt(A, B, CUTOFF, 200)
        other, _, _ = self.interrupt(B, A, CUTOFF, 200)
        wrong = dict(retiring=B, cutoff=1016, preferred="Either", read="wrong", run="1" * 32)
        for field, value in wrong.items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.recover(**dict(payload, **{field: value}))
        for key, wrong in (("kind", "ModelHistory"), ("effect", ["Ask"]), ("state", [])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.recover(**dict(payload, receipt=dict(payload["receipt"], **{key: wrong})))
        # Paths begin at the Unreported tag. Include a change to the same
        # writer in BOTH copies and changes Python list equality would miss.
        for path, wrong in (
            ((0,), "NoReply"), ((1,), other["receipt"]["details"][2][1]),
            ((1, 0, 0), A), ((1, 0, 1), 1030), ((1, 0, 2, 0), A), ((1, 0, 2, 2), 1031),
            ((1, 0, 3), "Spaced1"), ((1, 2, 1, 1), 7), ((1, 2, 2, 3, 2), ["Rested"]),
            ((2,), True), ((2,), 2), ((3, 0), "wrong"), ((3, 1), 2.0), ((3, 2), 3),
            ((3, 3, 0), "wrong"), ((3, 4, 0), True), ((3, 4, 1, 1), "other"),
            ((3, 4, 2, 2), CUTOFF + 1), ((4,), other["receipt"]["details"][2][4]),
            ((4, 1, 3, 0), ["NoReply"]), ((4, 1, 3, 1, 1), True),
        ):
            bad = deepcopy(payload)
            node = bad["receipt"]["details"][2]
            for index in path[:-1]:
                node = node[index]
            node[path[-1]] = wrong
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.recover(**bad)
        for duplicate in (START, "refusal", "local-101"):
            bad = deepcopy(payload)
            _, live, _, budget, _ = bad["receipt"]["details"][2]
            live[0][2][1] = budget[3][1] = duplicate
            with self.assertRaisesRegex(ValueError, "reused claim"):
                audit.recover(**bad)

    def test_only_matching_independent_bytes_corroborate_an_exchange(self):
        payload, unattended, _ = self.interrupt(A, B, CUTOFF, 200)
        rows = helpers.read(self.log)
        first, peer = rows
        no_peer = audit.recover(**payload, records=[first])
        self.assertEqual(no_peer[1], unattended[1])
        request = base64.b64decode(peer["body"])
        altered = base64.b64encode(request + b" ").decode()
        for bad in ([], [peer], [peer, first], [first, first], [*rows, peer],
                    [first, dict(peer, body=altered)], [first, dict(peer, status=402)],
                    [first, dict(peer, response_body=first["response_body"])],
                    [first, dict(peer, request_deploy_id=first["request_deploy_id"])]):
            with self.assertRaises(ValueError):
                audit.recover(**payload, records=bad)

    def test_archive_and_cell_from_opposite_sides_of_start_or_report(self):
        again, _, win = self.wake(A, B, CUTOFF)
        claimed, _, cmd = self.exchange(again, B, "last", win, 402)
        final = self.lose_receipt(claimed, B, cmd, "return", win + 2)
        expected = self.snapshot(claimed, win + 2)
        self.assertEqual(audit.recover(**expected)[1]["spent"], 2)
        for older, newer in ((again, claimed), (claimed, final)):
            for live, archive in permutations((older, newer)):
                mixed = [*live[:4], *archive[4:]]
                with self.assertRaises(ValueError):
                    audit.recover(**self.snapshot(mixed, win + 2))
        # Corrupt only the private outcome, retaining the allowance summary.
        wrong = deepcopy(claimed)
        wrong[5][1][3][0] = ["NoReply"]
        self.assertEqual(self.snapshot(wrong, win + 2)["receipt"]["details"][2], [])

    def test_runner_route_and_immutable_lookup_in_every_rendering(self):
        for (holder, peer), preferred in product(permutations((A, B)), ("Either", A, B)):
            source = audit.Unreported(holder, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("@decisions <<- cell & @index <<- archive", source)
            self.assertIn(f'["runner", ["{peer}", _, _]] => readDebit!(record, index, *out)', source)
            body = source.split("contract readDebit(")[1].split("contract confirmModel(")[0]
            self.assertIn("lookupNote!(index, [], *found)", body)
            self.assertNotIn("<<-", body)
            self.assertIn('out!(["Unreported", record, index.nth(0), index.nth(3), entry])', body)
            self.assertIn('context == ["Context", store, ["Question", input, step], past]', body)
            self.assertNotIn('"Next"', source)
