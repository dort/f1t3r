"""Lose the second client after a real in-memory response and a prepared fixture return."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (activation_race, check_replies, helpers, model_body, model_clients, model_counted, model_flat,
               model_saved_answer as saved, model_transcript_worker, model_unreported)
from .flat_cost import depth
from .test_model_handover import CUTOFF
from .test_model_history import size
from .test_model_return import EXPIRED, NOTE, PENDING, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_model_unreported import UnreportedScenario
from .test_query_start import fresh


def verdict(status):
    return dict(deploy=NOTE, views={reader: dict(deploy=NOTE, state=status) for reader in activation_race.READERS})


class SavedAnswerScenario(UnreportedScenario):
    controller = saved.SavedAnswer(A, CUTOFF)

    def prepare(self, signer, cmd, note=NOTE):
        term = model_counted.command_term(self.run_id, URI, cmd)
        return encode(dict(signer=signer, deploy=note, term=term)).decode()

    def stop(self, holder=A, peer=B, at=CUTOFF, compact=False, start="last"):
        again, wake, win = self.wake(holder, peer, at)
        with TemporaryDirectory() as client, TemporaryDirectory() as remote:
            session, grant, claimed, won = self.start(again, peer, start, win)
            after = self.read_flat(claimed, peer, "confirmed", win + 1)
            request = session.send((start, won, dict(after, client=peer, records=[])))
            session.close()
            self.handler.status = 200
            body = json.dumps(model_transcript_worker.response(start),
                              separators=(",", ":") if compact else None).encode()
            status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            self.assertEqual((status, data), (200, body))
            cmd = model_flat.answer(**after, client=peer, status=status, data=data)
            self.assertEqual(cmd[1:5], grant[1:])
            self.assertEqual(cmd[4], [claimed[1][1], "Compact1"])
            original = Path(client) / "answer"
            original.write_text(self.prepare(peer, cmd))
            copy = Path(remote) / "copy"
            copy.write_bytes(original.read_bytes())
            prepared = copy.read_text()
        self.assertFalse(original.exists() or copy.exists())
        snapshot = self.snapshot(claimed, win + 2)
        rows = helpers.read(self.log)
        self.assertEqual([r["status"] for r in rows], [402, 200])
        self.assertEqual(self.handler.served, 2)
        self.assertEqual(claimed[0], again[0])
        self.assertEqual(claimed[4][3][1:3], [2, self.limit])
        for who in (holder, peer):
            self.refused(claimed, who, grant, win + 3)
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(claimed, who, "restart", win + 3)))
        self.refused(claimed, "agent", wake, win + 3)
        self.refused(claimed, holder, cmd, win + 3)
        return claimed, cmd, dict(**snapshot, uri=URI, key=[cmd[3], start], records=rows,
                                  prepared=prepared, submission={"ready": NOTE})


class SavedAnswer(SavedAnswerScenario, unittest.TestCase):
    def test_what_survives_the_stop(self):
        for (old, peer), at, compact in product(permutations((A, B)), (CUTOFF, CUTOFF + 1), (False, True)):
            _, _, payload = self.stop(old, peer, at, compact)
            held = dict(status="Unreported", key=payload["key"], provider=200)
            for changes in (dict(prepared=None, submission=None), dict(submission=None)):
                self.assertEqual(fresh(dict(payload, **changes), saved.__name__), held)
            for records in (None, payload["records"][:1]):
                self.assertEqual(fresh(dict(payload, records=records), saved.__name__), dict(held, provider=None))
            for state in (PENDING, EXPIRED):
                result = fresh(dict(payload, submission=verdict(state)), saved.__name__)
                self.assertEqual(result, dict(held, submission=dict(deploy=NOTE, state=state)))
            self.assertEqual(fresh(payload, saved.__name__), dict(held, relay=payload["prepared"]))
            self.assertEqual(self.handler.served, 2)

    def history_after_loss(self, state, payload, writer):
        # Neither worker gets the pending snapshot, saved copy or client files.
        head = self.history(state, [], "head", 1060)
        target = fresh(head, model_flat.__name__)["earlier"]
        prior = self.history(state, target, "prior", 1061)
        pair = dict(latest=head, earlier=prior, retiring=payload["retiring"], cutoff=CUTOFF)
        first, second = fresh(pair, model_flat.__name__)
        self.assertEqual([first["status"], first["spent"], first["recipe"]], ["Refused", 1, "Spaced1"])
        self.assertEqual([second["status"], second["spent"], second["recipe"]], ["Answered", 2, "Compact1"])
        self.assertEqual((second["key"], second["note"], second["value"]),
                         (payload["key"], writer, ["Ids", ["A", "C"]]))
        self.assertEqual(second["delivery"], ["helper", "delivery", 1048])
        self.assertIsNone(second["provider"])
        rows = helpers.read(self.log)
        self.assertEqual((rows, self.handler.served), (payload["records"], 2))
        prior["records"], head["records"] = rows[:1], rows[1:]
        self.assertEqual(model_flat.recover(**pair), [dict(first, provider=402), dict(second, provider=200)])
        return second

    def race(self, claimed, cmd, payload, order, other=NOTE):
        # The original may have been delayed after the Ready observation.
        # Neither a missing receipt nor a pending verdict yields a new relay.
        peer = claimed[2][4][0]
        copies = dict(original=self.prepare(peer, cmd, other), relay=saved.recover(**payload)["relay"])
        state = claimed
        writer = json.loads(copies[order[0]])["deploy"]
        for i, name in enumerate(order):
            deploy = json.loads(copies[name])
            self.assertEqual(deploy["term"], model_counted.command_term(self.run_id, URI, cmd))
            if i == 0:
                state, missing = Queue(self).submit(state, deploy["signer"], cmd, deploy["deploy"],
                                                    deploy["term"], 1040, "lost")
                self.assertIsNone(missing)
            else:
                result = self.issue(state, deploy["signer"], cmd, deploy["deploy"], 1041)
                self.assertEqual(result, ("Ignored", state, ["Quiet"], []))
            self.assertEqual(state[4][0], claimed[4][0] + 1)
            self.assertEqual(state[4][3], claimed[4][3])
            self.assertEqual(state[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], claimed[0][3][1]])
        with self.assertRaises(ValueError):
            saved.recover(**dict(payload, **self.snapshot(state, 1042)))
        offer = model_counted.convert(state[2][1])
        self.assertEqual(offer[6:], [writer, ["Ids", ["A", "C"]]])
        sent, reply = self.apply(state, "helper", ["Start", offer], "delivery", 1048)
        self.assertEqual(reply["kind"], "Started")
        self.refused(sent, "helper", ["Start", offer], 1049)
        self.refused(sent, peer, cmd, 1049)
        return self.history_after_loss(sent, payload, writer), offer

    def test_lost_note_and_late_copy_in_both_orders(self):
        for (holder, peer), at, compact in product(permutations((A, B)), (CUTOFF, CUTOFF + 1), (False, True)):
            state, cmd, payload = self.stop(holder, peer, at, compact)
            outcomes = [self.race(state, cmd, payload, order) for order in permutations(("original", "relay"))]
            self.assertEqual(*outcomes)

    def test_delayed_copy_after_rollback_cannot_repeat_the_tool(self):
        for holder, peer in permutations((A, B)):
            claimed, cmd, payload = self.stop(holder, peer)
            delayed = json.loads(fresh(payload, saved.__name__)["relay"])
            state = self.lose_receipt(claimed, peer, cmd, NOTE, 1040)
            offer, number = model_flat.pack(state[2][1]), model_flat.pack(state[0][2][1])
            for at, (actor, signal, writer, kind) in enumerate((
                ("helper", ["Start", offer], "delivery", "Started"),
                ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
                ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
                ("agent", ["Step"], "pause", "Ask"),
                ("helper", ["Answer", number, ["Rests"]], "rest", "Pause"),
                ("owner", ["Rollback", cmd[4][0]], "rollback", "Restored"),
            ), 1048):
                state, receipt = self.apply(state, actor, signal, writer, at)
                self.assertEqual(receipt["kind"], kind)
            self.assertEqual(state[1][:2], [3, "rollback"])
            self.assertEqual(delayed["term"], model_counted.command_term(self.run_id, URI, cmd))
            self.assertEqual(self.issue(state, delayed["signer"], cmd, delayed["deploy"], 1054),
                             ("Ignored", state, ["Quiet"], []))
            self.refused(state, "helper", ["Start", offer], 1055)
            proof = self.history_after_loss(state, payload, NOTE)
            self.assertEqual(proof["repair"], cmd[4][0])

    def test_wrong_author_target_writer_version_or_bytes(self):
        state, cmd, p = self.stop()
        _, _, compact = self.stop(compact=True)
        _, _, rival = self.stop(start="another-start")
        self.assertEqual(p["receipt"], compact["receipt"])
        for alternate in (rival, compact):
            for key in ("records", "prepared"):
                with self.subTest(field=key), self.assertRaises(ValueError):
                    saved.recover(**dict(p, **{key: alternate[key]}))
        for field, wrong in ((1, ["Number", 7]), (2, "wrong-input"), (3, STEP), (5, START),
                             (4, [cmd[4][0], "Spaced1"]), (4, ["other", "Compact1"])):
            changed = [*cmd[:field], wrong, *cmd[field + 1:]]
            self.refused(state, B, changed, 1040)
            with self.assertRaisesRegex(ValueError, "different saved"):
                saved.recover(**dict(p, prepared=self.prepare(B, changed)))
        for writer in ("", "last", "next-step", "refusal", START, STEP, "audit", cmd[4][0]):
            with self.assertRaises(ValueError):
                saved.recover(**dict(p, prepared=self.prepare(B, cmd, writer), submission={"ready": writer}))
        bad = verdict(PENDING)
        bad["views"]["observer"]["state"] = EXPIRED
        for changes in (dict(prepared=None), dict(prepared=p["prepared"] + " "),
                        dict(prepared=self.prepare(A, cmd)),
                        dict(key=[STEP, START]), dict(uri="rho:id:" + "b" * 54), dict(preferred="Either"),
                        dict(submission={"ready": "elsewhere"}), dict(submission=bad),
                        dict(records=p["records"] * 2), dict(records=p["records"][::-1])):
            with self.assertRaises(ValueError):
                saved.recover(**dict(p, **changes))

    def test_one_copy_of_past_reproduces_both_requests(self):
        for extra in (0, 300):
            if extra:
                self.before = deepcopy(self.before)
                for _ in range(extra):
                    self.before[0][3][1] = ["Add", ["Rested"], self.before[0][3][1]]
            claimed, _, payload = self.stop()
            receipt = payload["receipt"]
            old = self.controller
            self.controller = model_unreported.Unreported(A, CUTOFF)
            previous = self.snapshot(claimed, receipt["details"][1])
            self.controller = old
            self.assertEqual(saved.unpack(receipt), previous["receipt"])
            pair = model_unreported.recover(**previous, records=payload["records"])
            self.assertEqual([p["provider"] for p in pair], [402, 200])
            self.assertEqual(fresh(payload, saved.__name__)["relay"], payload["prepared"])
            self.assertEqual((depth(receipt), depth(previous["receipt"])), (13, 16))
            self.assertEqual(size(receipt), 1964 + extra * len('["Rested"],'))
            self.assertEqual(size(previous["receipt"]), 3393 + 2 * extra * len('["Rested"],'))

    def test_the_controller_must_compare_before_sharing(self):
        state, _, payload = self.stop()
        changed = deepcopy(state)
        # Change only the archive, keeping its length and newest row.
        _, _, (_, (_, _, (_, _, context)), _, _), _ = changed[5][1]
        context[3] = deepcopy(context[3])
        context[3][2][1] = ["User", "other"]
        self.assertEqual(changed[0], state[0])
        self.assertEqual(self.snapshot(changed, 1031)["receipt"]["details"][2], [])
        # The projected read has only one copy. An edit here necessarily
        # changes both reconstructed prompts. Check against independent bytes.
        altered = deepcopy(payload)
        shared = altered["receipt"]["details"][2]
        shared[1][2][2][3].append(["Rested"])
        self.assertIsNone(saved.recover(**dict(altered, records=None))["provider"])
        with self.assertRaisesRegex(ValueError, "provider evidence"):
            saved.recover(**altered)
        for field, value in ((1, "last"), (2, shared[1][0]), (3, ["Number", True]),
                             (4, "changed"), (5, 1021), (6, [["NoReply"], []])):
            altered = deepcopy(payload)
            altered["receipt"]["details"][2][4][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                saved.recover(**altered)

    def test_only_the_checked_runner_result_changes(self):
        for holder, priority in product((A, B), (A, B, "Either")):
            source = saved.SavedAnswer(holder, CUTOFF).install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            base = model_unreported.Unreported(holder, CUTOFF).install(self.run_id, model_clients.KEYS,
                                                                       preferred=priority)
            before, after = source.split("contract readDebit(")
            self.assertEqual(before.split("// The runner holds")[0], base.split("// The runner holds")[0])
            branch, rest = after.split("contract confirmModel(")
            self.assertEqual(rest, base.split("contract confirmModel(")[1])
            self.assertIn('context == ["Context", store, ["Question", input, step], past]', branch)
            self.assertIn('out!(["SharedContext", record, index.nth(0), index.nth(3),', branch)
            self.assertNotIn('out!(["Unreported"', source)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent relay comparison")
    def test_mork_matches_delivery_of_the_copy_and_the_actual_writer(self):
        cases = []
        atoms = {}

        def atom(data):
            return atoms.setdefault(data, f"bytes{len(atoms)}")

        for (holder, peer), compact in product(permutations((A, B)), (False, True)):
            state, cmd, p = self.stop(holder, peer, compact=compact)
            first, second = model_unreported.recover(saved.unpack(p["receipt"]), p["run"], p["read"],
                                                      holder, CUTOFF, A)
            row = p["records"][1]
            meta = json.loads(base64.b64decode(row["body"]))["metadata"]
            logged = ("Logged", row["request_deploy_id"], meta["start"], meta["assignment"][2][0],
                      atom(base64.b64decode(row["body"])), str(row["status"]),
                      atom(base64.b64decode(row["response_body"])))
            debit = ("Debit", second["event"], *second["key"], str(second["spent"]), str(second["cap"]))
            prefix = [
                ("Retires", p["retiring"]),
                (first["status"], first["client"], first["event"], *first["key"], first["writer"],
                 first["repair"], str(first["spent"]), str(first["cap"])),
                ("Prior", *second["key"], *second["prior"][1][0], second["prior"][1][1]),
                debit,
                (second["status"], second["client"], second["event"], *second["key"], second["repair"],
                 second["recipe"], str(second["number"]), atom(bytes.fromhex(second["request_body"]))),
                logged,
            ]
            deploy = json.loads(p["prepared"])
            copy = ("Copy", deploy["signer"], cmd[2], cmd[3], cmd[5], *cmd[4], str(cmd[1][1]),
                    atom(model_body.response_bytes(cmd[7])), deploy["deploy"])
            facts = [*prefix, copy, ("Publication", p["submission"]["ready"], "Ready")]
            decision = saved.recover(**p)
            cases.append((facts, ("Relay", json.loads(decision["relay"])["deploy"])))
            cases.extend(broken_relay_evidence(facts))
            for status in (PENDING, EXPIRED):
                cases.append(([*prefix, copy, ("Publication", NOTE, status)], None))
            for order in permutations(("original", "relay")):
                # Two distinct submissions by the same winner, both prepared
                # before it stopped. A history read distinguishes the writers.
                proof, offer = self.race(state, cmd, p, order, other="alternate")
                facts = [debit, logged,
                         (proof["status"], proof["client"], proof["event"], *proof["key"], proof["repair"],
                          atom(bytes.fromhex(proof["request_body"])),
                          atom(bytes.fromhex(proof["client_response"]["body"])), proof["writer"]),
                         ("Offer", *offer[2:4], *offer[5:7], *offer[-1][1])]
                cases.append((facts, ("Applied", proof["writer"])))
                cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_saved_answer.mm2", cases)
        # Relay has 8 omissions, 44 changed arguments and 2 inactive verdicts.
        # Each historical check has 4 omissions and 25 changed arguments.
        self.assertEqual(counts, dict(Relay=4, Applied=8, withheld=4 * 54 + 8 * 29))
