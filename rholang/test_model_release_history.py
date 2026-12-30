"""F8. Delay a saved EndBody across rollback, re-adoption and a new answer."""
import base64
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_capture, model_clients, model_counted,
               model_flat, model_release_history_worker as worker, model_reopen_worker)
from .model_release_history import ReleaseHistory
from .test_model_handover import CUTOFF
from .test_model_history import size
from .test_model_reopen import ReleaseScenario
from .test_model_return import URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


class Archive(ReleaseScenario, unittest.TestCase):
    controller = ReleaseHistory(A, CUTOFF)
    limit = 3

    def read_pair(self, state, target, at):
        same, reply = self.apply(state, "runner", ["ReleaseHistory", target], "pair", at)
        self.assertEqual(same, state)
        return dict(receipt=reply, read="pair", run=self.run_id, target=target)

    def keep_block(self, state, actor, signal, writer, height):
        term = model_counted.command_term(self.run_id, URI, signal)
        after, block = Queue(self).submit(state, actor, signal, writer, term, height, "block-only")
        self.blocks[writer] = block
        self.refused(after, actor, signal, height + 1)
        return after

    def prepare_release(self, old=A, peer=B, compact=False):
        self.blocks = {}
        claim, answer, _ = self.stop(old, peer, compact=compact)
        begin, end = model_capture.pieces(answer, "prefix")
        partial = self.keep_block(claim, peer, begin, "prefix", 1038)
        held, closed, decision = self.release(partial, answer, peer)
        wake = ["ResumeModel", *closed[2][1:]]
        for state in (partial, held):
            self.refused(state, "owner", ["Rollback", answer[4][0]], 1042)
            self.refused(state, "owner", ["Decide", "new", "check", "Replace"], 1042)
            self.refused(state, "agent", wake, 1042)
            self.refused(state, peer, ["StartModel", *answer[1:5]], 1042)
        self.assertEqual(self.handler.served, 2)
        head = self.history(closed, [], "second", 1041)
        earlier = self.history(closed, [1, *closed[5][1][0]], "first", 1042)
        proposal = model_reopen_worker.recover(head, earlier, old, CUTOFF, A, self.limit)["proposal"]
        self.assertEqual(proposal, wake)
        asked = self.lose_receipt(closed, "agent", wake, "third-step", 1043)
        grant, _, third = self.exchange(asked, peer, "third", 1048, 200)
        noted = self.lose_receipt(grant, peer, third, "applied", 1052)
        offer = model_flat.pack(noted[2][1])
        self.assertEqual(offer[6:], ["applied", ["Ids", ["A", "C"]]])
        self.assertEqual(noted[0][3], ["Past", ["Add", ["Did", "open_tasks", offer[-1]], held[0][3][1]]])
        self.assertEqual(noted[4][3][1:3], [3, 3])
        self.refused(noted, "owner", decision, 1053)
        self.refused(noted, "agent", wake, 1053)
        self.assertEqual(self.read_pair(grant, [], 1051)["receipt"]["details"][1], [])
        return noted, answer, end, offer

    def advance(self, state, role, signal, writer, height, expected):
        kind, after, *_ = self.issue(state, role, signal, writer, height)
        self.assertEqual(kind, expected, (writer, signal))
        return after

    def replace_again(self, noted, offer, peer, arrival=None, end=None):
        def delayed(state, phase, at):
            if arrival != phase:
                return state
            self.refused(state, self.controller.client, end, at)
            self.refused(state, peer, [*end[:6], "wrong-prefix", end[7]], at)
            late = self.keep_block(state, peer, end, "tail", at)
            self.assertEqual(late[:4], state[:4])
            self.assertEqual(late[5], state[5])
            self.assertEqual(late[4][:2], state[4][:2])
            self.assertEqual(late[4][3], state[4][3])
            self.assertEqual(late[4][2][end[5]][2][:3], ["tail", at, peer])
            return late

        state = self.keep_block(noted, "helper", ["Start", offer], "delivery", 1056)
        self.assertEqual(state[2][0], "Started")
        for at, (actor, signal, writer, kind) in enumerate((
            ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
            ("agent", ["Step"], "pause", "Ask"),
            ("helper", ["Answer", model_flat.pack(noted[0][2][1]), ["Rests"]], "rest", "Pause"),
            ("agent", ["AddD", offer[5]], "new-task", "Added"),
            ("owner", ["Rollback", offer[5]], "local-134", "Restored"),
        ), 1057):
            state = self.advance(state, actor, signal, writer, at, kind)
        self.assertEqual(state[1][0], 3)
        state = delayed(state, "rolled", 1064)

        # Replay the existing second lesson. The refusal and the owner's
        # wake used two additional question numbers before the delivery.
        for i, row in enumerate(self.rows[134:178], 135):
            command = model_flat.pack(row["signal"])
            if command[0] in ("Event", "Answer"):
                command[1][1] += 2
            state = self.advance(state, self.actors[row["signer"]], command, row["deploy"], i * 10,
                                 row["receipt"]["kind"])
        published = self.publish(state, 1790)
        decision = ["Decide", *published[2][2][1:3], "Augment"]
        active = self.advance(published, "owner", decision, "adoption", 1800, "Adopted")
        self.assertEqual(active[1][:2], [4, "adoption"])
        active = delayed(active, "adopted", 1802)
        event = ["Event", model_flat.pack(active[0][2][1]), "adoption", "query-send"]
        heard = self.advance(active, "agent", event, "new-input", 1810, "Hear")
        asked = self.advance(heard, "agent", ["Step"], "new-step", 1820, "Ask")
        won, _, answer = self.exchange(asked, peer, "new-start", 1831, 200)
        won = delayed(won, "claimed", 1833)
        current = self.lose_receipt(won, peer, answer, "new-note", 1834)
        self.assertEqual(current[2][1][6:], ["new-note", ["Ids", ["A", "D"]]])
        return delayed(current, "noted", 1836)

    def audit(self, state, at, rows, *, isolated=False):
        def recover(data, module):
            return fresh(data, module.__name__) if isolated else module.recover(**data)

        head = self.history(state, [], "head", at)
        latest = recover(dict(head, limit=3), model_flat)
        self.assertEqual((latest["spent"], latest["repair"], latest["value"], latest["prediction"]),
                         (1, "adoption", ["Ids", ["A", "D"]], ["Ids", ["A", "C", "D"]]))
        self.assertEqual(model_flat.recover(**head, limit=3, records=rows[3:])["provider"], 200)
        pair = self.read_pair(state, latest["earlier"], at + 1)
        earlier = self.history(state, recover(pair, worker), "first", at + 2)
        payload = dict(pair, earlier=earlier, retiring=self.controller.client, cutoff=CUTOFF, preferred=A)
        proof = recover(payload, worker)
        self.assertEqual(proof["proposal"], [])
        self.assertEqual(proof["second"]["context"][1][:2], [2, "local-97"])
        self.assertEqual(proof["successor"]["delivery"], ["helper", "delivery", 1056])
        self.assertEqual(proof["successor"]["value"], ["Ids", ["A", "C"]])
        self.assertEqual(proof["prefix"][0], "prefix")
        self.assertEqual(proof["checked_inclusions"], [])
        checked = worker.recover(**payload, records=rows[:3], uri=URI, inclusions=self.blocks)
        self.assertEqual(set(checked["checked_inclusions"]), set(self.blocks))
        for key, row in zip(("first", "second", "successor"), rows[:3], strict=True):
            self.assertIsNone(proof[key]["provider"])
            self.assertEqual(bytes.fromhex(proof[key]["request_body"]), base64.b64decode(row["body"]))
            self.assertEqual(checked[key]["provider"], row["status"])
        return proof, payload

    def test_displaced_successor_before_and_after_late_answer(self):
        noted, answer, end, offer = self.prepare_release()
        current = self.replace_again(noted, offer, B)
        rows = helpers.read(self.log)
        self.assertEqual([row["status"] for row in rows], [402, 200, 200, 200])
        proof, payload = self.audit(current, 1840, rows, isolated=True)
        self.assertEqual((proof["late"], proof["client_response"]), ([], None))
        late = self.keep_block(current, B, end, "tail", 1850)
        new, _ = self.audit(late, 1860, rows, isolated=True)
        self.assertEqual(new["late"], ["tail", 1850, B, answer])
        self.assertEqual(new["successor"], proof["successor"])
        self.assertEqual(worker.recover(**payload), proof)
        # The two original receipts repeat the same store and Past.
        # Project both from the same snapshot for a size comparison.
        closed, successor, _ = worker.unpack(**{k: payload[k] for k in ("receipt", "run", "read", "target")})
        self.assertLess(size(payload["receipt"]), size(closed["receipt"]) + size(successor["receipt"]))
        with self.assertRaisesRegex(ValueError, "unexpected successor"):
            model_reopen_worker.recover(closed, payload["earlier"], A, CUTOFF, A, 3, successor=successor)

    def test_late_suffix_cannot_replace_the_new_answer_or_its_delivery(self):
        for (old, peer), compact, phase in product(permutations((A, B)), (False, True),
                                                    ("rolled", "adopted", "claimed", "noted")):
            with self.subTest(old=old, compact=compact, phase=phase):
                noted, answer, end, offer = self.prepare_release(old, peer, compact)
                current = self.replace_again(noted, offer, peer, phase, end)
                rows = helpers.read(self.log)
                self.assertEqual(len(rows), 4)
                self.refused(current, peer, end, 1838)
                self.refused(current, peer, answer, 1838)
                self.refused(current, "helper", ["Start", offer], 1838)
                live = ["Start", model_flat.pack(current[2][1])]
                sent = self.lose_receipt(current, "helper", live, "new-delivery", 1839)
                proof, _ = self.audit(sent, 1840, rows)
                self.assertEqual(proof["late"][3], answer)
                self.assertEqual(proof["offer"], [])
                self.assertEqual(bytes.fromhex(proof["client_response"]["body"]),
                                 base64.b64decode(rows[1]["response_body"]))
                self.assertEqual(bytes.fromhex(proof["successor"]["client_response"]["body"]),
                                 base64.b64decode(rows[2]["response_body"]))
                head = model_flat.recover(**self.history(sent, [], "final", 1844), limit=3)
                self.assertEqual(head["delivery"], ["helper", "new-delivery", 1839])
                self.assertEqual((helpers.read(self.log), self.handler.served), (rows, 4))

    def test_snapshot_requires_a_closed_upload_and_an_adjacent_note(self):
        noted, answer, end, offer = self.prepare_release()
        current = self.replace_again(noted, offer, B)
        target = [3, "third-step", "third"]
        command = ["ReleaseHistory", target]
        for actor in model_clients.KEYS.keys() - {"runner"}:
            self.refused(current, actor, command, 1840)
        for wrong in ([], [4, *target[1:]], [3, "new-step", "third"], [2, "next-step", "last"]):
            self.assertEqual(self.read_pair(current, wrong, 1840)["receipt"]["details"][1], [])
        for wrong in ([3.0, *target[1:]], [True, *target[1:]], [3, "bad@", "third"]):
            with self.assertRaises(ValueError):
                model_counted.command_term(self.run_id, URI, ["ReleaseHistory", wrong])
        for key in (("Prefix", "last"), "last"):
            changed = deepcopy(current)
            del changed[4][2][key]
            self.assertEqual(self.read_pair(changed, target, 1840)["receipt"]["details"][1], [])
        changed = deepcopy(current)
        changed[5][3][3][1][3] = ["new-step", "new-start"]
        self.assertEqual(self.read_pair(changed, target, 1840)["receipt"]["details"][1], [])
        for index in (1, 3):
            changed = deepcopy(current)
            context = changed[5][2][2][1][2][2]
            context[index] = ["different"]
            self.assertEqual(self.read_pair(changed, target, 1840)["receipt"]["details"][1], [])
        # A prior lookup still shows the same successor before delivery.
        head = self.read_pair(noted, [], 1055)
        first = self.history(noted, worker.recover(**head), "first", 1056)
        proof = worker.recover(**head, earlier=first, retiring=A, cutoff=CUTOFF, preferred=A)
        self.assertEqual(proof["successor"]["delivery"], [])
        self.assertEqual(proof["proposal"], [])

    def test_swapped_writers_receipts_and_prefixes(self):
        noted, _, end, offer = self.prepare_release()
        current = self.replace_again(noted, offer, B)
        rows = helpers.read(self.log)
        late = self.keep_block(current, B, end, "tail", 1840)
        proof, payload = self.audit(late, 1841, rows)
        for path, wrong in (
                ((1, 0), 4), ((2,), 2), ((3, 0), "new-step"), ((4, 0), "new-step"),
                ((4, 1, 4, 5), "adoption"), ((4, 1, 4, 6), "tail"), ((4, 1, 4, 7), ["Ids", ["A", "D"]]),
                ((4, 2, 1), "decision"), ((4, 3, 1, 1), 2), ((4, 3, 1, 4, 1, 1), "loss"),
                ((5, 3), "tail"), ((5, 5, 2, 5), "third"), ((5, 6, 3, 4, 0), "adoption"),
                ((6, 0), "applied"), ((6, 1), 1041), ((6, 2), A), ((6, 3, 5), "third"),
                ((6, 3, 6), model_body.reports("last")[1][:-1])):
            changed = deepcopy(payload)
            part = changed["receipt"]["details"][1]
            for index in path[:-1]:
                part = part[index]
            part[path[-1]] = wrong
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        self.assertEqual(proof["late"][0], "tail")
        for writer in self.blocks:
            blocks = dict(self.blocks)
            del blocks[writer]
            with self.assertRaises(ValueError):
                worker.recover(**payload, uri=URI, inclusions=blocks)
        # A plausible distinct writer in an otherwise valid snapshot
        # still needs its own submission before we can attribute it.
        swapped = deepcopy(payload)
        swapped["receipt"]["details"][1][4][2][1] = "new-delivery"
        self.assertEqual(worker.recover(**swapped)["checked_inclusions"], [])
        with self.assertRaises(ValueError):
            worker.recover(**swapped, uri=URI, inclusions=self.blocks)
        for records in (rows, rows[1:], [rows[0], rows[2], rows[1]]):
            with self.assertRaises(ValueError):
                worker.recover(**payload, records=records)

    def test_one_peek_and_no_store_writes_in_the_new_route(self):
        for old, preferred in product((A, B), (A, B, "Either")):
            source = ReleaseHistory(old, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            route = source.split('["ReleaseHistory", target]] =>')[1].split('["ModelHistory", target]] =>')[0]
            self.assertEqual(route.count("@index <<- archive"), 1)
            layer = source.split("  contract releaseHistory(")[1].split("  contract entry(")[0]
            self.assertIn("resolvedNote!(index, [slot - 1, ask, start]", layer)
            for token in ("archive", "cell", "modelStep!", "reserveModel!", "putResolution!"):
                self.assertNotIn(token, layer)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace("position!(0)", "Nil"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_only_the_closed_question_gets_the_late_bytes(self):
        atoms, cases = {}, []

        def atom(value):
            return atoms.setdefault(tuple(value), f"bytes{len(atoms)}")

        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            noted, _, end, offer = self.prepare_release(old, peer, compact)
            state = self.replace_again(noted, offer, peer, "noted", end)
            proof, payload = self.audit(state, 1840, helpers.read(self.log))
            second, third = proof["second"], proof["successor"]
            decision, _, close = proof["decision"]
            writer, _, actor, begin = proof["prefix"]
            last, _, client, answer = proof["late"]
            _, _, _, previous, (ask, note, delivery, (_, debit)), *_ = payload["receipt"]["details"][1]
            facts = [
                ("Second", second["client"], second["event"], *second["key"], second["repair"],
                 second["recipe"], second["writer"]),
                ("Release", close[7], *close[2:4], close[5], close[4], close[6], decision),
                ("BeginBody", actor, *begin[2:4], begin[5], *begin[4], atom(begin[-1]), writer),
                ("EndBody", peer, *end[2:4], end[5], *end[4], end[6], atom([end[7]]), "tail"),
                ("Late", client, answer[3], answer[5], decision, atom(answer[-1][:-1]), atom(answer[-1][-1:]), last),
                ("Third", note[1][2][0], debit[0], *previous, *debit[3], str(debit[1]), str(debit[2])),
                ("Note", *note[4][2:4], note[1][2][1], *note[4][5:7], *note[4][7][1]),
                ("Delivery", delivery[0], ask, note[4][6], delivery[1]),
                ("Start", "helper", *offer[2:4], *offer[5:7], *offer[-1][1], self.blocks["delivery"]["deploy"]),
            ]
            expected = "Attributed", last, third["note"], third["delivery"][1]
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
            # Same suffix spelling on the successor, bound to another Start.
            other = model_body.reports(third["key"][1])[int(compact)]
            self.assertEqual(other[-1], end[-1])
            wrong = (*facts[3][:3], *third["key"], *facts[3][5:])
            cases.append(([*facts[:3], wrong, *facts[4:]], None))
            cases.append(([*facts[:6], (*facts[6][:-1], "D"), *facts[7:]], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_release_history.mm2", cases)
        self.assertEqual(counts, dict(Attributed=4, withheld=4 * (sum(map(len, facts)) + 2)))
