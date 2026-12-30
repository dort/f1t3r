"""Separate two debits from handler arrivals and the client's reported refusal."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_clients, model_counted, model_encoding_worker,
               model_flat, model_fresh_release_worker as worker, model_outage, model_release_refusal)
from .test_model_claim import claim_orders
from .test_model_fresh_release import RETURN, TARGET, WAKE, SecondCall, debit_facts, release_facts
from .test_model_refusal import ERROR
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


def exchanges(snapshot):
    """Compare the monitor ticks and exact handler rows across runs, excluding wall time."""
    return [(at, {k: v for k, v in row.items() if k != "time"}) for at, row in snapshot["provider"]]


def broken_reports(facts):
    yield from broken_relay_evidence(facts)
    # Agreement across histories alone would accept this pair.
    yield [(*fact[:-1], "wrong-base") if fact[0] == "ReportBase" else fact for fact in facts], None


class RefusalTests(SecondCall, unittest.TestCase):
    controller = model_release_refusal.ReleaseRefusal(A, 2000)
    refusal_read = ["ReleaseHistory", []]
    held_read = ["ReleaseHistory", "NoReply"]
    ask_read = ["ReleaseHistory", "Ask"]

    def read_refusal(self, state, data, at):
        self.observe_pair(state, data, [data[k]["target"] for k in ("original", "reply")], at)
        same, result = self.submit(state, "runner", self.refusal_read, "inspect-refusal", at + 2)
        self.assertEqual(same, state)
        data["latest"].update(read="inspect-refusal", result=result, target=[])

    def finish(self, config=(A, A, False), compact=False, late_first=False, *, lost=False, late=True):
        data, state, log, request, first, (client, report, _) = self.second_call(
            config, compact, lost=lost, refusal=True)
        if lost:
            report = model_flat.report(**self.read_flat(state, client, "lost", 1146),
                                       client=client, request=request, status=None, data=None)
        actions = [(client, report, "second-report")]
        if late:
            actions.insert(0 if late_first else 1, first)
        before = state
        for at, (actor, command, writer) in enumerate(actions, 1147):
            state, _ = self.issue_fresh(data, state, actor, command, writer, at)
        self.assertEqual(state[0][2:4], before[0][2:4])
        self.assertEqual(state[5][4], before[5][4])
        self.assertEqual(state[5][5][3][1], ["fresh", 2, 2, ["awake", "last"], []])
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        self.assertEqual(self.handler.served, 5)
        self.assertEqual([(r["request_deploy_id"], r["status"]) for r in helpers.read(self.log)[3:]],
                         [("question", 200), ("awake", 402)])
        if lost:
            self.assertEqual(self.issue(state, "runner", self.refusal_read, "check", 1149)[3], ["check", []])
            self.observe_release(state, data, 1150)
        else:
            self.read_refusal(state, data, 1150)
        return state, data

    def test_first_late_answer_on_either_side_of_the_report(self):
        for config, compact, earlier in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, earlier=earlier):
                state, data = self.finish(config, compact, earlier)
                proof = fresh(data, worker.__name__)
                current = proof["successor"]
                self.assertEqual((proof["phase"], proof["spent"], proof["proposal"]), ("Refused", 2, []))
                self.assertEqual((proof["key"], proof["answer"], proof["report"]), (TARGET[1:], RETURN, "missing"))
                self.assertEqual((current["key"], current["report"], current["remaining"]),
                                 (["awake", "last"], "second-report", 0))
                self.assertEqual((proof["provider"], current["provider"], current["provider_status"]),
                                 ("During", "During", 402))
                self.assertEqual(current["response"], ERROR.hex())
                first, second = (row for _, row in data["provider"][1:])
                latest = data["latest"]
                reply, = latest["result"]["views"]["observer"]["receipts"]
                old, *_ = worker.released(reply, self.run_id, latest["read"], [])
                self.assertEqual(old["request_body"], base64.b64decode(first["body"]).hex())
                self.assertEqual(proof["response"], base64.b64decode(first["response_body"]).hex())
                self.assertEqual(current["request_body"], base64.b64decode(second["body"]).hex())
                self.assertTrue(self.primary.stopped)
                self.refused(state, "agent", WAKE, 1200)
                self.refused(state, "agent", ["ResumeModel", *state[2][1:5]], 1200)
                self.refused(state, "owner", proof["decision"][2], 1200)
                self.refused(state, "agent", ["Step"], 1200)
                for role in A, B:
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1200)))

    def test_reset_after_the_first_acceptance_and_no_saved_answer(self):
        snapshots = []
        for status in (200, 402):
            data, asked = self.released_after_reset(refusal=status == 402)
            claimed, _, report = self.take_last_unit(data, asked, B, compact=False, lost=False, refusal=True)
            state, _ = self.issue_fresh(data, claimed, B, report, "second-report", 1147)
            self.read_refusal(state, data, 1150)
            snapshots.append((state, data["latest"]))
            proof = fresh(data, worker.__name__)
            self.assertEqual((proof["answer"], proof["response"], proof["proposal"]), (None, None, []))
            self.assertEqual((proof["spent"], proof["successor"]["response"]), (2, ERROR.hex()))
            self.assertEqual(self.handler.served, 5)
            self.assertEqual([row["status"] for _, row in data["provider"][1:]], [status, 402])
            if status == 402:
                self.assertEqual(proof["provider_status"], 402)
                self.assertEqual(state[4][3][4][0], 1)
                data["provider"][1][1]["response_body"] = "wrong"
                with self.assertRaisesRegex(ValueError, "unrelated credit refusal"):
                    worker.recover(**data)
        self.assertEqual(snapshots[0], snapshots[1])

    def test_lost_402_and_reported_402_have_the_same_exchanges_but_different_jobs(self):
        known, data = self.finish(late=False)
        held, lost = self.finish(lost=True, late=False)

        self.assertEqual(exchanges(data), exchanges(lost))
        self.assertEqual((known[0][1], held[0][1]), (["Turn", ["Rest"]], ["NoTurn"]))
        self.assertEqual((known[4][3][-1][0], held[4][3][-1]), (1, []))
        for observation, phase, response in ((data, "Refused", ERROR.hex()), (lost, "Reported", None)):
            proof = fresh(observation, worker.__name__)
            later = proof["successor"]
            self.assertEqual((proof["answer"], proof["phase"], proof["spent"], proof["proposal"]),
                             (None, phase, 2, []))
            self.assertEqual((later["response"], later["provider_status"]), (response, 402))
            blind = worker.recover(**dict(observation, provider=observation["provider"][:1]))
            self.assertEqual(blind["successor"]["provider"], "Unknown")
            self.assertIsNone(blind["successor"].get("provider_status"))
            self.assertEqual(blind["successor"]["response"], response)

    def release_in_transit(self, config, *, stall_before_send=False):
        waiting, data, destination = self.fresh_question(config)
        data["outage"]["restored"] = 226
        client = config[1]
        live = model_flat.live_start(self.client_read(waiting, client, "before-fresh", 1120))
        claimed, won = self.issue_fresh(data, waiting, client, next(live), "claim", 1121, verdict=True)
        confirmed = self.read_flat(claimed, client, "confirmed", 1122)
        request = live.send(("claim", won, dict(confirmed, client=client, records=[])))
        live.close()
        wire = None if stall_before_send else helpers.send_request(**request)
        missing = model_flat.report(**confirmed, client=client, request=request, status=None, data=None)
        held, _ = self.issue_fresh(data, claimed, client, missing, "missing", 1128)
        decision = ["SupersedeModel", *missing[1:4], claimed[1][1], "claim", "missing", "owner"]
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        asked, _ = self.issue_fresh(data, closed, "agent", WAKE, "awake", 1136)
        self.assertEqual(self.handler.served, 3)

        other = B if client == A else A
        holder = client if config[2] else other
        return asked, data, destination, confirmed, request, wire, holder

    def successor_arrives_first(self, config, compact, refusal, *, stall_before_send=False):
        """Delay the original POST until the successor has returned, on either side of send."""
        asked, data, destination, confirmed, request, wire, holder = self.release_in_transit(
            config, stall_before_send=stall_before_send)
        client = config[1]
        other = B if client == A else A
        last, _, command = self.take_last_unit(data, asked, holder, compact, lost=False, refusal=refusal)
        writer = "second-report" if refusal else "second-note"
        settled, _ = self.issue_fresh(data, last, holder, command, writer, 1147)
        self.assertEqual(self.handler.served, 4)
        self.assertEqual(data["provider"][-1][1]["request_deploy_id"], "awake")
        # The successor has settled by tick 225. Restore the helper route
        # before letting the original bytes reach the handler at tick 227.
        self.primary.stopped = self.peer = False
        self.handler.status = 200
        response = model_body.response_bytes(model_body.reports("claim")[int(compact)])
        if wire is None:
            # Negative control only. A stalled client uses its stale
            # confirmation after the owner has already closed the claim.
            wire = helpers.send_request(**request)
        self.addCleanup(wire.close)
        code, body = helpers.finish_exchange(self.handler, self.log, wire, response)
        data["provider"].append([227, helpers.read(self.log)[-1]])
        late = model_flat.answer(**confirmed, client=client, status=code, data=body)
        self.refused(settled, other, late, 1148)
        expected = deepcopy(settled)
        self.assertEqual(expected[4][2]["claim"][2], [])
        expected[4][2]["claim"][2] = [RETURN, 1148, late[-1]]
        state, _ = self.issue_fresh(data, settled, client, late, RETURN, 1148)
        self.assertEqual(state, expected)
        self.refused(state, "agent", WAKE, 1150)
        self.refused(state, holder, ["StartModel", *command[1:5]], 1150)
        if refusal:
            self.assertEqual(state[0][3], asked[0][3])
            self.read_refusal(state, data, 1151)
        else:
            offer = model_flat.pack(state[2][1])
            self.assertEqual(offer[3:], ["awake", ["Number", 13], state[1][1], writer, ["Ids", ["A", "C"]]])
            self.assertEqual(state[0][3][1], ["Add", ["Did", "open_tasks", offer[-1]], asked[0][3][1]])
            state, won = self.issue_fresh(data, state, "helper", ["Start", offer], "sent", 1151, verdict=True)
            self.assertEqual(won["kind"], "Started")
            helpers.append(destination, ["Accepted", self.run_id, offer, "sent"])
            data["destination"].append([246, helpers.read(destination)[-1]])
            self.observe_release(state, data, 1152)
        self.assertEqual(helpers.read(destination), [row for _, row in data["destination"]])
        self.assertEqual(self.handler.served, 5)
        rows = helpers.read(self.log)[3:]
        self.assertEqual(rows, [row for _, row in data["provider"][1:]])
        self.assertEqual([row["attempt"] for row in rows], ["14", "13"])
        return state, data

    def before_report(self, config, first, second):
        """Lose each connection before the handler or after its independent write."""
        asked, data, destination, _, original, wire, holder = self.release_in_transit(config)
        claimed, successor = self.start_last(data, asked, holder)
        for link, code, start, tick in ((helpers.send_request(**successor), second, "last", 216),
                                       (wire, first, "claim", 218)):
            self.handler.status = code
            body = ERROR if code == 402 else model_body.response_bytes(model_body.reports(start)[0])
            method = "do_POST" if code is None else "send_response"
            with closing(link), patch.object(self.handler, method, side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.finish_exchange(self.handler, self.log, link, body)
            if code is not None:
                data["provider"].append([tick, helpers.read(self.log)[-1]])
        receipt = self.observe_release(claimed, data, 1146)
        self.assertEqual(helpers.read(self.log)[3:], [row for _, row in data["provider"][1:]])
        self.assertEqual(self.handler.served, 3 + (first is not None) + (second is not None))
        self.assertEqual(helpers.read(destination), [row for _, row in data["destination"]])
        return claimed, data, receipt, (original, successor)

    def test_same_two_debits_with_zero_one_or_two_handler_rows(self):
        for config in claim_orders():
            baseline = None
            for first, second in product((None, 200, 402), repeat=2):
                with self.subTest(config=config, first=first, second=second):
                    state, data, receipt, requests = self.before_report(config, first, second)
                    self.discover_ask(state, data, receipt, 1149)
                    proof = fresh(data, worker.__name__)
                    self.assertEqual((proof["phase"], proof["spent"], proof["proposal"]), ("Ask", 2, []))
                    self.assertEqual(proof["successor"]["request_body"], requests[1]["payload"].hex())
                    for view, code in zip((proof, proof["successor"]), (first, second), strict=True):
                        self.assertEqual(view["provider"], "Unknown" if code is None else "During")
                        self.assertEqual(view["provider_status"], code)
                        self.assertIsNone(view.get("answer"))
                        self.assertIsNone(view.get("response"))
                    blind = worker.recover(**dict(data, provider=data["provider"][:1]))
                    if baseline is None:
                        baseline = state, receipt, proof
                    self.assertEqual((state, receipt, blind), baseline)
                    self.refused(state, "agent", WAKE, 1150)
                    for role in A, B:
                        with self.assertRaises(ValueError):
                            next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1150)))

    def test_refusal_evidence_must_match_one_attempt_and_cannot_back_a_late_answer(self):
        _, data, _, _ = self.before_report((A, A, False), 402, 402)
        prefix, second, first = data["provider"]
        self.assertEqual(second[1]["response_body"], first[1]["response_body"])
        for field in ("attempt", "request_deploy_id", "body"):
            changed = [second[0], dict(second[1], **{field: first[1][field]})]
            with self.subTest(field=field), self.assertRaises(ValueError):
                worker.recover(**dict(data, provider=[prefix, changed, first]))
        with self.assertRaisesRegex(ValueError, "duplicate provider row"):
            worker.recover(**dict(data, provider=[prefix, second, first, [219, second[1]]]))
        _, late = self.successor_arrives_first((A, A, False), False, False)
        for position in (1, 2):
            # The grant and request match. The recorded response contradicts the log.
            changed = deepcopy(late)
            _, row = changed["provider"][position]
            row.update(status=402, response_body=first[1]["response_body"])
            with self.assertRaisesRegex(ValueError, "unrelated fresh exchange"):
                worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare grants and arrivals")
    def test_mm2_counts_grants_separately_from_handler_rows(self):
        cases, atoms = [], {}

        def atom(raw):
            return atoms.setdefault(raw, f"bytes{len(atoms)}")

        for config, first, second in product(claim_orders(), (None, 200, 402), (None, 200, 402)):
            _, data, receipt, requests = self.before_report(config, first, second)
            _, _, _, _, entry, decision, _, phase = receipt["details"][1]
            tag, following, (_, _, (holder, grant, _), _), _ = phase
            winners = []
            for request in requests:
                meta = json.loads(request["payload"])["metadata"]
                winners.extend((request["request_id"], meta["start"], meta["assignment"][2][0]))
            core = [
                *debit_facts(entry, decision, phase),
                ("LiveGrant", tag, following, holder, grant),
                ("Winners", *winners),
            ]
            check = [*core, ("CheckDebits",)]
            cases.append((check, ("Reserved", "release", "question", "claim", "awake", "last")))
            cases.extend(broken_relay_evidence(check))

            # The handler sees 14 before 13 when both arrive. Include
            # the exact request, attempt header and body in each check.
            rows = iter(data["provider"][1:])
            for request, code, writer in ((requests[1], second, "last"), (requests[0], first, "claim")):
                wire = ("Wire", request["request_id"], writer, str(request["attempt"]), atom(request["payload"]))
                if code is None:
                    cases.append(([*core, wire], None))
                    continue
                _, row = next(rows)
                body = ERROR if code == 402 else model_body.response_bytes(model_body.reports(writer)[0])
                response = ("Response", writer, str(code), atom(body))
                arrival = ("Arrival", row["request_deploy_id"], row["attempt"], atom(base64.b64decode(row["body"])),
                           str(row["status"]), atom(base64.b64decode(row["response_body"])))
                facts = [*core, wire, response, arrival]
                cases.append((facts, ("Observed", request["request_id"], writer, str(request["attempt"]), str(code))))
                cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Reserved=54, Observed=72, withheld=36 + 54 * 50 + 72 * 64))

    def test_original_post_can_arrive_after_the_successor_settles(self):
        for config, compact, refusal in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, refusal=refusal):
                state, data = self.successor_arrives_first(config, compact, refusal)
                proof = fresh(data, worker.__name__)
                self.assertEqual((proof["spent"], proof["proposal"], proof["answer"]), (2, [], RETURN))
                successor = proof["successor"]
                self.assertEqual((proof["provider"], successor["provider"]), ("After", "During"))
                for result, (_, row) in zip((successor, proof), data["provider"][1:], strict=True):
                    self.assertEqual(bytes.fromhex(result["response"]), base64.b64decode(row["response_body"]))
                if refusal:
                    self.assertEqual((proof["phase"], successor["remaining"]), ("Refused", 0))
                else:
                    self.assertEqual((proof["phase"], successor["destination"]), ("Noted", "After"))

                # Only the transport fixture knows if the original POST
                # was already in flight. Handler arrival cannot date send.
                other, stale = self.successor_arrives_first(config, compact, refusal, stall_before_send=True)
                self.assertEqual(other, state)
                self.assertEqual(dict(stale, provider=exchanges(stale)), dict(data, provider=exchanges(data)))
                self.assertEqual(worker.recover(**stale), proof)

    def test_reordered_arrivals_still_require_valid_times_and_bytes(self):
        ordinary, _ = self.finish()
        state, data = self.successor_arrives_first((A, A, False), False, True)
        self.assertEqual(state, ordinary)
        prefix, second, first = data["provider"]
        proof = worker.recover(**data)
        self.assertEqual(worker.recover(**dict(data, provider=[prefix, second])),
                         dict(proof, provider="Unknown", provider_status=None))
        for rows in ([first, second], [second, [216, first[1]]], [[214, second[1]], first],
                     [[221, second[1]], first], [second, [231, first[1]]], [second, first, [228, first[1]]],
                     [second, [227, dict(first[1], body=second[1]["body"])]]):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, provider=[prefix, *rows]))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both in-flight requests")
    def test_mm2_joins_each_arrival_by_grant_and_bytes(self):
        cases, atoms, stores = [], {}, {}
        for config, compact, refusal in product(claim_orders(), (False, True), (False, True)):
            state, data = self.successor_arrives_first(config, compact, refusal)
            proof = worker.recover(**data)
            extra = list(self.store_facts(state, stores)) if refusal else []
            facts = release_facts(config, data, proof, atoms) + extra
            self.assertEqual([f[1] for f in facts if f[0] == "Returned"], ["awake", "question"])
            outcome = (("Exhausted", "release", RETURN, "awake", "last", "second-report") if refusal else
                       ("Delivered", "release", RETURN, "second-note", "sent"))
            cases.append((facts, outcome))
            cases.extend(broken_relay_evidence(facts))

            # The old FirstLog projection dropped the request bytes. Keep
            # every field and both responses, changing only JSON spacing.
            for _, row in data["provider"][1:]:
                saved = row["body"]
                raw = base64.b64decode(saved)
                spaced = json.dumps(json.loads(raw)).encode()
                self.assertNotEqual(raw, spaced)
                row["body"] = base64.b64encode(spaced).decode()
                with self.assertRaisesRegex(ValueError, "unrelated"):
                    worker.recover(**data)
                cases.append((release_facts(config, data, proof, atoms) + extra, None))
                row["body"] = saved
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Delivered=12, Exhausted=12, withheld=12 * (100 + 132 + 4)))

    def test_ordinary_readers_still_require_a_preceding_refusal(self):
        state, data = self.finish()
        with self.assertRaisesRegex(ValueError, "second debit needs the first refusal"):
            model_flat.recover(**self.history(state, [], "history", 1154))
        with self.assertRaisesRegex(ValueError, "inconsistent refusal count"):
            model_flat.recover(**self.read_flat(state, "runner", "balance", 1154), limit=2)
        self.assertEqual(self.observe_release(state, data, 1155)["details"][1][-1], ["Archived"])
        for role in A, B, "owner", "agent", "helper":
            self.refused(state, role, self.refusal_read, 1160)

    def test_rest_with_a_report_cannot_reopen_the_tool_decision(self):
        state, _ = self.finish()
        facts, store, job, decisions = state[:4]
        self.assertEqual((facts[1], facts[4], job[0]), (["Turn", ["Rest"]], ["Ready"], "Reported"))
        self.assertEqual(store, self.before[1])
        rollback = ["Rollback", store[1]]
        # Same repair with an empty job. The rollback command is valid.
        self.assertEqual(self.issue(self.before, "owner", rollback, "undo", 1000)[0], "Restored")
        record = decisions[store[2][0]]
        self.assertEqual(record[0], ["Decide", *store[2][:2], "Replace"])
        for role, command in (("owner", rollback), ("owner", ["Decide", "new", "check", "Replace"]),
                              ("owner", [*record[0][:3], "Augment"]), ("agent", ["AddD", store[1]]),
                              ("agent", ["Event", model_flat.pack(facts[2][1]), store[1], "query-send"]),
                              ("runner", ["Refresh"])):
            self.refused(state, role, command, 1200)
        recalled = self.issue(state, "owner", record[0], "again", 1201)
        self.assertEqual(recalled, ("Recalled", state, ["Quiet"], record))
        _, _, _, (_, view) = self.issue(recalled[1], "runner", self.refusal_read, "check", 1202)
        self.assertEqual(view[-1][0], "Refused")

    def mixed_stores(self, state):
        # AddD is possible before intake. Inject that store at just one
        # site, keeping the revision, writer and both manifests identical.
        kind, added, *_ = self.issue(self.before, "agent", ["AddD", state[1][1]], "extra", 1000)
        self.assertEqual(kind, "Added")
        self.assertEqual(added[1], [*state[1][:4], [*state[1][4], ["D", "open"]]])
        yield "live", [state[0], added[1], *state[2:]]
        for position in (4, 5):
            # The reference can share the store object across all three sites.
            slot = deepcopy(state[5][position])
            _, _, report, _ = slot
            _, _, (_, _, context) = report[1]
            context[1] = added[1]
            yield position, [*state[:5], {**state[5], position: slot}, *state[6:]]

    def test_live_refusal_requires_the_whole_store_at_both_asks(self):
        state, _ = self.finish()
        for site, changed in self.mixed_stores(state):
            with self.subTest(site=site):
                self.assertEqual(self.issue(changed, "runner", self.refusal_read, "check", 1160),
                                 ("ReleaseHistory", changed, ["Quiet"], ["check", []]))
                if site == "live":
                    for cmd in (["ReleaseHistory", TARGET], ["ModelHistory", []]):
                        expected = self.issue(state, "runner", cmd, "archive", 1161)[3]
                        self.assertTrue(expected[1])
                        self.assertEqual(self.issue(changed, "runner", cmd, "archive", 1161)[3], expected)

    def test_live_second_reports_require_the_adopted_base_and_valid_grant(self):
        pinned = ["ReleaseHistory", TARGET]
        for lost in (False, True):
            state, _ = self.finish(lost=lost)
            ticket = state[1][2][0]
            signals = (self.held_read, pinned) if lost else (self.refusal_read,)
            for signal in signals:
                view = self.issue(state, "runner", signal, "read", 1154)[3][1]
                self.assertEqual(view[-1][0], "Reported" if lost else "Refused")
            for fault in ("missing", "mode", "writer", "both bases", "recipe", "preference", "resolved"):
                with self.subTest(lost=lost, fault=fault):
                    changed = deepcopy(state)
                    decisions, index, slots = changed[3:6]
                    fields = slots[5][2][1][0]
                    if fault == "missing":
                        del decisions[ticket]
                    elif fault == "mode":
                        decisions[ticket][0][3] = "Augment"
                    elif fault == "writer":
                        decisions[ticket][1] = "other"
                    elif fault == "both bases":
                        for position in (4, 5):
                            slots[position][2][1][1] = "wrong-base"
                    elif fault == "recipe":
                        fields[3] = "Spaced1"
                        if lost:
                            changed[2][7][2] = fields[3]
                    elif fault == "preference":
                        # The peer may claim only after the last preferred height.
                        self.assertNotEqual(fields[0], fields[2][0])
                        fields[2][2] = fields[1]
                    else:
                        index[2]["last"] = index[2]["claim"]
                    for signal in signals:
                        self.assertEqual(self.issue(changed, "runner", signal, "bad", 1154),
                                         ("ReleaseHistory", changed, ["Quiet"], ["bad", []]))
                    if not lost and fault in ("missing", "mode", "writer"):
                        # The explicit key after a 402 describes only the older release.
                        archive = self.issue(changed, "runner", pinned, "old", 1155)[3][1]
                        self.assertEqual(archive[-1], ["Archived"])

    def test_the_live_summary_both_slots_and_the_exact_decision_are_required(self):
        state, _ = self.finish()
        for position in (4, 5):
            partial = deepcopy(state)
            del partial[5][position]
            self.assertIsNone(self.issue(partial, "runner", self.refusal_read, "waiting", 1160))
            other = ["ReleaseHistory", TARGET] if position == 5 else ["ModelHistory", []]
            self.assertTrue(self.issue(partial, "runner", other, "available", 1161)[3][1])
            if position == 4:
                # An impossible Start after its report already disqualifies the head.
                partial[5][5][2][1][0][2][2] = 1150
                self.assertEqual(self.issue(partial, "runner", self.refusal_read, "bad", 1162)[3], ["bad", []])
        for path, change in (((4, 3, 4, 0), 2), ((4, 3, 4, 1, 1), "missing"), ((4, 3, 4, 2, 2), 1148),
                             ((5, 5, 1, 1), "last"), ((5, 5, 2, 1, 1), "other"), ((5, 5, 2, 1, 2, 2, 3), ["Nil"]),
                             ((5, 5, 3, 0), ["NoReply"]), ((5, 5, 3, 1, 4), state[4][3][4]),
                             ((5, 4, 3, 0), model_outage.REFUSED), ((4, 2, "claim", 1, 2, 6), "second-report"),
                             ((2, 4), "missing"), ((0, 3, 1), ["Nil"])):
            changed = deepcopy(state)
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = change
            with self.subTest(path=path):
                self.assertEqual(self.issue(changed, "runner", self.refusal_read, "wrong", 1160)[3], ["wrong", []])

    def test_replacement_checks_matching_readers_against_independent_submissions_and_bytes(self):
        _, data = self.finish()
        for path, value in (((2,), 6), ((7,), ["Released"]), ((7, 3, 1), 1), ((7, 4), "missing"),
                            ((7, 5), 1142), ((7, 6), ["NoReply"]), ((7, 7, 0), True),
                            ((7, 7, 1, 1), "missing"), ((7, 7, 2, 0), TARGET[1:])):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        blocks = data["latest"]["inclusions"]
        for writer in ("missing", "release", "awake", "last", RETURN, "second-report"):
            missing = {k: v for k, v in blocks.items() if k != writer}
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(data["latest"], inclusions=missing)))
        prefix, first, (at, row) = data["provider"]
        for field in ("body", "response_body", "status", "attempt"):
            other = [at, dict(row, **{field: first[1][field]})]
            with self.subTest(field=field), self.assertRaises(ValueError):
                worker.recover(**dict(data, provider=[prefix, first, other]))
        with self.assertRaises(ValueError):
            worker.recover(**dict(data, provider=[prefix, first, [235, row]]))

    def test_rendered_read_precedes_the_generic_target_and_requires_both_peeks(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        self.assertLess(source.index('["ReleaseHistory", []]'), source.index('["ReleaseHistory", target]'))
        join = " ".join(source.split("contract joinRefusal(", 1)[1].split("contract entry(", 1)[0].split())
        self.assertIn("origin == base and repair == store and event == input", join)
        self.assertIn('wait == ["AwaitAnswer", ["Number", (n + 1)], ["Context", store,', join)
        self.assertEqual(source.count("checkedReport!("), 2)
        for call in ("refusedRelease!(facts, store, job, index, height, journal, *result)",
                     "readRelease!(facts, store, job, index, target, height, journal, *result)",
                     "checkedRelease!(facts, store, job, index, [count, old, first], height, journal, *out)",
                     "queryAttempt!(facts, store, job, journal.nth(0), *resumed)",
                     "lookupNote!(index, [], *current)",
                     "checkedRelease!(facts, store, job, index, [count - 1, old, first], height, journal, *out)",
                     "resolvedNote!(facts, store, job, index, target, height, journal.nth(2), *checked)",
                     "lookupNote!(index, [], *head)",
                     "resolvedNote!(facts, store, job, index, [count - 1, old, first], height, journal.nth(2), *prior)",
                     "checkedReport!(facts, store, journal.nth(0), index.nth(2), release, *out)",
                     'queryAttempt!(before, store, ["Question", input, step], decisions, *checked)'):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    def adoption_facts(self, state, store, at):
        ticket, check, repair, choice, _ = store[2]
        yield "Manifest", ticket, check, repair, choice
        _, record = self.apply(state, "runner", ["Decision", ticket], "adoption", at)
        command, writer, kind, (_, base), (_, active) = record["details"][2]
        yield "Adoption", *command, writer, kind, base, active

    def store_facts(self, state, stores):
        """Read the uncompressed evidence independently of ReleaseHistory."""
        def atom(store):
            return stores.setdefault(json.dumps(store), f"store{len(stores)}")

        for target, read in ((TARGET, "first"), ([], "second")):
            receipt = self.history(state, target, read, 1154)["receipt"]
            step, (_, attempt, writer, _), _, _ = receipt["details"][1][-1]
            fields, base, (_, _, context) = attempt
            frozen = context[1]
            yield "ReportBase", writer, base
            yield "FrozenStore", step, fields[2][1], writer, frozen[1], atom(frozen)
        _, receipt = self.apply(state, "runner", ["Inspect"], "live", 1155)
        facts, store, (job, event, step, start, writer, at, _) = receipt["state"]
        _, (_, (turn,)), _, _, (mode,) = facts
        yield "LiveStore", turn, mode, job, event, step, start, writer, str(at), store[1], atom(store)
        yield from self.adoption_facts(state, store, 1156)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check both calls")
    def test_mm2_needs_the_live_store_both_ends_of_the_refusal_and_both_logs(self):
        cases, atoms, stores = [], {}, {}
        for config, compact, earlier in product(claim_orders(), (False, True), (False, True)):
            state, data = self.finish(config, compact, earlier)
            proof = worker.recover(**data)
            evidence = release_facts(config, data, proof, atoms)
            facts = [*evidence, *self.store_facts(state, stores)]
            cases.append((facts, ("Exhausted", "release", RETURN, "awake", "last", "second-report")))
            cases.extend(broken_reports(facts))
            for _, changed in self.mixed_stores(state):
                cases.append(([*evidence, *self.store_facts(changed, stores)], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Exhausted=24, withheld=24 * (132 + 1 + 3)))

    def discover_live(self, state, data, pinned, signal, read, at):
        """Compare the two snapshots after dropping the original key from the lookup."""
        expected = worker.recover(**data)
        same, result = self.submit(state, "runner", signal, read, at)
        self.assertEqual(state, same)
        receipt, = result["views"]["observer"]["receipts"]
        self.assertEqual(receipt["details"][1][1:], pinned["details"][1][1:])
        data["latest"].update(read=read, result=result, target=signal[1])
        self.assertEqual(worker.recover(**data), expected)
        return expected

    def discover_ask(self, state, data, pinned, at):
        expected = self.discover_live(state, data, pinned, self.ask_read, "discover-ask", at)
        self.assertEqual((expected["phase"], expected["proposal"]), ("Ask", []))

    def lost_grant(self, config=(A, A, False), compact=False, early=False):
        """The wake and Start settle. Neither winning receipt reaches the replacement."""
        held, data, log, answer, decision = self.held(config, compact)
        client = config[1]
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        asked, _ = self.issue_fresh(data, closed, "agent", WAKE, "awake", 1136)
        if early:
            asked, _ = self.issue_fresh(data, asked, client, answer, RETURN, 1137)
        before = deepcopy(data)
        pinned = self.observe_release(asked, before, 1138)
        self.discover_ask(asked, before, pinned, 1141)

        peer = B if client == A else A
        holder = client if config[2] else peer
        live = model_flat.live_start(self.client_read(asked, holder, "prepare", 1142))
        claimed, verdict = self.issue_fresh(data, asked, holder, next(live), "last", 1143)
        self.assertIsNone(verdict)
        live.close()
        if not early:
            claimed, _ = self.issue_fresh(data, claimed, client, answer, RETURN, 1144)
        pinned = self.observe_release(claimed, data, 1146)
        self.discover_ask(claimed, data, pinned, 1149)
        self.assertEqual(self.handler.served, 4)
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        return (asked, before), (claimed, data)

    def test_lost_wake_and_start_recover_different_debits_from_the_same_head(self):
        for config, compact, early in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, early=early):
                (asked, before), (claimed, after) = self.lost_grant(config, compact, early)
                self.assertEqual(asked[5], claimed[5])
                self.assertEqual(asked[4][:2], claimed[4][:2])
                opened = fresh(before, worker.__name__)
                spent = fresh(after, worker.__name__)
                self.assertEqual((opened["spent"], opened["successor"], opened["answer"]),
                                 (1, None, RETURN if early else None))
                self.assertEqual((spent["spent"], spent["answer"], spent["successor"]["provider"]),
                                 (2, RETURN, "Unknown"))
                self.assertEqual(spent["successor"]["key"], ["awake", "last"])
                self.assertEqual(spent["decision"], opened["decision"])
                for state in (asked, claimed):
                    self.refused(state, "agent", WAKE, 1150)
                    self.refused(state, "owner", ["Rollback", state[1][1]], 1150)
                for role in (A, B):
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(claimed, role, "restart-" + role, 1150)))

    def test_live_ask_checks_adoption_counter_heights_and_grant_with_or_without_key(self):
        for state, _ in self.lost_grant():
            ticket = state[1][2][0]
            changes = [((0, 1), ["Turn", ["Rest"]]), ((0, 2), ["At", ["Zero"]]),
                       ((2, 1, 2), "question"), ((2, 3), 1133), ((2, 3), 1159), ((2, 5), "Spaced1"),
                       ((3, ticket), []), ((3, ticket, 1), "changed"), ((5, 4, 2, 1, 1), "other-base"),
                       ((4, 2, "claim", 1, 2, 6), "wrong-report"), ((4, 3, 4), [1, [], []])]
            if state[2][4]:
                changes.extend([((2, 4, 2), 1140), ((2, 4, 2), 1155), ((4, 2, "last"), ["closed"])])
            for path, value in changes:
                changed = deepcopy(state)
                part = changed
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
                for signal in (self.ask_read, ["ReleaseHistory", TARGET]):
                    with self.subTest(path=path, value=value, signal=signal):
                        self.assertEqual(self.issue(changed, "runner", signal, "wrong", 1154)[3], ["wrong", []])
            partial = deepcopy(state)
            del partial[5][4]
            self.assertIsNone(self.issue(partial, "runner", self.ask_read, "waiting", 1154))
            current = self.client_read(partial, A, "available", 1155)
            self.assertEqual(current, self.client_read(state, A, "available", 1155))
            if not state[2][4]:
                live = model_flat.live_start(current)
                self.assertEqual(self.issue(partial, A, next(live), "available-start", 1156)[0], "ModelStarted")
                live.close()

    def test_a_waiting_release_read_does_not_block_the_successor_outcome(self):
        for code in (None, 200, 402):
            with self.subTest(code=code):
                _, state, _, request, _, (client, cmd, _) = self.second_call(
                    (A, A, False), False, lost=code is None, refusal=code == 402)
                if code is None:
                    cmd = model_flat.report(**self.read_flat(state, client, "reset", 1146),
                                            client=client, request=request, status=None, data=None)
                kind, complete, *_ = self.issue(state, client, cmd, "outcome", 1149)
                self.assertEqual(kind, "Note" if code == 200 else "ModelReported")
                partial = deepcopy(state)
                del partial[5][4]
                self.assertIsNone(self.issue(partial, "runner", self.ask_read, "waiting", 1148))
                actual, after, *_ = self.issue(partial, client, cmd, "outcome", 1149)
                self.assertEqual(actual, kind)
                self.assertEqual(after[5][5][1], TARGET[1:])
                del complete[5][4]
                self.assertEqual(after, complete)
                self.assertEqual(self.issue(after, "runner", self.ask_read, "ended", 1150)[3], ["ended", []])

    def test_ask_selector_requires_a_live_successor_and_cannot_recover_a_wake(self):
        (asked, before), (_, after) = self.lost_grant()
        for role in ("agent", "owner", "helper", A, B):
            self.refused(asked, role, self.ask_read, 1154)
        for data in (before, after):
            for target in (TARGET, [], "NoReply", None):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    worker.recover(**dict(data, latest=dict(data["latest"], target=target)))
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                view["receipts"][0]["details"][1][-1] = ["Released"]
            with self.assertRaisesRegex(ValueError, "wrong live phase"):
                worker.recover(**changed)
        held, data, _, _, decision = self.held()
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        reported, *_ = self.lost_again((A, A, False), 200, None)
        refused, _ = self.finish()
        waiting, _, _ = self.fresh_question((A, A, False))
        for other in (waiting, held, closed, reported, refused):
            self.assertEqual(self.issue(other, "runner", self.ask_read, "wrong", 1154)[3], ["wrong", []])

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the live Ask with the adopted repair")
    def test_mm2_checks_the_repair_and_both_balances_before_a_second_report(self):
        cases, atoms = [], {}
        roles = {key: role for role, key in model_clients.KEYS.items()}

        def atom(value):
            return atoms.setdefault(json.dumps(value), f"value{len(atoms)}")

        def assignment(fields):
            claim = fields[2]
            return atom(fields), *(claim[:2] if claim else ("Free", "Free"))

        def evidence(state, data):
            # The worker already checked the terms of the simulated block entries.
            latest = data["latest"]
            receipt, = latest["result"]["views"]["observer"]["receipts"]
            _, (position, old, first), count, _, entry, decision, _, phase = receipt["details"][1]
            yield from debit_facts(entry, decision, phase)
            tag, step, fields, _ = phase
            base = entry[1][1][1]
            yield "AtHead", str(position), old, first, str(count), tag, step, base, *assignment(fields)

            # Compare three separate observations of the uncompressed state.
            history = self.history(state, [], "head", 1150)["receipt"]
            _, _, count, _, (_, report, _, (outcome, _)) = history["details"][1]
            _, (fields, _, (_, n, (_, store, (_, event, ask), past))), writer, _ = report
            client, start, _ = fields[2]
            yield ("FirstGap", str(count), event, ask, start, client, str(n[1]), store[1],
                   atom([store, past]), writer, *outcome)

            _, live = self.apply(state, "runner", ["Inspect"], "live", 1151)
            facts, store, (job, (_, event, step), *fields) = live["state"]
            _, (turn,), (_, counter), (_, past), (mode, number) = facts
            yield ("LiveAsk", turn, str(counter[1]), mode, str(number[1]), atom([store, past]),
                   job, event, step, *assignment(fields))
            yield from self.adoption_facts(state, store, 1152)
            if "last" in latest["inclusions"]:
                observed = latest["inclusions"]["last"]["views"]["observer"]
                yield "StartSubmission", roles[observed["signer"]], step, observed["deploy"]

        for config, early in product(claim_orders(), (False, True)):
            for state, data in self.lost_grant(config, early=early):
                facts = list(evidence(state, data))
                proof = worker.recover(**data)
                if proof["spent"] == 1:
                    result = ("OpenAfterRelease", "release", "awake")
                else:
                    result = ("ClaimedAfterRelease", "release", "awake", proof["successor"]["client"], "last")
                cases.append((facts, result))
                cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(OpenAfterRelease=12, ClaimedAfterRelease=12, withheld=12 * (85 + 89)))

    def read_held(self, state, data):
        pinned = self.observe_release(state, data, 1150)
        expected = self.discover_live(state, data, pinned, self.held_read, "discover", 1153)
        self.assertEqual((expected["phase"], expected["spent"], expected["proposal"]), ("Reported", 2, []))
        return expected

    def lost_again(self, config, first, second):
        claimed, data, _, requests = self.before_report(config, first, second)
        client = claimed[2][4][0]
        report = model_flat.report(**self.read_flat(claimed, client, "after-reset", 1149),
                                   client=client, request=requests[1], status=None, data=None)
        state, _ = self.issue_fresh(data, claimed, client, report, "unknown", 1150)
        self.assertEqual(state[0], claimed[0])
        self.read_held(state, data)
        return state, data

    def test_discover_both_reports_after_either_connection_resets(self):
        for config in claim_orders():
            baseline = None
            for first, second in product((None, 200, 402), repeat=2):
                with self.subTest(config=config, first=first, second=second):
                    state, data = self.lost_again(config, first, second)
                    proof = fresh(data, worker.__name__)
                    for view, status in ((proof, first), (proof["successor"], second)):
                        self.assertEqual((view["provider_status"], view["answer"], view["response"]),
                                         (status, None, None))
                    blind = worker.recover(**dict(data, provider=data["provider"][:1]))
                    snapshot = state, data["latest"], blind
                    if baseline is None:
                        baseline = snapshot
                    self.assertEqual(snapshot, baseline)
                    self.assertEqual(self.issue(state, "runner", self.refusal_read, "wrong", 1154)[3], ["wrong", []])
                    self.refused(state, "agent", WAKE, 1155)
                    self.refused(state, "owner", ["Rollback", state[1][1]], 1155)
                    for role in (A, B):
                        with self.assertRaises(ValueError):
                            next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1155)))

    def test_discover_each_late_writer_without_supplying_the_release_key(self):
        for config, compact, reverse in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, reverse=reverse):
                data, state, arrivals = self.missing_again(config, compact)
                if reverse:
                    arrivals.reverse()
                for i, (role, signal, writer) in enumerate(arrivals):
                    state, _ = self.issue_fresh(data, state, role, signal, writer, 1148 + i)
                    self.read_held(state, data)
                    proof = fresh(data, worker.__name__)
                    for view, ref in ((proof, RETURN), (proof["successor"], "second-late")):
                        self.assertEqual(view["answer"], ref if writer == ref or i else None)
                    self.refused(state, role, signal, 1154)
                self.assertEqual((len(data["destination"]), self.handler.served), (2, 5))

    def test_only_the_exact_live_second_hold_can_select_a_pair(self):
        config = (A, A, False)
        before, _, _, _ = self.before_report(config, None, 402)
        held, *_ = self.held()
        refused, _ = self.finish()
        for other in (before, held, refused):
            self.assertEqual(self.issue(other, "runner", self.held_read, "wrong", 1154)[3], ["wrong", []])
        data, state, arrivals = self.missing_again()
        self.read_held(state, data)
        with self.assertRaisesRegex(ValueError, "second debit needs the first refusal"):
            model_flat.recover(**self.history(state, [], "history", 1154))
        for site, changed in self.mixed_stores(state):
            with self.subTest(site=site):
                self.assertEqual(self.issue(changed, "runner", self.held_read, "wrong", 1154)[3], ["wrong", []])
        for role in ("agent", "owner", "helper", A, B):
            self.refused(state, role, self.held_read, 1154)
        for position in (4, 5):
            partial = deepcopy(state)
            del partial[5][position]
            self.assertIsNone(self.issue(partial, "runner", self.held_read, "waiting", 1154))
            for role, signal, writer in arrivals:
                self.assertEqual(self.issue(partial, role, signal, writer, 1155)[0], "LateAnswer")
        for path, value in (((0, 1), ["Turn", ["Rest"]]), ((0, 2), ["At", ["Zero"]]), ((0, 3, 1), ["Nil"]),
                            ((2, 4), "missing"), ((2, 7, 0), A), ((4, 3, 1), 1), ((4, 3, 4), [1, [], []]),
                            ((4, 2, "claim", 1, 2, 6), "unknown"), ((4, 2, "claim", 1, 1), 1137),
                            ((5, 4, 3, 0), model_outage.REFUSED), ((5, 5, 1, 0), "awake"),
                            ((5, 5, 2, 1, 0, 2, 2), 1150), ((5, 5, 2, 1, 2, 2, 3), ["Nil"])):
            changed = deepcopy(state)
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            for signal in (self.held_read, ["ReleaseHistory", TARGET]):
                with self.subTest(path=path, signal=signal):
                    self.assertEqual(self.issue(changed, "runner", signal, "wrong", 1154)[3], ["wrong", []])

    def test_second_hold_after_a_known_402_has_no_owner_release(self):
        waiting, _, _ = self.fresh_question((A, A, False))
        first, _, refusal = self.exchange(waiting, A, "claim", 1121, 402)
        refused = self.lose_receipt(first, A, refusal, "credit", 1128)
        wake = ["ResumeModel", "fresh", "question", "claim", "credit"]
        asked, _ = self.apply(refused, "agent", wake, "awake", 1136)
        second, _, missing = self.exchange(asked, B, "last", 1143, 402, lost=True)
        for state in (asked, second):
            self.assertEqual(self.issue(state, "runner", self.ask_read, "wrong", 1146)[3], ["wrong", []])
        held = self.lose_receipt(second, B, missing, "unknown", 1147)
        ordinary = model_flat.recover(**self.history(held, [], "history", 1154))
        self.assertEqual((ordinary["status"], ordinary["spent"], ordinary["prior"][0]), ("NoReply", 2, 1))
        self.assertEqual(self.issue(held, "runner", self.held_read, "wrong", 1155)[3], ["wrong", []])

    def test_discovery_cannot_substitute_a_different_read_or_publish_a_wake(self):
        data, state, arrivals = self.missing_again()
        for i, (role, signal, writer) in enumerate(arrivals):
            state, _ = self.issue_fresh(data, state, role, signal, writer, 1148 + i)
        self.read_held(state, data)
        for target in (TARGET, [], "Held", None):
            with self.subTest(target=target), self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(data["latest"], target=target)))
        for path, value in (((1, 1), "awake"), ((2,), 6), ((7,), ["Released"]), ((7, 4), "missing"),
                            ((7, 6, 0), RETURN), ((7, 6, 2), arrivals[0][1][-1])):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1]
                for index in path[:-1]:
                    part = part[index]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both NoReply records")
    def test_mm2_checks_the_two_reports_independently_of_late_bytes(self):
        cases, atoms = [], {}

        def atom(value):
            return atoms.setdefault(json.dumps(value), f"value{len(atoms)}")

        def gaps(state, data, *, include_requests=False):
            receipt, = data["latest"]["result"]["views"]["observer"]["receipts"]
            _, target, _, _, entry, decision, _, phase = receipt["details"][1]
            yield from debit_facts(entry, decision, phase)
            tag, step, (_, _, (holder, start, _), _), _, writer, at, _ = phase
            yield "SecondReport", tag, step, start, holder, writer, str(at)

            # Project the two uncompressed histories and the live state
            # separately. Keep actual Step IDs out of the shared context.
            for key, read in ((target, "first"), ([], "last")):
                record = self.history(state, key, read, 1154)["receipt"]
                _, query, count, link, (_, report, _, (outcome, _)) = record["details"][1]
                _, (fields, base, wait), writer, at = report
                yield "ReportBase", writer, base
                _, n, (_, store, (_, event, ask), past) = wait
                client, start, _ = fields[2]
                if include_requests:
                    original = model_counted.convert(model_flat.restore(wait), expand=True)
                    request = model_encoding_worker.reconstruct(self.run_id, original, fields[:3], fields[3])
                    yield "Assigned", ask, client, start, atom(request["payload"].hex())
                frozen = (event, ask, start, client, str(n[1]), store[1], atom([store, past]), writer)
                if key:
                    yield "FirstGap", str(query[0]), *frozen, *outcome
                else:
                    yield "LastGap", str(count), *link, *frozen, str(at), *outcome
            _, live = self.apply(state, "runner", ["Inspect"], "live", 1155)
            facts, store, (job, event, step, start, writer, at, outcome, assignment, _) = live["state"]
            _, (turn,), (_, counter), (_, past), (mode, number) = facts
            yield ("LiveGap", turn, str(counter[1]), mode, str(number[1]), atom([store, past]),
                   job, event, step, start, assignment[0], writer, str(at), *outcome)
            yield from self.adoption_facts(state, store, 1156)

        for config, first, second in product(claim_orders(), (None, 200, 402), (None, 200, 402)):
            state, data = self.lost_again(config, first, second)
            facts = [*gaps(state, data), ("CheckHold",)]
            cases.append((facts, ("Held", "release", "question", "claim", "missing", "awake", "last", "unknown")))
            cases.extend(broken_reports(facts))

        for config, compact, reverse in product(claim_orders(), (False, True), (False, True)):
            data, state, arrivals = self.missing_again(config, compact)
            if reverse:
                arrivals.reverse()
            for i, (role, signal, writer) in enumerate(arrivals):
                state, _ = self.issue_fresh(data, state, role, signal, writer, 1148 + i)
            self.read_held(state, data)
            facts = list(gaps(state, data, include_requests=True))
            receipt, = data["latest"]["result"]["views"]["observer"]["receipts"]
            _, (_, old, first), _, _, _, _, late, phase = receipt["details"][1]
            for step, start, (writer, _, body) in ((old, first, late), (phase[1], phase[2][2][1], phase[-1])):
                facts.append(("LateAt", step, start, writer, atom(model_body.response_bytes(body).hex())))
            for client, signal, writer in arrivals:
                facts.append(("Submitted", signal[3], signal[5], client, writer,
                              atom(model_body.response_bytes(signal[-1]).hex())))
            for _, row in data["provider"][1:]:
                raw = base64.b64decode(row["body"])
                meta = json.loads(raw)["metadata"]
                facts.append(("Returned", row["request_deploy_id"], meta["start"], meta["assignment"][2][0],
                              str(row["status"]), atom(raw.hex()), atom(base64.b64decode(row["response_body"]).hex())))
            cases.append((facts, ("BothLate", "release", "missing", RETURN, "unknown", "second-late")))
            cases.extend(broken_reports(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Held=54, BothLate=24, withheld=54 * 105 + 24 * 150))
