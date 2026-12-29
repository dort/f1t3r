"""A version change between Ask and Start, two distinct attempts and two rollbacks."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, gslt, helpers, model_claim_worker, model_clients,
               model_encoding, model_encoding_worker as worker, model_history_worker,
               model_outage, model_transcript_worker as legacy)
from .test_model_body import spelling
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue, RouteScenario
from .test_query_start import fresh


class EncodingScenario(RouteScenario):
    controller = model_encoding

    def submit(self, state, who, signal, writer, height):
        term = gslt.Call(signal).term(self.run_id, URI)
        after, result = Queue(self).submit(state, who, signal, writer, term, height, None)
        receipt = activation_race.agreed(result, model_clients.KEYS[who], term, self.run_id)
        return after, receipt

    def claim(self, asked, client, writer, at):
        def peek(state, ref, height):
            same, receipt = self.submit(state, client, ["QueryAttempt"], ref, height)
            self.assertEqual(same, state)
            return dict(receipt=receipt, read=ref, run=self.run_id, client=client, records=[])

        before = peek(asked, writer + "-before", at - 1)
        session = worker.live_start(before)
        cmd = next(session)
        self.assertEqual(cmd[4], [asked[1][1], asked[2][5]])
        claimed, won = self.submit(asked, client, cmd, writer, at)
        after = peek(claimed, writer + "-after", at + 1)
        return session, before, claimed, (writer, won, after)

    def complete(self, asked, client, writer, at, note, height, data):
        session, _, claimed, settled = self.claim(asked, client, writer, at)
        request = session.send(settled)
        with self.assertRaises(StopIteration):
            next(session)
        status, body = helpers.exchange_bytes(self.handler, self.log, **request, response_body=data)
        after = settled[2]
        answer = worker.answer(after["receipt"], self.run_id, after["read"], client, status, body)
        self.assertEqual(answer[4], [asked[1][1], asked[2][5]])
        other = "Spaced1" if asked[2][5] == "Compact1" else "Compact1"
        for wrong in (asked[1][1], [asked[1][1], other], [asked[1][1], "Unknown"]):
            self.refused(claimed, client, [*answer[:4], wrong, *answer[5:]], height)
        for wrong in (other, "Unknown"):
            corrupted = deepcopy(claimed)
            corrupted[2][-1] = wrong
            self.refused(corrupted, client, [*answer[:4], [asked[1][1], wrong], *answer[5:]], height)
        # Drop the Note receipt. Use only the history read for recovery.
        term = gslt.Call(answer).term(self.run_id, URI)
        state, missing = Queue(self).submit(claimed, client, answer, note, term, height, "lost")
        self.assertIsNone(missing)
        self.assertEqual(state[2][1][6], note)
        self.refused(state, client, answer, height + 1)
        return state, settled[1]

    def history(self, state, target, height):
        cmd = ["ModelHistory", target]
        read = "read-" + str(height)
        term = gslt.Call(cmd).term(self.run_id, URI)
        same, result = Queue(self).submit(state, "runner", cmd, read, term, height, None)
        self.assertEqual(same, state)
        receipt = model_history_worker.indexed_receipt(result, self.run_id, URI, read, target)
        return dict(receipt=receipt, run=self.run_id, read=read, target=target)


class Encodings(EncodingScenario, unittest.TestCase):
    def rollback(self, first=A, second=B):
        self.provider()
        self.assertEqual(self.asked[2][5], "Spaced1")
        state, early = self.complete(self.asked, first, START, 1016, NOTE, 1040, spelling(True))
        for i, row in enumerate(self.rows[104:178], 105):
            kind, state, *_ = self.issue(state, self.actors[row["signer"]], row["signal"], row["deploy"], i * 10)
            self.assertEqual(kind, row["receipt"]["kind"], i)
            if i == 134:
                self.assertEqual(state[1][0], 3)
        again = self.new_question(self.publish(state, 1790), "Augment")
        self.assertEqual(again[2][5], "Compact1")
        state, late = self.complete(again, second, "next-start", 1831, "next-note", 1834,
                                    legacy.response("next-start"))
        offer = state[2][1]
        entries = state[5]
        for at, (actor, signal, name, expected) in enumerate((
            ("helper", ["Start", offer], "delivery", "Started"),
            ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
            ("agent", ["Step"], "pause", "Ask"),
            ("helper", ["Answer", state[0][2][1], ["Rests"]], "rest", "Pause"),
            ("owner", ["Rollback", "adoption"], "rollback", "Restored"),
        ), 1840):
            kind, state, *_ = self.issue(state, actor, signal, name, at)
            self.assertEqual(kind, expected, at)
            self.assertIs(state[5], entries)
        self.assertEqual(state[1][:2], [5, "rollback"])
        self.assertEqual((self.handler.served, len(helpers.read(self.log))), (2, 2))
        return state, (self.asked, again), (early, late)

    def test_both_requests_after_two_rollbacks_and_changed_defaults(self):
        for first, second in product((A, B), repeat=2):
            state, _, _ = self.rollback(first, second)
            target = []
            rows = helpers.read(self.log)
            for index, (recipe, user, step, count, other_count, result) in enumerate((
                ("Compact1", second, "step", 3664, 3697, ["A", "D"]),
                ("Spaced1", first, STEP, 2239, 2213, ["A", "C"]),
            )):
                payload = self.history(state, target, 1850 + index)
                proof = fresh(payload, worker.__name__)
                self.assertEqual((proof["recipe"], proof["client"], proof["key"][0]), (recipe, user, step))
                self.assertEqual(proof["value"], ["Ids", result])
                self.assertFalse({"command", "offer", "wait"} & proof.keys())
                self.assertIsNone(proof["provider"])
                row = rows[1 - index]
                data = base64.b64decode(row["body"])
                self.assertEqual((bytes.fromhex(proof["request_body"]), len(data)), (data, count))
                self.assertEqual(bytes.fromhex(proof["client_response"]["body"]), base64.b64decode(row["response_body"]))
                self.assertEqual(worker.recover(**payload, records=[row]), dict(proof, provider=200))
                # Change the process default, including the default for
                # the embedded prompt. Leave the recorded recipe alone.
                alternate = (", ", ": ") if index == 0 else (",", ":")
                with patch.object(json, "_default_encoder", json.JSONEncoder(separators=alternate)):
                    changed = json.dumps(json.loads(data)).encode()
                    self.assertEqual(len(changed), other_count)
                    self.assertEqual(json.loads(changed), json.loads(data))
                    self.assertEqual(worker.recover(**payload), proof)
                swapped = dict(row, body=base64.b64encode(changed).decode())
                for wrong in ([swapped], rows, [rows[index]], [dict(row, response_body="")]):
                    with self.assertRaisesRegex(ValueError, "provider evidence"):
                        worker.recover(**payload, records=wrong)
                target = proof["previous"]
            self.assertEqual(target, [])
            self.assertEqual((self.handler.served, helpers.read(self.log)), (2, rows))

    def test_no_grant_from_a_missing_unknown_or_changed_version(self):
        self.provider()
        session, before, _, (writer, won, after) = self.claim(self.asked, A, START, 1016)
        session.close()
        command = next(worker.live_start(before))
        for wrong in ("Compact1", "Unknown", [], False):
            forged = [command[4][0], wrong]
            if wrong is False:  # Only lists and text survive the ground command encoder.
                with self.assertRaisesRegex(ValueError, "ground term"):
                    gslt.Call([*command[:4], forged]).term(self.run_id, URI)
            else:
                self.refused(self.asked, A, [*command[:4], forged], 1016)
            for receipt in (before, after):
                changed = deepcopy(receipt)
                changed["receipt"]["details"][2][0][-1] = wrong
                with self.assertRaisesRegex(ValueError, "recipe"):
                    next(worker.live_start(changed))
            for path in ("state", "details", "confirmation"):
                altered, peek = deepcopy(won), deepcopy(after)
                if path == "state":
                    altered["state"][2][-1] = wrong
                elif path == "details":
                    altered["details"][4] = forged
                else:
                    peek["receipt"]["details"][2][0][-1] = wrong
                live = worker.live_start(before)
                self.assertEqual(next(live), command)
                with self.assertRaisesRegex(ValueError, "recipe"):
                    live.send((writer, altered, peek))
        self.refused(self.asked, A, [*command[:4], command[4][0]], 1016)
        with self.assertRaises(ValueError):
            next(legacy.live_start(before))
        with self.assertRaises(ValueError):
            next(worker.live_start(after))
        missing = deepcopy(before)
        missing["receipt"]["details"][2][0].pop()
        with self.assertRaisesRegex(ValueError, "recipe"):
            next(worker.live_start(missing))
        for wrong in ("Unknown", "Compact1"):
            corrupted = deepcopy(self.asked)
            corrupted[2][-1] = wrong
            self.refused(corrupted, A, [*command[:4], [command[4][0], wrong]], 1016)
        for lost in (None, dict(won, kind="Ignored"), dict(won, details=[])):
            live = worker.live_start(before)
            next(live)
            with self.assertRaises(ValueError):
                live.send((writer, lost, after))
        self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_one_exact_request_in_either_claim_order_after_the_switch(self):
        for winner, loser in permutations((A, B)):
            self.provider()
            earlier = {c: self.attempt(self.asked, c, c + "-read", 1015) for c in (A, B)}
            sessions = {c: worker.live_start(earlier[c]) for c in (A, B)}
            commands = {c: next(sessions[c]) for c in (A, B)}
            self.assertEqual(commands[A], commands[B])
            claimed, won = self.submit(self.asked, winner, commands[winner], START, 1016)
            same, lost = self.submit(claimed, loser, commands[loser], "loser", 1017)
            self.assertEqual((same, lost["kind"]), (claimed, "Ignored"))
            with self.assertRaises(ValueError):
                sessions[loser].send(("loser", lost, self.attempt(same, loser, "lost", 1018)))
            peek = self.attempt(same, winner, "won", 1018)
            for own in (START, "loser"):
                # Even handing the loser the winning receipt cannot turn
                # that signer's fresh read into authority for the other.
                attempt = worker.live_start(earlier[loser])
                next(attempt)
                with self.assertRaises(ValueError):
                    attempt.send((own, won, self.attempt(same, loser, "other", 1018)))
            with patch.object(json, "_default_encoder", json.JSONEncoder(separators=(",", ":"))):
                request = sessions[winner].send((START, won, peek))
            with self.assertRaises(StopIteration):
                next(sessions[winner])
            self.assertEqual(len(request["payload"]), 2239)
            helpers.exchange_bytes(self.handler, self.log, **request, response_body=spelling(False))
            row, = helpers.read(self.log)
            metadata = json.loads(base64.b64decode(row["body"]))["metadata"]
            self.assertEqual((metadata["start"], metadata["assignment"]), (START, [A, 1014, [winner, START, 1016]]))
            self.assertEqual(self.handler.served, 1)

    def test_loss_between_start_and_note_with_zero_or_one_logged_request(self):
        _, heard, *_ = self.issue(self.before, "agent", self.event, "local-100", 1000)
        for (holder, peer), height in product(permutations((A, B)), (1010, 1015)):
            _, asked, *_ = self.issue(heard, "agent", ["Step"], STEP, height)
            views = []
            for status in (None, 402, 200):
                self.provider()
                live, before, claim, settled = self.claim(asked, holder, START, 1021)
                with self.assertRaisesRegex(ValueError, "no winning Start"):
                    model_claim_worker.recover(before["receipt"], self.run_id, before["read"], peer)
                if status is not None:
                    request = live.send(settled)
                    self.handler.status = status
                    response = model_outage.REFUSAL if status == 402 else spelling(False)
                    helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
                live.close()
                # No report or Note made it back to the controller. Give
                # the new worker just the peer's own verified read.
                same, receipt = self.submit(claim, peer, ["QueryAttempt"], "recovery", 1023)
                self.assertEqual(same, claim)
                payload = dict(receipt=receipt, run=self.run_id, read="recovery", client=peer)
                view = fresh(payload, model_claim_worker.__name__)
                views.append(view)
                self.assertEqual(set(view), {"key", "client", "recipe", "request_body", "provider"})
                self.assertEqual((view["key"], view["client"], view["recipe"], view["provider"]),
                                 ([STEP, START], holder, asked[2][-1], None))
                with self.assertRaises(ValueError):
                    next(worker.live_start(dict(payload, records=[])))
                self.assertEqual(self.handler.served, int(status is not None))
                if status is not None:
                    row, = helpers.read(self.log)
                    self.assertEqual((row["status"], base64.b64decode(row["body"])),
                                     (status, bytes.fromhex(view["request_body"])))
                else:
                    self.assertEqual(helpers.read(self.log), [])
                damaged = deepcopy(payload)
                damaged["receipt"]["details"][2][0][-1] = "Unknown"
                with self.assertRaisesRegex(ValueError, "recipe"):
                    model_claim_worker.recover(**damaged)
            self.assertEqual(views, [views[0]] * 3)

    def test_history_checks_the_original_ask_height_and_ignores_the_current_default(self):
        state, _, _ = self.rollback()
        payload = self.history(state, [STEP, START], 1850)
        for wrong in ("Compact1", "Unknown", [], None):
            changed = deepcopy(payload)
            fields = changed["receipt"]["details"][1][3][1][1]
            if wrong is None:
                fields.pop()
            else:
                fields[-1] = wrong
            with self.assertRaisesRegex(ValueError, "recipe"):
                worker.recover(**changed)
        with self.assertRaises(ValueError):
            model_history_worker.recover(**payload)
        with self.assertRaises(ValueError):
            next(worker.live_start(payload))

    def test_ask_alone_selects_the_recipe_and_both_arms_reply(self):
        kind, heard, *_ = self.issue(self.before, "agent", self.event, "local-100", 1000)
        self.assertEqual(kind, "Hear")
        for height, expected in ((1014, "Spaced1"), (1015, "Compact1"), (1016, "Compact1")):
            _, asked, *_ = self.issue(heard, "agent", ["Step"], STEP, height)
            self.assertEqual(asked[2][5], expected)
            session, _, _, settled = self.claim(asked, A, START, height + 6)
            data = session.send(settled)["payload"]
            # Independent of the worker's request builder and serializer.
            reference = {"model": "fake", "messages": [{"role": "user", "content": json.dumps(self.context)}],
                         "metadata": {"run": self.run_id, "start": START, "number": asked[0][4][1],
                                      "assignment": [A, height + 4, [A, START, height + 6]]}}
            separators = None if height < 1015 else (",", ":")
            self.assertEqual(data, json.dumps(reference, separators=separators).encode())
            self.assertEqual(len(data), 2239 if height < 1015 else 2213)
        for priority in ("Either", A, B):
            source = model_encoding.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            self.assertEqual(source.count('["AnswerModel", n, input, ask, [store.nth(1), recipe]'), 2)
            self.assertIn('["StartModel", n, input, ask, [store.nth(1), recipe]]', source)
            self.assertIn('["ModelNote", [priority, through, [client, start, at], recipe]', source)
            for version in ("Spaced1", "Compact1"):
                send = f'out!(["ModelJob", question, "{priority}", height + 4, [], "{version}"])'
                self.assertEqual(source.count(send), 1)
                with self.assertRaisesRegex(ValueError, "silent arm"):
                    check_replies.check(source.replace(send, "Nil"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the request spelling comparison")
    def test_mm2_needs_the_same_known_recipe_and_exact_bytes_at_each_start(self):
        cases, atoms = [], {}

        def atom(data):
            return atoms.setdefault(data, "b" + str(len(atoms)))

        for first, second in product((A, B), repeat=2):
            state, asks, starts = self.rollback(first, second)
            for asked, won, row in zip(asks, starts, helpers.read(self.log), strict=True):
                _, question, _, _, _, version = asked[2]
                start, _, _, step, (repair, selected), client, _ = won["details"]
                saved = worker.recover(**self.history(state, [step, start], 1851))
                data = base64.b64decode(row["body"])
                meta = json.loads(data)["metadata"]
                facts = [
                    ("Ask", question[2], asked[1][1], version),
                    ("Start", step, repair, client, start, selected),
                    ("Note", saved["key"][0], saved["repair"], saved["client"], saved["key"][1],
                     saved["recipe"], atom(bytes.fromhex(saved["request_body"])),
                     atom(bytes.fromhex(saved["client_response"]["body"]))),
                    ("Logged", row["request_deploy_id"], meta["assignment"][2][0], meta["start"],
                     atom(data), str(row["status"]), atom(base64.b64decode(row["response_body"]))),
                ]
                cases.append((facts, ("Matched", step, start, version)))
                cases.extend(broken_relay_evidence(facts))
                unknown = [tuple("Future" if item == version else item for item in fact) for fact in facts]
                cases.append((unknown, None))
                changed = json.dumps(json.loads(data), separators=(",", ":") if version == "Spaced1" else None)
                cases.append(([*facts[:3], (*facts[3][:4], atom(changed.encode()), *facts[3][5:])], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_encoding.mm2", cases)
        self.assertEqual(counts, dict(Matched=8, withheld=216))
