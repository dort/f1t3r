"""A fresh model claim after Pause, with the primary helper queue still stopped."""
from copy import deepcopy
import base64
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, helpers, model_claim, model_clients, model_counted,
               model_flat, model_fresh_claim as reader, model_transcript_worker)
from .test_model_claim import claim_orders
from .test_model_fresh_reply import FreshScenario
from .test_model_refusal import ERROR
from .test_model_return import URI, broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


class InterruptedClaim(FreshScenario):
    controller = reader.FreshClaim(A, 2000)
    query = ["ModelClaim", "question", "claim", "buffer", "rest"]

    def interrupt_fresh(self, config=(A, A, False), *, accepted=False, decision="decision", refusal=False):
        waiting, data, log = self.fresh_question(config, decision=decision)
        client = config[1]
        live = model_flat.live_start(self.client_read(waiting, client, "before-fresh", 1120))
        start = next(live)
        claimed, won = self.issue_fresh(data, waiting, client, start, "claim", 1121, verdict=accepted)
        self.assertEqual(claimed[4][:3], waiting[4][:3])
        self.assertEqual(claimed[4][3], ["fresh", 1, 2, ["question", "claim"], []])
        self.assertEqual(claimed[5], waiting[5])
        self.assertEqual(claimed[0], waiting[0])
        block = data["latest"]["inclusions"]["claim"]
        self.assertTrue(all("receipts" not in view for view in block["views"].values()))
        if accepted:
            current = self.client_read(claimed, client, "confirm-fresh", 1122)
            request = live.send(("claim", won, current))
            with self.assertRaises(StopIteration):
                next(live)
            # The fake handler increments served and flushes its row before sending the status.
            self.handler.status = 402 if refusal else 200
            response = ERROR if refusal else model_transcript_worker.response("claim")
            with patch.object(self.handler, "send_response", side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
        else:
            self.assertIsNone(won)
            term = model_counted.command_term(self.run_id, URI, start)
            with self.assertRaisesRegex(ValueError, "missing receipt"):
                activation_race.agreed(block, model_clients.KEYS[client], term, self.run_id)
        live.close()
        for role in (A, B):
            restarted = self.client_read(claimed, role, "restart-" + role, 1123)
            with self.assertRaises(ValueError):
                next(model_flat.live_start(restarted))
            self.refused(claimed, role, start, 1124)
        self.refused(claimed, "agent", ["Step"], 1124)
        self.refused(claimed, "owner", ["Rollback", claimed[1][1]], 1124)
        self.assertTrue(self.primary.stopped)
        self.assertEqual(self.primary.accepted, [])
        self.assertEqual(self.alternate.accepted, [("helper", w) for w in ("pause", "new-send", "rest")])

        targets = [data[k]["target"] for k in ("original", "reply")]
        self.observe_pair(claimed, data, targets, 1125)
        same, result = self.submit(claimed, "runner", self.query, "live", 1127)
        self.assertEqual(same, claimed)
        data["latest"].update(read="live", target=self.query[1:3], result=result)
        for view in result["views"].values():
            self.assertEqual(view["receipts"][0]["details"][1][:4], ["Unreported", 1127, 3, ["next", "model"]])
        records = helpers.read(self.log)
        self.assertEqual((self.handler.served, len(records)), (3 + accepted, 3 + accepted))
        self.assertEqual([r["request_deploy_id"] for r in records[2:]], ["next"] + ["question"] * accepted)
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        data["provider"] = [[at, row] for at, row in zip((88, 178), records[2:])]
        return data, claimed


class ClaimTests(InterruptedClaim, unittest.TestCase):
    def test_same_claim_after_lost_verdict_or_lost_reply(self):
        for config in claim_orders():
            with self.subTest(config=config):
                before, left = self.interrupt_fresh(config)
                after, right = self.interrupt_fresh(config, accepted=True)
                self.assertEqual(left, right)
                for key in ("original", "reply", "latest", "destination", "outage"):
                    self.assertEqual(before[key], after[key])
                unknown = fresh(before, reader.__name__)
                known = fresh(after, reader.__name__)
                self.assertEqual((known["provider"], unknown["provider"]), ("During", "Unknown"))
                self.assertEqual(dict(known, provider="Unknown", provider_status=None), unknown)
                self.assertEqual(unknown["prior"]["targets"], [[2, "second", "next-start"], [3, "next", "model"]])
                self.assertEqual(unknown["key"], ["question", "claim"])
                self.assertEqual((unknown["status"], unknown["spent"], unknown["client"]),
                                 ("Unreported", 1, config[1]))
                self.assertEqual(unknown["writers"], ["rest", "fresh", "question", "claim"])
                self.assertEqual(unknown["timing"], ["During"] * 4)
                self.assertFalse({"command", "offer", "relay", "request", "request_body"} & known.keys())
                # Removing a real acceptance from the monitor cannot turn it into a known miss.
                after["provider"].pop()
                self.assertEqual(reader.recover(**after), unknown)

    def test_pinned_read_without_any_note_and_after_answer(self):
        data, claimed = self.interrupt_fresh(accepted=True)
        _, ordinary = self.apply(claimed, "runner", self.query[:2], "plain", 1128)
        partial = [*claimed[:5], {}, claimed[-1]]
        for state in (claimed, partial):
            same, pinned = self.apply(state, "runner", self.query, "pin", 1128)
            self.assertEqual(same, state)
            self.assertEqual(pinned["details"][1], ordinary["details"][1])
            self.assertEqual(model_claim.recover(pinned, self.run_id, "pin", "question")["key"], self.query[1:3])
            for i in range(1, len(self.query)):
                wrong = self.query.copy()
                wrong[i] = "elsewhere"
                _, empty = self.apply(state, "runner", wrong, "miss", 1128)
                self.assertEqual(empty["details"], ["miss", []])
        for role in ("helper", "owner", A, B, "agent"):
            self.refused(claimed, role, self.query, 1128)
        _, missing = self.apply(claimed, "runner", ["DeliveryStatus", [4, "question", "claim"]], "none", 1128)
        self.assertEqual(missing["details"], ["none", []])
        # Separate controls from the same state. Supply the logged bytes
        # to the original winner or record NoReply, without a new call.
        current = self.read_flat(claimed, A, "at-return", 1128)
        row = data["provider"][-1][1]
        answer = model_flat.answer(**current, client=A, status=200, data=base64.b64decode(row["response_body"]))
        noted, result = self.apply(claimed, A, answer, "noted", 1129)
        self.assertEqual(result["kind"], "Note")
        _, stale = self.apply(noted, "runner", self.query, "stale", 1130)
        self.assertEqual(stale["details"], ["stale", []])
        self.assertEqual(self.observe(noted, 1130, step="question")["receipt"]["details"][1][0], "Recorded")
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        held, result = self.apply(claimed, A, report, "missing", 1129)
        self.assertEqual(result["kind"], "ModelReported")
        self.assertEqual(held[0], claimed[0])
        _, stale = self.apply(held, "runner", self.query, "stale", 1130)
        self.assertEqual(stale["details"], ["stale", []])
        saved = model_claim.recover(**self.observe(held, 1130, step="question"))
        self.assertEqual((saved["status"], saved["key"], saved["spent"]), ("NoReply", self.query[1:3], 1))
        self.refused(held, A, answer, 1131)
        self.refused(held, "agent", ["ResumeModel", "fresh", "question", "claim", "missing"], 1200)
        self.assertEqual(self.handler.served, 4)

    def test_two_start_ids_with_the_same_signer_term_and_block(self):
        waiting, _, _ = self.fresh_question((A, A, False))
        session = model_flat.live_start(self.client_read(waiting, A, "before-fresh", 1120))
        start = next(session)
        session.close()
        for first, second in (("claim", "other"), ("other", "claim")):
            claimed, won = self.submit(waiting, A, start, first, 1121, "block-only")
            same, lost = self.submit(claimed, A, start, second, 1121, "block-only")
            self.assertEqual(same, claimed)
            for node, view in won["views"].items():
                self.assertEqual(view["deploy"], first)
                self.assertEqual(dict(view, deploy=second), lost["views"][node])
            self.assertTrue(all("receipts" not in v for v in won["views"].values()))
            discovery = self.observe(claimed, 1123, step="question")
            proof = model_claim.recover(**discovery)
            self.assertEqual(proof["key"], ["question", first])
            for candidate, expected in ((first, discovery["receipt"]["details"][1]), (second, [])):
                cmd = ["ModelClaim", "question", candidate, "buffer", "rest"]
                _, pinned = self.apply(claimed, "runner", cmd, "pin", 1123)
                self.assertEqual(pinned["details"], ["pin", expected])
        self.assertEqual(self.handler.served, 3)

    def test_rendered_guard_has_one_reply_and_no_archive_walk(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        body = source.split("contract readFresh(")[1].split("contract entry(")[0]
        self.assertNotIn("lookupNote!", body)
        success = 'out!(["Unreported", height, count, [old, prior], debit, record])'
        self.assertEqual(body.count(success), 1)
        with self.assertRaises(ValueError):
            check_replies.check(source.replace(success, "Nil"))

    def test_crossed_or_missing_runner_evidence_cannot_name_the_claim(self):
        data, _ = self.interrupt_fresh(accepted=True)
        for key, target in (("original", []), ("reply", []), ("latest", []),
                            ("latest", ["next", "claim"]), ("latest", ["question", "model"])):
            with self.subTest(key=key, target=target), self.assertRaises(ValueError):
                reader.recover(**dict(data, **{key: dict(data[key], target=target)}))
        for writer in data["latest"]["inclusions"]:
            for field in ("signer", "term_sha256", "state", "block"):
                changed = deepcopy(data)
                for view in changed["latest"]["inclusions"][writer]["views"].values():
                    view[field] = "other"
                with self.subTest(writer=writer, field=field), self.assertRaises(ValueError):
                    reader.recover(**changed)
        for path, value in (((2,), 4), ((3, 1), "start"), ((4, 1), True), ((4, 3, 1), "model"),
                            ((5, 0, 2, 1), "other"), ((5, 0, 2, 2), 1128)):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1]
                for index in path[:-1]:
                    part = part[index]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                reader.recover(**changed)
        other, _ = self.interrupt_fresh(accepted=True, decision="different")
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            reader.recover(**dict(data, latest=other["latest"], provider=other["provider"]))
        for view in data["latest"]["result"]["views"].values():
            view["receipts"] = []
        with self.assertRaisesRegex(ValueError, "all four reads empty"):
            reader.recover(**data)

    def test_only_the_exact_independent_exchange_counts(self):
        data, _ = self.interrupt_fresh(accepted=True)
        old, (at, row) = data["provider"]
        for field in ("request_deploy_id", "attempt", "session", "path", "status", "has_authorization",
                      "body", "response_body"):
            wrong = dict(row, **{field: "other"})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "unrelated fresh exchange"):
                reader.recover(**dict(data, provider=[old, [at, wrong]]))
        for extra in ([[at, old[1]]], [[at, row]] * 2, [[174, row]], [[True, row]]):
            with self.assertRaises(ValueError):
                reader.recover(**dict(data, provider=[old, *extra]))
        with self.assertRaises(ValueError):
            reader.recover(**dict(data, destination=data["destination"] * 2))
        for back, start, provider in ((170, "After", "After"), (175, "Uncertain", "After"),
                                      (178, "During", "After"), (179, "During", "During")):
            proof = reader.recover(**dict(data, outage=dict(data["outage"], restored=back)))
            self.assertEqual((proof["timing"][-1], proof["provider"]), (start, provider))

    @staticmethod
    def facts(data):
        proof = reader.recover(**data)
        prior = proof["prior"]
        _, old, first = prior["targets"][1]
        buffer, sent, follow = prior["buffer"], prior["phase"][1], prior["following"][-2]
        pause, event, step, start = proof["writers"]
        client, times = proof["client"], proof["timing"]
        prefix = "During" if prior["timing"] == ["During"] * 12 else "Outside"
        receipt, = data["latest"]["result"]["views"]["observer"]["receipts"]
        status, _, _, head, debit, _ = receipt["details"][1]
        source, spent, cap, grant, _ = debit
        facts = [(prefix, "Continued", buffer, old, first, sent, follow),
                 (prior["provider"], "Provider", data["provider"][0][1]["request_deploy_id"], first),
                 (prior["destination"], "Received", buffer, old, sent),
                 (times[0], "helper", "Pause", follow, pause),
                 (times[1], "agent", "Hear", event, "query-send"),
                 (times[2], "agent", "Step", event, step),
                 (times[3], client, "StartModel", step, start),
                 ("Pinned", data["buffer"], proof["pause"][1], *data["latest"]["target"]),
                 ("Head", *head, proof["event"], step),
                 ("Spend", source, *grant, str(spent), str(cap)),
                 ("Live", client, proof["event"], *proof["key"], status)]
        if len(data["provider"]) == 2:
            facts.append((proof["provider"], "Provider", data["provider"][1][1]["request_deploy_id"], start))
        return facts

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the live claim comparison")
    def test_mm2_holds_both_claims_even_with_provider_evidence(self):
        cases = []
        hold = ("HoldDuring", "buffer", "rest", "fresh", "question", "claim")
        for config in claim_orders():
            for accepted in (False, True):
                data, _ = self.interrupt_fresh(config, accepted=accepted)
                facts = self.facts(data)
                cases.append((facts, hold))
                core = facts[:-1] if accepted else facts
                extra = facts[len(core):]
                cases.extend((broken + extra, None) for broken, _ in broken_relay_evidence(core))
                for back in (107, 140, 170, 175):
                    shortened = dict(data, outage=dict(data["outage"], restored=back))
                    cases.append((self.facts(shortened), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_claim.mm2", cases)
        self.assertEqual(counts, dict(HoldDuring=12, withheld=12 * (sum(map(len, core)) + 4)))
