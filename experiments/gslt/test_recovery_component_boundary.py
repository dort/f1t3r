"""Exercise interrupted tools and model holds against the same request binding."""
import unittest

from . import decision_reference as ref, importance_component as component
from . import tool_recovery as recovery
from .task_changes import snapshot


OBLIGATIONS = {"promise:012": {"unresolved": True, "obligation": "ship",
                               "issuance_id": "i-12"}}


class InterruptedToolTests(unittest.TestCase):
    def setUp(self):
        self.state = {"step": {"id": "s", "revision": 1, "digest": "package"}}
        self.action = recovery.offer(
            self.state, "s", 1, request="r1", model_call=0, depends="promise:012",
            route="chat.1", position=0, tool_revision="shell.v1", arguments={})
        self.assertIsNone(recovery.notice(self.state))
        self.assertTrue(recovery.start(self.state, self.action, "start.1", "shell.v1"))
        self.state = snapshot(self.state)

    def check_hold(self, status):
        self.assertEqual(self.state["step"]["tool"]["status"], status)
        notice = recovery.notice(self.state)
        self.assertEqual(notice["route"], "chat.1")
        self.assertEqual(notice["text"], "I'm waiting for confirmation of an earlier tool call.")
        self.state = snapshot(self.state)
        self.assertEqual(recovery.notice(self.state), notice)
        return notice["id"]

    def test_one_approved_chat_text_preserves_distinct_recovery_states(self):
        started = self.check_hold("started")
        self.assertEqual(started, self.action)
        self.assertTrue(recovery.resolve(self.state, self.action, "start.1", "owner",
                                         "did-not-run", statement="decision.1"))
        pending = self.check_hold("retry-pending")
        self.assertTrue(recovery.resolve(self.state, self.action, "start.1", "helper", "late"))
        disputed = self.check_hold("disputed")
        self.assertEqual(len({started, pending, disputed}), 3)
        self.assertEqual(self.state["step"]["tool"]["conflicting_result"], "late")

    def test_helper_result_is_never_a_model_outcome(self):
        binding = self.state["step"]["tool"]["binding"]
        bound = ref.bind_depends([binding["depends"]], attempt_id=binding["request"],
                                 obligations=OBLIGATIONS)
        for status in ("started", "finished"):
            tool = self.state["step"]["tool"]
            self.assertEqual(tool["status"], status)
            self.assertEqual(ref.propose(attempt=tool["binding"], bound=bound,
                                         obligations=OBLIGATIONS),
                             ("no-proposal", "outcome-not-admissible:None"))
            if status == "started":
                # Even a tool result spelled like a provider outcome stays a tool result.
                self.assertTrue(recovery.resolve(self.state, self.action, "start.1",
                                                 "helper", "unknown"))
                self.state = snapshot(self.state)
        self.assertEqual(tool["result"], "unknown")
        self.assertIsNone(recovery.notice(self.state))


class ModelHoldTests(unittest.TestCase):
    def setUp(self):
        self.bound = ref.bind_depends(["promise:012"], attempt_id="r1", obligations=OBLIGATIONS)

    def test_saved_attempt_covers_stop_before_consumption_log_append(self):
        # The loop can recover from the saved attempt even with an empty index.
        consumed = component.consume(self.bound["depends"], instruction_id="ins-1",
                                     request_id=self.bound["attempt_id"])
        saved = snapshot(dict(bound=self.bound, consumption=consumed))
        records = [saved["consumption"]]
        self.assertTrue(component.already_bound("ins-1", records))
        self.assertEqual(component.cleanup({"instruction": "ins-1"}, records), "discarded")
        self.assertEqual(component.cleanup({"instruction": "ins-2"}, records), "kept")

    def test_pending_proposal_blocks_reproposal_after_restore(self):
        attempt = {"request": "r1", "outcome": "rejected"}
        decision, _ = ref.propose(attempt=attempt, bound=self.bound, obligations=OBLIGATIONS)
        self.assertEqual(decision, "propose")
        pending = snapshot([{"request": attempt["request"]}])
        self.assertEqual(ref.propose(attempt=attempt, bound=self.bound, obligations=OBLIGATIONS,
                                     pending_proposals=pending),
                         ("no-proposal", "proposal-already-pending"))

    def test_bridge_bounds_apply_to_an_eligible_model_hold(self):
        attempt = {"request": "r1", "outcome": "unknown"}
        for count, expected in [(0, ("granted", "repeat-within-bounds")),
                                (5, ("refused", "rolling-24h-bounds"))]:
            bridge = dict(released=count, last_release_has_tool_answer=True,
                          allowance_spent_today=count)
            self.assertEqual(ref.decide(attempt=attempt, bound=self.bound, bridge=bridge,
                                        obligations=OBLIGATIONS), expected)


if __name__ == "__main__":
    unittest.main()
