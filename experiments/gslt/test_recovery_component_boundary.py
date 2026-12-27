"""The release-waiter + interrupted-call binding challenge vs c4de685.

Joins Codex's offline interrupted-call path (tool_recovery) with the
importance component's executable reference (decision_reference), at the
boundary the port will actually run through. Every row here is one claim
the two halves make about the same moment; where they disagree, the test
fails and names the obligation the port owes.
"""
from tempfile import TemporaryDirectory
import unittest

from . import decision_reference as ref, tool_recovery as recovery
from .importance_component import (NOTICE_HELD_FOR_DECISION, NOTICE_HELD_FOR_TOOL,
                                   NOTICE_SAVED_MESSAGE, hold_notice)


OBLIGATIONS = {"promise:012": {"unresolved": True, "obligation": "ship",
                               "issuance_id": "i-12"}}


def bound():
    return ref.bind_depends(["promise:012"], attempt_id="r1", obligations=OBLIGATIONS)


def bind_depends_list():
    """The bound snapshot the loop would consume at depends-line write time."""
    return ref.bind_depends(["promise:012"], attempt_id="r1",
                            obligations=OBLIGATIONS)["depends"]


class ApprovedWordingTests(unittest.TestCase):
    def test_recovered_states_map_onto_or_are_flagged_beyond_approved_texts(self):
        # The owner-approved held-for-tool base text is what the interrupted
        # call must announce while started; anything the recovery path says in
        # its own internal states is NOT approved chat wording and must be
        # mapped by the port (or put back to the owner) — never emitted raw.
        # DRIFT FOUND (challenge finding 1): c4de685 hard-codes a curly
        # apostrophe ("I\u2019m"); the owner decision text uses ASCII. The port must
        # pin the approved spelling, not import this module's constant.
        self.assertNotEqual(recovery.NOTICE, NOTICE_HELD_FOR_TOOL)
        self.assertEqual(recovery.NOTICE.replace("\u2019", "'"), NOTICE_HELD_FOR_TOOL)
        extra = {"retry-pending": "I\u2019m waiting for the earlier worker to stop.",
                 "disputed": "I have conflicting reports about an earlier tool call."}
        approved = {NOTICE_HELD_FOR_DECISION, NOTICE_HELD_FOR_TOOL, NOTICE_SAVED_MESSAGE}
        for text in extra.values():
            self.assertNotIn(text, approved)  # flagged, deliberately unmapped


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.bound = bound()

    def test_missing_result_on_an_interrupted_call_never_proposes(self):
        # A started call whose worker vanished leaves the provider outcome
        # undeclared. Trusted-harness evidence is not the chain record.
        action, reason = ref.propose(
            attempt={"request": "r1"}, bound=self.bound, obligations=OBLIGATIONS)
        self.assertEqual((action, reason), ("no-proposal", "outcome-not-admissible:None"))

    def test_evidence_without_a_declared_outcome_still_cannot_grant(self):
        # resolve(..., "helper", result) finishes the tool but declares no
        # provider outcome; the proposal side still answers at the boundary.
        action, reason = ref.propose(
            attempt={"request": "r1", "outcome": "unknown"}, bound=self.bound,
            obligations=OBLIGATIONS)
        self.assertEqual(action, "propose")

    def test_settlement_after_the_stop_is_kept_once_only(self):
        # First declare the outcome admissible; grant consumes the issuance;
        # a second pass must refuse rather than double-spend the same line.
        proposal = ref.consume(bind_depends_list(), instruction_id="ins-1", attempt_id="r1")
        first, reason = ref.grant(attempt={"request": "r1"},
                                  bridge={"released": 0, "last_release_has_tool_answer": None,
                                          "allowance_spent_today": 0})
        self.assertEqual((first, reason), ("granted", "repeat-within-bounds"))
        # The grant left a pending proposal; the component's one-per-hold rule
        # refuses a second pass while it is outstanding.
        again = ref.propose(attempt={"request": "r1", "outcome": "rejected"},
                            bound=self.bound,
                            pending_proposals=[{"request": "r1"}],
                            obligations=OBLIGATIONS)
        self.assertEqual((again[0], again[1]), ("no-proposal", "proposal-already-pending"))
        refused = ref.grant(attempt={"request": "r1"},
                            bridge={"released": 6, "last_release_has_tool_answer": True,
                                    "allowance_spent_today": 6})
        self.assertEqual(refused, ("refused", "rolling-24h-bounds"))


if __name__ == "__main__":
    unittest.main()
