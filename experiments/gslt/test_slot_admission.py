"""A recovered prefix and c's admission are separate facts about one read."""
from collections import Counter
import os
from pathlib import Path
import unittest

from rholang.row_race import ACTIVE, CORRECT, NOW
from .check_row_evidence import compare_actions
from .check_slot_admission import cases


class SlotEvidenceTests(unittest.TestCase):
    def test_early_lesson_can_close_with_a_free_admitted_or_completed_c(self):
        # Due Now fails on b. With ab present the other five ordinary
        # rows can be in any state and c can be at any of three stages.
        counts = Counter((answer[0], *answer[3:]) for _, answer in cases([NOW]) if answer)
        for stage in ("Free", "Admitted", "Completed"):
            self.assertEqual(counts[stage, "Ready"], 32)
            self.assertEqual(counts[stage, "Teach", "b", "seal", "by-b"], 32)
        self.assertEqual(counts.total(), 3 * (128 + 32))

    def test_a_missing_c_never_supplies_the_later_d_lesson(self):
        observations = Counter(answer for _, answer in cases([ACTIVE + NOW]) if answer)
        for stage, writer in (("Free", "Nil"), ("Admitted", "claim")):
            self.assertEqual(observations[stage, writer, "Nil", "Gap", "c"], 32)
        lessons = {a: n for a, n in observations.items() if a[3] == "Teach"}
        self.assertEqual(lessons, {("Completed", "claim", "by-c", "Teach", "d", "seal", "by-d"): 16})

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent slot comparison")
    def test_mm2_requires_c_evidence_and_the_matching_seal_status(self):
        # Three different first failures and full coverage. Reuse every
        # writer name across views, including all the omission controls.
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "slot_admission.mm2",
                                 cases([NOW, ACTIVE, ACTIVE + NOW, CORRECT]))
        self.assertEqual(counts, dict(Free=544, Admitted=544, Completed=593, withheld=5636))
