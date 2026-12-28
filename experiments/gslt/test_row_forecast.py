"""Compare projections with the checked schedules, including an unseen next draft."""
from collections import Counter
import os
from pathlib import Path
import unittest

from rholang.row_race import ACTIVE, CORRECT, NOW
from rholang.test_search import candidates
from .check_row_evidence import compare_actions
from .check_row_forecast import cases, hold_out


class ForecastComparisonTests(unittest.TestCase):
    def test_exact_sample_counts_and_costs(self):
        counts = Counter((action[2], *action[5:]) for _, action in cases(candidates("Open")) if action)
        # Four c drafts with abc present and five optional rows. A single
        # d draft has four optional rows, the e draft three and coverage none.
        self.assertEqual(counts, {("c", "1", "1", "1", "2", "1", "1"): 128,
                                  ("d", "2", "2", "0", "2", "1", "1"): 16,
                                  ("e", "3", "3", "0", "3", "2", "0"): 8,
                                  ("Covered", "6", "6", "0", "6", "5", "0"): 1})

    def test_two_earlier_successes_do_not_predict_the_next_lesson(self):
        reports = hold_out(candidates("Open"))
        self.assertEqual(reports["FirstGap"], dict(triples=210, one_group=120, two_prior_fits=60,
                                                   missed_after_two=36, checks_error_twice=732, groups_error_twice=732))
        self.assertEqual(reports["BothWaiting"], dict(triples=210, one_group=150, two_prior_fits=100,
                                                      missed_after_two=40, checks_error_twice=540, groups_error_twice=540))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare retirement facts")
    def test_matching_retirement_selection_and_prefix_are_all_needed(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_forecast.mm2",
                                 cases([NOW, ACTIVE, ACTIVE + NOW, CORRECT]))
        samples = 32 + 16 + 1
        self.assertEqual(counts, dict(Sample=samples, withheld=4 * 256 + 64 + 4 * samples + 48))
