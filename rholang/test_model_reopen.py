"""Owner release with two or three units allocated before the first Start."""
from copy import deepcopy
from itertools import permutations, product
import unittest

from . import (check_replies, helpers, model_clients, model_delayed_answer_worker as prior, model_flat,
               model_reopen_worker as worker)
from .model_reopen import Funded, Reopen
from .test_model_handover import CUTOFF
from .test_model_routes import A, B
from .test_model_saved_answer import SavedAnswerScenario
from .test_query_start import fresh


class ReleaseScenario(SavedAnswerScenario):
    controller = Reopen(A, CUTOFF)

    def release(self, claimed, answer, peer):
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        held = self.lose_receipt(claimed, peer, report, "loss", 1040)
        decision = ["SupersedeModel", *answer[1:4], answer[4][0], answer[5], "loss", "owner"]
        closed = self.lose_receipt(held, "owner", decision, "decision", 1041)
        self.assertEqual(closed[0], ["State", ["Turn", ["Rest"]], *held[0][2:4], ["Ready"]])
        self.assertEqual(closed[2], ["Released", answer[2], answer[3], answer[5], "loss", "decision"])
        self.assertEqual(closed[4][3], held[4][3])
        self.assertEqual(closed[5], held[5])
        return held, closed, decision

    def evidence(self, state, successor=False):
        limit = self.limit
        target = [2, "next-step", "last"] if successor else []
        second = self.history(state, target, "second", 1080)
        first = self.history(state, prior.follow(second, limit=limit), "first", 1081)
        return dict(latest=second, earlier=first, retiring=self.controller.client,
                    cutoff=CUTOFF, preferred=A, limit=limit)


class OwnerRelease(ReleaseScenario, unittest.TestCase):
    def test_closure_does_not_restore_the_spent_unit(self):
        for old, peer in permutations((A, B)):
            claimed, answer, saved = self.stop(old, peer)
            _, closed, _ = self.release(claimed, answer, peer)
            wake = ["ResumeModel", *closed[2][1:]]
            self.refused(closed, "agent", wake, 999999)
            self.refused(closed, "agent", ["Step"], 1042)
            for role in model_clients.CLIENTS:
                self.refused(closed, role, ["StartModel", *answer[1:5]], 1042)
            late = self.lose_receipt(closed, peer, answer, "late", 1042)
            self.assertEqual(late[:4], closed[:4])
            for state in (closed, late):
                payload = self.evidence(state)
                self.assertEqual(fresh(payload, worker.__name__)["proposal"], [])
                with self.assertRaises(ValueError):
                    worker.recover(**dict(payload, limit=3))
            self.assertEqual(helpers.read(self.log), saved["records"])

    def test_rendered_copies_bind_the_wake_and_the_original_holder(self):
        for variant, old, preferred in product((Reopen, Funded), (A, B), (A, B, "Either")):
            model = variant(old, CUTOFF)
            source = model.install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn(f'[event, 2, {model.controller.limit}, grant, _]', source)
            self.assertIn('["ResumeModel", input, ask, start, report, decision]', source)
            self.assertEqual(source.count('[repair, recipe],'), 2)
            self.assertNotIn("ModelClosed", source)


