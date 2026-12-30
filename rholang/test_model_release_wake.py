"""Recover the owner's release with neither its verdict nor the first report key."""
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_clients, model_flat, model_fresh_release_worker as worker,
               model_release_refusal)
from .test_model_claim import claim_orders
from .test_model_fresh_release import ReleaseScenario, RETURN, TARGET, WAKE
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


RELEASE = ["ReleaseHistory", "Released"]


class ReleaseWake(ReleaseScenario, unittest.TestCase):
    controller = model_release_refusal.ReleaseRefusal(A, 2000)

    def test_rendered_wake_rechecks_the_adoption_without_a_slot_lookup(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        checks = source.split("contract releasedAttempt(", 1)[1].split("contract readRelease(", 1)[0]
        self.assertNotRegex(checks, r"lookupNote!|peekNote!|cell!|archive!")
        self.assertEqual(source.count("wakeStep!("), 1)
        for call in ('releasedAttempt!(facts, store, job, decisions, *prior)',
                     'releasedAttempt!(facts, store, job, journal.nth(0), *prior)',
                     'wakeStep!(actor, signal, identity, facts, store, job, height, *out)'):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    def discover(self, state, data, at=1131):
        # Keep the Buffer and the two earlier targets. No first key is
        # supplied to either the new runner or the replacement worker.
        self.observe_pair(state, data, [data[k]["target"] for k in ("original", "reply")], at)
        same, result = self.submit(state, "runner", RELEASE, "discover-release", at + 2)
        self.assertEqual(same, state)
        data["latest"] = dict(read="discover-release", result=result, target="Released",
                              inclusions=data["latest"]["inclusions"])
        receipt, = result["views"]["observer"]["receipts"]
        pinned = self.issue(state, "runner", ["ReleaseHistory", TARGET], "pinned", at + 2)
        self.assertEqual(receipt["details"][1], model_flat.pack(pinned[3][1]))
        audit = fresh(data, worker.__name__)
        self.assertEqual((audit["phase"], audit["proposal"], audit["spent"], audit["successor"]),
                         ("Released", WAKE, 1, None))
        return audit

    def closed(self, config=(A, A, False), compact=False, placement=2):
        held, data, log, answer, decision = self.held(config, compact)
        self.assertEqual(self.issue(held, "runner", RELEASE, "early", 1129)[3], ["early", []])
        self.refused(held, "agent", WAKE, 1129)
        if placement == 0:
            held, _ = self.issue_fresh(data, held, config[1], answer, RETURN, 1129)
        state, verdict = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        self.assertIsNone(verdict)
        if placement == 1:
            state, _ = self.issue_fresh(data, state, config[1], answer, RETURN, 1131)
        self.assertEqual(state[4][3], held[4][3])
        proof = self.discover(state, data)
        self.assertEqual(proof["answer"], RETURN if placement < 2 else None)
        self.assertEqual(proof["decision"], ["release", 1130, decision])
        return state, data, proof, answer, log

    def test_lost_owner_and_wake_verdicts_do_not_repeat_the_question(self):
        for config, compact, placement in product(claim_orders(), (False, True), range(3)):
            with self.subTest(config=config, compact=compact, placement=placement):
                state, data, proof, answer, log = self.closed(config, compact, placement)
                for role in (A, B):
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1134)))
                asked, verdict = self.issue_fresh(data, state, "agent", proof["proposal"], "awake", 1135)
                self.assertIsNone(verdict)
                if placement == 2:
                    asked, _ = self.issue_fresh(data, asked, config[1], answer, RETURN, 1136)
                self.assertEqual(asked[0][3], state[0][3])
                self.assertEqual(asked[4][3], state[4][3])
                self.assertEqual(self.issue(asked, "runner", RELEASE, "stale", 1137)[3], ["stale", []])
                self.refused(asked, "agent", proof["proposal"], 1137)
                self.refused(asked, config[1], answer, 1137)
                same, result = self.submit(asked, "runner", ["ReleaseHistory", "Ask"], "after", 1138)
                self.assertEqual(same, asked)
                data["latest"].update(read="after", result=result, target="Ask")
                later = fresh(data, worker.__name__)
                self.assertEqual((later["phase"], later["spent"], later["answer"], later["proposal"]),
                                 ("Ask", 1, RETURN, []))
                self.assertEqual(later["decision"], proof["decision"])
                self.assertEqual(later["writers"].count("awake"), 1)
                self.assertEqual(self.handler.served, 4)
                self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])

    def test_the_same_wake_survives_zero_or_one_handler_arrival(self):
        for config in claim_orders():
            for outcome in (None, 200, 402):
                data, state = self.interrupt_fresh(config, accepted=outcome is not None, refusal=outcome == 402)
                report = ["ReportModel", ["Number", 12], "fresh", "question", [state[1][1], "Compact1"],
                          "claim", ["NoReply"]]
                held, _ = self.issue_fresh(data, state, config[1], report, "missing", 1128)
                decision = ["SupersedeModel", *report[1:4], state[1][1], "claim", "missing", "owner"]
                closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
                proof = self.discover(closed, data)
                self.assertEqual((proof["answer"], proof["provider_status"]), (None, outcome))
                self.assertEqual(self.handler.served, 3 + (outcome is not None))
                if outcome is None:
                    blind = closed, data["latest"], proof
                else:
                    self.assertEqual((closed, data["latest"], dict(proof, provider="Unknown", provider_status=None)),
                                     blind)

    def test_only_the_winning_wake_can_supply_the_next_step(self):
        state, original, proof, _, _ = self.closed()
        for first, second in (("left-wake", "right-wake"), ("right-wake", "left-wake")):
            data = deepcopy(original)
            asked, _ = self.issue_fresh(data, state, "agent", proof["proposal"], first, 1135)
            same, result = self.submit(asked, "agent", proof["proposal"], second, 1135, "block-only")
            self.assertEqual(same, asked)
            same, read = self.submit(asked, "runner", ["ReleaseHistory", "Ask"], "after", 1136)
            self.assertEqual(same, asked)
            data["latest"].update(read="after", result=read, target="Ask")
            audit = fresh(data, worker.__name__)
            self.assertEqual((audit["writers"][-1], audit["spent"], audit["proposal"]), (first, 1, []))
            # Both terms are identical. A finalized submission alone cannot name the winner.
            data["latest"]["inclusions"][first] = result
            with self.assertRaises(ValueError):
                worker.recover(**data)

    def test_read_and_wake_require_the_live_repair_and_exact_release(self):
        state, data, _, _, _ = self.closed()
        ticket = state[1][2][0]
        for path, value in (
                ((3, ticket), None), ((3, ticket), []), ((3, ticket, 1), "other"), ((3, ticket, 0, 3), "Augment"),
                ((0, 1), ["NoTurn"]), ((0, 2), ["At", ["Zero"]]), ((0, 4), ["Model", ["Zero"]]),
                ((2, 5), "other"), ((4, 1), ["other", "claim"]), ((4, 3, 1), 2),
                ((4, 2, "claim", 1, 2, 6), "other"), ((4, 2, "claim", 1, 1), 1140),
                ((5, 4, 2, 1, 1), "other-base")):
            with self.subTest(path=path, value=value):
                changed = deepcopy(state)
                field = changed
                for k in path[:-1]:
                    field = field[k]
                if value is None:
                    del field[path[-1]]
                else:
                    field[path[-1]] = value
                for signal in (RELEASE, ["ReleaseHistory", TARGET]):
                    self.assertEqual(self.issue(changed, "runner", signal, "bad", 1135)[3], ["bad", []])
                if path[0] != 5:  # Wake has no private slot dependency.
                    self.refused(changed, "agent", WAKE, 1135)
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.refused(state, role, RELEASE, 1135)
        for role in model_clients.KEYS.keys() - {"agent"}:
            self.refused(state, role, WAKE, 1135)
        for i in range(1, len(WAKE)):
            self.refused(state, "agent", [*WAKE[:i], "other", *WAKE[i + 1:]], 1135)
        for target in (TARGET, [], "Ask", "Noted", "NoReply"):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(data["latest"], target=target)))
        for writer in ("claim", "missing", "release"):
            changed = deepcopy(data)
            del changed["latest"]["inclusions"][writer]
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                worker.recover(**changed)
        for view in data["latest"]["result"]["views"].values():
            view["receipts"][0]["details"][1][-1] = ["Archived"]
        with self.assertRaisesRegex(ValueError, "wrong live phase"):
            worker.recover(**data)

    def test_a_missing_slot_stalls_only_the_read(self):
        state, _, _, answer, _ = self.closed()
        partial = deepcopy(state)
        del partial[5][4]
        self.assertIsNone(self.issue(partial, "runner", RELEASE, "wait", 1134))
        late, accepted = self.apply(partial, A, answer, RETURN, 1135)
        self.assertEqual(accepted["kind"], "LateAnswer")
        awake, receipt = self.apply(late, "agent", WAKE, "awake", 1136)
        self.assertEqual(receipt["kind"], "Ask")
        self.assertEqual(awake[4][3], state[4][3])
        self.assertEqual(self.issue(awake, "runner", RELEASE, "ended", 1137)[3], ["ended", []])

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the release with the live job")
    def test_mm2_matches_the_first_report_and_current_adoption_before_wake(self):
        cases, atoms = [], {}
        roles = {key: role for role, key in model_clients.KEYS.items()}

        def context(store, past):
            return atoms.setdefault(json.dumps([store, past]), f"context{len(atoms)}")

        for config, placement in product(claim_orders(), range(3)):
            state, data, proof, _, _ = self.closed(config, placement=placement)
            latest = data["latest"]
            receipt, = latest["result"]["views"]["observer"]["receipts"]
            _, (pos, ask, start), head, _, entry, (owner, _, command), _, (phase,) = receipt["details"][1]
            old, (_, (fields, base, (_, n, frozen)), report, _), _, (outcome, debit) = entry
            event, spent, limit, grant, _ = debit
            _, number, *target, role = command
            block = latest["inclusions"][owner]["views"]["observer"]
            facts = [
                ("Report", fields[2][0], frozen[2][1], old, fields[2][1], frozen[1][1], str(n[1]), report, *outcome),
                ("FirstDebit", event, str(spent), str(limit), *grant),
                ("Owner", owner, role, str(number[1]), *target),
                ("Included", roles[block["signer"]], command[0], block["deploy"]),
                ("AtRelease", str(pos), ask, start, str(head), phase, base),
            ]
            # Re-read the head and the live cell separately on the same fixed copy.
            history = self.history(state, [], "head", 1134)["receipt"]
            _, _, count, _, (_, record, _, (body, _)) = history["details"][1]
            _, (fields, _, (_, n, (_, store, (_, event, step), past))), writer, _ = record
            client, key, _ = fields[2]
            facts.append(("FirstGap", str(count), event, step, key, client, str(n[1]), store[1],
                          context(store, past), writer, *body))
            _, live = self.apply(state, "runner", ["Inspect"], "live", 1135)
            (_, (_, (turn,)), (_, counter), (_, past), (mode,)), store, job = live["state"]
            ticket, check, repair, choice, _ = store[2]
            _, adoption = self.apply(state, "runner", ["Decision", ticket], "adoption", 1136)
            choice_cmd, writer, kind, (_, origin), (_, active) = adoption["details"][2]
            facts.extend([("LiveRelease", turn, str(counter[1]), mode, context(store, past), *job),
                          ("Manifest", ticket, check, repair, choice),
                          ("Adoption", *choice_cmd, writer, kind, origin, active)])
            cases.append((facts, tuple(proof["proposal"])))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(ResumeModel=18, withheld=18 * sum(map(len, facts))))
