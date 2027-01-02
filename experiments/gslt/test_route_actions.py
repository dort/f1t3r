"""Check the offline comparison independently of the delivery histories."""
import unittest

from .check_route_actions import check_batch, route_rules
from .check_row_evidence import action_tuple

# Deliberately list the consumer first. The shared Step binds across both
# observations, including the nested tuple in the intermediate result.
SOURCE = """
(exec 12 (, (Seen $v ($step $start)) (Read $v $step $start))
         (, (Action $v Started $step $start)))
(exec 11 (, (Submitted $v $step $start) (Logged $v $step $start))
         (, (Seen $v ($step $start))))
"""


class RouteActionTests(unittest.TestCase):
    def test_mork_arity_applies_at_each_depth(self):
        for pattern, width in (("Action $v {}", 61), ("Action $v (History {})", 62),
                               ("Logged $v {}", 61)):
            def rule(n):
                term = pattern.format(" ".join(["x"] * n))
                if term.startswith("Logged"):
                    return f"(exec 1 (, ({term})) (, (Action $v Done)))"
                return f"(exec 1 (, (Logged $v Done)) (, ({term})))"

            self.assertEqual(len(route_rules(rule(width))), 1)
            with self.assertRaisesRegex(ValueError, "arity 63"):
                route_rules(rule(width + 1))

    def test_mork_counts_distinct_variables_across_the_whole_rule(self):
        def rule(last):
            first = " ".join(f"$a{i}" for i in range(32))
            second = " ".join(f"$b{i}" for i in range(31))
            return (f"(exec 1 (, (Seen $v {first}) (Read $v ({second} {last}))) "
                    f"(, (Action $v $a0 $b0)))")

        # The view, 32 names in Seen and 31 more inside Read exactly fit.
        self.assertEqual(len(route_rules(rule("$a0"))), 1)
        with self.assertRaisesRegex(ValueError, "64 distinct variables"):
            route_rules(rule("$new"))

    def test_nested_history_must_keep_its_shape_and_order(self):
        rules = route_rules(SOURCE.replace("Started $step $start", "Started (History $step $start)"))
        rows = [(kind, "a", "b") for kind in ("Submitted", "Logged", "Read")]
        result = action_tuple(["Started", ["History", "a", "b"]])
        self.assertEqual(result, ("Started", ("History", "a", "b")))
        check_batch(rules, [(rows, result)])
        for wrong in (("Started", "History", "a", "b"), ("Started", ("History", "b", "a"))):
            with self.assertRaisesRegex(ValueError, "case 0"):
                check_batch(rules, [(rows, wrong)])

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
