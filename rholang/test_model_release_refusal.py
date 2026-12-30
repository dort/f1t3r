"""Two debits, one refusal. Only the first call can supply a late answer."""
import base64
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_clients, model_flat, model_fresh_release_worker as worker,
               model_outage, model_release_refusal)
from .test_model_claim import claim_orders
from .test_model_fresh_release import RETURN, TARGET, WAKE, SecondCall, release_facts
from .test_model_refusal import ERROR
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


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

        # The handler also records the wall time of each independent run.
        def exchanges(snapshot):
            return [(at, {k: v for k, v in row.items() if k != "time"}) for at, row in snapshot["provider"]]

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

    def test_ordinary_readers_still_require_a_preceding_refusal(self):
        state, data = self.finish()
        with self.assertRaisesRegex(ValueError, "second debit needs the first refusal"):
            model_flat.recover(**self.history(state, [], "history", 1154))
        with self.assertRaisesRegex(ValueError, "inconsistent refusal count"):
            model_flat.recover(**self.read_flat(state, "runner", "balance", 1154), limit=2)
        self.assertEqual(self.observe_release(state, data, 1155)["details"][1][-1], ["Archived"])
        for role in A, B, "owner", "agent", "helper":
            self.refused(state, role, self.refusal_read, 1160)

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
        for call in ("refusedRelease!(facts, store, job, index, height, journal.nth(2), *result)",
                     "lookupNote!(index, [], *head)",
                     "resolvedNote!(facts, store, job, index, [count - 1, old, first], height, steps, *prior)"):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check both calls")
    def test_mm2_needs_both_ends_of_the_one_refusal_and_both_logs(self):
        cases, atoms = [], {}
        for config, compact, earlier in product(claim_orders(), (False, True), (False, True)):
            _, data = self.finish(config, compact, earlier)
            proof = worker.recover(**data)
            facts = release_facts(config, data, proof, atoms)
            cases.append((facts, ("Exhausted", "release", RETURN, "awake", "last", "second-report")))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Exhausted=24, withheld=24 * 83))
