"""Compare the two price models on identical work, separating prices from receipt evidence."""
import os
from pathlib import Path
import unittest

from rholang import row_quote
from .check_row_cost import INTERVALS, REPORT, schedule
from .check_row_evidence import compare_actions
from .check_row_quote import BOUNDS, calibrate, compare, controls, starts


class QuoteComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {name: schedule(BOUNDS.read_text(), name, bounds=True) for name in INTERVALS}

    def test_prices_are_fitted_before_coverage_and_before_bounds(self):
        training = []
        for name in INTERVALS:
            _, (c, d, coverage) = schedule(REPORT.read_text(), name)
            training.extend([c, d])
        self.assertEqual(calibrate(training), (row_quote.CHECK, row_quote.PLAN, row_quote.SEAL, row_quote.RECOVERY))
        with self.assertRaisesRegex(ValueError, "Forecast lessons"):
            calibrate([*training, coverage])
        for name in self.runs:
            rows, cut = next(starts(*self.runs[name]))
            before = compare(name, rows, cut)
            changed = [(b, w, reply, phlo + 1000) for b, w, reply, phlo in rows]
            after = compare(name, changed, cut)
            self.assertEqual(before[:-1], after[:-1])
            self.assertEqual(after[-1] - before[-1], (len(rows) - cut) * 1000)

    def test_sized_rates_help_on_coverage_but_the_longest_price_is_not_a_cap(self):
        for name, total, count, start, expected, outside in (
                ("FirstGap", 6088244, 12, 31, (1564654, 1842519, 1886007), (2, 8)),
                ("BothWaiting", 5987933, 10, 29, (1482372, 1729054, 1771718), (2, 7))):
            payments, intervals = self.runs[name]
            self.assertEqual(sum(r[3] for r in payments), total)
            results = {}
            for rows, cut in starts(payments, intervals):
                batch, *values = compare(name, rows, cut)
                results[batch] = values
            self.assertEqual(len(results), count)
            self.assertNotIn(15, results)  # retired without a recovered selection
            self.assertEqual(results[6][:2], results[start][:2])
            self.assertEqual(tuple(results[start][2:]), expected)
            self.assertEqual(results[start][1], results[start][3])
            self.assertEqual((sum(paid < lo for lo, _, _, _, paid in results.values()),
                              sum(paid > hi for _, hi, _, _, paid in results.values())), outside)
            worse = [b for b, (_, _, flat, sized, paid) in results.items() if abs(sized - paid) >= abs(flat - paid)]
            self.assertEqual(worse, [6] if name == "BothWaiting" else [])

    def test_last_gap_separates_three_plan_prices_from_h_and_the_seal(self):
        def plan(size):
            return row_quote.PLAN[0] + (size - 2) * row_quote.PLAN[1]

        estimate = (plan(7), row_quote.CHECK, plan(8), row_quote.SEAL[0] + 5 * row_quote.SEAL[1],
                    plan(8) + row_quote.RECOVERY)
        for name, start, forecast, bounds in (
                ("FirstGap", 41, (166963, 82501, 182317, 229816, 183600), (167021, 82550, 182375, 230000, 183675)),
                ("BothWaiting", 37, (166923, 82453, 182260, 229753, 183494), (166919, 82449, 182115, 229631, 183493))):
            original = schedule(REPORT.read_text(), name)
            _, _, longest, _, _, full = compare(name, original[1][-1], 0)
            self.assertEqual((full, full - longest), (1885756, 43237) if name == "FirstGap" else (1772447, 43393))
            for data, paid in ((original, forecast), (self.runs[name], bounds)):
                coverage = data[1][-1]
                end = coverage[-5:]
                self.assertEqual([r[2]["kind"] for r in end], ["RowPlan", "Checked", "RowPlan", "Sealed", "RowPlan"])
                self.assertEqual(end[0][2]["details"][-1], ["h"])
                self.assertEqual(end[1][2]["details"][1], "h")
                self.assertEqual(tuple(r[3] for r in end), paid)
                batch, low, high, _, sized, total = compare(name, end, 0)
                self.assertEqual((batch, low, high, sized, total),
                                 (start, sum(estimate), sum(estimate), 813164, sum(paid)))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent journal checks")
    def test_a_missing_pre_restart_reply_blocks_recovery_even_when_the_suffix_is_complete(self):
        for name, expected in (("FirstGap", dict(Recovered=12, withheld=1100)),
                               ("BothWaiting", dict(Recovered=10, withheld=906))):
            inputs = controls(starts(*self.runs[name]))
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs), expected)
