"""Match each OnePass book to its own ticket's replies, up to that read only."""
from copy import deepcopy
from itertools import combinations, pairwise
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import row_cells
from .check_one_pass import ONE_PASS, after_stop, plan_evidence, plan_journal, plans, prices, recoveries
from .check_row_cost import cases, charges, observations
from .check_row_evidence import compare_actions
from .check_row_quote import BOUNDS


def audits(rows):
    for prefix in plans(rows):
        through, facts, posted, verified = plan_journal(prefix)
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

    def test_positions_count_submissions_even_when_both_queues_share_a_batch(self):
        # The MM2 join trusts every Posted edge. Check the extractor
        # against the trace, including both sides of the 16-entry limit.
        for name, (_, rows) in self.runs.items():
            positions = 0
            for prefix in plans(rows):
                through, _, posted, _ = plan_journal(prefix)
                self.assertEqual(int(through[2]), len(prefix))
                self.assertEqual([(int(p[2]), int(p[3])) for p in posted], list(pairwise(range(len(prefix) + 1))))
                for index, (edge, (_, _, reply, _)) in enumerate(zip(posted, prefix, strict=True)):
                    self.assertEqual(edge[:2], ("Posted", through[1]))
                    self.assertEqual(edge[4:], (reply["kind"], f"w{index}"))
                positions += len(posted)
            self.assertEqual(positions, 157 if name == "FirstGap" else 137)

    def test_plan_evidence_stays_with_the_installed_strategy_and_draft(self):
        for name, (_, rows) in self.runs.items():
            expected = plan_evidence(rows, name)
            self.assertEqual(plan_evidence([(*r[:3], i) for i, r in enumerate(rows)], name), expected)
            changed = deepcopy(rows)
            coverage = recoveries(changed)[-1]
            plan = coverage[-5][2]["details"]
            plan[1] = "FirstGap" if name == "BothWaiting" else "BothWaiting"
            with self.assertRaisesRegex(ValueError, "strategy"):
                plan_evidence(changed, name)
            plan[1] = name
            plan[2][2] = recoveries(rows)[0][-1][2]["details"][2][2]
            with self.assertRaisesRegex(ValueError, "draft"):
                plan_evidence(changed, name)
            changed = deepcopy(rows)
            recoveries(changed)[-1][-1][2]["details"][3] = ["h"]
            with self.assertRaisesRegex(ValueError, "sealed plan"):
                plan_evidence(changed, name)

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the per-plan comparison")
    def test_each_charged_or_unpriced_plan_has_its_own_book_and_advice(self):
        mork = Path(os.environ["MORK_BIN"])
        matches, advice = [], []
        for family in ("Bounds", "OnePass", "Resume", "Quote"):
            for name in row_cells.STRATEGIES:
                _, rows = observations(family + name)
                books, suggestions = plan_evidence(rows, name)
                self.assertEqual(len(books), len(list(plans(rows))))
                matches.extend(books)
                advice.extend(suggestions)
        self.assertEqual(compare_actions(mork, "row_cost.mm2", matches), dict(Matched=118))
        self.assertEqual(compare_actions(mork, "row_strategy.mm2", advice),
                         dict(Single=60, Pair=10, SealRows=24, withheld=24))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the last gap comparison")
    def test_the_sealed_book_cannot_vouch_for_either_earlier_read_around_h(self):
        controls = []
        for name, (_, rows) in self.runs.items():
            changed = deepcopy(rows)
            coverage = recoveries(changed)[-1]
            for index, other in ((-5, "g"), (-3, "h")):
                book = coverage[index][2]["details"][2][3]
                book["a"], book[other] = book[other], book["a"]
            # The original coverage check sees these as two plain reads.
            self.assertEqual(next(cases([coverage])), next(cases([recoveries(rows)[-1]])))
            original, advice = plan_evidence(rows, name)
            altered, same = plan_evidence(changed, name)
            self.assertEqual(advice, same)
            self.assertEqual(original[:-3], altered[:-3])
            self.assertEqual(original[-1], altered[-1])
            controls.extend((facts, None) for facts, _ in altered[-3:-1])
        self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", controls),
                         dict(withheld=4))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the advice comparison")
    def test_unchanged_writers_cannot_justify_pairing_again_or_sealing_before_h(self):
        name = "BothWaiting"
        _, rows = self.runs[name]
        changed = deepcopy(rows)
        reads = {p[-1][0]: p[-1][2]["details"] for p in plans(changed)}
        reads[15][3] = ["c", "d"]  # d has already answered.
        reads[37][3] = []          # h is still empty.
        original, advice = plan_evidence(rows, name)
        same, altered = plan_evidence(changed, name)
        self.assertEqual(original, same)
        self.assertEqual([(old, new) for (_, old), (_, new) in zip(advice, altered, strict=True) if old != new],
                         [(("Single", "c"), ("Pair", "c", "d")), (("Single", "h"), ("SealRows",))])
        with self.assertRaisesRegex(ValueError, "missing .*extra"):
            compare_actions(Path(os.environ["MORK_BIN"]), "row_strategy.mm2", altered)

    def test_measured_plan_savings_and_retirement_increases_use_different_installations(self):
        # These are two historical reports. Only OnePass has the
        # repaired retirement guard. Neither run continued ticket 12.
        for name, total, installed, plans_saved, extra_retired, last, paid, restart in (
                ("FirstGap", 5819869, 233118, 331008, 45991, (127540, 82505, 134219, 229647, 135036), 461592, 1245644),
                ("BothWaiting", 5739857, 233130, 307875, 47203, (127640, 82502, 134253, 229760, 135129), 461310, 1146474)):
            _, old = observations("Bounds" + name, text=BOUNDS.read_text())
            _, new = observations("OnePass" + name, text=ONE_PASS.read_text())
            self.assertEqual([r[:3] for r in old], [r[:3] for r in new])
            self.assertEqual(sum(r[3] for r in new), total)
            self.assertEqual(new[0][3], installed)
            self.assertEqual(max(r[3] for r in new), installed)

            def changes(kind):
                return [b[3] - a[3] for a, b in zip(old, new, strict=True) if a[2]["kind"] == kind]

            self.assertLess(max(changes("RowPlan")), 0)
            self.assertEqual(sum(changes("RowPlan")), -plans_saved)
            self.assertGreater(min(changes("Retired")), 0)
            self.assertEqual(sum(changes("Retired")), extra_retired)
            self.assertEqual(tuple(r[3] for r in recoveries(new)[-1][-5:]), last)
            costs = {b: (spent, left) for b, _, _, spent, left in prices(new)}
            self.assertEqual(costs[15], (paid, None))
            self.assertEqual(after_stop(new)["phlo"], restart)
            self.assertEqual(costs[41 if name == "FirstGap" else 37][1], sum(last[1:]))

    def test_a_different_or_repeated_charge_table_cannot_price_the_copy(self):
        report = BOUNDS.read_text()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            list(charges(report, "OnePassFirstGap"))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            list(charges(report + report, "BoundsFirstGap"))

    def test_repaired_bounds_need_both_labels_even_when_the_receipts_are_identical(self):
        report = ONE_PASS.read_text()
        label = "BoundsBothWaiting at `5689136`, all 54:"
        unlabelled = report.replace(" at `5689136`, all 55:", ":").replace(" at `5689136`, all 54:", ":")
        for altered in (report + BOUNDS.read_text(), report + report, unlabelled, report.replace(label, ""),
                        report.replace(label, "BoundsBothWaiting:"),
                        report.replace(label, label.replace("5689136", "18b6f34")),
                        report.replace(label, label.replace("54", "55"))):
            for name in row_cells.STRATEGIES:
                with self.assertRaisesRegex(ValueError, "repaired Bounds pair"):
                    list(charges(altered, "Bounds" + name))

    def test_repaired_bounds_and_one_pass_share_a_schedule_but_pay_for_different_plans(self):
        report = ONE_PASS.read_text()
        for name, total, saved, plans_saved, extra_retired, last in (
                ("FirstGap", 6135167, 315298, 331037, {11: 140, 16: -33, 27: 76, 46: -108, 50: 17},
                 (39487, -5, 48097, 150, 48563)),
                ("BothWaiting", 6030905, 291048, 308472, {11: 170, 16: 218, 25: -27, 42: 68, 46: 197},
                 (39286, -1, 48092, 47, 48452))):
            _, control = observations("Bounds" + name, text=report)
            _, single = observations("OnePass" + name, text=report)
            self.assertEqual([r[:3] for r in control], [r[:3] for r in single])
            self.assertEqual(sum(r[3] for r in control), total)
            delta = [(a[0], a[2]["kind"], a[3] - b[3]) for a, b in zip(control, single, strict=True)]
            self.assertEqual(sum(cost for _, _, cost in delta), saved)
            reads = [cost for _, kind, cost in delta if kind == "RowPlan"]
            self.assertEqual(len(reads), 16 if name == "FirstGap" else 14)
            self.assertGreater(min(reads), 0)
            self.assertEqual(sum(reads), plans_saved)
            self.assertEqual({b: -cost for b, kind, cost in delta if kind == "Retired"}, extra_retired)
            # Keep the h check and seal separate from the three reads.
            gap = 41 if name == "FirstGap" else 37
            self.assertEqual(tuple(cost for b, _, cost in delta if gap <= b <= gap + 4), last)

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
            through, book_facts, posted, verified = plan_journal(altered)
            inputs.append(([through, *book_facts, *posted, *verified], None))
        self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs), dict(withheld=4))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the MM2 interval boundary")
    def test_a_single_posting_cannot_fill_two_positions_even_with_all_receipts(self):
        inputs = []
        for _, rows in self.runs.values():
            for ticket in recoveries(rows):
                facts, _ = next(cases([ticket]))
                # For each adjacent pair keep just one posting, claiming
                # it covers both. Preserve even the omitted one's reply.
                postings = [f for f in facts if f[0] == "Posted"]
                for left, right in pairwise(postings):
                    rest = [f for f in facts if f not in (left, right)]
                    for retained in (left, right):
                        forged = (*retained[:2], left[2], right[3], *retained[4:])
                        inputs.append(([*rest, forged], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs)
        self.assertEqual(counts, dict(withheld=146))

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
