"""Recover Note 104 with neither live client and compare exact fake exchanges."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, gslt, helpers, model_body,
               model_body_worker as worker, model_clients, model_transcript,
               model_transcript_worker as live)
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue, RouteScenario, Session
from .test_query_start import fresh


def spelling(compact):
    return json.dumps(live.response(START), separators=(",", ":") if compact else None).encode()


class BodyScenario(RouteScenario):
    controller = model_body

    def completed(self, holder, compact=False, *, command_only=False):
        self.controller = model_transcript if command_only else type(self).controller
        self.provider()
        # The other client is gone before this question arrives.
        Session(self, B if holder == A else A).stop()
        asked = self.ask()
        session = self.propose(asked, holder, 1015)
        claimed, verdict = session.submit(asked, START, 1016)
        self.assertEqual(session.receive(verdict), ["QueryAttempt"])
        same, read = session.submit(claimed, "after", 1017)
        self.assertEqual(same, claimed)
        request = session.receive(read)
        with self.assertRaises(StopIteration):
            next(session.live)
        helpers.append(session.journal, dict(intent=STEP, start=START))
        status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=spelling(compact))
        self.assertEqual((status, data), (200, spelling(compact)))
        peek, = read["views"]["observer"]["receipts"]
        if command_only:
            answer = live.answer(peek, self.run_id, "after", helpers.read(self.log), holder)
        else:
            answer = worker.answer(peek, self.run_id, "after", holder, status, data)
        session.signal = answer
        noted, missing = session.submit(claimed, NOTE, 1040, "lost")
        session.stop()
        self.assertIsNone(missing)
        self.assertEqual(noted[:3], self.rows[103]["receipt"]["state"])
        self.assertEqual((self.handler.served, len(helpers.read(self.log))), (1, 1))
        self.refused(noted, holder, answer, 1041)
        return claimed, answer, noted, helpers.read(self.log)

    def next_answer(self, asked, client):
        session = Session(self, client)
        _, first = session.submit(asked, "again", 1830)
        session.receive(first)
        claimed, verdict = session.submit(asked, "next-start", 1831)
        session.receive(verdict)
        _, view = session.submit(claimed, "confirmed", 1832)
        request = session.receive(view)
        self.provider()
        status, data = helpers.exchange_bytes(self.handler, self.log, **request,
                                              response_body=live.response("next-start"))
        peek, = view["views"]["observer"]["receipts"]
        new = worker.answer(peek, self.run_id, "confirmed", client, status, data)
        session.stop()
        return claimed, new, data


class Bodies(BodyScenario, unittest.TestCase):
    def verified(self, state, *, command_only=False):
        command = ["ModelTranscript", STEP]
        term = gslt.Call(command).term(self.run_id, URI)
        same, result = Queue(self).submit(state, "runner", command, "recover", term, 1042, None)
        self.assertEqual(same, state)
        receipt = activation_race.agreed(result, model_clients.KEYS["runner"], term, self.run_id)
        return dict(receipt=receipt, run=self.run_id, step=STEP, read="recover", records=[], command_only=command_only)

    def test_same_question_command_and_offer_with_and_without_the_response(self):
        for holder in (A, B):
            _, command, old, rows = self.completed(holder, command_only=True)
            original = self.verified(old, command_only=True)
            proof = fresh(original, worker.__name__)
            self.assertIsNone(proof["client_response"])
            self.assertIsNone(proof["provider"])
            self.assertEqual(bytes.fromhex(proof["request_body"]), base64.b64decode(rows[0]["body"]))
            for inputs in (original, dict(original, records=rows)):
                with self.assertRaisesRegex(ValueError, "missing client"):
                    worker.recover(**dict(inputs, command_only=False))
            # The old verifier still needs its own log, even for this closed answer.
            baseline = self.read(old, STEP, 1042, rows)
            self.assertEqual(fresh(baseline, live.__name__)["offer"], proof["offer"])
            with self.assertRaisesRegex(ValueError, "provider evidence"):
                live.verify(**dict(baseline, records=[]))
            compact = dict(rows[0], response_body=base64.b64encode(spelling(True)).decode())
            with self.assertRaisesRegex(ValueError, "provider evidence"):
                live.verify(**dict(baseline, records=[compact]))

            _, returned, new, records = self.completed(holder)
            self.assertEqual(returned[:-1], command)
            self.assertEqual([*new[:4], new[4][:3]], old)
            payload = self.verified(new)
            restored = fresh(payload, worker.__name__)
            body = dict(status=200, body=spelling(False).hex())
            self.assertEqual(restored, dict(proof, client_response=body))
            self.assertFalse({"command", "wait"} & restored.keys())
            self.assertEqual(restored["offer"][6:], [NOTE, ["Ids", ["A", "C"]]])
            self.assertEqual(fresh(dict(payload, records=records), worker.__name__), dict(restored, provider=200))

    def test_same_json_and_unequal_bytes_in_both_directions(self):
        self.assertEqual(json.loads(spelling(True)), json.loads(spelling(False)))
        self.assertEqual([len(spelling(c)) for c in (False, True)], [189, 174])
        for holder in (A, B):
            copies = [self.completed(holder, compact) for compact in (False, True)]
            for left, right in permutations(copies):
                _, _, state, rows = left
                _, _, other, alternate = right
                self.assertEqual(state[:4], other[:4])
                self.assertEqual(state[4][:3], other[4][:3])
                self.assertNotEqual(state[4][3], other[4][3])
                payload = self.verified(state)
                proof = fresh(payload, worker.__name__)
                self.assertEqual(bytes.fromhex(proof["client_response"]["body"]),
                                 base64.b64decode(rows[0]["response_body"]))
                self.assertIsNone(proof["provider"])
                self.assertEqual(worker.recover(**dict(payload, records=rows))["provider"], 200)
                for bad in (alternate, rows * 2, [dict(rows[0], status=402)], [dict(rows[0], body="")]):
                    with self.assertRaisesRegex(ValueError, "provider evidence"):
                        worker.recover(**dict(payload, records=bad))

    def test_swapped_or_incomplete_fragments_cannot_advance_or_verify(self):
        for holder, peer in permutations((A, B)):
            claimed, answer, noted, rows = self.completed(holder)
            payload = self.verified(noted)
            self.refused(claimed, peer, answer, 1040)
            self.refused(claimed, holder, answer[:-1], 1040)
            report = answer[-1]
            for altered in ([], report[:-1], [*report[:4], *reversed(report[4:])],
                            model_body.reports("other")[0], [*report, report[4]],
                            [*report[:2], "ff" + report[2], *report[3:]], ["HTTP", "402", *report[2:]]):
                self.refused(claimed, holder, [*answer[:-1], altered], 1040)
                changed = deepcopy(payload)
                changed["receipt"]["details"][1][-1] = altered
                for records in ([], rows):
                    with self.assertRaisesRegex(ValueError, "wrong client report"):
                        worker.recover(**dict(changed, records=records))
            # Even a syntactically perfect client copy may have no corresponding exchange.
            self.provider()
            kind, replay, *_ = self.issue(claimed, holder, answer, NOTE, 1040)
            self.assertEqual((kind, replay), ("Note", noted))
            self.assertIsNone(fresh(self.verified(replay), worker.__name__)["provider"])
            self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_delivery_and_rollback_preserve_the_original_bytes(self):
        for holder, compact in ((A, True), (B, False)):
            _, answer, state, rows = self.completed(holder, compact)
            for i, row in enumerate(self.rows[104:178], 105):
                actor = self.actors[row["signer"]]
                kind, state, *_ = self.issue(state, actor, row["signal"], row["deploy"], i * 10)
                self.assertEqual(kind, row["receipt"]["kind"], i)
                if i in (110, 134, 143, 178):
                    payload = self.read(state, STEP, i * 10 + 1, [])
                    proof = fresh(payload, worker.__name__)
                    self.assertEqual(proof["client_response"], dict(status=200, body=spelling(compact).hex()))
                    self.assertEqual(proof["delivery"], ["helper", "local-110", 1100])
                    self.assertEqual(proof["context"], self.context)
                    self.assertEqual(worker.recover(**dict(payload, records=rows)), dict(proof, provider=200))
                    self.refused(state, holder, answer, i * 10 + 2)
            self.assertEqual((state[1][0], proof["context"][1][0]), (3, 2))

            # A second repaired question is harmless until its own Note.
            asked = self.new_question(self.publish(state, 1790), "Augment")
            before = self.read(asked, STEP, 1821, [])
            self.assertEqual(worker.recover(**before), proof)
            client = B if holder == A else A
            claimed, new, data = self.next_answer(asked, client)
            self.refused(claimed, client, [*new[:-1], answer[-1]], 1833)
            kind, after, *_ = self.issue(claimed, client, new, "next-note", 1834)
            self.assertEqual(kind, "Note")
            self.assertEqual(self.read(after, STEP, 1835, rows)["receipt"]["details"][1], [])
            current = self.read(after, "step", 1836, [])
            restored = fresh(current, worker.__name__)
            self.assertEqual(restored["client_response"]["body"], data.hex())
            self.assertEqual(restored["offer"][7], ["Ids", ["A", "D"]])
            self.assertEqual(restored["prediction"], ["Ids", ["A", "C", "D"]])
            self.assertEqual(self.handler.served, 1)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare archived bytes")
    def test_mm2_requires_an_independent_match_on_both_bodies(self):
        # Give identical byte strings the same atom across all views.
        atoms = {}

        def symbol(data):
            return atoms.setdefault(data, "b" + str(len(atoms)))

        cases = []
        for holder, compact in product((A, B), (False, True)):
            _, _, state, (row,) = self.completed(holder, compact)
            proof = worker.recover(**self.verified(state))
            _, _, (client, start, _) = proof["assignment"]
            step, note = proof["offer"][3], proof["offer"][6]
            request = symbol(bytes.fromhex(proof["request_body"]))
            body = symbol(bytes.fromhex(proof["client_response"]["body"]))
            logged = json.loads(base64.b64decode(row["body"]))["metadata"]
            facts = [("Note", step, client, start, note, request),
                     ("Client", client, start, note, str(proof["client_response"]["status"]), body),
                     ("Logged", row["request_deploy_id"], logged["start"], symbol(base64.b64decode(row["body"])),
                      str(row["status"]), symbol(base64.b64decode(row["response_body"])))]
            cases.append((facts, ("Matched", note)))
            cases.extend(broken_relay_evidence(facts))
            cases.append(([*facts[:2], (*facts[2][:-1], symbol(spelling(not compact)))], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_body.mm2", cases)
        self.assertEqual(counts, dict(Matched=4, withheld=76))

    def test_archive_read_and_delivery_share_the_exact_body(self):
        for preference in ("Either", A, B):
            source = model_body.install(self.run_id, model_clients.KEYS, preferred=preference)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("saveModel!(signal.nth(7), facts", source)
            self.assertIn("result!([height, record, delivery, body])", source)
            self.assertIn('["helper", identity, height], body]', source)
            for report in model_body.reports(START):
                self.assertIn(json.dumps(report).replace(json.dumps(START), "winner"), source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
