"""Evidence and work between the first observation of abd and recovery of the d lesson."""
from copy import deepcopy
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import row_cells
from .check_one_pass import after_stop, continuation, prices, recoveries
from .check_row_cost import cases, observations
from .check_row_evidence import compare_actions
from .check_row_quote import BOUNDS


class ResumeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {strategy: (observations("OnePass" + strategy), observations("Resume" + strategy))
                    for strategy in row_cells.STRATEGIES}

    def test_count_all_submissions_between_the_same_stop_and_the_same_lesson(self):
        for strategy, ((_, control), (_, rows)) in self.runs.items():
            self.assertEqual([r for r in control if r[0] <= 15], [r for r in rows if r[0] <= 15])
            paired = strategy == "BothWaiting"
            self.assertEqual(after_stop(rows), dict(same_ticket=True, batches=5, submissions=5,
                             stopped_book_bytes=479, retained=list("abd"), rechecked=[],
                             commands=dict(RowPlan=3, Checked=1, Sealed=1), receipt_bytes=5205 if paired else 5196,
                             phlo=None, peak=None))
            self.assertEqual(after_stop(control), dict(same_ticket=False, batches=9 if paired else 11,
                             stopped_book_bytes=479, retained=[], rechecked=list("abd"),
                             submissions=11 if paired else 12, receipt_bytes=9219 if paired else 10123,
                             commands=dict(Retired=1, Begun=1, Checked=4, RowBounds=1, RowPlan=3 if paired else 4,
                                           Sealed=1), phlo=None, peak=None))
            # Use synthetic charges equal to the batch number. The fresh
            # read costs 16 even though it repeats the stopped book.
            priced = [(b, w, r, b) for b, w, r, _ in rows]
            costs = {b: left for b, _, _, _, left in prices(priced)}
            self.assertEqual(costs[15], sum(range(16, 21)))
            self.assertEqual(costs[16], costs[15] - 16)
            self.assertEqual(after_stop(priced)["phlo"], costs[15])
            self.assertEqual(after_stop(priced)["peak"], 20)
            partial = [r if r[0] != 16 else (*r[:3], None) for r in priced]
            with self.assertRaisesRegex(ValueError, "incomplete charges"):
                after_stop(partial)

    def test_historical_bounds_prices_include_retirement_through_recovery_on_the_new_ticket(self):
        for name, total, peak in (("FirstGap", 1293182, 175100), ("BothWaiting", 1180670, 174801)):
            _, rows = observations("Bounds" + name, text=BOUNDS.read_text())
            report = after_stop(rows)
            self.assertEqual((report["same_ticket"], report["phlo"], report["peak"]), (False, total, peak))
            self.assertIsNone(next(left for b, _, _, _, left in prices(rows) if b == 15))

    def test_unbound_or_malformed_intermediate_reads_are_refused_before_mork(self):
        for (_, control), (_, rows) in self.runs.values():
            with self.assertRaises(ValueError):
                continuation(recoveries(control)[1])
            for batch in (15, 16, 18):
                for field in ("identity", "ticket", "advice", "verdict", "seal"):
                    changed = deepcopy(recoveries(rows)[1])
                    details, = [r["details"] for b, _, r, _ in changed if b == batch]
                    if field == "identity":
                        details[0] = changed[0][1]
                    elif field == "ticket":
                        details[2][0] = changed[1][1]
                    elif field == "advice":
                        details[-1] = ["c", "d"]
                    elif field == "verdict":
                        details[2][3]["d"][1] = ["Agreed"]
                    else:
                        details[2][-1] = ["Teach", "d", changed[-2][1]]
                    with self.assertRaisesRegex(ValueError, "intermediate"):
                        continuation(changed)

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the continuation audit")
    def test_intermediate_books_cannot_borrow_the_writer_from_the_replacement_ticket(self):
        for (control, _), (_, rows) in self.runs.values():
            ticket = recoveries(rows)[1]
            original = next(cases([ticket], cut=5))
            facts, action = continuation(ticket)
            inputs = [(facts, action)]
            for i, fact in enumerate(facts):
                if fact[0] in ("Verified", "Posted", "WaitingForC", "ReadyForD", "Read", "Result"):
                    inputs.append((facts[:i] + facts[i + 1:], None))
            # The original audit checks the final book only. Its facts
            # are unchanged even when every intervening read agrees on
            # a different real writer of d on the same draft.
            for mask in range(1, 8):
                changed = deepcopy(ticket)
                for b, _, reply, _ in changed:
                    if b in (15, 16, 18) and mask & {15: 1, 16: 2, 18: 4}[b]:
                        reply["details"][2][3]["d"][0] = control["lessons"][1]["witness"]
                self.assertEqual(next(cases([changed], cut=5)), original)
                inputs.append((continuation(changed)[0], None))
            # Use IDs from this journal, too. Even two agreeing rows
            # cannot exchange writers across all three snapshots.
            swapped = deepcopy(ticket)
            for b, _, reply, _ in swapped:
                if b in (15, 16, 18):
                    book = reply["details"][2][3]
                    book["a"], book["b"] = book["b"], book["a"]
            inputs.append((continuation(swapped)[0], None))
            # Both gap reads remain present. Reverse their supposed
            # order or use the first ID twice in the interruption claim.
            mark = facts[0]
            for pair in (mark[-2:][::-1], (mark[-2], mark[-2])):
                inputs.append(([(*mark[:-2], *pair), *facts[1:]], None))
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs)
            self.assertEqual(counts, dict(Continued=1, withheld=38))
