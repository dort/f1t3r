"""Lose the original model client before its saved reply reaches the repaired tool."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (activation_race, helpers, model_body, model_claim, model_counted, model_delivery_status as status,
               model_flat, model_fresh_claim as claim, model_fresh_relay as relay, model_fresh_reply as delivered)
from .test_model_claim import claim_orders
from .test_model_fresh_reply import FreshScenario
from .test_model_return import EXPIRED, PENDING, URI, broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


RETURN = "fresh-note"


class RelayScenario(FreshScenario):
    controller = claim.FreshClaim(A, 2000)

    def stop(self, config=(A, A, False), compact=False):
        waiting, data, log = self.fresh_question(config)
        client = config[1]
        with TemporaryDirectory() as root:
            live = model_flat.live_start(self.client_read(waiting, client, "before-fresh", 1120))
            state, won = self.issue_fresh(data, waiting, client, next(live), "claim", 1121, verdict=True)
            current = self.client_read(state, client, "confirm-fresh", 1122)
            request = live.send(("claim", won, current))
            live.close()
            response = model_body.response_bytes(model_body.reports("claim")[int(compact)])
            code, body = helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
            answer = model_flat.answer(**self.read_flat(state, client, "at-return", 1123),
                                       client=client, status=code, data=body)
            saved = Path(root) / "client"
            term = model_counted.command_term(self.run_id, URI, answer)
            saved.write_bytes(encode(dict(signer=client, deploy=RETURN, term=term)))
            copy = saved.read_bytes().decode()
            delayed = encode(dict(signer=client, deploy="delayed", term=term)).decode()
        self.assertFalse(saved.exists())
        targets = [data[k]["target"] for k in ("original", "reply")]
        self.observe_pair(state, data, targets, 1124)
        query = ["ModelClaim", "question", "claim", "buffer", "rest"]
        same, result = self.submit(state, "runner", query, "live", 1126)
        self.assertEqual(same, state)
        data["latest"].update(read="live", target=query[1:3], result=result)
        rows = helpers.read(self.log)
        self.assertEqual((self.handler.served, len(rows)), (4, 4))
        data["provider"] = [[88, rows[2]], [178, rows[3]]]
        return state, log, delayed, dict(snapshot=data, prepared=copy, submission={"ready": RETURN})

    def decode(self, original):
        """The simulated queue can read only the preserved fixture text."""
        item = json.loads(original)
        (run, cmd), _ = json.JSONDecoder().raw_decode(item["term"].split("entry!(", 1)[1])
        self.assertEqual(run, self.run_id)
        self.assertEqual(item["term"], model_counted.command_term(run, URI, cmd))
        return item["signer"], cmd, item["deploy"]


class RelayTests(RelayScenario, unittest.TestCase):
    def test_only_the_original_ready_copy_and_exact_exchange_qualify(self):
        for compact in (False, True):
            _, _, _, data = self.stop(compact=compact)
            _, answer, _ = self.decode(data["prepared"])
            snap = data["snapshot"]
            held = claim.recover(**snap)
            self.assertEqual(held["provider"], "During")
            for change in (dict(prepared=None, submission=None), dict(submission=None)):
                self.assertEqual(fresh(dict(data, **change), relay.__name__), held)
            for state in (PENDING, EXPIRED):
                submission = dict(deploy=RETURN, views={name: dict(deploy=RETURN, state=state)
                                                        for name in activation_race.READERS})
                proof = fresh(dict(data, submission=submission), relay.__name__)
                self.assertEqual(proof, dict(held, submission=dict(deploy=RETURN, state=state)))
            no_log = dict(snap, provider=snap["provider"][:1])
            self.assertEqual(fresh(dict(data, snapshot=no_log), relay.__name__), dict(held, provider="Unknown", provider_status=None))
            original = json.loads(data["prepared"])
            other = model_body.reports("claim")[int(not compact)]
            term = model_counted.command_term(self.run_id, URI, [*answer[:-1], other])
            for change in (dict(signer=B), dict(term=term), dict(term=original["term"] + " ")):
                with self.assertRaisesRegex(ValueError, "different saved return"):
                    relay.recover(**dict(data, prepared=encode(dict(original, **change)).decode()))
            with self.assertRaises(ValueError):
                relay.recover(**dict(data, submission={"ready": "other"}))
            with self.assertRaises(ValueError):
                relay.recover(**dict(data, prepared=None))
            for writer in ("live", "claim", "rest", "buffer", "refusal", "local-104", "local-84",
                           "new-note", "decision"):
                reused = encode(dict(original, deploy=writer)).decode()
                with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "reused|repeated"):
                    relay.recover(snap, reused, {"ready": writer})
            self.assertEqual(self.handler.served, 4)

    def test_note_lost_with_another_submission_in_either_order(self):
        for config, compact, first in product(claim_orders(), (False, True), (RETURN, "delayed")):
            with self.subTest(config=config, first=first, compact=compact):
                self.finish(config, compact, first)

    def finish(self, config, compact, first):
        state, log, delayed, data = self.stop(config, compact)
        before = fresh(data, relay.__name__)
        self.assertEqual(before["relay"], data["prepared"])
        copies = [before["relay"], delayed]
        if first != RETURN:
            copies.reverse()
        client, answer, writer = self.decode(copies[0])
        self.assertEqual((client, writer), (config[1], first))
        self.refused(state, B if client == A else A, answer, 1127)
        # The live snapshot predates both submissions. Either ID can settle first.
        payload = deepcopy(data["snapshot"])
        offered, _ = self.issue_fresh(payload, state, client, answer, writer, 1128)
        role, command, second = self.decode(copies[1])
        same, ignored = self.submit(offered, role, command, second, 1128, "block-only")
        self.assertEqual(same, offered)
        won = payload["latest"]["inclusions"][first]
        for node, view in won["views"].items():
            self.assertNotIn("receipts", view)
            self.assertEqual(dict(view, deploy=second), ignored["views"][node])
        target = [4, *before["key"]]
        lookup = self.read_status(offered, 1129, target)
        receipt = status.observation(lookup["result"], self.run_id, URI, lookup["read"], target, "DeliveryStatus")
        exchange = payload["provider"][-1][1]
        proof = status.check_status(receipt, self.run_id, URI, lookup["read"], target, None, None,
                                    records=[exchange])
        self.assertEqual((proof["phase"], proof["note"], proof["value"]),
                         (["Offered"], first, ["Ids", ["A", "C"]]))
        self.assertEqual(offered[4][0], 4)
        self.assertEqual(offered[0][3][1], ["Add", ["Did", "open_tasks", proof["value"]], state[0][3][1]])
        offer = receipt["details"][1][4][1][4]
        sent, verdict = self.issue_fresh(payload, offered, "helper", ["Start", offer],
                                         "sent", 1130, verdict=True)
        self.assertEqual((verdict["kind"], verdict["details"]), ("Started", ["sent"]))
        helpers.append(log, ["Accepted", self.run_id, offer, "sent"])
        self.assertTrue(self.primary.stopped)
        self.assertEqual(self.primary.accepted, [])
        self.assertEqual(self.alternate.accepted[-1], ("helper", "sent"))
        self.observe_pair(sent, payload, before["prior"]["targets"], 1131)
        last = self.read_status(sent, 1133, target)
        payload["latest"].update({k: last[k] for k in ("read", "target", "result")})
        rows = helpers.read(log)
        self.assertEqual((self.handler.served, len(helpers.read(self.log)), len(rows)), (4, 4, 3))
        payload["destination"].append([197, rows[-1]])
        final = fresh(payload, delivered.__name__)
        self.assertEqual(final["writers"], [*before["writers"], first, "sent"])
        self.assertEqual((final["timing"], final["provider"], final["destination"]),
                         (["During"] * 6, "During", "During"))
        self.assertEqual(final["target"], target)
        self.assertEqual(final["prior"], before["prior"])
        self.assertEqual(final["value"], ["Ids", ["A", "C"]])
        blocks = payload["latest"]["inclusions"]
        del blocks[first]
        blocks[second] = ignored
        times = payload["outage"]["observations"]
        times[second] = times.pop(first)
        with self.assertRaisesRegex(ValueError, "attributed submissions"):
            delivered.recover(**payload)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the saved return comparison")
    def test_mm2_requires_the_same_live_question_exchange_and_ready_copy(self):
        cases, atoms = [], {}

        def atom(data):
            return atoms.setdefault(data, f"bytes{len(atoms)}")

        for config in claim_orders():
            for compact in (False, True):
                _, _, _, data = self.stop(config, compact)
                snap = data["snapshot"]
                proof = claim.recover(**snap)
                view = snap["latest"]
                receipt, = view["result"]["views"]["observer"]["receipts"]
                current = model_claim.recover(receipt, self.run_id, view["read"], view["target"][0])
                _, _, _, head, debit, _ = receipt["details"][1]
                event, spent, cap, grant, _ = debit
                _, old, prior = proof["prior"]["targets"][1]
                pause = proof["pause"][1]
                row = snap["provider"][-1][1]
                raw = base64.b64decode(row["body"])
                meta = json.loads(raw)["metadata"]
                signer, cmd, writer = self.decode(data["prepared"])
                facts = [
                    ("Continued", proof["prior"]["buffer"], old, prior, pause),
                    ("Pinned", snap["buffer"], pause, *view["target"]),
                    ("Head", *head, event, grant[0]),
                    ("Spend", event, *grant, str(spent), str(cap)),
                    (current["status"], current["client"], current["event"], *current["key"], current["repair"],
                     current["recipe"], str(current["number"]), atom(bytes.fromhex(current["request_body"]))),
                    ("Logged", row["request_deploy_id"], meta["start"], meta["assignment"][2][0], atom(raw),
                     str(row["status"]), atom(base64.b64decode(row["response_body"]))),
                    ("Copy", signer, cmd[2], cmd[3], cmd[5], *cmd[4], str(cmd[1][1]),
                     atom(model_body.response_bytes(cmd[7])), writer),
                    ("Publication", data["submission"]["ready"], "Ready"),
                ]
                decision = relay.recover(**data)
                cases.append((facts, ("Relay", json.loads(decision["relay"])["deploy"])))
                cases.extend(broken_relay_evidence(facts))
                for inactive in (PENDING, EXPIRED):
                    cases.append(([*facts[:-1], ("Publication", writer, inactive)], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_relay.mm2", cases)
        self.assertEqual(counts, dict(Relay=12, withheld=12 * (sum(map(len, facts)) + 2)))
