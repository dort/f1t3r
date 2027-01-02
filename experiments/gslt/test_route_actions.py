"""Check the offline comparison independently of the delivery histories."""
import unittest

from .check_route_actions import check_batch, route_rules

# Deliberately list the consumer first. The shared Step binds across both
# observations, including the nested tuple in the intermediate result.
SOURCE = """
(exec 12 (, (Seen $v ($step $start)) (Read $v $step $start))
         (, (Action $v Started $step $start)))
(exec 11 (, (Submitted $v $step $start) (Logged $v $step $start))
         (, (Seen $v ($step $start))))
"""


class RouteActionTests(unittest.TestCase):
    def test_distinct_views_never_complete_one_another(self):
        rules = route_rules(SOURCE)
        sent = ("Submitted", "a", "b")
        logged = ("Logged", "a", "b")
        read = ("Read", "a", "b")
        action = ("Started", "a", "b")
        good = ([sent, logged, read], action)
        cases = [good, ([sent, logged], None), ([read], None),
                 ([sent, logged, ("Read", "a", "other")], None),
                 ([sent, ("Logged", "other", "b"), read], None)]
        check_batch(rules, cases * 25)
        for wrong in (None, ("Started", "b", "a")):
            with self.assertRaisesRegex(ValueError, "case 125"):
                check_batch(rules, cases * 25 + [(good[0], wrong)])
        with self.assertRaisesRegex(ValueError, "case 1"):
            check_batch(rules, [good, ([sent, logged], action)])
        with self.assertRaisesRegex(ValueError, "precomputed"):
            check_batch(rules, [([("Action", *action)], action)])

    def test_cross_view_and_unordered_rules_are_outside_the_comparison(self):
        for old, new in (("Read $v", "Read $u"), ("Logged $v $step", "Logged $v $v"),
                         ("Started $step", "Started $v"), ("Started $step", "Started $other"),
                         ("exec 11", "exec 12"), ("exec 11", "exec 13")):
            with self.subTest(edit=new), self.assertRaises(ValueError):
                route_rules(SOURCE.replace(old, new))
