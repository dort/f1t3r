"""A competing report and a saved answer for the same fresh Start. Offline only."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_claim, model_clients, model_delivery_status, model_flat,
               model_fresh_claim, model_fresh_outcome as outcome, model_fresh_relay, model_fresh_reply)
from .test_model_claim import claim_orders
from .test_model_fresh_claim import InterruptedClaim
from .test_model_fresh_relay import RelayScenario, RETURN
from .test_model_return import STEP, broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh
from .test_task_tool import SECOND


class OutcomeTests(RelayScenario, InterruptedClaim, unittest.TestCase):
    controller = outcome.FreshOutcome(A, 2000)

    def read_outcome(self, state, payload, height):
        self.observe_pair(state, payload, [payload[k]["target"] for k in ("original", "reply")], height)
        latest = payload["latest"]
        read = f"outcome-{height}"
        same, result = self.submit(state, "runner", ["ModelClaim", latest["target"][0]], read, height + 2)
        self.assertEqual(same, state)
        latest.update(read=read, result=result)

    def race(self, config=(A, A, False), compact=False, held=True):
        state, log, _, data = self.stop(config, compact)
        ready = model_fresh_relay.recover(**data)
        client, answer, writer = self.decode(ready["relay"])
        # Both submissions precede knowledge of either outcome. Inject a
        # contradictory statement by the same client, never a second call.
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        payload = data["snapshot"]
        first, name = (report, "missing") if held else (answer, writer)
        won, _ = self.issue_fresh(payload, state, client, first, name, 1128)
        self.assertEqual(won[4][0], 4)
        self.assertEqual(won[4][3], ["fresh", 1, 2, ["question", "claim"], []])
        if held:
            settled, _ = self.issue_fresh(payload, won, client, answer, writer, 1128)
            self.assertEqual(settled[:2], state[:2])
            self.assertEqual(settled[3:], won[3:])
            self.assertEqual(settled[2][:-1], won[2][:-1])
            self.assertEqual(settled[2][-1], [writer, 1128, answer[-1]])
            # These two writes share a block and observation interval.
            times = payload["outage"]["observations"]
            times[writer][1:] = times[name][1:]
            other = payload["latest"]["inclusions"][writer]
        else:
            settled, other = self.submit(won, client, report, "missing", 1128, "block-only")
            self.assertEqual(won, settled)
            self.assertEqual(settled[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], state[0][3][1]])
        for node, view in payload["latest"]["inclusions"][name]["views"].items():
            self.assertEqual(view["block"], other["views"][node]["block"])
            self.assertNotIn("receipts", view)
            self.assertNotIn("receipts", other["views"][node])
        self.read_outcome(settled, payload, 1129)
        return payload, settled, log, answer

    def test_both_orders_recover_exact_bytes_without_either_verdict(self):
        for config, compact, held in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, held=held):
                payload, state, log, answer = self.race(config, compact, held)
                proof = fresh(payload, outcome.__name__)
                self.assertEqual(proof["prior"]["targets"], [[2, "second", "next-start"], [3, "next", "model"]])
                self.assertEqual(proof["pause"], ["Pause", "rest", 1112])
                self.assertEqual((proof["key"], proof["client"], proof["spent"]), (["question", "claim"], config[1], 1))
                self.assertEqual(proof["writer"], "missing" if held else RETURN)
                self.assertEqual(proof["answer"], RETURN)
                self.assertEqual(proof["status"], "NoReply" if held else "Answered")
                self.assertEqual(proof["value"], None if held else ["Ids", ["A", "C"]])
                self.assertEqual(proof["provider"], "During")
                self.assertEqual(proof["timing"], ["During"] * (6 if held else 5))
                raw = bytes.fromhex(proof["response"])
                self.assertEqual(raw, model_body.response_bytes(answer[-1]))
                self.assertEqual(raw, base64.b64decode(helpers.read(self.log)[-1]["response_body"]))
                self.assertFalse({"command", "offer", "relay"} & proof.keys())
                # Both outcomes remain attributable without any fresh provider evidence.
                blind = dict(payload, provider=payload["provider"][:1])
                self.assertEqual(outcome.recover(**blind), dict(proof, provider="Unknown", provider_status=None))
                self.refused(state, config[1], answer, 1132)
                for role in (A, B):
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1132)))
                    self.refused(state, role, ["StartModel", *answer[1:5]], 1132)
                self.finish_delivery(payload, state, log, proof, answer)

    def finish_delivery(self, payload, state, log, proof, answer):
        offer = ["send.0", "fixture", "fresh", "question", answer[1], answer[4][0], RETURN, ["Ids", ["A", "C"]]]
        target = [4, *proof["key"]]
        lookup = self.read_status(state, 1133, target)
        if proof["status"] == "NoReply":
            for view in lookup["result"]["views"].values():
                self.assertEqual(view["receipts"][0]["details"], [lookup["read"], []])
            self.refused(state, "helper", ["Start", offer], 1134)
            self.assertEqual(helpers.read(log), [row for _, row in payload["destination"]])
        else:
            check = model_delivery_status.recover(**lookup)
            self.assertEqual((check["note"], check["phase"]), (RETURN, ["Offered"]))
            sent, verdict = self.issue_fresh(payload, state, "helper", ["Start", offer], "sent", 1134, verdict=True)
            self.assertEqual((verdict["kind"], verdict["details"]), ("Started", ["sent"]))
            helpers.append(log, ["Accepted", self.run_id, offer, "sent"])
            self.observe_pair(sent, payload, proof["prior"]["targets"], 1135)
            last = self.read_status(sent, 1137, target)
            payload["latest"].update({k: last[k] for k in ("read", "target", "result")})
            rows = helpers.read(log)
            self.assertEqual(len(rows), 3)
            payload["destination"].append([197, rows[-1]])
            final = fresh(payload, model_fresh_reply.__name__)
            self.assertEqual((final["destination"], final["value"]), ("During", proof["value"]))
            self.assertEqual(final["writers"], [*proof["writers"], "sent"])
        self.assertTrue(self.primary.stopped)
        self.assertEqual(self.primary.accepted, [])
        self.assertEqual(self.alternate.accepted.count(("helper", "sent")), int(proof["status"] == "Answered"))
        self.assertEqual(self.handler.served, 4)
        self.assertEqual([r["request_deploy_id"] for r in helpers.read(self.log)[2:]], ["next", "question"])

    def test_logged_refusal_cannot_corroborate_a_prepared_success(self):
        _, _, _, data = self.stop()
        refused, _ = self.interrupt_fresh(accepted=True, refusal=True)
        proof = model_fresh_claim.recover(**refused)
        self.assertEqual((proof["status"], proof["provider_status"]), ("Unreported", 402))
        with self.assertRaisesRegex(ValueError, "different saved return"):
            model_fresh_relay.recover(**dict(data, snapshot=refused))

    def test_no_copy_after_actual_connection_loss_preserves_the_hold(self):
        for refusal in (False, True):
            with self.subTest(refusal=refusal):
                self.check_reset(refusal)

    def check_reset(self, refusal):
        payload, live = self.interrupt_fresh(accepted=True, refusal=refusal)
        claim = fresh(payload, model_fresh_claim.__name__)
        self.assertEqual((claim["status"], claim["spent"], claim["provider"]), ("Unreported", 1, "During"))
        self.assertEqual(claim["provider_status"], 402 if refusal else 200)
        report = ["ReportModel", ["Number", 12], "fresh", "question", [live[1][1], "Compact1"], "claim", ["NoReply"]]
        held, _ = self.issue_fresh(payload, live, A, report, "missing", 1128)
        self.read_outcome(held, payload, 1129)
        proof = fresh(payload, outcome.__name__)
        self.assertEqual((proof["status"], proof["writer"], proof["spent"]), ("NoReply", "missing", 1))
        self.assertEqual((proof["answer"], proof["response"], proof["value"]), (None, None, None))
        self.assertEqual(proof["provider"], "During")
        self.assertEqual(proof["provider_status"], 402 if refusal else 200)
        payload["provider"].pop()
        self.assertEqual(outcome.recover(**payload), dict(proof, provider="Unknown", provider_status=None))
        self.check_hold(held)
        self.assertEqual(self.handler.served, 4)

    def check_hold(self, state):
        base = state[1][1]
        for role in (A, B):
            reading = self.read_flat(state, role, "restart-" + role, 1200)
            proof = fresh(dict(reading, limit=2), model_flat.__name__)
            self.assertEqual((proof["reason"], proof["remaining"], proof["command"]), ("NoReply", 1, []))
        self.refused(state, "agent", ["Step"], 1200)
        self.refused(state, "agent", ["ResumeModel", "fresh", "question", "claim", "missing"], 1200)
        self.refused(state, "helper", ["Answer", ["Number", 12], ["Define", base, state[1][2], SECOND]], 1200)
        self.refused(state, "owner", ["Decide", "draft", "check", "Replace"], 1200)
        self.refused(state, "owner", ["Rollback", base], 1200)

    def test_late_answer_requires_the_holder_version_and_whole_body_once(self):
        live, _, delayed, data = self.stop()
        client, answer, writer = self.decode(data["prepared"])
        held = self.lose_receipt(live, client, ["ReportModel", *answer[1:6], ["NoReply"]], "missing", 1128)
        self.refused(held, client, answer, 1127)
        for role in (B, "helper", "owner", "runner", "agent"):
            self.refused(held, role, answer, 1129)
        for i, value in enumerate((["Number", 10], "buffer", "next", [answer[4][0], "Spaced1"],
                                   "model", ["Rests"], model_body.reports("model")[0]), 1):
            changed = answer.copy()
            changed[i] = value
            self.refused(held, client, changed, 1129)
        self.refused(held, client, [*answer[:4], ["other", answer[4][1]], *answer[5:]], 1129)
        self.refused(held, client, [*answer[:-1], [*answer[-1][:-1], ""]], 1129)
        _, _, rival = self.decode(delayed)
        for first, second in ((writer, rival), (rival, writer)):
            after, _ = self.submit(held, client, answer, first, 1129, "block-only")
            same, _ = self.submit(after, client, answer, second, 1129, "block-only")
            self.assertEqual(same, after)
            self.refused(after, client, [*answer[:-1], model_body.reports("claim")[1]], 1130)
            self.check_hold(after)
            receipt = self.observe(after, 1201, step="question")["receipt"]
            self.assertEqual(receipt["details"][1][-1], [first, 1129, answer[-1]])
            for step in ("next", "second", "claim"):
                miss = self.observe(after, 1201, step=step)
                self.assertEqual(miss["receipt"]["details"][1], [])
        self.assertEqual(self.handler.served, 4)

    def test_a_second_debit_keeps_the_refusal_link_and_cannot_stand_in_for_the_fresh_claim(self):
        # The same installation can also see NoReply after a 402. Its
        # linked history is distinct from the first-debit recovery case.
        live, _, answer = self.exchange(self.resume(A, retire=True), B, "next-start", 1032, 200)
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        held = self.lose_receipt(live, B, report, "missing", 1034)
        saved = self.lose_receipt(held, B, answer, "late-copy", 1035)
        read = self.observe(saved, 1036, "second")
        receipt = read["receipt"]
        tag, writer, at, linked, late = receipt["details"][1]
        self.assertEqual((tag, writer, at, late), ("Held", "missing", 1034, ["late-copy", 1035, answer[-1]]))
        self.assertEqual(linked[0], "Linked")
        current = model_claim.recover(**dict(read, receipt=dict(receipt, details=[read["read"], linked])))
        self.assertEqual((current["spent"], current["status"], current["prior"][1][1]), (2, "NoReply", "refusal"))
        with self.assertRaises(ValueError):
            outcome.recorded(receipt, self.run_id, read["read"], "second")
        self.assertEqual(self.handler.served, 2)

    def test_the_held_reader_preserves_the_only_available_claim(self):
        # A two-debit ModelJob can answer by either Step. Once a
        # report is the job, even the underlying read is head-only.
        _, held, _, _ = self.race()
        live, _, answer = self.exchange(self.resume(A, retire=True), B, "next-start", 1032, 200)
        prior = self.observe(live, 1033, STEP)
        self.assertEqual(prior["receipt"]["details"][1][0], "Linked")
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        second = self.lose_receipt(live, B, report, "missing", 1034)
        for state in (held, second):
            current = state[4][1][0]
            for step in ("question", "next", "second", STEP, "claim"):
                plain = model_flat.pack(model_claim.snapshot(state[:-1], step, 1201))
                wrapped = self.observe(state, 1201, step)["receipt"]["details"][1]
                if step == current:
                    self.assertEqual((wrapped[0], wrapped[3]), ("Held", plain))
                else:
                    self.assertEqual((plain, wrapped), ([], []))

    def test_a_held_report_has_no_helper_claim_in_the_active_layout(self):
        _, state, _, _ = self.race()
        step = state[4][1][0]
        claims = state[4][2]
        self.assertNotIn("Send", claims)
        self.assertTrue(outcome.matches_hold(state, step))
        claims[step] = ["helper", "unexpected", 1130]
        self.assertFalse(outcome.matches_hold(state, step))
        # A ModelSends head ignores the older Step entry, even when both are present.
        claims["Send"] = []
        self.assertTrue(outcome.matches_hold(state, step))
        claims["Send"] = claims.pop(step)
        self.assertFalse(outcome.matches_hold(state, step))

    def test_held_job_must_match_the_immutable_report(self):
        _, state, _, answer = self.race()
        for field, value in ((1, "buffer"), (4, "different"), (5, 1127), (7, [B, 1118, "Compact1"])):
            changed = deepcopy(state)
            changed[2][field] = value
            miss = self.observe(changed, 1133, step="question")
            self.assertEqual(miss["receipt"]["details"][1], [])
        incorrect = deepcopy(state)
        incorrect[4][3] = ["fresh", 2, 2, ["question", "claim"], []]
        self.assertEqual(self.observe(incorrect, 1133, "question")["receipt"]["details"][1], [])
        # Remove the latest slot before a late return. Its writer can
        # still record the answer. Only the lookup by Step must wait.
        partial = deepcopy(state)
        partial[2][-1] = []
        del partial[5][4]
        self.assertIsNone(self.issue(partial, "runner", ["ModelClaim", "question"], "miss", 1133))
        saved, receipt = self.apply(partial, A, answer, RETURN, 1134)
        self.assertEqual(receipt["kind"], "LateAnswer")
        self.assertEqual(saved[3:], partial[3:])
        self.assertEqual(saved[:2], state[:2])
        self.assertIsNone(self.issue(saved, "runner", ["ModelClaim", "question"], "miss2", 1135))

    def test_crossed_claim_copy_or_block_cannot_attest_the_outcome(self):
        held, _, _, _ = self.race()
        note, _, _, _ = self.race(held=False)
        for data in (held, note):
            for key in ("original", "reply", "latest"):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    outcome.recover(**dict(data, **{key: dict(data[key], target=[])}))
            for writer in data["latest"]["inclusions"]:
                changed = deepcopy(data)
                for view in changed["latest"]["inclusions"][writer]["views"].values():
                    view["term_sha256"] = "other"
                with self.subTest(writer=writer), self.assertRaises(ValueError):
                    outcome.recover(**changed)
            for at in (174, 181):
                with self.assertRaises(ValueError):
                    outcome.recover(**dict(data, provider=[data["provider"][0], [at, data["provider"][1][1]]]))
            changed = deepcopy(data)
            row = changed["provider"][-1][1]
            other = model_body.response_bytes(model_body.reports("claim")[1])
            row["response_body"] = base64.b64encode(other).decode()
            with self.assertRaisesRegex(ValueError, "different fresh response"):
                outcome.recover(**changed)
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                del view["receipts"]
            with self.assertRaises(ValueError):
                outcome.recover(**changed)
        for path, value in (((1,), "other"), ((2,), True), ((3, 2), 5), ((3, 3, 1), "elsewhere"),
                            ((4,), []), ((4, 0), "missing"), ((4, 0), "new-note"), ((4, 1), 1127),
                            ((4, 1), 1132), ((4, 2), model_body.reports("claim")[1])):
            changed = deepcopy(held)
            for view in changed["latest"]["result"]["views"].values():
                item = view["receipts"][0]["details"][1]
                for i in path[:-1]:
                    item = item[i]
                item[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                outcome.recover(**changed)

    def test_rendered_late_path_never_waits_for_a_slot_or_invokes_the_tool(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        process = source.split("contract resolveStep(")[1].split("contract readOutcome(")[0]
        self.assertNotRegex(process, "archive|lookupNote|modelStep|invokeTask")
        self.assertEqual(process.count('signal == ["AnswerModel",'), 2)
        for call in ('saved!([identity, height, signal.nth(7)])', 'out!(["Held", report, lost, view, late])'):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the late answer comparison")
    def test_mm2_separates_a_note_from_the_same_saved_bytes_on_hold(self):
        atoms, cases = {}, []

        def atom(raw):
            return atoms.setdefault(raw, f"bytes{len(atoms)}")

        for config, compact, held in product(claim_orders(), (False, True), (False, True)):
            payload, _, _, answer = self.race(config, compact, held)
            verified = outcome.recover(**payload)
            latest = payload["latest"]
            receipt, = latest["result"]["views"]["observer"]["receipts"]
            current, fields, _, context, _, _ = outcome.recorded(receipt, self.run_id, latest["read"], "question")
            view = receipt["details"][1]
            record = view[3] if held else view
            _, _, _, previous, [step, entry, _, (body, debit)] = record
            event, spent, cap, grant, _ = debit
            _, client_start, _ = fields[2]
            row = payload["provider"][-1][1]
            raw = base64.b64decode(row["body"])
            meta = json.loads(raw)["metadata"]
            prior = verified["prior"]
            n = str(current["number"])
            facts = [
                ("Continued", prior["buffer"], *prior["targets"][1][1:], verified["pause"][1]),
                ("Following", payload["buffer"], verified["pause"][1], *context[2][1:]),
                ("Link", *previous, *latest["target"]),
                ("Spend", event, *grant, str(spent), str(cap)),
                ("Assigned", current["client"], current["event"], *current["key"], current["repair"],
                 current["recipe"], n, atom(bytes.fromhex(current["request_body"]))),
                ("Logged", row["request_deploy_id"], meta["start"], meta["assignment"][2][0], atom(raw),
                 str(row["status"]), atom(base64.b64decode(row["response_body"]))),
                ("Copy", config[1], answer[2], answer[3], answer[5], *answer[4], str(answer[1][1]), RETURN,
                 atom(model_body.response_bytes(answer[-1]))),
            ]
            if held:
                late, _, saved = view[4]
                facts.extend([("Report", fields[2][0], event, step, client_start, current["repair"], n, entry[2], *body),
                              ("Held", *latest["target"], view[1], late, atom(model_body.response_bytes(saved)))])
                expected = (verified["status"], verified["writer"], verified["answer"])
            else:
                _, _, source, ask, number, repair, note, (_, ids) = entry[4]
                facts.extend([("Note", step, client_start, fields[2][0], note, atom(model_body.response_bytes(body))),
                              ("Offered", source, ask, str(number[1]), repair, note, *ids)])
                expected = (verified["status"], verified["writer"])
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_outcome.mm2", cases)
        self.assertEqual(counts, dict(Answered=12, NoReply=12, withheld=12 * (61 + 62)))
