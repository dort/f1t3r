"""Two debits, one refusal. Only the first call can supply a late answer."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_fresh_release_worker as worker,
               model_outage, model_release_refusal)
from .test_model_claim import claim_orders
from .test_model_fresh_release import RETURN, TARGET, WAKE, SecondCall, release_facts
from .test_model_refusal import ERROR
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


def exchanges(snapshot):
    """Compare the monitor ticks and exact handler rows across runs, excluding wall time."""
    return [(at, {k: v for k, v in row.items() if k != "time"}) for at, row in snapshot["provider"]]


class RefusalTests(SecondCall, unittest.TestCase):
    controller = model_release_refusal.ReleaseRefusal(A, 2000)
    refusal_read = ["ReleaseHistory", []]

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

    def successor_arrives_first(self, config, compact, refusal, *, stall_before_send=False):
        """Delay the original POST until the successor has returned, on either side of send."""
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
            self.assertEqual(state[0][3], claimed[0][3])
            self.read_refusal(state, data, 1151)
        else:
            offer = model_flat.pack(state[2][1])
            self.assertEqual(offer[3:], ["awake", ["Number", 13], state[1][1], writer, ["Ids", ["A", "C"]]])
            self.assertEqual(state[0][3][1], ["Add", ["Did", "open_tasks", offer[-1]], claimed[0][3][1]])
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
        self.assertEqual(worker.recover(**dict(data, provider=[prefix, second])), dict(proof, provider="Unknown"))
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
        self.assertEqual(counts, dict(Delivered=12, Exhausted=12, withheld=12 * (100 + 112 + 4)))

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

    def test_the_live_summary_both_slots_and_the_exact_decision_are_required(self):
        state, _ = self.finish()
        for position in (4, 5):
            partial = deepcopy(state)
            del partial[5][position]
            self.assertIsNone(self.issue(partial, "runner", self.refusal_read, "waiting", 1160))
            other = ["ReleaseHistory", TARGET] if position == 5 else ["ModelHistory", []]
            self.assertTrue(self.issue(partial, "runner", other, "available", 1161)[3][1])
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
        for call in ("refusedRelease!(facts, store, job, index, height, journal.nth(2), *result)",
                     "lookupNote!(index, [], *head)",
                     "resolvedNote!(facts, store, job, index, [count - 1, old, first], height, steps, *prior)"):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    def store_facts(self, state, stores):
        """Read the uncompressed evidence independently of ReleaseHistory."""
        def atom(store):
            return stores.setdefault(json.dumps(store), f"store{len(stores)}")

        for target, read in ((TARGET, "first"), ([], "second")):
            receipt = self.history(state, target, read, 1154)["receipt"]
            step, (_, attempt, writer, _), _, _ = receipt["details"][1][-1]
            fields, _, (_, _, context) = attempt
            frozen = context[1]
            yield "FrozenStore", step, fields[2][1], writer, frozen[1], atom(frozen)
        _, receipt = self.apply(state, "runner", ["Inspect"], "live", 1155)
        facts, store, (job, event, step, start, writer, at, _) = receipt["state"]
        _, (_, (turn,)), _, _, (mode,) = facts
        yield "LiveStore", turn, mode, job, event, step, start, writer, str(at), store[1], atom(store)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check both calls")
    def test_mm2_needs_the_live_store_both_ends_of_the_refusal_and_both_logs(self):
        cases, atoms, stores = [], {}, {}
        for config, compact, earlier in product(claim_orders(), (False, True), (False, True)):
            state, data = self.finish(config, compact, earlier)
            proof = worker.recover(**data)
            evidence = release_facts(config, data, proof, atoms)
            facts = [*evidence, *self.store_facts(state, stores)]
            cases.append((facts, ("Exhausted", "release", RETURN, "awake", "last", "second-report")))
            cases.extend(broken_relay_evidence(facts))
            for _, changed in self.mixed_stores(state):
                cases.append(([*evidence, *self.store_facts(changed, stores)], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Exhausted=24, withheld=24 * (112 + 3)))
