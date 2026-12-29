"""Compare both slots of each RowBounds read with earlier replies on the same copy."""
from copy import deepcopy
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from .check_one_pass import remembered, retirement_windows
from .check_row_cost import observations
from .check_row_evidence import compare_actions


class RetirementWindowTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {(family, name): observations(family + name)[1]
                    for family in ("Bounds", "OnePass", "Resume", "Quote")
                    for name in ("FirstGap", "BothWaiting")}

    def test_the_last_retirement_has_a_receipt_but_no_later_read(self):
        for (family, name), rows in self.runs.items():
            first = name == "FirstGap"
            if family in ("Bounds", "OnePass"):
                middle, last = (30, 49) if first else (28, 45)
                expected = {11: [19], 16: [19, middle], middle - 3: [middle, last],
                            last - 3: [last], last + 1: []}
            else:
                middle = 25 if family == "Quote" else 24
                last = middle + (19 if first else 17)
                expected = {11: [middle], middle - 3: [middle, last], last - 3: [last], last + 1: []}
            reads, windows = retirement_windows(rows)
            self.assertEqual(reads, expected)
            self.assertEqual(list(reads), [b for b, _, r, _ in rows if r["kind"] == "Retired"])
            self.assertEqual(len(windows), sum(map(len, reads.values())))

    def test_losing_a_record_or_a_reply_cannot_turn_it_into_a_gap(self):
        for rows in self.runs.values():
            short = deepcopy(rows)
            short[-2][2]["details"][3].pop(0)
            with self.assertRaisesRegex(ValueError, "retirement record"):
                retirement_windows(short)
            # d is required even on the unsealed attempt with c missing.
            with self.assertRaisesRegex(ValueError, "row count"):
                retirement_windows([row for row in rows if row[0] != 14])

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for retirement evidence")
    def test_mm2_reconstructs_each_record_and_requires_the_evidence_for_both_scores(self):
        inputs = []
        for rows in self.runs.values():
            for facts, expected in retirement_windows(rows)[1]:
                inputs.append((facts, expected))
                for i, fact in enumerate(facts):
                    # The compact record names writers through d. Coverage
                    # additionally requires the four later agreements.
                    relevant = fact[0] in ("At", "Sealed", "Unsealed", "Retired") or fact[1] in ("a", "b", "c", "d")
                    if relevant or (expected[2] == "Covered" and fact[0] == "Agreed"):
                        inputs.append((facts[:i] + facts[i + 1:], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_bounds.mm2", inputs)
        self.assertEqual(counts, dict(Sealed=32, Unsealed=8, withheld=460))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the records beside d")
    def test_consistently_swapping_two_writers_outside_the_d_lesson_changes_no_score(self):
        for rows in self.runs.values():
            altered = deepcopy(rows)
            for _, _, reply, _ in altered:
                if reply["kind"] == "RowBounds":
                    for entry in reply["details"][3]:
                        if entry[1][:2] != ["Teach", "d"]:
                            entry[3], entry[4] = entry[4], entry[3]
            self.assertEqual(remembered(altered), remembered(rows))
            actual = retirement_windows(altered)[1]
            for (facts, original), (sources, changed) in zip(retirement_windows(rows)[1], actual, strict=True):
                self.assertEqual(facts, sources)
                self.assertEqual(original[-2:], changed[-2:])
                self.assertEqual(original == changed, original[2] == "d")
            with self.assertRaisesRegex(ValueError, "missing .*extra"):
                compare_actions(Path(os.environ["MORK_BIN"]), "row_bounds.mm2", actual)
