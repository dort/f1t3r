"""Lose the winning client after BeginBody settles, before EndBody is published."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, helpers, model_capture, model_capture_worker,
               model_clients, model_counted, model_delayed_answer_worker, model_flat, model_reopen_worker,
               model_saved_answer, model_suffix_worker as worker)
from .model_suffix import Suffix, WithUnit
from .test_model_handover import CUTOFF
from .test_model_reopen import ReleaseScenario
from .test_model_return import EXPIRED, PENDING, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


def verdict(state):
    return dict(deploy="tail", views={reader: dict(deploy="tail", state=state) for reader in activation_race.READERS})


class SavedSuffix(ReleaseScenario, unittest.TestCase):
    controller = Suffix(A, CUTOFF)

    def interrupt(self, old=A, peer=B, compact=False, start="last", writer="prefix"):
        claimed, answer, saved = self.stop(old, peer, compact=compact, start=start)
        begin, end = model_capture.pieces(answer, writer)
        term = model_counted.command_term(self.run_id, URI, begin)
        partial, block = Queue(self).submit(claimed, peer, begin, writer, term, 1038, "block-only")
        activation_race.check_inclusion(block, model_clients.KEYS[peer], term)
        # Only after the first submission is final, prepare a distinct
        # fixture deploy. The replacement gets no original client files.
        with TemporaryDirectory() as remote:
            copy = Path(remote) / "copy"
            with TemporaryDirectory() as local:
                original = Path(local) / "end"
                original.write_text(self.prepare(peer, end, "tail"))
                copy.write_bytes(original.read_bytes())
            self.assertFalse(original.exists())
            prepared = copy.read_text()
        payload = dict(**self.snapshot(partial, 1039), limit=self.limit, uri=URI, key=saved["key"],
                       records=saved["records"], inclusion=block, prepared=prepared, submission={"ready": "tail"})
        self.assertEqual(payload["receipt"]["details"][2][1], saved["receipt"]["details"][2])
        self.assertEqual(partial[:4], claimed[:4])
        self.assertEqual(partial[4][3:], claimed[4][3:])
        return partial, answer, end, payload

    def test_one_read_and_separate_publication_evidence(self):
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            partial, answer, end, p = self.interrupt(old, peer, compact)
            held = dict(status="Partial", key=p["key"], prefix_writer="prefix", inclusion_checked=True, provider=200)
            self.assertEqual(fresh(p, worker.__name__), dict(held, relay=p["prepared"]))
            for changes in (dict(prepared=None, submission=None), dict(submission=None)):
                self.assertEqual(fresh(dict(p, **changes), worker.__name__), held)
            for records in (None, p["records"][:1]):
                self.assertEqual(fresh(dict(p, records=records), worker.__name__), dict(held, provider=None))
            self.assertEqual(fresh(dict(p, inclusion=None), worker.__name__), dict(held, inclusion_checked=False))
            for state in (PENDING, EXPIRED):
                observed = fresh(dict(p, submission=verdict(state)), worker.__name__)
                self.assertEqual(observed, dict(held, submission=dict(deploy="tail", state=state)))
            with self.assertRaises(ValueError):
                model_saved_answer.unpack(p["receipt"])
            for client in (old, peer):
                with self.assertRaises(ValueError):
                    worker.recover(**dict(p, **self.snapshot(partial, 1040, client)))
                self.refused(partial, client, ["StartModel", *answer[1:5]], 1040)
            self.assertEqual((helpers.read(self.log), self.handler.served), (p["records"], 2))

    def test_only_the_original_command_on_the_finalized_prefix(self):
        _, answer, end, p = self.interrupt()
        _, _, other, alt = self.interrupt(compact=True)
        _, _, rival, foreign = self.interrupt(start="another")
        _, _, repeated, same = self.interrupt(writer="another")
        self.assertEqual(end[-1], rival[-1])
        self.assertEqual(end[-1], repeated[-1])
        self.assertNotEqual(end[-1], other[-1])
        pending = verdict(PENDING)
        pending["views"]["observer"]["state"] = EXPIRED
        for changes in (dict(prepared=None), dict(prepared=p["prepared"] + " "),
                        dict(prepared=self.prepare(A, end, "tail")), dict(prepared=self.prepare(B, answer, "tail")),
                        dict(uri="rho:id:" + "b" * 54), dict(limit=3),
                        dict(records=p["records"][::-1]), dict(records=p["records"] * 2),
                        dict(submission=pending), dict(submission={"ready": "prefix"}),
                        dict(inclusion=same["inclusion"]), dict(prepared=same["prepared"])):
            with self.subTest(fields=list(changes)), self.assertRaises(ValueError):
                worker.recover(**dict(p, **changes))
        for replacement in (alt, foreign):
            for field in ("prepared", "records", "inclusion", "receipt"):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    worker.recover(**dict(p, **{field: replacement[field]}))
        for i in range(len(end)):
            changed = [*end[:i], "other", *end[i+1:]]
            with self.subTest(i=i), self.assertRaises(ValueError):
                worker.recover(**dict(p, prepared=self.prepare(B, changed, "tail")))
        for name in ("", "prefix", "last", "next-step", "refusal", "audit", answer[4][0]):
            with self.subTest(name=name), self.assertRaises(ValueError):
                worker.recover(**dict(p, prepared=self.prepare(B, end, name), submission={"ready": name}))
        for field, value in (("state", PENDING), ("signer", model_clients.KEYS[A]),
                             ("deploy", "tail"), ("term_sha256", "bad"), ("block", "unrelated")):
            invalid = deepcopy(p)
            invalid["inclusion"]["views"]["observer"][field] = value
            with self.assertRaises(ValueError):
                worker.recover(**invalid)
        for path, value in (((0,), "tail"), ((1,), 1037.0), ((1,), 1040), ((2,), A), ((3, 0), "EndBody"),
                            ((3, 1, 1), True), ((3, 5), "other"), ((3, 6, 4), "ff")):
            invalid = deepcopy(p)
            part = invalid["receipt"]["details"][2][2]
            for i in path[:-1]:
                part = part[i]
            part[path[-1]] = value
            with self.assertRaises(ValueError):
                worker.recover(**invalid)

    def test_late_join_after_a_pending_carrier_and_two_identical_finalized_terms(self):
        for variant, (old, peer), compact in product((Suffix, WithUnit), permutations((A, B)), (False, True)):
            self.controller = variant(old, CUTOFF)
            self.limit = self.controller.controller.limit
            claimed, answer, saved = self.stop(old, peer, compact=compact)
            begin, _ = model_capture.pieces(answer, "first")
            term = model_counted.command_term(self.run_id, URI, begin)
            queues = {name: Queue(self) for name in ("first", "second")}
            same, pending = queues["first"].submit(claimed, peer, begin, "first", term, 1036, "carrier")
            self.assertEqual(same, claimed)
            self.assertEqual(pending["views"], dict.fromkeys(activation_race.READERS,
                                                           dict(deploy="first", state=PENDING)))
            with self.assertRaisesRegex(ValueError, PENDING):
                activation_race.check_inclusion(pending, model_clients.KEYS[peer], term)
            for winner, loser in permutations(queues):
                # The carrier is discarded. Either submission can now take
                # the cell first. Keep the blocks but lose both receipts.
                partial, won = queues[winner].submit(same, peer, begin, winner, term, 1038, "block-only")
                joined, lost = queues[loser].submit(partial, peer, begin, loser, term, 1039, "block-only")
                self.assertEqual(joined, partial)
                for block in (won, lost):
                    activation_race.check_inclusion(block, model_clients.KEYS[peer], term)
                read = dict(**self.snapshot(joined, 1040), limit=self.limit)
                found = fresh(read, worker.__name__)
                self.assertEqual(found, dict(status="Partial", key=saved["key"], prefix_writer=winner,
                                             inclusion_checked=False, provider=None))
                changed = deepcopy(read)
                changed["receipt"]["details"][2][1][3][3][1] = loser
                with self.assertRaises(ValueError):
                    worker.locate(**changed)

                # Challenge the reader with another copy bound to the
                # ignored writer, even granting it positive readiness.
                _, end = model_capture.pieces(answer, winner)
                _, other = model_capture.pieces(answer, loser)
                self.assertEqual(end[:6] + end[7:], other[:6] + other[7:])
                ready = dict(**read, key=found["key"], uri=URI, records=saved["records"],
                             prepared=self.prepare(peer, end, "tail"), submission={"ready": "tail"})
                self.assertNotIn("relay", worker.recover(**ready))
                with self.assertRaisesRegex(ValueError, "wrong prefix submission"):
                    worker.recover(**ready, inclusion=lost)
                with self.assertRaisesRegex(ValueError, "different saved suffix"):
                    worker.recover(**dict(ready, prepared=self.prepare(peer, other, "other-tail"),
                                          submission={"ready": "other-tail"}, inclusion=lost))
                with self.assertRaises(ValueError):
                    worker.recover(**ready, inclusion=pending)
                for status in (None, verdict(PENDING), verdict(EXPIRED)):
                    self.assertNotIn("relay", worker.recover(**dict(ready, inclusion=won, submission=status)))
                result = fresh(dict(ready, inclusion=won), worker.__name__)
                self.assertEqual(result["relay"], ready["prepared"])
                self.refused(joined, peer, other, 1041)
                self.refused(joined, peer, ["StartModel", *answer[1:5]], 1041)
                noted = self.lose_receipt(joined, peer, end, "tail", 1042)
                self.assertEqual(noted[2][1][6:], ["tail", ["Ids", ["A", "C"]]])
                self.assertEqual(noted[4][3], claimed[4][3])
                self.refused(noted, peer, end, 1043)
                with self.assertRaisesRegex(ValueError, "no open partial"):
                    worker.locate(**dict(self.snapshot(noted, 1044), limit=self.limit))
                self.assertEqual((self.handler.served, helpers.read(self.log)), (2, saved["records"]))

    def test_release_explains_the_balance_only_while_the_job_is_released(self):
        for variant, limit in ((Suffix, 2), (WithUnit, 3)):
            self.controller = variant(A, CUTOFF)
            self.limit = limit
            partial, answer, end, p = self.interrupt()
            self.assertEqual(worker.recover(**p)["relay"], p["prepared"])
            held, closed, _ = self.release(partial, answer, B)
            late = self.lose_receipt(closed, B, end, "tail", 1042)
            for state in (partial, held, closed, late):
                data = dict(self.read_flat(state, "runner", "owner-read", 1043), limit=limit)
                if state in (partial, held):
                    with self.assertRaises(ValueError):
                        worker.release(**data)
                    continue
                observed = fresh(data, worker.__name__)
                self.assertEqual(observed, dict(status="Released", key=p["key"], event=answer[2], report="loss",
                                                decision="decision", remaining=limit - 2,
                                                reason="Exhausted" if limit == 2 else "UnitLeft"))
                for i, bad in ((1, 2.0), (2, 5 - limit), (3, "Unknown")):
                    changed = deepcopy(data)
                    changed["receipt"]["details"][2][i] = bad
                    with self.assertRaises(ValueError):
                        worker.release(**changed)
            broken = deepcopy(closed)
            broken[4][3][3] = ["other", "last"]
            for state, at in ((broken, 1041), (closed, 1040)):
                self.assertEqual(self.snapshot(state, at)["receipt"]["details"][2], [])
            wake = ["ResumeModel", *closed[2][1:]]
            if limit == 2:
                self.refused(late, "agent", wake, 999999)
            else:
                awake = self.lose_receipt(late, "agent", wake, "third", 1044)
                with self.assertRaises(ValueError):
                    worker.release(**self.read_flat(awake, "runner", "owner-read", 1045), limit=limit)
                self.assertEqual(awake[4][3], partial[4][3])
            self.assertEqual(self.handler.served, 2)

    def test_delayed_original_and_copy_cross_noreply_and_owner_release(self):
        for variant, limit in ((Suffix, 2), (WithUnit, 3)):
            self.controller, self.limit = variant(A, CUTOFF), limit
            self.race_orders()

    def race_orders(self):
        counts = dict(Direct=0, Applied=0, Superseded=0)
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            partial, answer, end, p = self.interrupt(old, peer, compact)
            relay = fresh(p, worker.__name__)["relay"]
            original = self.prepare(peer, end, "tail")
            self.assertEqual(relay, original)
            loss = ["ReportModel", *answer[1:6], ["NoReply"]]
            close = ["SupersedeModel", *answer[1:4], answer[4][0], answer[5], "loss", "owner"]
            for order in permutations(("original", "relay", "loss", "decision")):
                state, block = partial, None
                for at, item in enumerate(order, 1040):
                    if item == "loss":
                        _, state, _, _ = self.issue(state, peer, loss, item, at)
                    elif item == "decision":
                        _, state, _, _ = self.issue(state, "owner", close, item, at)
                    else:
                        deploy = json.loads(original if item == "original" else relay)
                        if block is not None:
                            # Re-execute on a copy. This is not a second inclusion of that ID.
                            self.refused(state, deploy["signer"], end, at)
                        else:
                            state, block = Queue(self).submit(state, deploy["signer"], end, deploy["deploy"],
                                                              deploy["term"], at, "block-only")
                    self.assertEqual(state[4][3], partial[4][3])
                with self.assertRaisesRegex(ValueError, "no open partial"):
                    worker.recover(**dict(p, **self.snapshot(state, 1044)))
                self.assertEqual(state[4][0], partial[4][0] + 1)
                head = self.history(state, [], "head", 1045)
                _, capture = self.apply(state, old, ["ModelCapture", "last"], "read-prefix", 1046)
                arrival = min(order.index("original"), order.index("relay"))
                if arrival < order.index("loss"):
                    outcome = "Direct"
                    target = model_flat.recover(**head, records=p["records"][1:], limit=self.limit)["earlier"]
                else:
                    proof = model_delayed_answer_worker.recover(**self.evidence(state), records=p["records"])
                    target = proof["second"]["earlier"]
                    outcome = "Superseded" if order.index("loss") < order.index("decision") < arrival else "Applied"
                    self.assertEqual(proof["status"], outcome)
                    self.assertEqual(proof["second"]["writer"], "loss")
                    if outcome == "Superseded":
                        self.assertEqual(proof["late"], ["tail", 1040 + arrival, peer, answer])
                        self.assertEqual(proof["offer"], [])
                        self.assertEqual(state[0][3], partial[0][3])
                        self.assertEqual(state[2][0], "Released")
                if outcome != "Superseded":
                    offer = model_flat.pack(state[2][1])
                    self.assertEqual(offer[6:], ["tail", ["Ids", ["A", "C"]]])
                    self.assertEqual(state[0][3], ["Past", ["Add", ["Did", "open_tasks", offer[-1]], partial[0][3][1]]])
                    sent = self.lose_receipt(state, "helper", ["Start", offer], "delivery", 1048)
                    self.refused(sent, peer, end, 1049)
                earlier = self.history(state, target, "previous", 1047)
                checked = model_capture_worker.check_upload(
                    head, earlier, old, CUTOFF, A, capture, "read-prefix", URI,
                    {"prefix": p["inclusion"], "tail": block}, limit=self.limit)
                self.assertEqual(checked, ["prefix", "tail"])
                counts[outcome] += 1
            self.assertEqual((self.handler.served, helpers.read(self.log)), (2, p["records"]))
        self.assertEqual(counts, dict(Direct=64, Applied=24, Superseded=8))

    def test_delayed_suffix_after_the_successors_delivery_start(self):
        self.controller, self.limit = WithUnit(A, CUTOFF), 3
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            partial, answer, end, p = self.interrupt(old, peer, compact)
            relay = json.loads(fresh(p, worker.__name__)["relay"])
            _, closed, _ = self.release(partial, answer, peer)
            wake = model_reopen_worker.recover(**self.evidence(closed))["proposal"]
            asked = self.lose_receipt(closed, "agent", wake, "third-step", 1043)
            grant, _, third = self.exchange(asked, peer, "third", 1048, 200)
            noted = self.lose_receipt(grant, peer, third, "applied", 1052)
            offer = model_flat.pack(noted[2][1])
            sent = self.lose_receipt(noted, "helper", ["Start", offer], "delivery", 1056)
            final, block = Queue(self).submit(sent, relay["signer"], end, relay["deploy"], relay["term"],
                                               1057, "block-only")
            self.assertEqual(final[:4], sent[:4])
            self.assertEqual(final[4][3], sent[4][3])
            self.refused(final, peer, end, 1058)
            history = self.evidence(final, successor=True)
            records = helpers.read(self.log)
            self.assertEqual((self.handler.served, records[:2]), (3, p["records"]))
            proof = model_reopen_worker.recover(**history, successor=self.history(final, [], "third-read", 1079),
                                                 records=records)
            self.assertEqual(proof["late"], ["tail", 1057, peer, answer])
            self.assertEqual(proof["successor"]["note"], "applied")
            self.assertEqual(proof["successor"]["delivery"], ["helper", "delivery", 1056])
            _, capture = self.apply(final, old, ["ModelCapture", "last"], "prefix-read", 1082)
            data = dict(**history, capture=capture, read="prefix-read", uri=URI,
                        inclusions={"prefix": p["inclusion"], "tail": block})
            self.assertEqual(fresh(data, model_capture_worker.__name__), ["prefix", "tail"])
            with self.assertRaises(ValueError):
                model_capture_worker.check_upload(**dict(data, limit=2))

    def test_no_new_relay_after_the_claim_has_changed(self):
        partial, answer, end, p = self.interrupt()
        held, closed, _ = self.release(partial, answer, B)
        for state in (held, closed):
            with self.assertRaisesRegex(ValueError, "no open partial"):
                worker.recover(**dict(p, **self.snapshot(state, 1042)))
            self.refused(state, B, ["StartModel", *answer[1:5]], 1042)
        self.assertEqual(self.handler.served, 2)

    def test_only_the_runner_projection_changes(self):
        for variant, old, preferred in product((Suffix, WithUnit), (A, B), ("Either", A, B)):
            model = variant(old, CUTOFF)
            source = model.install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertEqual(source.count("@decisions <<- cell & @index <<- archive"), 1)
            self.assertEqual(source.count("readProgress!("), 1)
            self.assertIn('["Partial", record, index.nth(2).get(["Prefix", start])]', source)
            self.assertIn(f'out!([job, 2, {model.controller.limit}, "Exhausted"])', source)
            previous = model_capture.Capture.install(model, self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(source.split('["ModelCapture", start]] =>')[1],
                             previous.split('["ModelCapture", start]] =>')[1])
            with self.assertRaises(ValueError):
                check_replies.check(source.replace('else { out!([job, 2,', 'else { out!([]) | out!([job, 2,'))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_mork_requires_the_logged_bytes_final_prefix_and_ready_original(self):
        cases, atoms = [], {}

        def atom(value):
            return atoms.setdefault(value, f"bytes{len(atoms)}")

        def logged(name, row, *body):
            request = base64.b64decode(row["body"])
            meta = json.loads(request)["metadata"]
            return (name, meta["assignment"][2][0], row["request_deploy_id"], meta["start"],
                    atom(request), str(row["status"]), *map(atom, body))

        for variant, (old, peer), compact in product((Suffix, WithUnit), permutations((A, B)), (False, True)):
            self.controller = variant(old, CUTOFF)
            self.limit = self.controller.controller.limit
            _, _, _, p = self.interrupt(old, peer, compact)
            read, height, (_, snapshot, (writer, _, client, begin)) = p["receipt"]["details"]
            shared = dict(p["receipt"], details=[read, height, snapshot])
            first, second, _ = model_saved_answer.evidence(shared, p["run"], read, old, CUTOFF, A,
                                                            p["key"], None, limit=self.limit)
            refused, success = p["records"]
            body = base64.b64decode(success["response_body"])
            cut = body.index(b"fixture.") + len(b"fixture.") + len(second["key"][1]) + 96
            prefix = bytes.fromhex(begin[-1][2]) + begin[-1][3].encode() + bytes.fromhex(begin[-1][4])
            deploy = json.loads(p["prepared"])
            _, end = worker.saved_end(p["prepared"], self.run_id, URI, peer)
            block = p["inclusion"]["views"]["observer"]
            signer, = (role for role, key in model_clients.KEYS.items() if key == block["signer"])
            term = model_counted.command_term(self.run_id, URI, begin)
            facts = [
                ("Retires", old),
                (first["status"], first["client"], first["event"], *first["key"], first["writer"], first["repair"],
                 str(first["spent"]), str(first["cap"]), atom(bytes.fromhex(first["request_body"])),
                 atom(bytes.fromhex(first["report"][2][2]))),
                logged("Logged", refused, base64.b64decode(refused["response_body"])),
                ("Prior", *second["key"], *second["prior"][1][0], second["prior"][1][1]),
                ("Debit", second["event"], *second["key"], str(second["spent"]), str(second["cap"])),
                (second["status"], second["client"], second["event"], *second["key"], second["repair"],
                 second["recipe"], str(second["number"]), atom(bytes.fromhex(second["request_body"]))),
                logged("Response", success, body[:cut], body[cut:]),
                ("StoredPrefix", client, *begin[2:4], begin[5], *begin[4], str(begin[1][1]), atom(prefix), writer,
                 atom(activation_race.digest(term))),
                ("Finalized", signer, block["deploy"], atom(block["term_sha256"])),
                ("EndBody", deploy["signer"], *end[2:4], end[5], *end[4], str(end[1][1]), end[6],
                 atom(bytes.fromhex(end[7])), deploy["deploy"]),
                ("Publication", p["submission"]["ready"], "Ready"),
            ]
            cases.append((facts, ("Relay", json.loads(worker.recover(**p)["relay"])["deploy"])))
            cases.extend(broken_relay_evidence(facts))
            for state in (PENDING, EXPIRED):
                cases.append(([*facts[:-1], ("Publication", "tail", state)], None))
            # A second finalized submission had the same signer and term.
            # Only the stored writer can join to the two candidate suffixes.
            stored, finalized, original, ready = facts[-4:]
            rival = [("Finalized", signer, "other", finalized[-1]),
                     (*original[:-3], "other", original[-2], "rival"), ("Publication", "rival", "Ready")]
            alternate = (*stored[:-2], "other", stored[-1])
            for pair in ([*facts[-3:], *rival], [*rival, *facts[-3:]]):
                cases.append(([*facts[:-3], *pair], ("Relay", "tail")))
                cases.append(([*facts[:-4], alternate, *pair], ("Relay", "rival")))
                cases.append(([*facts[:-4], *pair], None))
            cases.append(([*facts[:-3], original, ready, *rival], None))
            cases.append(([*facts[:-3], finalized, *rival], None))
            cases.append(([*facts[:-3], finalized, original, *rival], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_suffix.mm2", cases)
        self.assertEqual(counts, dict(Relay=40, withheld=8 * (sum(map(len, facts)) + 7)))
