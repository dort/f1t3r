"""Compare conditional bounds with resumption, priced suffixes and independent MM2 joins."""
import os
from pathlib import Path
import unittest

from rholang.row_race import ACTIVE, CORRECT, NOW
from .check_row_cost import REPORT
from .check_row_evidence import compare_actions
from .check_row_remaining import cases, interruptions, suffixes


class RemainingComparisonTests(unittest.TestCase):
    def test_all_interrupted_books_finish_with_the_serial_lesson(self):
        self.assertEqual(interruptions(), {
            "FirstGap": dict(books=448, checks=480, batches=2304, pairs=0,
                             within_five=343, guaranteed_five=255, split_within_five=343),
            "BothWaiting": dict(books=448, checks=544, batches=2208, pairs=112,
                                within_five=368, guaranteed_five=287, split_within_five=279),
        })

    def test_each_unsealed_plan_in_a_completed_forecast_interval(self):
        text = REPORT.read_text()
        for name, count, start, last, price in (("FirstGap", 12, 31, 41, 845197), ("BothWaiting", 10, 29, 37, 844883)):
            rows = {batch: rest for batch, *rest in suffixes(text, name)}
            self.assertEqual(len(rows), count)
            # Coverage needs all the work that is still possible at every read.
            for batch in range(start, last + 3, 2):
                checks, batches, actual, waits, _ = rows[batch]
                self.assertEqual((checks[1], batches[1]), (actual, waits))
            self.assertEqual(rows[last], [(1, 1), (5, 5), 1, 5, price])
            self.assertEqual(rows[last + 2][:-1], [(0, 0), (3, 3), 0, 3])
            self.assertEqual(rows[6][:2], rows[start][:2])
            self.assertEqual(rows[6][3], 5)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the independent gap count")
    def test_mork_requires_an_open_ticket_and_each_slot_even_after_a_witness(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_remaining.mm2",
                                 cases([ACTIVE, ACTIVE + NOW, CORRECT, NOW]))
        self.assertEqual(counts, dict(Remaining=384, withheld=8290))
