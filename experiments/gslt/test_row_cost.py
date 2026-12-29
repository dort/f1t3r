"""The coverage interval cannot price its own forecast or supply a missing receipt."""
import os
from pathlib import Path
import unittest

from .check_row_cost import REPORT, cases, charges, compare, measure
from .check_row_evidence import compare_actions


class CostComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = REPORT.read_text()
        cls.runs = {name: measure(text, name) for name in ("FirstGap", "BothWaiting")}

    def test_the_header_cannot_hide_charges_or_change_the_unit(self):
        name = "CoverageBothWaiting"
        header = "| Batch | Queue | Receipt | Phlo |\n|---|---|---|---:|"
        pair = "| 29 | 1 | Checked | 123 |\n| 29 | 2 | Checked | 234 |"
        table = f"{name}:\n\n{header}\n{pair}\n"
        self.assertEqual(list(charges(table, name)), [(29, 1, "Checked", 123), (29, 2, "Checked", 234)])
        for changed in (header.replace("Phlo", "Bytes"), pair, header.splitlines()[0] + "\n" + pair):
            with self.assertRaisesRegex(ValueError, "phlo header"):
                list(charges(table.replace(header, changed), name))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            list(charges(table + "\n" + table, name))

    def test_first_two_examples_predict_the_wrong_price_order(self):
        first, paired = self.runs["FirstGap"], self.runs["BothWaiting"]
        self.assertEqual((first[0], paired[0]), (5959852, 5858880))
        self.assertEqual(compare("FirstGap", *first[1:]),
                         dict(batches_twice=12, phlo_twice=1375199, actual_batches=15,
                              repriced=1564654, actual_phlo=1885756))
        self.assertEqual(compare("BothWaiting", *paired[1:]),
                         dict(batches_twice=10, phlo_twice=1377544, actual_batches=13,
                              repriced=1482372, actual_phlo=1772447))

    def test_changing_coverage_cannot_change_the_prediction(self):
        def raise_price(segment):
            (batch, writer, reply, charge), *rest = segment
            return [(batch, writer, reply, charge + 1000), *rest]

        for name, (_, intervals, forecast) in self.runs.items():
            before = compare(name, intervals, forecast)
            c, d, coverage = intervals
            self.assertEqual(compare(name, [c, d, raise_price(coverage)], forecast),
                             dict(before, actual_phlo=before["actual_phlo"] + 1000))
            with self.assertRaisesRegex(ValueError, "calibration"):
                compare(name, [raise_price(c), d, coverage], forecast)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to verify the interruption controls")
    def test_every_submission_and_reply_needed_including_both_members_of_pairs(self):
        for _, intervals, _ in self.runs.values():
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", cases(intervals))
            self.assertEqual(counts, dict(Recovered=3, withheld=150))
