"""Finite checks and negative controls for action identity and continuation."""
import unittest

from . import check_bound as check
from . import joint_case as joint


class Preservation(unittest.TestCase):
    def test_guarded_machine(self):
        result = check.compare(check.Table(check.RUN, check.LOCAL_KEYS))
        self.assertEqual(result, dict(states=9, events=452, checks=4068, accepted=10,
                                      tightened=190, can_finish=9))

    def test_shortest_counterexamples(self):
        for fault, length in check.FAULTS.items():
            with self.subTest(fault=fault):
                witness = check.compare(check.broken(fault))
                self.assertEqual(len(witness["path"]), length)
                self.assertNotEqual(witness["observed"], witness["expected"])
                if fault == "lost late receipt":
                    self.assertEqual(witness["expected"], ["Noted", "done"])
                else:
                    self.assertEqual(witness["observed"], ["Started", "waiting"])

    def test_ledger_requires_the_outstanding_dispatch(self):
        machine = joint.Controller()
        key = joint.action_id(0)
        self.assertEqual(machine.deliver(key, "early"), "unknown-action")
        self.assertEqual(machine.dispatch(0), key)
        self.assertIsNone(machine.dispatch(0))
        for other in (("other", *key[1:]), (key[0], "other", *key[2:]), (*key[:3], "other"),
                      (*key[:2], False, key[3]), joint.action_id(1)):
            self.assertEqual(machine.deliver(other, "wrong"), "unknown-action")
        self.assertEqual(machine.effects, [])
        self.assertEqual(machine.deliver(key, "ok"), "committed")
        self.assertEqual(machine.deliver(key, "again"), "duplicate-ignored")
        self.assertEqual(machine.effects, ["ok"])
        resumed, _ = joint.interrupted(joint.Controller)
        self.assertEqual(resumed.effects, ["result-0", "result-1"])
        self.assertTrue(resumed.finished)
