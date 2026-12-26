"""Queue timing, outstanding history and recovery in the bounded controller."""
from dataclasses import replace
import unittest

from rholang.turns import packages
from .check_turns import explore


class QueueTests(unittest.TestCase):
    def test_every_reachable_state_can_finish_with_evidence(self):
        self.assertEqual(explore(), dict(states=110, checks=1100, accepted=154, commuting_pairs=18,
                                         complete=15, can_finish=110))

    def test_previous_rule_strands_the_last_proposal(self):
        def old_rule(state, role, cmd, deploy):
            if (role == "agent" and cmd.op == "Queue" and len(state.history) == 2
                    and state.phase != "idle" and state.version in (1, 2) and not state.pending):
                return replace(state, pending=cmd.target), "Queued"
            return state.predict(role, cmd, deploy)

        result = explore(old_rule)
        self.assertEqual(result["fault"], "stranded proposal")
        self.assertEqual(result["path"], (["Offered", "Started", "Selected", "Started", "Finished"] * 2
                                         + ["Offered", "Queued", "Started", "Selected", "Started", "Finished"]))

    def test_queue_cannot_replace_an_outstanding_grant(self):
        def forget_claim(state, role, cmd, deploy):
            after, kind = state.predict(role, cmd, deploy)
            if kind == "Started" and state.pending:
                after = replace(after, model_start="")
            return after, kind

        self.assertEqual(explore(forget_claim), dict(fault="queue timing changed behaviour",
                                                    path=["Offered", "Queued", "Started"]))

    def test_every_phase_protects_the_running_selector(self):
        def switch_early(state, role, cmd, deploy):
            after, kind = state.predict(role, cmd, deploy)
            if kind == "Queued":
                after = replace(after, active=packages()[1])
            return after, kind

        self.assertEqual(explore(switch_early), dict(fault="changed running step", path=["Offered", "Queued"]))
