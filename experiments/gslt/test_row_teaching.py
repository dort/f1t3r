"""Early decisions must match the most eliminating discrepancy of a full scan."""
import os
from pathlib import Path
import unittest

from rholang import row_teaching
from rholang.row_race import ACTIVE, CORRECT, NOW
from .check_row_evidence import compare_actions
from .check_row_teaching import begin, cases, check, compare, histories, observe, other_drafts, path


class TeachingComparisonTests(unittest.TestCase):
    def test_recover_each_program_from_only_the_chosen_examples(self):
        self.assertEqual(path("a", ranked=False), [(ACTIVE, "c", 3), (NOW, "b", 2), (CORRECT, "Covered", 8)])
        self.assertEqual(path("a", ranked=True), [(ACTIVE, "d", 1), (CORRECT, "Covered", 8)])
        self.assertEqual(path("a", ranked=True, scan=True), [(ACTIVE, "d", 8), (CORRECT, "Covered", 8)])
        # e and g both remove six candidates. The earlier row e wins
        # for Due Now, even though the table-order lesson is b.
        self.assertEqual(path("ac", ranked=False)[0], (NOW, "b", 2))
        self.assertEqual(path("ac", ranked=True)[0], (NOW, "e", 1))

    def test_all_other_seeded_training_sets_including_unreachable_ones(self):
        self.assertEqual(compare(list(histories())[1:]),
                         dict(histories=127, ordinary=1123, ranked=1051, scan=1296, changed=10,
                              fewer_drafts=3, more_drafts=0, fewer_checks=35, more_checks=0))

    def test_ranked_can_cost_more_on_another_consistent_draft(self):
        counts, slower = other_drafts()
        self.assertEqual(counts, {("first", "less"): 36, ("first", "equal"): 92,
                                  ("other", "less"): 95, ("other", "equal"): 40, ("other", "more"): 1})
        later = ACTIVE + [["Open", [["Due", "Later"]]]]
        self.assertEqual(slower, [("a", later, 3, 5)])
        order = row_teaching.priority(row_teaching.policy("a"))
        self.assertEqual(order[:5], list("degbc"))
        # Even with c already disproved the four higher ranks must agree.
        state = check(begin(later, "a"), "c", "a")
        for key in order[:4]:
            self.assertEqual(observe(state, "a"), ("Gap", key))
            state = check(state, key, "a")
        self.assertEqual(observe(state, "a"), ("Ready",))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check positional MM2 evidence")
    def test_mork_on_two_different_priority_orders_and_ties(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_teaching.mm2", cases(["a", "ab"]))
        self.assertEqual(counts, dict(Gap=3094, Ready=1770, Teach=1768, Covered=2, withheld=15034))
