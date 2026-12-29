"""Match each OnePass book to its own ticket's replies, up to that read only."""
from copy import deepcopy
from itertools import combinations
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import row_cells
from .check_one_pass import plans, prices, recoveries
from .check_row_cost import cases, charges, journal, observations
from .check_row_evidence import compare_actions
from .check_row_quote import BOUNDS


def audit(prefix):
    symbols = {writer: f"w{i}" for i, (_, writer, _, _) in enumerate(prefix)}
    _, read, plan, _ = prefix[-1]
    ticket = symbols[plan["details"][2][0]]
    facts, posted, verified = journal(prefix, symbols, ticket)
    return ("Through", ticket, str(len(prefix)), symbols[read]), facts, posted, verified


def audits(rows):
    for prefix in plans(rows):
        through, facts, posted, verified = audit(prefix)
        _, ticket, _, read = through
        complete = [through, *facts, *posted, *verified]
        yield complete, ("Matched", ticket, read)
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


def seal_controls(prefix):
    """Keep the read intact while changing only the independently supplied seal facts."""
    facts, _ = next(cases([prefix]))
    receipt, = [f for f in facts if f[0] == "Verified" and f[2] == "Sealed"]
    rest = [f for f in facts if f != receipt]
    start, closer = receipt[:3], receipt[-1]
    yield rest + [(*start, closer)], None
    if receipt[3] == "Teach":
        yield rest + [(*start, "Covered", closer)], None
        yield rest + [(*receipt[:-2], "w0", closer)], None
    else:
        yield rest + [(*start, "Teach", "h", "w0", closer)], None


class OnePassJournalTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {name: observations("OnePass" + name) for name in row_cells.STRATEGIES}

    def test_each_read_starts_at_its_own_begin_and_stops_at_the_current_book(self):
        for name, (result, rows) in self.runs.items():
            self.assertEqual(observations("OnePass" + name, reverse=True), (result, rows))
            self.assertTrue(all(price is None for _, _, _, price in rows))
            with self.assertRaisesRegex(ValueError, "charge table"):
                list(prices(rows))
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

    def test_bounds_paid_through_a_plan_and_remaining_on_that_same_ticket(self):
        # Historical Bounds prices only. The synthetic OnePass schedule
        # has the same receipts but cannot inherit these charges.
        for name, total, stopped, gap, paid, left in (
                ("FirstGap", 2070908, 472319, 41, 1555383, 678600),
                ("BothWaiting", 1867306, 472313, 37, 1441733, 677688)):
            _, rows = observations("Bounds" + name, text=BOUNDS.read_text())
            self.assertEqual([r[:3] for r in rows], [r[:3] for r in self.runs[name][1]])
            costs = {batch: values for batch, *values in prices(rows)}
            self.assertEqual(sum(v[1] for v in costs.values()), total)
            self.assertEqual(costs[15][2:], [stopped, None])
            self.assertEqual(costs[gap][2:], [paid, left])
            self.assertEqual(costs[gap + 4][2:], [paid + left, 0])
            for ticket in recoveries(rows):
                full = sum(r[3] for r in ticket)
                for batch, _, reply, _ in ticket:
                    if reply["kind"] == "RowPlan":
                        self.assertEqual(sum(costs[batch][2:]), full)

    def test_a_different_or_repeated_charge_table_cannot_price_the_copy(self):
        report = BOUNDS.read_text()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            list(charges(report, "OnePassFirstGap"))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            list(charges(report + report, "BoundsFirstGap"))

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

    def test_seal_fields_come_from_the_reply_even_when_the_recovery_read_is_intact(self):
        for _, rows in self.runs.values():
            for prefix in plans(rows):
                if not prefix[-1][2]["details"][2][-1]:
                    with self.assertRaisesRegex(ValueError, "sealed plan"):
                        next(cases([prefix]))
                    continue
                for field in ("ticket", "choice", "writer"):
                    altered = deepcopy(prefix)
                    details = altered[-2][2]["details"]
                    if field == "ticket":
                        details[0] = "other"
                    elif field == "choice":
                        details[1] = ["Teach", "h", details[1][-1]]
                    else:
                        details[1][-1] = altered[0][1]
                    with self.assertRaisesRegex(ValueError, "seal"):
                        next(cases([altered]))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent seal audit")
    def test_entire_tickets_need_both_the_seal_reply_and_the_read(self):
        for name, (_, rows) in self.runs.items():
            sealed = recoveries(rows)
            lengths = [10, 11, 19] if name == "FirstGap" else [11, 10, 18]
            self.assertEqual(list(map(len, sealed)), lengths)
            inputs = list(cases(sealed))
            for prefix in sealed:
                inputs.extend(seal_controls(prefix))
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs)
            self.assertEqual(counts, dict(Recovered=3, withheld=234))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the ordered selection check")
    def test_two_real_failures_cannot_trade_places_even_if_read_and_seal_agree(self):
        _, rows = self.runs["BothWaiting"]
        first = next(p for p in plans(rows) if p[-1][0] == 10)
        inputs = []
        # c and d failed in the same group. Give the seal d's actual
        # witness, then also change the read. The prefix still selects c.
        for change_read in (False, True):
            altered = deepcopy(first)
            _, _, _, book, seal = altered[-1][2]["details"][2]
            details = altered[-2][2]["details"]
            details[1][1], details[2] = "d", book["d"]
            if change_read:
                seal[1] = "d"
            facts, _ = next(cases([altered]))
            inputs.append((facts, None))
            through, book_facts, posted, verified = audit(altered)
            inputs.append(([through, *book_facts, *posted, *verified], None))
        self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs), dict(withheld=4))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the MM2 interval boundary")
    def test_a_gap_on_either_side_of_the_only_possible_join_blocks_32_submissions(self):
        _, rows = self.runs["FirstGap"]
        full = next(p for p in plans(rows) if p[-1][0] == 45)
        # Extra reads of the unsealed full book, each with its own ID.
        def extended(extra):
            rows = full[:-2]
            for i in range(extra):
                read = deepcopy(full[-3][2])
                read["details"][0] = f"extra{i}"
                rows.append((44 + i, read["details"][0], read, None))
            return rows + [(batch + extra, *rest) for batch, *rest in full[-2:]]

        with self.assertRaisesRegex(ValueError, "two spans"):
            next(cases([extended(14)]))
        valid = next(cases([extended(13)]))
        inputs = [valid]
        for position in ("15", "16"):
            missing = [f for f in valid[0] if not (f[0] == "Posted" and f[2] == position)]
            inputs.append((missing, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs)
        self.assertEqual(counts, dict(Recovered=1, withheld=2))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent plan audit")
    def test_even_an_unsealed_read_requires_the_corresponding_row_writers(self):
        for name, (_, rows) in self.runs.items():
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", audits(rows))
            expected = (16, 378) if name == "FirstGap" else (14, 352)
            self.assertEqual(counts, dict(Matched=expected[0], withheld=expected[1]))
