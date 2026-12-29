"""Evidence and work from the first observation of abd through retirement of the d lesson."""
from copy import deepcopy
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import row_cells, row_quote
from .check_one_pass import (ONE_PASS, RESUME, after_stop, calibration, continuation, phases, prices,
                             recoveries, remembered, resume_cut, resume_prices)
from .check_row_cost import cases, observations
from .check_row_evidence import compare_actions
from .check_row_quote import BOUNDS


class ResumeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {strategy: (observations("OnePass" + strategy), observations("Resume" + strategy))
                    for strategy in row_cells.STRATEGIES}
        cls.priced = [observations("OnePass" + name, text=ONE_PASS.read_text())[1] for name in cls.runs]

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

    def test_paired_reports_separate_installation_and_later_history_from_recovery(self):
        measurements = (
            ("FirstGap", [103009, 82272, 108366, 175190, 109313], 229717, 5146399,
             (6435, 846, 667494, -83, -741, -481)),
            ("BothWaiting", [102956, 82219, 108337, 174897, 109272], 229652, 5165438,
             (6429, 771, 568793, -410, -1269, 105)),
        )
        for old, (name, charges, peak, total, delta) in zip(self.priced, measurements, strict=True):
            _, new = observations("Resume" + name, text=RESUME.read_text())
            self.assertEqual([r[:3] for r in old if r[0] <= 15], [r[:3] for r in new if r[0] <= 15])
            self.assertEqual(len(new), 48)
            self.assertEqual(max(r[3] for r in new), peak)
            self.assertEqual([row[3] for row in resume_prices(recoveries(new)[1], 5)], charges)
            self.assertEqual(after_stop(new)["phlo"], sum(charges))
            restart, resume = phases(old), phases(new)
            labels = ("installation", "through stop after installation", "through recovery of d",
                      "later retirements", "later history reads", "other work after recovery")
            self.assertEqual({k: restart[k] - resume[k] for k in restart}, dict(zip(labels, delta, strict=True)))
            self.assertEqual(sum(resume.values()), total)
            # A missing charge outside recovery still matters for the whole run.
            partial = [*new[:-1], (*new[-1][:3], None)]
            self.assertEqual(after_stop(partial)["phlo"], sum(charges))
            with self.assertRaisesRegex(ValueError, "complete charge table"):
                phases(partial)

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the retirement window audit")
    def test_two_consistent_history_reads_need_the_original_replies_and_retirement(self):
        for name, ((_, control), (_, resumed)) in self.runs.items():
            for rows, withheld in ((control, 43 if name == "FirstGap" else 41),
                                   (resumed, 40), (observations("Quote" + name)[1], 42)):
                facts, decision = remembered(rows)
                inputs = [(facts, decision)]
                for i, fact in enumerate(facts):
                    if fact[0] in ("Posted", "Verified", "Result", "Read", "Retired", "SavedD"):
                        inputs.append((facts[:i] + facts[i + 1:], None))
                # Both snapshots still pass the isolated reader. Vary the
                # position, or exchange real IDs while keeping every score.
                for mask in (1, 2, 3):
                    for change in ("position", "a/b", "seal/retirement", "c/d"):
                        altered = deepcopy(rows)
                        windows = [r[2]["details"][3] for r in altered if r[2]["kind"] == "RowBounds"][-2:]
                        for index, window in enumerate(windows):
                            if not mask & (1 << index):
                                continue
                            sample = window[index]
                            if change == "position":
                                window.reverse()
                            elif change == "a/b":
                                sample[3], sample[4] = sample[4], sample[3]
                            elif change == "seal/retirement":
                                sample[1][-1], sample[2] = sample[2], sample[1][-1]
                            else:
                                sample[5][1], sample[6][1] = sample[6][1], sample[5][1]
                        inputs.append((remembered(altered)[0], None))
                if rows is control:
                    # Both windows claim d came from the interrupted
                    # ticket. In the first window exchange the two d IDs
                    # so each ID still occurs just once in that read.
                    altered = deepcopy(rows)
                    first, second = [r[2]["details"][3] for r in altered if r[2]["kind"] == "RowBounds"][-2:]
                    interrupted = first[1][6][1]
                    self.assertEqual(interrupted, next(r[1] for r in rows if r[0] == 14))
                    first[1][6][1], first[0][6][1] = first[0][6][1], interrupted
                    second[1][6][1] = interrupted
                    inputs.append((remembered(altered)[0], None))
                counts = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", inputs)
                self.assertEqual(counts, dict(Remembered=1, withheld=withheld))

    def test_later_history_belongs_to_its_own_live_ticket(self):
        for _, (_, rows) in self.runs.values():
            changed = deepcopy(rows)
            first, last = [r[2]["details"] for r in changed if r[2]["kind"] == "RowBounds"][-2:]
            first[1], last[1] = last[1], first[1]
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                remembered(changed)

    def test_rates_exclude_the_stopped_ticket_and_all_coverage_charges(self):
        self.assertEqual(calibration(self.priced), row_quote.ONE_PASS)
        changed = []
        for rows in self.priced:
            # Alter every charge outside the two training intervals,
            # including checks on ab and the earlier d on ticket 12.
            end = recoveries(rows)[1][-1][0]
            changed.append([(b, w, r, c if 6 <= b <= 10 or 20 <= b <= end else c + 10000)
                            for b, w, r, c in rows])
        self.assertEqual(calibration(changed), row_quote.ONE_PASS)
        # Now alter just the first c check inside the training set.
        i = next(i for i, row in enumerate(changed[0]) if row[0] == 7)
        row = changed[0][i]
        changed[0][i] = (*row[:3], row[3] + 700)
        self.assertEqual(calibration(changed), (row_quote.ONE_PASS[0] + 100, *row_quote.ONE_PASS[1:]))

    def test_coverage_outside_the_fit_costs_less_than_both_long_path_estimates(self):
        errors = []
        for rows in self.priced:
            ticket = recoveries(rows)[-1]
            self.assertEqual(ticket[-1][2]["details"][2][-1][0], "Covered")
            for i, (_, _, plan, _) in enumerate(ticket):
                if plan["kind"] != "RowPlan" or plan["details"][2][-1]:
                    continue
                _, strategy, live, _ = plan["details"]
                estimates = []
                for one_pass in (False, True):
                    options = dict(run=plan["run"], strategy=strategy, one_pass=one_pass)
                    _, quote = row_quote.transition(live, "runner", ["RowQuote", live[0]], "quote", **options)
                    result = row_quote.observe(quote, "quote", live=live, **options)
                    # Coverage takes the long path from every unsealed plan.
                    self.assertEqual(result["checks"][1], sum(r[2]["kind"] == "Checked" for r in ticket[i:]))
                    estimates.append(result["phlo"][1])
                actual = sum(r[3] for r in ticket[i:])
                self.assertLess(actual, estimates[1])
                self.assertLess(estimates[1], estimates[0])
                errors.append(estimates[1] - actual)
        self.assertEqual((len(errors), min(errors), max(errors)), (13, 10690, 20941))

    def test_predict_before_pricing_the_five_unpaid_submissions(self):
        for _, (_, rows) in self.runs.values():
            ticket = recoveries(rows)[1]
            cut = resume_cut(ticket)
            self.assertEqual(cut, 5)
            expected = [(16, "RowPlan", 101129), (17, "Checked", 80949), (18, "RowPlan", 108965),
                        (19, "Sealed", 174414), (20, "RowPlan", 109985)]
            self.assertEqual(resume_prices(ticket, cut), [(*line, None) for line in expected])
            priced = [(b, w, r, b * 100) for b, w, r, _ in ticket]
            self.assertEqual(resume_prices(priced, cut), [(*line, line[0] * 100) for line in expected])
            self.assertEqual(sum(line[2] for line in expected), 575442)
            for wrong in (cut - 1, cut + 1):
                with self.assertRaisesRegex(ValueError, "stopped plan"):
                    resume_prices(ticket, wrong)
            with self.assertRaisesRegex(ValueError, "one fresh read"):
                resume_cut(ticket[:cut] + ticket[cut + 1:])

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the interruption boundary")
    def test_only_the_fresh_read_starts_the_price_of_continuing(self):
        mork = Path(os.environ["MORK_BIN"])
        for _, (_, rows) in self.runs.values():
            ticket = recoveries(rows)[1]
            # The general price audit accepts all three unsealed
            # starts. Only the middle one prices the replacement.
            cuts = [i for i, row in enumerate(ticket) if row[0] in (15, 16, 18)]
            intervals = [next(cases([ticket], cut=i)) for i in cuts]
            self.assertEqual(compare_actions(mork, "row_cost.mm2", intervals), dict(Recovered=3))
            inputs = []
            for i in range(len(ticket) + 1):
                facts, action = continuation(ticket, cut=i)
                inputs.append((facts, action if i == cuts[1] else None))
            facts, _ = continuation(ticket)
            for read in facts[0][-2:]:
                inputs.append(([f for f in facts if f != ("OpenPlan", facts[0][1], read)], None))
            self.assertEqual(compare_actions(mork, "row_cost.mm2", inputs), dict(Continued=1, withheld=12))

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
