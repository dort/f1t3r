"""Finish question 37 with one guarded client and recover the transcript without its files."""
import base64
from contextlib import closing
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_encoding_worker, model_flat,
               model_past_repair_worker as general, model_spend_audit as audit, model_spend_page as guarded,
               query_start_worker)
from .model_repair_race import CAPACITY, Script
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_release_spend_worker import ColdFixture
from .test_model_return import broken_relay_evidence
from .test_model_spend_page import Pages
from .test_model_spend_page_race import FULL, STOP, PageHost
from .test_model_spend_race import eligible_probe
from .test_query_start import CHECKOUT
from .test_trial_check import receipt


def evidence(previous, won, after, request, records, reads, proof):
    """Compare the grant, original release, immutable Note, recovered bytes and independent log."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    writer, (_, n), event, step, version, client, at = won["details"]
    (_, _, claim, recipe), _, (_, number, (_, store, (_, source, ask), _)) = after["receipt"]["details"][2]
    _, position, (prior, (_, record, _, (body, debit))), *_ = reads.views[0]
    _, fields, _, _, offer, _, _ = record
    release = reads.views[1]
    meta = json.loads(request["payload"])["metadata"]
    row, = records
    response = proof["client_response"]
    return [
        (won["kind"], str(n), event, step, atom(version), client, writer, str(at)),
        ("Confirmed", str(number[1]), source, ask, atom([store[1], recipe]), *claim[:2], str(claim[2])),
        ("Head", str(position), atom(prior), offer[3], atom([offer[5], fields[3]]), *fields[2][:2], str(fields[2][2]),
         offer[6], atom(offer[7]), atom(model_body.response_bytes(body).hex())),
        ("Spent", debit[0], str(debit[1]), str(debit[2]), *debit[3]),
        ("Previous", str(previous[2]), atom(previous[-1][3][3]), atom(previous[5])),
        (release[-1][0], str(release[1][0]), atom(release[5]), atom(release[-1][3][3]), atom(release[-1][4][-1])),
        ("Prepared", request["request_id"], meta["assignment"][2][0], meta["start"], atom(request["payload"].hex())),
        (proof["status"], str(proof["number"]), proof["key"][0], proof["client"], proof["key"][1], proof["note"],
         atom(proof["value"]), atom(proof["request_body"]), str(response["status"]), atom(response["body"]),
         "Unknown" if proof["provider"] is None else "Known"),
        ("Handler", str(len(records)), row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
         str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
    ], ("Matched", client, writer, offer[6])


class SpendNoteTests(ColdFixture):
    def test_emitted_before_follows_the_first_debit_and_previous_winner(self):
        source = guarded.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        for name, old, new in (
            ("entry", "index, anchor, 0, false", "index, anchor, 0, true"),
            ("releaseBefore", "target == [count, ask, grant]", "true"),
            ("releaseBefore", "lookupNote!(index, target", "lookupNote!(index, []"),
            ("releaseBefore", "[event, 1, 2,", "[event, 2, 2,"),
            ("releaseBefore", "checked!([nextStep, first, called])", "checked!([nextStep, first, at])"),
            ("releaseBefore", "target.nth(0) - 1, nextStep, first, called", "target.nth(0) - 2, nextStep, first, called"),
            ("priorDelivery", "not (until < sent)", "true"),
            ("priorDelivery", "[position - 1, old, first]", "[position - 1, step, start]"),
            ("priorDelivery", "archivedPair!(release, delivery", "archivedPair!([], delivery"),
            ("archivedPair", "link == [ask, original]", "true"),
            ("archivedPair", "release.nth(4), decision, late", "release.nth(4), decision, []"),
            ("archivedPair", "delivery.nth(5)", "[]"),
        ):
            with self.subTest(name=name, old=old):
                offset = source.index(f"contract {name}(")
                self.assertIn(old, source[offset:].split("contract ", 2)[1])
                changed = source[:offset] + source[offset:].replace(old, new, 1)
                with self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                    check_replies.check(changed)

    def survivor(self, mode, client, style):
        pages, _, _, _, _, awake = self.path(mode)
        finished = self.complete(awake, B, 3180, pages)
        # Only the surviving model client participates from this new input through Note.
        state = self.open(finished, 37, 3200)
        through = state[2][3]
        reads = Pages(state, through + 2)
        if client == B:
            early = self.observe(state, B, "early", through)
            with self.assertRaisesRegex(ValueError, "no open priority grant"):
                next(guarded.live_start(early, reads, capacity=CAPACITY, fresh=True))
            self.assertEqual(reads.commands, [])
        before = self.observe(state, client, "before", through + 1 if client == B else through)
        with closing(guarded.live_start(before, reads, capacity=CAPACITY, fresh=True)) as live:
            command = next(live)
            self.assertEqual(command, start(state))
            self.assertEqual(len(reads.commands), 14)
            # Compare the actual guarded Start with an independent expansion of the Pause writes.
            kind, claimed, effect, details = issue(guarded.MODEL, state, client, command, "s37", 3240)
            verdict = model_flat.pack(dict(run=RUN, kind=kind, state=claimed[:3], effect=effect, details=details))
            grant = "s37", verdict, self.observe(claimed, client, "after37", 3241)
            request = live.send(grant)
            baseline, expected, warm = self.warm_grant(state, client, 3240, pages)
            self.assertEqual((claimed, grant, request), (baseline, expected, warm))
            handler = helpers.provider_handler(CHECKOUT)
            with TemporaryDirectory() as directory:
                log = Path(directory) / "arrivals"
                body = model_body.response_bytes(model_body.reports(grant[0])[style])
                exchange = helpers.exchange_bytes(handler, log, **request, response_body=body)
                answer = live.send(exchange)
                records = helpers.read(log)
            self.assertEqual(handler.served, 1)
            self.assertTrue(query_start_worker.matches_bytes(records, request, body, status=200))
        kind, noted, _, _ = issue(guarded.MODEL, claimed, client, answer, "note37", 3242)
        self.assertEqual(kind, "Note")
        for role in (A, B):
            for signal in (command, answer):
                self.assertEqual(issue(guarded.MODEL, noted, role, signal, "stale", 3243),
                                 ("Ignored", noted, ["Quiet"], []))
        return noted, reads.views[0][2], grant, request, records

    def test_one_client_absent_before_the_input_and_no_client_files_after_note(self):
        cases = []
        for mode, client, style in product(self.prefix, (A, B), (0, 1)):
            with self.subTest(mode=mode, client=client, style=style):
                state, previous, (_, won, after), request, records = self.survivor(mode, client, style)
                reads = Pages(state, 3250)
                proof = audit.answered(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual((len(reads.commands), proof["number"], proof["spent"]), (16, 37, 1))
                self.assertEqual(reads.commands[:2], [["RepairHead"], ["ReleaseHistory", "Before", [15, "q37", "s37"]]])
                self.assertEqual(reads.views[1][1], [13, "q34", "s34"])
                self.assertEqual([v[2][0] for c, v in zip(reads.commands, reads.views) if c[0] == "RepairPage"],
                                 [12, 10, 9])
                self.assertEqual(proof["value"], ["Ids", ["A", "D"] if mode == "Augment" else ["A", "C", "D"]])
                self.assertEqual((proof["provider"], proof["client"], proof["delivery"]), (None, client, []))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof))
                self.assertEqual(proof["request_body"], request["payload"].hex())
                self.assertEqual(proof["client_response"], dict(status=200, body=base64.b64decode(
                    records[0]["response_body"]).hex()))
                facts, expected = evidence(previous, won, after, request, records, reads, proof)
                cases.append((facts, expected))
                cases.extend(broken_relay_evidence(facts))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_note.mm2", cases)
            self.assertEqual(counts, dict(Matched=8, withheld=len(cases) - 8))

    def test_both_full_races_and_the_stop_with_long_writers(self):
        for scenario, reverse in ((STOP, False), (FULL, False), (FULL, True)):
            host = PageHost(scenario, reverse=reverse)
            result = host.run(scenario)
            proof = audit.answered(RUN, Pages(host.state, 21000), [], capacity=CAPACITY)
            confirm = eligible_probe(host.trace) + (5 if scenario == STOP else 16)
            ref, at, opened = receipt(host.trace, confirm)["details"]
            fields, _, (tag, number, _) = opened
            full, _ = Script(RUN, host.state, None).warm(RUN, ref, at, opened)
            warm = model_encoding_worker.reconstruct(RUN, linked([tag, number, full]), fields[:3], fields[3])
            self.assertEqual(proof["request_body"], warm["payload"].hex())
            self.assertEqual(proof["key"], host.state[4][1])
            self.assertEqual((proof["client"], proof["note"]), (result["winner"], result["note"]))
            self.assertEqual(len(warm["payload"]), result["request_bytes"])
            self.assertEqual(proof["client_response"]["body"], model_body.response_bytes(
                model_body.reports(result["start"])[0]).hex())
            # The original installation cannot cross the second pair through RepairPage.
            reads = Pages(host.state, 21000)
            if "index.nth(0) - page, job" in host.source:
                with self.assertRaisesRegex(ValueError, "missing repair page"):
                    general.latest(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands[1][1][1], 13)
                self.assertEqual(reads.commands[1][2], proof["earlier"])
            else:
                self.assertEqual(general.latest(RUN, reads, [], capacity=CAPACITY), proof)

    def test_delivery_can_start_between_any_two_reads(self):
        state, *_ = self.survivor("Replace", B, 0)
        offered = audit.answered(RUN, Pages(state, 3250), [], capacity=CAPACITY)
        start_send = ["Start", model_flat.pack(state[2][1])]
        for cut in range(1, 16):
            reads = Pages(state, 3250)
            at = reads.height + cut

            def advance(commands):
                if len(reads.commands) == cut:
                    kind, reads.state, *_ = issue(guarded.MODEL, state, "helper", start_send, "send37", at)
                    self.assertEqual(kind, "Started")
                return reads(commands)

            self.assertEqual(audit.answered(RUN, advance, [], capacity=CAPACITY), offered)
            self.assertEqual(issue(guarded.MODEL, reads.state, "helper", start_send, "late", 3300)[:2],
                             ("Ignored", reads.state))
            found = audit.answered(RUN, Pages(reads.state, 3301), [], capacity=CAPACITY)
            self.assertEqual(found, dict(offered, delivery=["helper", "send37", at]))

    def test_the_previous_release_cannot_replace_the_fresh_grant_or_the_pause(self):
        state, *_ = self.survivor("Replace", A, 0)
        # Alter one returned field at a time, after the runner has read it.
        for index, path, value in (
            (0, (1,), 14), (0, (2, 0, 1), "s34"), (0, (2, 1, 3, 0, 3), "s35"),
            (0, (2, 1, 3, 1, 1), True), (0, (2, 1, 1, 5), ["other"]),
            (0, (3, 1), "other"), (0, (4, 1, 6), "note35"),
            (1, (1, 0), 11), (1, (2,), 14), (1, (5, 2, 5), "s31"),
            (1, (7, 1), "q37"), (1, (7, 9, 3), "other"),
            (2, (0, 3), "other"), (2, (1, 1, 2, 3), "other"),
        ):
            def change(command, reply):
                if reply["height"] == 3250 + index:
                    node = reply["details"][1]
                    for field in path[:-1]:
                        node = node[field]
                    node[path[-1]] = value

            with self.subTest(index=index, path=path), self.assertRaises(ValueError):
                audit.answered(RUN, Pages(state, 3250, change), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            audit.answered(RUN, Pages(state, 3250), [], capacity=64)

    def test_only_the_log_distinguishes_another_admissible_response_encoding(self):
        state, previous, (_, won, after), request, records = self.survivor("Replace", A, 0)

        def reformat(command, reply):
            if command == ["RepairHead"]:
                reply["details"][1][2][1][3][0] = model_body.reports("s37")[1]

        reads = Pages(state, 3250, reformat)
        proof = audit.answered(RUN, reads, [], capacity=CAPACITY)
        body = bytes.fromhex(proof["client_response"]["body"])
        self.assertEqual(json.loads(body), json.loads(base64.b64decode(records[0]["response_body"])))
        self.assertIsNone(proof["provider"])
        self.assertFalse(query_start_worker.matches_bytes(records, request, body, status=200))
        facts, _ = evidence(previous, won, after, request, records, reads, proof)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_note.mm2", [(facts, None)])
            self.assertEqual(counts, dict(withheld=1))
