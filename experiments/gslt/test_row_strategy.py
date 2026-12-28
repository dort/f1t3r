"""Compare work and lessons on the seven Open drafts that agree on a and b."""
import os
from pathlib import Path
import unittest

from rholang import learn, row_race, row_strategy
from rholang.test_search import candidates
from .check_row_evidence import compare_actions
from .check_row_strategy import cases


class StrategyComparisonTests(unittest.TestCase):
    def test_extra_work_and_saved_groups_across_both_orders(self):
        drafts = [draft for draft in candidates("Open") if learn.example(draft, "Open")[1] not in ("a", "b")]
        self.assertEqual(len(drafts), 7)
        reference = None
        for name, reverse, groups, checks in (("FirstGap", False, 15, 15),
                                               ("BothWaiting", False, 12, 19),
                                               ("BothWaiting", True, 12, 19)):
            reports = [row_strategy.exercise(draft, name, reverse=reverse) for draft in drafts]
            self.assertEqual(sum(len(r["groups"]) for r in reports), groups)
            self.assertEqual(sum(r["stops"][-1]["evaluations"] for r in reports), checks)
            self.assertEqual(sum(len(r["stops"][-1]["rows"]) for r in reports), checks)
            lessons = [(r["outcome"], r["successor"]) for r in reports]
            if reference is None:
                reference = lessons
            self.assertEqual(lessons, reference)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 rules")
    def test_only_a_known_missing_d_can_join_c(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_strategy.mm2", cases([row_race.ACTIVE]))
        # Both a and b present, c and d absent, any subset of e through h.
        self.assertEqual(counts["Pair"], 16)
        # Active first fails on c. With abc present both copies can request a seal.
        self.assertEqual(counts["SealRows"], 2 * 32)
        self.assertEqual(counts["Single"], 2 * 256 - 16 - 2 * 32)
        self.assertEqual(counts["withheld"], 3 * 256 + 2 * 32 + 2 * 16)
