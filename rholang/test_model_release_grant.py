"""A replacement has Buffer and Pause but neither fresh writer nor an outcome."""
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, model_clients, model_flat, model_fresh_claim as worker,
               model_fresh_relay, model_release_refusal)
from .test_model_claim import claim_orders
from .test_model_fresh_release import SecondCall, WAKE
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh
from .test_task_tool import SECOND


DISCOVER = ["ModelClaim", "buffer", "rest"]


class FirstGrant(SecondCall, unittest.TestCase):
    controller = model_release_refusal.ReleaseRefusal(A, 2000)

    def discover(self, state, data):
        pinned = worker.recover(**data)
        same, result = self.submit(state, "runner", DISCOVER, "discover", 1127)
        self.assertEqual(same, state)
        data["latest"].update(read="discover", target=[], result=result)
        proof = worker.recover(**data)
        self.assertEqual(proof, pinned)
        self.assertEqual((proof["status"], proof["spent"], proof["key"]),
                         ("Unreported", 1, ["question", "claim"]))
        self.assertFalse({"request", "command", "proposal", "relay"} & proof.keys())
        return proof

    def test_no_arrival_and_two_lost_replies_leave_the_same_claim(self):
        for config in claim_orders():
            for status in (None, 200, 402):
                data, state = self.interrupt_fresh(config, accepted=status is not None, refusal=status == 402)
                proof = self.discover(state, data)
                self.assertEqual(fresh(data, worker.__name__), proof)
                self.assertEqual(proof["provider_status"], status)
                self.assertEqual(self.handler.served, 3 + (status is not None))
                blind = worker.recover(**dict(data, provider=data["provider"][:1]))
                self.assertEqual(blind, dict(proof, provider="Unknown", provider_status=None))
                observed = state, data["latest"], blind
                if status is None:
                    before = observed
                else:
                    self.assertEqual(before, observed)
                change = ["Define", state[1][1], state[1][2], SECOND]
                self.refused(state, "helper", ["Answer", ["Number", 12], change], 1128)
                self.refused(state, "owner", ["Rollback", state[1][1]], 1128)
                self.refused(state, "agent", WAKE, 1128)

    def test_identical_competing_starts_and_no_private_slots(self):
        waiting, _, _ = self.fresh_question((A, A, False))
        self.assertEqual(self.issue(waiting, "runner", DISCOVER, "early", 1120)[3], ["early", []])
        live = model_flat.live_start(self.client_read(waiting, A, "prepare", 1120))
        start = next(live)
        live.close()
        for winner, other in (("claim", "rival"), ("rival", "claim")):
            state, _ = self.submit(waiting, A, start, winner, 1121, "block-only")
            same, _ = self.submit(state, A, start, other, 1121, "block-only")
            self.assertEqual(same, state)
            state = [*state[:5], {}, *state[6:]]
            record = self.issue(state, "runner", DISCOVER, "read", 1122)[3][1]
            self.assertEqual(record[4], ["fresh", 1, 2, ["question", winner], []])
            for writer in (winner, other):
                cmd = ["ModelClaim", "question", writer, *DISCOVER[1:]]
                self.assertEqual(self.issue(state, "runner", cmd, "pin", 1122)[3][1],
                                 record if writer == winner else [])
            for cmd in (["ModelClaim", "other", "rest"], ["ModelClaim", "buffer", "pause"]):
                self.assertEqual(self.issue(state, "runner", cmd, "wrong", 1122)[3], ["wrong", []])
            for role in model_clients.KEYS.keys() - {"runner"}:
                self.refused(state, role, DISCOVER, 1122)
        self.assertEqual(self.handler.served, 3)

    def test_no_discovery_after_note_report_or_second_start(self):
        for code, lost in ((200, False), (402, False), (200, True)):
            waiting, _, _ = self.fresh_question((A, A, False))
            state, _, command = self.exchange(waiting, A, "claim", 1121, code, lost=lost)
            self.assertEqual(self.issue(state, "runner", DISCOVER, "before", 1126)[3][1][0], "Unreported")
            after = self.lose_receipt(state, A, command, "outcome", 1127)
            self.assertEqual(self.issue(after, "runner", DISCOVER, "after", 1128)[3], ["after", []])
        _, second, *_ = self.second_call((A, A, False), False, lost=True)
        self.assertEqual(self.issue(second, "runner", DISCOVER, "later", 1145)[3], ["later", []])

    def test_grant_uses_the_installed_preference_at_start_even_after_retirement(self):
        waiting, _, _ = self.fresh_question((A, A, False))
        command = ["StartModel", ["Number", 12], "fresh", "question", [waiting[1][1], "Compact1"]]
        # At 1118 the reservation through 1118 lapses. An earlier grant survives.
        self.controller = model_release_refusal.ReleaseRefusal(A, 1118)
        for client, at, expected in ((A, 1117, A), (B, 1118, "Either")):
            state, receipt = self.apply(waiting, client, command, "claim", at)
            self.assertEqual(receipt["kind"], "ModelStarted")
            for cmd in (DISCOVER, self.query):
                view = self.issue(state, "runner", cmd, "read", 1127)[3][1]
                self.assertEqual(view[-1][0][:3], [expected, 1118, [client, "claim", at]])
                changed = deepcopy(state)
                changed[2][4][2] = 1118 if client == A else 1117
                self.assertEqual(self.issue(changed, "runner", cmd, "bad", 1127)[3], ["bad", []])
        self.refused(waiting, A, command, 1118)
        self.refused(waiting, B, command, 1117)
        # Retirement after the original window preserves the original priority.
        self.controller = model_release_refusal.ReleaseRefusal(A, 1119)
        state, _ = self.apply(waiting, B, command, "claim", 1119)
        self.assertEqual(self.issue(state, "runner", DISCOVER, "read", 1127)[3][1][-1][0][0], A)

    def test_both_lookups_check_the_grant_and_the_preceding_send(self):
        _, state = self.interrupt_fresh((A, B, False))
        ticket = state[1][2][0]
        for path, value in (
                ((3, ticket), None), ((3, ticket, 0, 3), "Augment"), ((0, 1), ["Turn", ["Think"]]),
                ((2, 4, 2), 1113), ((2, 4, 2), 1118), ((2, 4, 2), 1128), ((2, 4, 0), "helper"),
                ((2, 2), "Either"), ((2, 3), 1115), ((2, 5), "Spaced1"), ((4, 3, 1), 2),
                ((4, 2, "claim"), ["Superseded"]), ((4, 2, "next"), None),
                ((4, 2, "next", 1), "wrong"), ((4, 2, "next", 2), 1109), ((7, 2, 6, 2), 1115)):
            changed = deepcopy(state)
            field = changed
            for k in path[:-1]:
                field = field[k]
            if value is None:
                del field[path[-1]]
            else:
                field[path[-1]] = value
            for cmd in (DISCOVER, self.query):
                with self.subTest(path=path, value=value, cmd=cmd):
                    self.assertEqual(self.issue(changed, "runner", cmd, "bad", 1127)[3], ["bad", []])

    def test_discovery_cannot_substitute_for_a_pinned_relay(self):
        state, _, _, saved = self.stop()
        data = saved["snapshot"]
        self.assertIn("relay", model_fresh_relay.recover(**saved))
        pinned = data["latest"].copy()
        self.discover(state, data)
        with self.assertRaises(ValueError):
            model_fresh_relay.recover(**saved)
        for latest, wrong in ((pinned, []), (data["latest"], self.query[1:3])):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(latest, target=wrong)))

    def test_independent_submissions_and_claim_are_required(self):
        data, state = self.interrupt_fresh(accepted=True)
        self.discover(state, data)
        latest = data["latest"]
        for writer in latest["inclusions"]:
            blocks = latest["inclusions"].copy()
            del blocks[writer]
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(latest, inclusions=blocks)))
        for path in ((3, 0), (4, 3, 1), (5, 0, 2, 1), (5, 2, 2, 2, 2)):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                field = view["receipts"][0]["details"][1]
                for k in path[:-1]:
                    field = field[k]
                field[path[-1]] = "unrelated"
            with self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_rendered_claim_rechecks_the_assignment_without_a_slot(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        body = source.split("contract checkedFresh(", 1)[1].split("contract checkedOutcome(", 1)[0]
        self.assertNotRegex(body, r"lookupNote!|cell!|archive!|<- (?:cell|archive)")
        for call in ("freezeRequest!(job.nth(1), through - 4, *opened)",
                     "availableJob!(question, called, *selected)",
                     "readFresh!(facts, store, job, journal, index, step, start, buffer, pause, height, *out)"):
            self.assertEqual(body.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))
        for target in ("[]", "[step, start]"):
            call = f"checkedFresh!(facts, store, job, journal, index, {target}, buffer, pause, height, *result)"
            self.assertEqual(source.count(call), 1)
            self.assertIn("@journal <<- cell & @index <<- archive", source.split(call)[0].rsplit("for (", 1)[1])

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the first grant comparison")
    def test_mm2_matches_the_live_assignment_to_the_claim_and_submissions(self):
        cases, atoms = [], {}
        roles = {key: role for role, key in model_clients.KEYS.items()}

        def atom(value):
            return atoms.setdefault(json.dumps(value), f"value{len(atoms)}")

        def view(data, name):
            receipt, = data[name]["result"]["views"]["observer"]["receipts"]
            return receipt["details"][1]

        def evidence(state, data):
            # Project the original three observations and two further
            # reads of one fixed state. No fresh provider row is needed.
            yield "ByPause", *DISCOVER[1:]
            (_, buffer, _), steps, (_, send, _, _, _, _, (_, pause, _)) = view(data, "original")[-1]
            yield "ContinuedAt", buffer, steps[-1][1], send, pause
            _, _, count, _, (old, (_, earlier, *_), (_, sent, _), _), _ = view(data, "reply")
            yield "PriorDelivery", str(count), old, earlier[2][1], sent
            kind, _, count, head, debit, (fields, base, wait) = view(data, "latest")
            source, spent, cap, key, _ = debit
            yield "FirstClaim", kind, str(count), *head, source, *key, str(spent), str(cap)
            _, number, (_, repair, (_, event, ask), past) = wait
            yield ("Waiting", str(number[1]), event, ask, *fields[2][:2], atom(fields),
                   repair[1], base, atom([repair, past]))

            _, inspected = self.apply(state, "runner", ["Inspect"], "inspect", 1128)
            facts, store, (job, (_, event, step), *assignment) = inspected["state"]
            _, (turn,), (_, counter), (_, past), (mode, number) = facts
            yield ("Live", turn, str(counter[1]), mode, str(number[1]), atom([store, past]),
                   job, event, step, *assignment[2][:2], atom(assignment))
            ticket, check, active, choice, _ = store[2]
            yield "Manifest", ticket, check, active, choice
            _, decision = self.apply(state, "runner", ["Decision", ticket], "decision-read", 1129)
            command, owner, kind, (_, origin), (_, current) = decision["details"][2]
            yield "Adoption", *command, owner, kind, origin, current
            blocks = data["latest"]["inclusions"]
            question, grant = (blocks[writer]["views"]["observer"] for writer in key)
            yield "StepSubmission", roles[question["signer"]], question["deploy"]
            yield "StartSubmission", roles[grant["signer"]], step, grant["deploy"]

        for config, status in product(claim_orders(), (None, 200, 402)):
            data, state = self.interrupt_fresh(config, accepted=status is not None, refusal=status == 402)
            proof = self.discover(state, data)
            facts = list(evidence(state, data))
            cases.append((facts, ("Unreported", proof["key"][0], proof["client"], proof["key"][1])))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_claim.mm2", cases)
        self.assertEqual(counts, dict(Unreported=18, withheld=len(cases) - 18))
