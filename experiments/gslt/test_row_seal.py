"""Contradictory status and absent actions must fail a live comparison."""
import os
from pathlib import Path
import unittest

from rholang import row_cells, row_race
from .check_row_evidence import RUN, compare_actions
from .check_row_seal import archived_case, live_case


class SealStatusTests(unittest.TestCase):
    def setUp(self):
        request = ["Begin", "genesis", "Open", row_race.ACTIVE]
        state, _ = row_cells.transition([], "agent", request, "draft", run=RUN)
        self.facts = [("At", "a")]
        for key in "abcd":
            state, _ = row_cells.transition(state, "runner", ["CheckRow", "draft", key], "by-" + key, run=RUN)
            self.facts.extend([("Agreed" if key in "ab" else "Differs", key), ("Result", key, "by-" + key)])
        self.facts.extend(("Pending", k) for k in "efgh")
        self.open = state
        self.done, _ = row_cells.transition(state, "runner", ["SealRows", "draft"], "commit", run=RUN)
        self.unsealed = ("Unsealed", "Yes")
        self.sealed = ("Sealed", "Teach", "c", "commit")
        self.other = ("Sealed", "Teach", "d", "commit")
        self.teach = ("Teach", "c", "commit", "by-c")

    def test_one_status_from_the_live_book(self):
        for state in (self.open, self.done):
            archive, _ = archived_case(state, self.facts)
            for extra in ([], [self.unsealed, self.sealed], [self.sealed, self.sealed], [self.other],
                          [archive[-1]], [archive[-1], self.unsealed], [self.sealed, archive[-1]]):
                with self.assertRaisesRegex(ValueError, "seal status"):
                    live_case(state, self.facts + extra)
        self.assertEqual(live_case(self.done, self.facts + [self.sealed])[1], self.teach)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent joins")
    def test_raw_joins_are_neither_an_exclusivity_check_nor_an_idle_signal(self):
        mork = Path(os.environ["MORK_BIN"])
        # Bypass the input check deliberately. A wrong selected key yields
        # no action. Contradictory statuses yield two. Neither can pass.
        for extra, error in (([self.other], r"missing .*Teach"), ([self.unsealed, self.sealed], r"extra .*SealRows")):
            with self.assertRaisesRegex(ValueError, error):
                compare_actions(mork, "row_seal.mm2", [(self.facts + extra, self.teach)])
        controls = [archived_case(state, self.facts) for state in (self.open, self.done)]
        compare_actions(mork, "row_seal.mm2", [live_case(self.done, self.facts + [self.sealed]), *controls])
