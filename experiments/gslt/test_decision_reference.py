"""Probe batch Codex named for Iterfly, run against the executable reference.

Schedules: stale dependency, reordered send, proposal queued during a hold,
plus the baseline rows every earlier review established. Offline model; no
loop, provider or network. Run from the repository root:

    python3 -B -m unittest -v experiments.gslt.test_decision_reference
"""
import unittest

from . import decision_reference as ref


OBLIGATIONS = {
    "promise:012": {"unresolved": True, "obligation": "cross-review the GSLT runs",
                    "issuance_id": "iss-promise-012"},
    "person:owner": {"unresolved": True, "route": "chat.1", "input_id": "m1",
                     "issuance_id": "iss-person-m1"},
    "task:pull": {"unresolved": True, "revision": 3, "issuance_id": "iss-task-pull"},
}


def attempt(request="request.1", outcome="unknown"):
    return {"request": request, "outcome": outcome}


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
        self.assertEqual((action, reason), ("no-proposal", "obligation-changed-during-hold"))

    def test_reordered_send_refuses_the_binding_then_holds_on_empty(self):
        """Intake for `person:owner` had not reached durable storage when the
        attempt was saved (reordering), so the whole record refuses and the
        stored list is empty; an empty list answers no."""
        early = dict(OBLIGATIONS, **{"person:owner": None})
        with self.assertRaises(ref.IntakeError):
            ref.bind_depends(["person:owner"], attempt_id="attempt.1", obligations=early)
        action, reason = ref.decide(attempt=attempt(), bound=None, bridge=fresh_bridge())
        self.assertEqual((action, reason), ("no-proposal", "empty-or-unmatched-depends"))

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
        self.assertEqual(action, "no-proposal")
        # while the correctly keyed record decides normally.
        action, reason = ref.decide(attempt=attempt("request.2"),
                                    bound=second, bridge=fresh_bridge(),
                                    obligations=live("task:pull"))
        self.assertEqual(action, "granted")

    def test_proposal_queued_during_a_hold(self):
        """One proposal per hold: an undecided proposal blocks a second one."""
        bound = self.bound()
        action, reason = ref.decide(attempt=attempt(), bound=bound, bridge=fresh_bridge(),
                                    pending_proposals=["proposal.1"],
                                    obligations=live("promise:012"))
        self.assertEqual((action, reason), ("no-proposal", "proposal-already-pending"))

    def test_owner_decision_settles_first_without_person_entry(self):
        decisions = [{"request": "request.1"}]
        action, reason = ref.decide(attempt=attempt(), bound=None, bridge=fresh_bridge(),
                                    owner_decisions=decisions)
        self.assertEqual((action, reason), ("settled", "owner-decision-first"))

    def test_first_release_needs_no_prior_tool_answer(self):
        bridge = {"released": 0, "last_release_has_tool_answer": None, "allowance_spent_today": 0}
        action, reason = ref.decide(attempt=attempt(), bound=self.bound(), bridge=bridge,
                                    obligations=live("promise:012"))
        self.assertEqual(action, "granted")

    def test_later_release_without_fresh_tool_answer_holds(self):
        bridge = fresh_bridge(last_release_has_tool_answer=False)
        action, reason = ref.decide(attempt=attempt(), bound=self.bound(), bridge=bridge,
                                    obligations=live("promise:012"))
        self.assertEqual((action, reason), ("refused", "no-fresh-tool-answer-since-last-release"))

    def test_rolling_24h_bounds_block_at_five(self):
        bridge = fresh_bridge(allowance_spent_today=5)
        action, reason = ref.decide(attempt=attempt(), bound=self.bound(), bridge=bridge,
                                    obligations=live("promise:012"))
        self.assertEqual((action, reason), ("refused", "rolling-24h-bounds"))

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