class OneRemaining(ReleaseScenario, unittest.TestCase):
    controller = Funded(A, CUTOFF)
    limit = 3

    def test_only_an_exact_agent_wake_after_the_owner_decision(self):
        claimed, answer, _ = self.stop()
        held, closed, decision = self.release(claimed, answer, B)
        wake = ["ResumeModel", *closed[2][1:]]
        self.refused(closed, "agent", wake, 1040)
        self.refused(closed, "agent", wake[:-1], 1042)
        for role in model_clients.KEYS:
            if role != "agent":
                self.refused(closed, role, wake, 1042)
            if role != "owner":
                self.refused(held, role, decision, 1042)
        for i in range(len(wake)):
            self.refused(closed, "agent", [*wake[:i], "other", *wake[i+1:]], 1042)
        for state in (claimed, held, [*closed[:4], *held[4:]]):
            self.refused(state, "agent", wake, 1042)
        applied = self.lose_receipt(held, B, answer, "original", 1041)
        self.refused(applied, "owner", decision, 1042)
        self.refused(applied, "agent", wake, 1042)
        self.assertEqual(applied[2][0], "Offered")
        self.assertEqual(self.handler.served, 2)

    def finish(self, old, peer, compact, arrival):
        claimed, answer, saved = self.stop(old, peer, compact=compact)
        held, state, decision = self.release(claimed, answer, peer)
        observed = fresh(self.evidence(state), worker.__name__)
        self.assertEqual(observed["proposal"], ["ResumeModel", *state[2][1:]])
        wake = observed["proposal"]

        def race(previous, stage):
            if arrival != stage:
                return previous
            self.refused(previous, old, answer, 1042 + stage * 4)
            updated = self.lose_receipt(previous, peer, answer, "late", 1042 + stage * 4)
            self.assertEqual(updated[:4], previous[:4])
            self.assertEqual(updated[4][3:], previous[4][3:])
            self.assertEqual(updated[5], previous[5])
            return updated

        asked = self.lose_receipt(race(state, 0), "agent", wake, "third-step", 1043)
        self.assertEqual(asked[0][3], held[0][3])
        self.assertEqual(asked[4][3], held[4][3])
        self.assertEqual(asked[2][1], ["Question", answer[2], "third-step"])
        self.refused(asked, "agent", wake, 1044)
        asked = race(asked, 1)
        grant, command, third = self.exchange(asked, peer, "third", 1048, 200)
        self.refused(asked, old, command, 1048)
        self.assertEqual(grant[4][3][1:3], [3, 3])
        self.assertEqual(third[1][1], answer[1][1] + 1)
        noted = self.lose_receipt(race(grant, 2), peer, third, "applied", 1052)
        offer = model_flat.pack(noted[2][1])
        self.assertEqual(offer[6:], ["applied", ["Ids", ["A", "C"]]])
        self.assertEqual(noted[0][3], ["Past", ["Add", ["Did", "open_tasks", offer[-1]], held[0][3][1]]])
        sent = self.lose_receipt(race(noted, 3), "helper", ["Start", offer], "delivery", 1056)
        end = race(sent, 4)
        for role, cmd in (("owner", decision), (peer, answer), ("agent", wake), (peer, command), (peer, third)):
            self.refused(end, role, cmd, 1060)
        data = dict(self.evidence(end, successor=True), successor=self.history(end, [], "third-read", 1079))
        proof = fresh(data, worker.__name__)
        self.assertEqual(proof["proposal"], [])
        self.assertEqual(proof["late"][3], answer)
        self.assertEqual(proof["successor"]["delivery"], ["helper", "delivery", 1056])
        records = helpers.read(self.log)
        self.assertEqual(records[:2], saved["records"])
        self.assertEqual([row["status"] for row in records], [402, 200, 200])
        self.assertEqual(worker.recover(**data, records=records)["successor"]["provider"], 200)
        return data

    def test_late_evidence_across_wake_start_note_and_delivery(self):
        for (old, peer), compact, arrival in product(permutations((A, B)), (False, True), range(5)):
            self.finish(old, peer, compact, arrival)

    def test_unanswered_or_refused_successor_leaves_no_more_units(self):
        for status in (None, 402):
            claimed, answer, _ = self.stop()
            _, closed, _ = self.release(claimed, answer, B)
            wake = worker.recover(**self.evidence(closed))["proposal"]
            asked = self.lose_receipt(closed, "agent", wake, "again", 1042)
            grant, start, report = self.exchange(asked, B, "third", 1044, status, lost=status is None)
            end = self.lose_receipt(grant, B, report, "last-report", 1046)
            self.assertEqual(end[4][3][1:3], [3, 3])
            self.assertEqual(end[0][3], closed[0][3])
            for cmd in (wake, ["Step"], ["ResumeModel", *end[2][1:5]]):
                self.refused(end, "agent", cmd, 2000)
            self.refused(end, B, start, 2000)
            self.assertEqual(self.handler.served, 2 if status is None else 3)

    def test_replacement_rejects_unlinked_successor(self):
        payload = self.finish(A, B, False, 0)
        for path, value in (((3, 0), "other"), ((4, 3, 1, 1), 2), ((4, 3, 1, 2), 4),
                            ((4, 3, 1, 4, 1, 1), "edited"), ((4, 1, 4, 6), "late")):
            changed = deepcopy(payload)
            item = changed["successor"]["receipt"]["details"][1]
            for i in path[:-1]:
                item = item[i]
            item[path[-1]] = value
            with self.assertRaises(ValueError):
                worker.recover(**changed)
