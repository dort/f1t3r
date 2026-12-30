"""Recover the successor's live Note and compare a private replay with the actual offer."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, learn, learn_probe, model_clients, model_flat, model_fresh_release_worker as worker,
               model_release_refusal, task_package)
from .test_model_claim import claim_orders
from .test_model_fresh_release import ConfirmationScenario, RETURN, TARGET, release_facts
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_pending_query import publish
from .test_query_start import fresh
from .test_task_package import control


NOTE = ["ReleaseHistory", "Noted"]


class LiveNote(ConfirmationScenario, unittest.TestCase):
    controller = model_release_refusal.ReleaseRefusal(A, 2000)

    def test_rendered_replay_checks_a_private_copy_without_publishing(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        reader = source.split("contract readRelease(", 1)[1].split("contract refusedRelease(", 1)[0]
        self.assertNotRegex(reader, r"(?:cell|archive|govern|writeNote|startDelivery)!")
        self.assertIn('waiting == ["Offered", offer]', reader)
        self.assertIn("details == [store.nth(1), offer.nth(7), prediction]", reader)
        for call in ('queryAttempt!(before, store, question, journal.nth(0), *repair)',
                     'sendStep!("helper", ["Answer", offer.nth(4), ["Wants", "open_tasks"]], offer.nth(6),'
                     '\n                            before, store, question, *replayed)'):
            self.assertEqual(reader.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))

    def discover(self, state, data, at):
        pinned = self.observe_release(state, data, at)
        expected = worker.recover(**data)
        same, result = self.submit(state, "runner", NOTE, "discover-note", at + 3)
        self.assertEqual(same, state)
        receipt, = result["views"]["observer"]["receipts"]
        self.assertEqual(receipt["details"][1][1:], pinned["details"][1][1:])
        data["latest"].update(read="discover-note", result=result, target="Noted")
        self.assertEqual(worker.recover(**data), expected)
        self.assertEqual((expected["phase"], expected["spent"], expected["proposal"]), ("Noted", 2, []))
        return expected["successor"]

    def test_discover_from_offer_through_local_ask_only(self):
        data, state, _, _, late, answer = self.second_call((A, A, False), False)
        data["outage"]["restored"] = 300
        self.assertEqual(self.issue(state, "runner", NOTE, "early", 1146)[3], ["early", []])
        state, _ = self.issue_fresh(data, state, *answer, 1147)
        offer = model_flat.pack(state[2][1])
        accepted = ["Accepted", self.run_id, offer, "sent"]
        self.assertEqual(self.discover(state, data, 1148)["status"], ["Offered"])
        steps = [
            ("helper", ["Start", offer], "sent", "Started"),
            ("owner", ["Unknown", offer, "sent"], "held", "Held"),
            (*late, "Held"),
            ("owner", ["Confirm", "held", [accepted]], "confirmed", "OwnerConfirmed"),
            ("agent", ["Step"], "following", "OwnerConfirmed"),
        ]
        for i, (actor, command, writer, status) in enumerate(steps):
            at = 1152 + 5 * i
            state, _ = self.issue_fresh(data, state, actor, command, writer, at)
            proof = self.discover(state, data, at + 1)
            self.assertEqual((proof["status"][0], proof["destination"]), (status, "Unknown"))
            self.assertEqual(bool(proof["following"]), writer == "following")
            for position in (4, 5):
                partial = deepcopy(state)
                del partial[5][position]
                self.assertIsNone(self.issue(partial, "runner", NOTE, "waiting", at + 4))
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.refused(state, role, NOTE, 1177)
        rested, _ = self.apply(state, "helper", ["Answer", ["Number", 14], ["Rests"]], "pause", 1178)
        self.assertEqual(self.issue(rested, "runner", NOTE, "ended", 1179)[3], ["ended", []])
        self.assertEqual(self.issue(rested, "runner", ["ReleaseHistory", TARGET], "old", 1179)[3][1][-1],
                         ["Archived"])

    def test_lost_send_verdict_changes_only_the_destination_evidence(self):
        cases, atoms = [], {}
        for config, during in product(claim_orders(), (False, True)):
            for lost in (False, True):
                data, asked, statement = self.through_ask(config, during=during, lost=lost)
                self.discover(asked, data, 1166)
                proof = fresh(data, worker.__name__)
                later = proof["successor"]
                self.assertEqual(later["following"], ["Ask", ["Number", 14], "following", 1161])
                facts = release_facts(config, data, proof, atoms, statement=statement)
                if not lost:
                    self.assertEqual(later["destination"], "During")
                    saved = data["latest"], dict(proof, successor=dict(later, destination="Unknown"))
                    cases.append((facts, ("Corroborated", "release", RETURN, "second-note", "sent",
                                          "hold-fresh", "confirmed", "following")))
                    cases.extend(broken_relay_evidence(facts))
                else:
                    self.assertEqual((data["latest"], proof), saved)
                    cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
            self.assertEqual(counts, dict(Corroborated=12, withheld=len(cases) - 12))

    def test_live_note_needs_the_adoption_and_the_unresolved_second_grant(self):
        data, state, _ = self.through_ask()
        self.discover(state, data, 1166)
        ticket = state[1][2][0]
        for path, value in (
                ((3, ticket), []), ((3, ticket, 3, 1), "wrong-base"), ((4, 2, "last"), state[4][2]["claim"]),
                ((5, 5, 1), ["question", "other"]), ((5, 5, 2, 1, 1), 1120),
                ((5, 5, 2, 1, 2, 2), 1135), ((5, 5, 2, 1, 3), "Spaced1"), ((5, 5, 2, 5), ["Ids", ["A"]])):
            changed = deepcopy(state)
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            for signal in (NOTE, ["ReleaseHistory", TARGET]):
                with self.subTest(path=path, signal=signal):
                    self.assertEqual(self.issue(changed, "runner", signal, "wrong", 1170)[3], ["wrong", []])
        for target in (TARGET, [], "Ask", "NoReply"):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=dict(data["latest"], target=target)))
        for view in data["latest"]["result"]["views"].values():
            view["receipts"][0]["details"][1][-1] = ["Released"]
        with self.assertRaisesRegex(ValueError, "wrong live phase"):
            worker.recover(**data)

    def first_pair(self, mode):
        """Use the actual owner choice on a shorter history. The release now occupies positions 1 and 2."""
        run, state, *_ = control()
        pending = publish(run, state)
        choose = ["Decide", *pending[2][2][1:3], mode]
        kind, active, *_ = task_package.transition(pending, "owner", choose, "repair", run=run)
        self.assertEqual(kind, "Adopted")
        self.before = [*active, *self.controller.initial()[4:]]
        self.provider()
        live, _, report = self.exchange(self.question(1010), A, "one", 1016, 200, lost=True)
        held = self.lose_receipt(live, A, report, "report", 1018)
        decision = ["SupersedeModel", *report[1:4], report[4][0], "one", "report", "owner"]
        released = self.lose_receipt(held, "owner", decision, "release", 1019)
        awake = self.lose_receipt(released, "agent", ["ResumeModel", *released[2][1:]], "next", 1020)
        live, _, answer = self.exchange(awake, B, "two", 1027, 200)
        return self.lose_receipt(live, B, answer, "note", 1029)

    def test_replay_checks_accepted_ids_and_prediction_even_if_all_copies_agree(self):
        old, new = ["Ids", ["A"]], ["Ids", ["A", "C"]]
        for mode, value, prediction, wrong in (("Augment", old, new, new), ("Replace", new, [], old)):
            state = self.first_pair(mode)
            same, receipt = self.apply(state, "runner", NOTE, "inspect", 1030)
            self.assertEqual(same, state)
            original, _, _, phase = worker.released(receipt, self.run_id, "inspect", "Noted")
            self.assertEqual((original["position"], phase[4][7], phase[5]), (1, value, prediction))
            if os.getenv("MORK_BIN"):
                with patch.object(learn, "CASES", [(key, status, "NA") for key, status in state[1][4]]):
                    for manifest in state[1][2:4]:
                        learn_probe.check_mork(Path(os.environ["MORK_BIN"]), manifest[4][3])
            changed = deepcopy(state)
            # Corrupt the local Did, current offer and immutable Note in concert.
            changed[0][3][1][1][2] = changed[2][1][7] = changed[5][2][2][4][7] = wrong
            self.assertEqual(self.issue(changed, "runner", ["DeliveryStatus", []], "check", 1031)[3][1][-1],
                             ["Offered"])
            for target in ("Noted", receipt["details"][1][1]):
                self.assertEqual(self.issue(changed, "runner", ["ReleaseHistory", target], "bad", 1032)[3], ["bad", []])