class ReviewSchedules(unittest.TestCase):
    """Schedules from Codex's and Claude's cross-reviews of bd5a3d4."""

    def obligations(self, **changes):
        base = {"person:owner": {"unresolved": True, "input_id": "m1", "route": "chat.1",
                                 "issuance_id": "iss-m1"}}
        record = base["person:owner"]
        if changes.get("new_input"):
            record = dict(record, input_id="m2", issuance_id="iss-m2")
        if changes.get("new_route"):
            record = dict(record, route="chat.2")
        if changes.get("resolved"):
            record = dict(record, unresolved=False)
        return {"person:owner": record}

    def bound(self, **changes):
        return ref.bind_depends(["person:owner"], attempt_id="r1",
                                obligations=self.obligations())

    def attempt(self, **changes):
        a = {"request": "r1", "outcome": "unknown"}
        if changes.get("settled"):
            a.update(settled=True, outcome="answered")
        if changes.get("different_call"):
            a["request"] = "r2"
        return a

    def bridge(self):
        return {"released": 1, "last_release_has_tool_answer": True, "allowance_spent_today": 0}

    def test_same_person_new_input_while_held_is_stale(self):
        """Codex: m1 answered, m2 arrives from the same person during the hold.
        The snapshot keeps the input id, so the record no longer matches."""
        bound = self.bound()
        action, reason = ref.decide(attempt=self.attempt(), bound=bound, bridge=self.bridge(),
                                    obligations=self.obligations(new_input=True))
        self.assertEqual((action, reason), ("no-proposal", "obligation-changed-during-hold"))

    def test_route_change_is_stale(self):
        bound = self.bound()
        action, reason = ref.decide(attempt=self.attempt(), bound=bound, bridge=self.bridge(),
                                    obligations=self.obligations(new_route=True))
        self.assertEqual((action, reason), ("no-proposal", "obligation-changed-during-hold"))

    def test_settled_attempt_is_not_input(self):
        bound = self.bound()
        action, reason = ref.propose(attempt=self.attempt(settled=True), bound=bound,
                                     obligations=self.obligations())
        self.assertEqual((action, reason), ("no-proposal", "attempt-already-settled"))

    def test_intake_requires_the_identifying_fields(self):
        """A person record without input_id or route refuses at intake."""
        for missing in ({"unresolved": True, "route": "c"}, {"unresolved": True, "input_id": "m"},
                        {"unresolved": True, "input_id": "m", "route": "c"}):
            with self.assertRaises(ref.IntakeError):
                ref.bind_depends(["person:owner"], attempt_id="r1", obligations={"person:owner": missing})

    def test_consumption_two_stop_points(self):
        """Codex's crash schedules. Stop 1: attempt saved, source left, stop —
        the saved binding serves only its own attempt, and cleanup of it does
        not discard a newer line. Stop 2: attempt saved, source cleared, stop —
        a later attempt starts empty until a fresh source arrives, even when
        the text is identical."""
        source = {"issuance_id": "iss-1", "unresolved": True, "input_id": "m1", "route": "c"}
        first = ref.consume([source], instruction_id="ins-1", attempt_id="r1")
        # Stop 1: leftover matches the saved consumption -> discarded; a newer
        # line (its own instruction id) survives even though it names the same
        # still-outstanding obligation (Codex review of b675692).
        leftover = {"instruction_id": "ins-1", "issuance_id": "iss-1"}
        fresh_line = {"instruction_id": "ins-2", "issuance_id": "iss-1"}
        self.assertEqual(ref.cleanup(leftover, [first]), "discarded")
        self.assertEqual(ref.cleanup(fresh_line, [first]), "kept")
        # Stop 2: attempt two has no source until a fresh one arrives; an
        # identical-text rebind gets a new issuance id and consumes once.
        second = ref.bind_depends(["person:owner"], attempt_id="r2",
                                  obligations={"person:owner": dict(source, issuance_id="iss-2")})
        self.assertNotEqual(first["issuance_id"], second["depends"][0]["issuance_id"])
        again = ref.consume(second["depends"][0], instruction_id="ins-3", attempt_id="r2")
        self.assertEqual(ref.cleanup(leftover, [first, again]), "discarded")

    def test_successive_lines_same_outstanding_promise_both_consume_once(self):
        """Codex's reproduction, now corrected: two calls depend on the same
        still-outstanding promise. Each line carries its own instruction id,
        so both bind to their own call and neither line is mistaken for the
        other's left-over."""
        table = {"promise:017": dict(unresolved=True, obligation="answer",
                                     issuance_id="issue-17")}
        first = ref.bind_depends(["promise:017"], attempt_id="call-1", obligations=table)
        fresh = ref.bind_depends(["promise:017"], attempt_id="call-2", obligations=table)
        c1 = ref.consume(first["depends"], instruction_id="ins-A", attempt_id="call-1")
        c2 = ref.consume(fresh["depends"], instruction_id="ins-B", attempt_id="call-2")
        self.assertEqual(c1["issuances"], c2["issuances"])          # same promise
        self.assertNotEqual(c1["instruction_id"], c2["instruction_id"])  # different lines
        self.assertEqual(ref.cleanup({"instruction_id": "ins-A", "issuance_id": "issue-17"},
                                     [c1, c2]), "discarded")
        self.assertEqual(ref.cleanup({"instruction_id": "ins-B", "issuance_id": "issue-17"},
                                     [c1, c2]), "discarded")
        self.assertEqual(ref.cleanup({"instruction_id": "ins-C", "issuance_id": "issue-17"},
                                     [c1, c2]), "kept")

    def test_two_entries_on_one_line_consume_once_and_survive_the_stops(self):
        snaps = []
        table = {"promise:017": dict(unresolved=True, obligation="answer",
                                     issuance_id="issue-17"),
                 "task:pull": dict(unresolved=True, revision=3, issuance_id="iss-task-pull")}
        bound = ref.bind_depends(["promise:017", "task:pull"], attempt_id="call-1",
                                 obligations=table)
        done = ref.consume(bound["depends"], instruction_id="ins-AB", attempt_id="call-1")
        self.assertEqual(sorted(done["issuances"]), sorted(["issue-17", "iss-task-pull"]))
        self.assertEqual(ref.cleanup({"instruction_id": "ins-AB"}, [done]), "discarded")
        self.assertEqual(ref.cleanup({"instruction_id": "ins-XY"}, [done]), "kept")

    def test_non_admissible_outcomes_do_not_propose(self):
        """Only unknown/rejected on-chain outcomes may propose (Claude's
        post-Codex revision): missing outcome, interrupted call, failed or
        answered results leave proposal to the recovery paths that own them."""
        bound = self.bound()
        for outcome in (None, "interrupted", "failed"):
            attempt_dict = {"request": "r1", "outcome": outcome} if outcome is not None \
                else {"request": "r1"}
            action, reason = ref.propose(attempt=attempt_dict, bound=bound,
                                         obligations=self.obligations())
            self.assertEqual(action, "no-proposal")
            self.assertTrue(reason.startswith("outcome-not-admissible"))
        # an answered result settles before either boundary can be reached
        action, reason = ref.propose(attempt={"request": "r1", "outcome": "answered"},
                                     bound=bound, obligations=self.obligations())
        self.assertEqual((action, reason), ("no-proposal", "attempt-already-settled"))
        for outcome in ("unknown", "rejected"):
            action, _ = ref.propose(attempt={"request": "r1", "outcome": outcome},
                                    bound=bound, obligations=self.obligations())
            self.assertEqual(action, "propose")

    def test_after_refusal_a_message_never_proposes(self):
        """Claude: e4f1550 — the message is saved and noticed, and never leads
        to a proposal while the hold is active."""
        action, reason = ref.after_refusal({"hold_active": True}, "new message")
        self.assertEqual((action, reason), ("saved-noticed", "message-during-hold-never-proposes"))
