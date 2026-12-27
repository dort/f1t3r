"""Fixture for the owner-approved importance component (2026-12-26).

Pins the approved wording verbatim and the §2 rules: a verified, still
outstanding dependency is the only thing that can lead to a proposal;
missing, empty, unverifiable or settled lines hold. Run:
    python3 -B -m unittest -v experiments.gslt.test_importance_component
"""
import unittest

from . import decision_reference as ref
from . import importance_component as ic


class ApprovedNoticeWording(unittest.TestCase):
    def test_decision_hold_text(self):
        text, _ = ic.hold_notice("held_for_decision", replied_to_message=False)
        self.assertEqual(text, "I'm waiting for a decision on an earlier request.")

    def test_tool_hold_text(self):
        text, _ = ic.hold_notice("held_for_tool", replied_to_message=False)
        self.assertEqual(text, "I'm waiting for confirmation of an earlier tool call.")

    def test_saved_message_suffix_only_when_answering_a_message(self):
        text, _ = ic.hold_notice("held_for_decision", replied_to_message=True)
        self.assertTrue(text.endswith(" I've saved your message."))
        text, _ = ic.hold_notice("held_for_tool", replied_to_message=False)
        self.assertNotIn("saved", text)

    def test_undefined_states_raise(self):
        with self.assertRaises(ValueError):
            ic.hold_notice("disputed-reports", replied_to_message=False)


class DependsRecordRules(unittest.TestCase):
    """Owner-approved §2: missing, empty, unverifiable or settled lines mean
    iter holds and waits; only a verified, still-outstanding dependency can
    produce a proposal."""

    OBLIGATIONS = {"person:owner": {"unresolved": True, "input_id": "m1",
                                    "route": "chat.1", "issuance_id": "iss-m1"}}

    def bridge_ok(self):
        return {"released": 0, "allowance_spent_today": 0}

    def attempt(self):
        return {"request": "r1", "outcome": "unknown"}

    def decide_with(self, entries, obligations, **attempt_changes):
        try:
            snap = ic.intake(entries, obligations)
        except ic.IntakeError:
            snap = []
        bound = None
        if snap:
            bound = dict(attempt_id="r1", depends=snap)
            bound["identity"] = ref.sha256(
                ref.encode(["r1", [s["issuance_id"] for s in snap]])).hexdigest()
        attempt = self.attempt(); attempt.update(attempt_changes)
        return ref.decide(attempt=attempt, bound=bound, bridge=self.bridge_ok(),
                          obligations=obligations)

    def test_verified_dependency_proposes(self):
        action, reason = self.decide_with(["person:owner"], self.OBLIGATIONS)
        self.assertEqual((action, reason), ("granted", "repeat-within-bounds"))

    def test_missing_entry_holds(self):
        action, reason = self.decide_with([], self.OBLIGATIONS)
        self.assertEqual((action, reason), ("no-proposal", "empty-or-unmatched-depends"))

    def test_unknown_entry_refuses_intake_and_holds(self):
        action, reason = self.decide_with(["promise:nope"], self.OBLIGATIONS)
        self.assertEqual((action, reason), ("no-proposal", "empty-or-unmatched-depends"))

    def test_dependency_resolved_during_hold_holds(self):
        """Intake saw an outstanding record; by decision time it is resolved.
        Code-only recheck without any model call holds."""
        snap = ic.intake(["person:owner"], self.OBLIGATIONS)
        bound = dict(attempt_id="r1", depends=snap)
        bound["identity"] = ref.sha256(
            ref.encode(["r1", [s["issuance_id"] for s in snap]])).hexdigest()
        resolved = {"person:owner": dict(self.OBLIGATIONS["person:owner"], unresolved=False)}
        # code-only staleness check agrees with the full decision path
        self.assertFalse(ic.still_outstanding(snap[0], resolved))
        action, reason = ref.decide(attempt=self.attempt(), bound=bound,
                                    bridge=self.bridge_ok(), obligations=resolved)
        self.assertEqual((action, reason), ("no-proposal", "obligation-changed-during-hold"))

    def test_resolved_before_intake_leaves_an_empty_line(self):
        """A record already resolved at storage time refuses the whole line;
        the caller stores an empty depends list and the empty-list rule holds."""
        action, reason = self.decide_with(["person:owner"], {"person:owner": dict(
            self.OBLIGATIONS["person:owner"], unresolved=False)})
        self.assertEqual((action, reason), ("no-proposal", "empty-or-unmatched-depends"))

    def test_settled_attempt_holds(self):
        action, reason = self.decide_with(["person:owner"], self.OBLIGATIONS, settled=True)
        self.assertEqual((action, reason), ("no-proposal", "attempt-already-settled"))

    def test_consumption_survives_both_stops(self):
        snapshots = ic.intake(["person:owner"], self.OBLIGATIONS)
        first = ic.consume(snapshots, instruction_id="ins-1", request_id="r1")
        leftover = {"instruction": "ins-1"}
        newer_line = {"instruction": "ins-2"}
        self.assertEqual(ic.cleanup(leftover, [first]), "discarded")
        self.assertEqual(ic.cleanup(newer_line, [first]), "kept")

    def test_fresh_line_for_same_outstanding_promise_survives(self):
        """Codex review of b675692 reproduced at 90c2a30: before the fix,
        cleanup keyed only on the obligation issuance id and discarded BOTH
        a consumed line and a fresh line naming the same still-outstanding
        promise. With loop-allocated instruction ids the fresh line stays."""
        table = {"promise:017": dict(unresolved=True, obligation="answer",
                                     issuance_id="issue-17")}
        first = ic.consume(ic.intake(["promise:017"], table),
                           instruction_id="ins-A", request_id="call-1")
        fresh = ic.consume(ic.intake(["promise:017"], table),
                           instruction_id="ins-B", request_id="call-2")
        self.assertEqual(first["issuances"], fresh["issuances"])
        self.assertEqual(ic.cleanup({"instruction": "ins-A"}, [first]), "discarded")
        self.assertEqual(ic.cleanup({"instruction": "ins-B"}, [first]), "kept")
        self.assertFalse(ic.already_bound("ins-B", [first]))

    def test_consumed_instruction_never_binds_twice(self):
        table = {"promise:017": dict(unresolved=True, obligation="answer",
                                     issuance_id="issue-17")}
        snap = ic.intake(["promise:017"], table)[0]
        with self.assertRaises(ic.IntakeError):
            ic.consume([snap], instruction_id=None, request_id="call-2")
        done = ic.consume([snap], instruction_id="ins-X", request_id="call-1")
        self.assertTrue(ic.already_bound("ins-X", [done]))
        with self.assertRaises(ic.IntakeError):
            ic.cleanup({}, [done])   # a line without an instruction id is refused


if __name__ == "__main__":
    unittest.main()
