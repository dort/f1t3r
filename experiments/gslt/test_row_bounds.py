"""Compare partial Waiting observations with every compatible lesson and the MM2 joins."""
from collections import Counter
import os
from pathlib import Path
import unittest

from rholang.row_race import ACTIVE, CORRECT, NOW
from rholang.test_search import candidates
from .check_row_bounds import cases, interruptions
from .check_row_evidence import compare_actions


class BoundsComparisonTests(unittest.TestCase):
    def test_all_nine_waiting_observations_have_compatible_serial_drafts(self):
        lessons, counts = interruptions(candidates("Open"))
        self.assertEqual(len(lessons), 9)
        self.assertEqual(lessons["Gap", "Differs"], {"c", "d"})
        self.assertEqual(lessons["Gap", "Agreed"], {"c", "e", "Covered"})
        self.assertEqual(lessons["Agreed", "Agreed"], {"e", "Covered"})
        self.assertEqual(counts, {("FirstGap", "Fits"): 8, ("FirstGap", "Longer"): 6, ("FirstGap", "Unknown"): 14,
                                  ("BothWaiting", "Fits"): 13, ("BothWaiting", "Longer"): 2,
                                  ("BothWaiting", "Unknown"): 13})

    def test_retiring_without_a_seal_preserves_all_four_availability_patterns(self):
        # Of 36 drafts, seven agree on ab. Each remaining subset of efgh
        # can accompany any choice of which Waiting rows have settled.
        results = Counter((result[0], result[7] == "Gap", result[9] == "Gap")
                          for _, result in cases(candidates("Open")) if result)
        for c in (False, True):
            for d in (False, True):
                self.assertEqual(results["Unsealed", c, d], 7 * 16)
        self.assertEqual(results["Sealed", False, True], 4 * 16)
        self.assertEqual(results["Sealed", False, False], 4 * 16 + 16 + 8 + 1)
        self.assertEqual(results.total(), 448 + 153)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the retirement bounds")
    def test_mork_requires_the_prefix_writers_retirement_and_explicit_gap_or_result(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_bounds.mm2",
                                 cases([NOW, ACTIVE, ACTIVE + NOW, CORRECT]))
        self.assertEqual(counts, dict(Unsealed=192, Sealed=49, withheld=3629))
