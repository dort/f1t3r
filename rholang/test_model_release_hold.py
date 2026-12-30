"""Recover a first NoReply before the owner decides, without either client's key."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, model_body, model_clients, model_flat, model_fresh_outcome as worker,
               model_release_refusal)
from .test_model_claim import claim_orders
from .test_model_fresh_release import RETURN, SecondCall, TARGET, WAKE
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh
from .test_task_tool import SECOND


DISCOVER = ["ModelClaim", []]
PINNED = ["ModelClaim", TARGET[1]]


class FirstHold(SecondCall, unittest.TestCase):
    controller = model_release_refusal.ReleaseRefusal(A, 2000)

    def discover(self, state, data):
        self.observe_pair(state, data, [data[k]["target"] for k in ("original", "reply")], 1130)
        same, result = self.submit(state, "runner", DISCOVER, "discover", 1132)
        self.assertEqual(same, state)
        latest = data["latest"]
        latest.update(read="discover", target=[], result=result)
        proof = worker.recover(**data)
        same, pinned = self.submit(state, "runner", PINNED, "pinned", 1132)
        self.assertEqual(same, state)
        known = dict(latest, result=pinned, target=TARGET[1:], read="pinned")
        self.assertEqual(worker.recover(**dict(data, latest=known)), proof)
        self.assertEqual((proof["key"], proof["status"], proof["spent"], proof["writer"]),
                         (TARGET[1:], "NoReply", 1, "missing"))
        self.assertFalse({"proposal", "command", "request", "relay"} & proof.keys())
        return proof

    def reset(self, config, status):
        data, state = self.interrupt_fresh(config, accepted=status is not None, refusal=status == 402)
        self.assertEqual(self.issue(state, "runner", DISCOVER, "early", 1127)[3], ["early", []])
        report = ["ReportModel", ["Number", 12], "fresh", "question", [state[1][1], "Compact1"], "claim", ["NoReply"]]
        held, verdict = self.issue_fresh(data, state, config[1], report, "missing", 1128)
        self.assertIsNone(verdict)
        self.assertEqual(held[:2], state[:2])
        self.assertEqual(held[4][3], state[4][3])
        return held, data

    def test_losing_the_step_and_report_verdict_before_any_release(self):
        for config in claim_orders():
            for status in (None, 200, 402):
                state, data = self.reset(config, status)
                proof = self.discover(state, data)
                self.assertEqual(fresh(data, worker.__name__), proof)
                self.assertEqual((proof["answer"], proof["provider_status"]), (None, status))
                self.assertEqual(self.handler.served, 3 + (status is not None))
                blind = dict(proof, provider_status=None, provider="Unknown")
                self.assertEqual(worker.recover(**dict(data, provider=data["provider"][:1])), blind)
                snapshot = state, data["latest"], blind
                if status is None:
                    first = snapshot
                else:
                    self.assertEqual(snapshot, first)
                for role in (A, B):
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1133)))
                change = ["Define", state[1][1], state[1][2], SECOND]
                self.refused(state, "helper", ["Answer", ["Number", 12], change], 1134)
                self.refused(state, "owner", ["Rollback", state[1][1]], 1134)
                self.refused(state, "agent", WAKE, 1134)

    def test_late_evidence_and_release_in_either_order(self):
        for config, compact, late_first in product(claim_orders(), (False, True), (False, True)):
            state, data, _, answer, decision = self.held(config, compact)
            client = config[1]
            if late_first:
                state, _ = self.issue_fresh(data, state, client, answer, RETURN, 1129)
            proof = self.discover(state, data)
            self.assertEqual(proof["answer"], RETURN if late_first else None)
            self.assertEqual(fresh(data, worker.__name__), proof)
            self.refused(state, "owner", [*decision[:-2], "unrelated", "owner"], 1133)
            closed, _ = self.issue_fresh(data, state, "owner", decision, "release", 1134)
            if not late_first:
                closed, _ = self.issue_fresh(data, closed, client, answer, RETURN, 1135)
            self.assertEqual(self.issue(closed, "runner", DISCOVER, "stale", 1136)[3], ["stale", []])
            self.assertEqual(closed[4][2]["claim"][2][::2], [RETURN, answer[-1]])
            self.assertEqual(closed[4][3], state[4][3])
            self.assertEqual(closed[0][3], state[0][3])
            self.refused(closed, client, answer, 1137)
            self.assertEqual(self.handler.served, 4)

    def test_a_second_hold_cannot_stand_for_the_first(self):
        _, released, _ = self.missing_again(lost=True)
        self.assertEqual(self.issue(released, "runner", DISCOVER, "old", 1148)[3], ["old", []])
        pair = self.issue(released, "runner", ["ReleaseHistory", "NoReply"], "both", 1148)
        self.assertEqual(pair[3][1][-1][0], "Reported")

        # A second claim after a known refusal still has its own pinned reader.
        waiting, _, _ = self.fresh_question((A, A, False))
        first, _, refusal = self.exchange(waiting, A, "claim", 1121, 402)
        refused = self.lose_receipt(first, A, refusal, "credit", 1128)
        self.assertEqual(self.issue(refused, "runner", DISCOVER, "known", 1130)[3], ["known", []])
        wake = ["ResumeModel", "fresh", "question", "claim", "credit"]
        asked, _ = self.apply(refused, "agent", wake, "awake", 1136)
        second, _, missing = self.exchange(asked, B, "last", 1143, 402, lost=True)
        held = self.lose_receipt(second, B, missing, "unknown", 1147)
        self.assertEqual(self.issue(held, "runner", DISCOVER, "wrong", 1148)[3], ["wrong", []])
        ordinary = self.issue(held, "runner", ["ModelClaim", "awake"], "later", 1148)[3][1]
        self.assertEqual((ordinary[:2], ordinary[3][0]), (["Held", "unknown"], "Linked"))

    def test_first_hold_requires_the_same_adoption_wait_and_debit(self):
        state, _, _, _, _ = self.held()
        ticket = state[1][2][0]
        for path, value in (
                ((3, ticket), None), ((3, ticket, 0, 3), "Augment"), ((5, 4, 2, 1, 1), "wrong-base"),
                ((0, 1), ["Turn", ["Think"]]), ((0, 2), ["At", ["Zero"]]), ((4, 2, "claim"), ["Superseded"]),
                ((5, 4, 2, 1, 0, 2, 2), 1129), ((5, 4, 2, 1, 0, 2, 2), 1113),
                ((4, 3, 2), 3), ((2, 4), "unrelated"), ((5, 4, 2, 1, 2, 2, 3), ["Empty"])):
            changed = deepcopy(state)
            field = changed
            for k in path[:-1]:
                field = field[k]
            if value is None:
                del field[path[-1]]
            else:
                field[path[-1]] = value
            for cmd in (DISCOVER, PINNED):
                with self.subTest(path=path, cmd=cmd):
                    self.assertEqual(self.issue(changed, "runner", cmd, "bad", 1132)[3], ["bad", []])
        self.assertEqual(self.issue(state, "runner", ["ModelClaim", "next"], "old", 1132)[3], ["old", []])
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.refused(state, role, DISCOVER, 1132)

    def test_assignment_must_fit_the_original_window_and_request_encoding(self):
        state, _, _, _, _ = self.held((A, B, False))
        fields = state[5][4][2][1][0]
        priority, through, claim, _ = fields
        self.assertEqual((priority, claim[0]), (A, B))
        claim[2] = through
        self.assertEqual(self.issue(state, "runner", DISCOVER, "early", 1132)[3], ["early", []])
        claim[2] = through + 1
        self.assertEqual(self.issue(state, "runner", DISCOVER, "eligible", 1132)[3][1][0], "Held")
        # Changing both copies to the earlier recipe preserves their agreement.
        state[2][7][2] = fields[3] = "Spaced1"
        self.assertEqual(self.issue(state, "runner", DISCOVER, "wrong", 1132)[3], ["wrong", []])

    def test_missing_slot_stalls_neither_evidence_nor_owner(self):
        state, _, _, answer, decision = self.held()
        del state[5][4]
        self.assertEqual(self.issue(state, "runner", DISCOVER, "early", 1127)[3], ["early", []])
        self.assertEqual(self.issue(state, "runner", ["ModelClaim", "next"], "old", 1131)[3], ["old", []])
        for cmd in (DISCOVER, PINNED):
            self.assertIsNone(self.issue(state, "runner", cmd, "wait", 1131))
        late, result = self.apply(state, A, answer, RETURN, 1132)
        self.assertEqual(result["kind"], "LateAnswer")
        closed, result = self.apply(late, "owner", decision, "release", 1133)
        self.assertEqual(result["kind"], "Superseded")
        self.assertEqual(self.issue(closed, "runner", DISCOVER, "stale", 1134)[3], ["stale", []])
        self.assertEqual(closed[4][3], state[4][3])

    def test_the_lookup_term_and_independent_writers_are_required(self):
        state, data = self.reset((A, A, False), 200)
        self.discover(state, data)
        latest = data["latest"]
        with self.assertRaises(ValueError):
            worker.recover(**dict(data, latest=dict(latest, target=TARGET[1:])))
        for writer in latest["inclusions"]:
            blocks = latest["inclusions"].copy()
            del blocks[writer]
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(latest, inclusions=blocks)))
        for path, value in (((1,), "another-report"), ((3, 2), 5), ((3, 4, 0), "other"),
                            ((3, 4, 3, 1, 3, 1), "other"), ((4,), ["unknown", 1131, []])):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                field = view["receipts"][0]["details"][1]
                for k in path[:-1]:
                    field = field[k]
                field[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_rendered_hold_uses_the_joined_peek_and_one_private_lookup(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        entry = source.split('["ModelClaim", target]] =>', 1)[1].split('["ReleaseHistory",', 1)[0]
        self.assertIn('@decisions <<- cell & @index <<- archive', entry)
        self.assertIn('checkedOutcome!(facts, store, job, decisions.nth(0), index, target, height, *result)', entry)
        reader = source.split("contract checkedOutcome(", 1)[1].split("contract releasedAttempt(", 1)[0]
        self.assertNotRegex(reader, r"(?:cell|archive|putResolution|writeNote)!|<- (?:cell|archive)")
        self.assertEqual(reader.count("lookupNote!("), 1)
        for call in ('lookupNote!(index, [], *frozen)',
                     'queryAttempt!(facts, store, ["Question", input, step], decisions, *live)',
                     'out!(["Held", report, lost, ["Recorded", height, count, previous, entry.nth(1)], late])'):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the unresolved attempt")
    def test_mm2_holds_without_provider_evidence_and_checks_a_late_copy_separately(self):
        atoms, cases = {}, []
        roles = {key: role for role, key in model_clients.KEYS.items()}

        def atom(value):
            return atoms.setdefault(json.dumps(value), f"value{len(atoms)}")

        def evidence(state, data):
            # The worker verifies each submitted term. Independently project
            # the claim, history, live GSLT state and decision on a fixed copy.
            self.discover(state, data)
            latest = data["latest"]
            receipt, = latest["result"]["views"]["observer"]["receipts"]
            _, writer, at, (_, _, pos, _, (step, record, _, (_, debit))), _ = receipt["details"][1]
            event, spent, cap, key, _ = debit
            yield "HeldAt", str(pos), step, key[1], writer, str(at), record[1][1]
            yield "FirstDebit", event, str(spent), str(cap), *key
            start, report = (latest["inclusions"][w]["views"]["observer"] for w in (key[1], writer))
            yield "StartSubmission", roles[start["signer"]], step, start["deploy"]
            yield "ReportSubmission", roles[report["signer"]], step, key[1], report["deploy"]

            head = self.history(state, [], "head", 1133)["receipt"]
            _, _, count, _, (_, (_, (fields, base, wait), author, _), _, (body, _)) = head["details"][1]
            _, number, (_, repair, (_, source, ask), past) = wait
            client, grant, _ = fields[2]
            yield "ReportBase", author, base
            yield ("FirstGap", str(count), source, ask, grant, client, str(number[1]), repair[1],
                   atom([repair, past]), author, *body)

            _, live = self.apply(state, "runner", ["Inspect"], "live", 1134)
            facts, store, (job, event, ask, grant, report, at, outcome, assignment, _) = live["state"]
            _, (turn,), (_, counter), (_, past), (mode, number) = facts
            yield ("LiveGap", turn, str(counter[1]), mode, str(number[1]), atom([store, past]),
                   job, event, ask, grant, assignment[0], report, str(at), *outcome)
            ticket, check, active, choice, _ = store[2]
            yield "Manifest", ticket, check, active, choice
            _, record = self.apply(state, "runner", ["Decision", ticket], "adoption", 1135)
            command, owner, kind, (_, origin), (_, current) = record["details"][2]
            yield "Adoption", *command, owner, kind, origin, current

        for config in claim_orders():
            for status in (None, 200, 402):
                state, data = self.reset(config, status)
                facts = [*evidence(state, data), ("CheckFirst",)]
                cases.append((facts, ("Unresolved", "question", "claim", "missing")))
                cases.extend(broken_relay_evidence(facts))
            for compact in (False, True):
                held, data, _, answer, _ = self.held(config, compact)
                state, _ = self.issue_fresh(data, held, config[1], answer, RETURN, 1129)
                facts = list(evidence(state, data))
                latest = data["latest"]
                receipt, = latest["result"]["views"]["observer"]["receipts"]
                proof, *_ = worker.recorded(receipt, self.run_id, latest["read"], "question")
                writer, _, body = receipt["details"][1][-1]
                row = data["provider"][-1][1]
                raw = base64.b64decode(row["body"])
                meta = json.loads(raw)["metadata"]
                facts.extend([
                    ("LateAt", *proof["key"], writer, atom(model_body.response_bytes(body).hex())),
                    ("Submitted", answer[3], answer[5], config[1], RETURN,
                     atom(model_body.response_bytes(answer[-1]).hex())),
                    ("Assigned", proof["key"][0], proof["client"], proof["key"][1], atom(proof["request_body"])),
                    ("Returned", row["request_deploy_id"], meta["start"], meta["assignment"][2][0],
                     str(row["status"]), atom(raw.hex()), atom(base64.b64decode(row["response_body"]).hex())),
                ])
                cases.append((facts, ("LateOnHold", "question", "claim", "missing", RETURN)))
                cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Unresolved=18, LateOnHold=12, withheld=len(cases) - 30))
