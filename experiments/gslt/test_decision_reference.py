"""Probe batch Codex named for Iterfly, run against the executable reference.

Schedules: stale dependency, reordered send, proposal queued during a hold,
plus the baseline rows every earlier review established. Offline model; no
loop, provider or network. Run from the repository root:

    python3 -B -m unittest -v experiments.gslt.test_decision_reference
"""
import unittest

from . import decision_reference as ref


OBLIGATIONS = {
    "promise:012": {"unresolved": True},
    "person:owner": {"unresolved": True, "route": "chat.1"},
    "task:pull": {"unresolved": True},
}


def attempt(request="request.1"):
    return {"request": request, "outcome": "interrupted"}


def fresh_bridge(**over):
    bridge = {"released": 1, "last_release_has_tool_answer": True, "allowance_spent_today": 0}
    bridge.update(over)
    return bridge


def live(*entries):
    """The caller's current obligation table; tests pass the same entries."""
    return {e: OBLIGATIONS[e] for e in entries}


class DecisionSchedules(unittest.TestCase):
    def bound(self, entries=("promise:012",), obligations=OBLIGATIONS, request="request.1"):
        return ref.bind_depends(list(entries), attempt_id=request, obligations=obligations)

    def test_stale_dependency_holds(self):
        """The promise was fulfilled while the call was held."""
        bound = self.bound()
        now = dict(OBLIGATIONS, **{"promise:012": {"unresolved": False}})
        action, reason = ref.decide(attempt=attempt(), bound=bound, bridge=fresh_bridge(),
                                    obligations=now)
        self.assertEqual((action, reason), ("hold", "obligation-resolved-during-hold"))

    def test_reordered_send_refuses_the_binding_then_holds_on_empty(self):
        """Intake for `person:owner` had not reached durable storage when the
        attempt was saved (reordering), so the whole record refuses and the
        stored list is empty; an empty list answers no."""
        early = dict(OBLIGATIONS, **{"person:owner": None})
        with self.assertRaises(ref.IntakeError):
            ref.bind_depends(["person:owner"], attempt_id="attempt.1", obligations=early)
        action, reason = ref.decide(attempt=attempt(), bound=None, bridge=fresh_bridge())
        self.assertEqual((action, reason), ("hold", "empty-or-unmatched-depends"))

    def test_leftover_copy_with_identical_text_is_discarded_only_on_identity_match(self):
        """A newer request carrying identical text binds its own identity; a
        leftover copy from the older attempt never satisfies it."""
        first = self.bound(("task:pull",))
        second = ref.bind_depends(["task:pull"], attempt_id="request.2", obligations=OBLIGATIONS)
        self.assertNotEqual(first["identity"], second["identity"])
        # The leftover is matched against the intended call, so using the old
        # binding for the new request is refused as unmatched...
        action, _ = ref.decide(attempt=attempt("request.2"), bound=first,
                               bridge=fresh_bridge(), obligations=live("task:pull"))
        # ...the reference treats a binding whose attempt id differs as unusable:
        self.assertEqual(action, "hold")
        # while the correctly keyed record decides normally.
        action, reason = ref.decide(attempt={"request": "request.2", "outcome": "interrupted"},
                                    bound=second, bridge=fresh_bridge(),
                                    obligations=live("task:pull"))
        self.assertEqual(action, "repeat")

    def test_proposal_queued_during_a_hold(self):
        """One proposal per hold: an undecided proposal blocks a second one."""
        bound = self.bound()
        action, reason = ref.decide(attempt=attempt(), bound=bound, bridge=fresh_bridge(),
                                    pending_proposals=["proposal.1"],
                                    obligations=live("promise:012"))
        self.assertEqual((action, reason), ("hold", "proposal-already-pending"))

    def test_owner_decision_settles_first_without_person_entry(self):
        decisions = [{"request": "request.1"}]
        action, reason = ref.decide(attempt=attempt(), bound=None, bridge=fresh_bridge(),
                                    owner_decisions=decisions)
        self.assertEqual((action, reason), ("settled", "owner-decision-first"))

    def test_first_release_needs_no_prior_tool_answer(self):
        bridge = {"released": 0, "last_release_has_tool_answer": None, "allowance_spent_today": 0}
        action, reason = ref.decide(attempt=attempt(), bound=self.bound(), bridge=bridge,
                                    obligations=live("promise:012"))
        self.assertEqual(action, "repeat")

    def test_later_release_without_fresh_tool_answer_holds(self):
        bridge = fresh_bridge(last_release_has_tool_answer=False)
        action, reason = ref.decide(attempt=attempt(), bound=self.bound(), bridge=bridge,
                                    obligations=live("promise:012"))
        self.assertEqual((action, reason), ("hold", "no-fresh-tool-answer-since-last-release"))

    def test_rolling_24h_bounds_block_at_five(self):
        bridge = fresh_bridge(allowance_spent_today=5)
        action, reason = ref.decide(attempt=attempt(), bound=self.bound(), bridge=bridge,
                                    obligations=live("promise:012"))
        self.assertEqual((action, reason), ("hold", "rolling-24h-bounds"))

    def test_unknown_forms_and_missing_positive_evidence_refuse(self):
        # each bad case is passed as its own entry list; a bare string is not a list
        for bad in (["omega:blocked"], ["promise:zzz"], "promise:012"):
            with self.assertRaises(ref.IntakeError, msg=repr(bad)):
                ref.bind_depends([bad] if isinstance(bad, list) else bad,
                                 attempt_id="attempt.1", obligations=OBLIGATIONS)
        person_without_route = {"person:x": {"unresolved": True}}
        with self.assertRaises(ref.IntakeError):
            ref.bind_depends(["person:x"], attempt_id="attempt.1", obligations=person_without_route)


if __name__ == "__main__":
    unittest.main()
