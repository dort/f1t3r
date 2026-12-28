"""Match each OnePass book to its own ticket's replies, up to that read only."""
from copy import deepcopy
from itertools import combinations
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import row_cells
from .check_row_cost import journal, observations
from .check_row_evidence import compare_actions


def plans(rows):
    start = None
    for i, (_, _, reply, _) in enumerate(rows):
        if reply["kind"] == "Begun":
            start = i
        elif reply["kind"] == "Retired":
            start = None
        elif reply["kind"] == "RowPlan":
            if start is None:
                raise ValueError("plan outside a live evaluation")
            yield rows[start:i + 1]


def audits(rows):
    for prefix in plans(rows):
        symbols = {writer: f"w{i}" for i, (_, writer, _, _) in enumerate(prefix)}
        _, read, plan, _ = prefix[-1]
        ticket = symbols[plan["details"][2][0]]
        facts, posted, verified = journal(prefix, symbols, ticket)
        through = ("Through", ticket, str(len(prefix)), symbols[read])
        complete = [through, *facts, *posted, *verified]
        yield complete, ("Matched", ticket, symbols[read])
        yield [(*through[:-1], ticket), *complete[1:]], None
        # A read can show h even when the coordinator lacks h's reply.
        for receipt in verified:
            yield [f for f in complete if f != receipt], None
        writers = [f for f in facts if f[0] == "Result"]
        for result in writers:
            yield [f for f in complete if f != result], None
        # All writers still appear once. Even two agreements cannot trade IDs.
        for left, right in combinations(writers, 2):
            rest = [f for f in complete if f not in (left, right)]
            yield rest + [("Result", left[1], right[2]), ("Result", right[1], left[2])], None


class OnePassJournalTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {name: observations("OnePass" + name) for name in row_cells.STRATEGIES}

    def test_each_read_starts_at_its_own_begin_and_stops_at_the_current_book(self):
        for name, (result, rows) in self.runs.items():
            self.assertEqual(observations("OnePass" + name, reverse=True), (result, rows))
            self.assertTrue(all(price is None for _, _, _, price in rows))
            books = {p[-1][0]: p for p in plans(rows)}
            self.assertEqual(len(books), 16 if name == "FirstGap" else 14)
            for prefix in books.values():
                first, last = prefix[0], prefix[-1]
                self.assertEqual(first[1], last[2]["details"][2][0])
                self.assertEqual(first[2]["kind"], "Begun")
            stopped = books[15][-1][2]["details"]
            self.assertEqual((stopped[3], stopped[2][-1]), (["c"], []))
            self.assertEqual((books[15][0][0], books[20][0][0]), (12, 17))
            end = 45 if name == "FirstGap" else 41
            last = books[end][-5:]
            self.assertEqual([r[2]["kind"] for r in last], ["RowPlan", "Checked", "RowPlan", "Sealed", "RowPlan"])
            self.assertEqual(last[0][2]["details"][-1], ["h"])
            for batch in (end - 2, end):
                book = books[batch][-1][2]["details"][2][3]
                self.assertEqual(book["h"][0], last[1][1])

    def test_a_complete_journal_excludes_unsubmitted_rows_and_relabelled_replies(self):
        for _, rows in self.runs.values():
            prefix = next(plans(rows))
            extra = deepcopy(prefix)
            extra[-1][2]["details"][2][3]["h"] = ["other", ["Agreed"]]
            with self.assertRaisesRegex(ValueError, "row count"):
                next(audits(extra))
            wrong = deepcopy(prefix)
            checked = next(r[2] for r in wrong if r[2]["kind"] == "Checked")
            checked["details"][2][0] = "other"
            with self.assertRaisesRegex(ValueError, "unbound"):
                next(audits(wrong))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent plan audit")
    def test_even_an_unsealed_read_requires_the_corresponding_row_writers(self):
        for name, (_, rows) in self.runs.items():
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", audits(rows))
            expected = (16, 378) if name == "FirstGap" else (14, 352)
            self.assertEqual(counts, dict(Matched=expected[0], withheld=expected[1]))
