"""An interruption after ab can still lead to different lessons and opposite cost rankings."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import learn, row_cells, row_quote
from rholang.search import candidates
from .check_one_pass import (QUOTE, coverage_comparison, coverage_continuation, coverage_prices, prices,
                             quote_evidence, recoveries)
from .check_row_cost import cases, observations
from .check_row_evidence import RUN, compare_actions
from .check_row_remaining import resume
from .check_row_seal import snapshot


class CoverageComparisonTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {name: observations("Coverage" + name)[1] for name in row_cells.STRATEGIES}
        cls.tickets = {name: recoveries(rows)[-1] for name, rows in cls.rows.items()}
        cls.controls = {name: observations("Quote" + name, text=QUOTE.read_text())[1] for name in cls.rows}

    def test_the_same_estimates_precede_opposite_cost_rankings(self):
        paths = Counter()
        for draft in candidates("Open"):
            initial, _ = row_cells.transition([], "agent", ["Begin", "genesis", "Open", draft], "draft", run=RUN)
            live, _ = snapshot(initial, (True, True, False, False, False, False, False, False))
            if any(live[3][k][1] != ["Agreed"] for k in "ab"):
                continue
            # Price from just ab before recovering the actual lesson on either copy.
            outcome = []
            for name in ("FirstGap", "BothWaiting"):
                options = dict(run=RUN, strategy=name, one_pass=True)
                same, reply = row_quote.transition(live, "runner", ["RowQuote", "draft"], "read", **options)
                quote = row_quote.observe(reply, "read", live=live, **options)
                self.assertEqual(same, live)
                self.assertEqual(quote["commands"], [])
                self.assertEqual(reply["details"][3:], self.tickets[name][5][2]["details"][3:])
                checks, batches, pairs = resume(live, name)
                self.assertEqual(resume(live, name, True), (checks, batches, pairs))
                predicted = list(row_quote.path(2, checks, pair=bool(pairs), one_pass=True))
                self.assertEqual(len(predicted), batches + pairs)
                outcome.append((checks, batches, sum(predicted)))
            serial = learn.example(draft, "Open")
            paths[serial[1] if serial[0] == "Witness" else "Covered", *outcome] += 1
        self.assertEqual(paths, {
            ("c", (1, 5, 538489), (2, 5, 648555)): 4,
            ("d", (2, 7, 749684), (2, 5, 648555)): 1,
            ("e", (3, 9, 968715), (3, 7, 867586)): 1,
            ("Covered", (6, 15, 1672824), (6, 13, 1571695)): 1,
        })

    def test_the_second_fee_and_both_queues_are_charged_once(self):
        for name, ticket in self.tickets.items():
            pair = name == "BothWaiting"
            summary = coverage_prices(ticket, name)
            self.assertEqual(summary, dict(
                stopped_plan=None, quote_fee=None, predicted=[648555, 1571695] if pair else [538489, 1672824],
                batches=13 if pair else 15, submissions=14 if pair else 15, settled=None, after_stop=None))
            # Move a single synthetic charge along the whole ticket. A
            # split settlement still has only one entry for each member.
            for i, (batch, *_) in enumerate(ticket):
                priced = [(*r[:3], int(j == i)) for j, r in enumerate(ticket)]
                self.assertEqual(coverage_prices(priced, name), dict(
                    summary, stopped_plan=int(batch == 26), quote_fee=int(batch == 27),
                    settled=int(batch >= 28), after_stop=int(batch > 26)))
                left = {b: rest for b, _, _, _, rest in prices(priced)}
                self.assertEqual((left[26], left[28]), (int(batch > 26), int(batch > 28)))
            with self.assertRaisesRegex(ValueError, "incomplete charges"):
                coverage_prices([*priced[:-1], ticket[-1]], name)
            for i in range(len(ticket)):
                with self.assertRaises(ValueError):
                    coverage_prices(ticket[:i] + ticket[i + 1:], name)

    def test_quote_prefix_has_its_own_ticket_history_advice_and_price(self):
        for name, ticket in self.tickets.items():
            for index, field, value in ((3, 1, "other"), (4, 3, []), (5, 0, ticket[4][1]),
                                        (5, 3, [1, 1, 5, 5]), (5, 4, [575442, 575442])):
                changed = deepcopy(ticket[:6])
                changed[index][2]["details"][field] = value
                with self.assertRaises(ValueError):
                    quote_evidence(changed, name, coverage=True)
            with self.assertRaises(ValueError):
                quote_evidence(ticket[:6], name)

    def test_only_the_control_has_measured_charges_without_a_coverage_report(self):
        for name, total, differences in (
                ("FirstGap", 1663902, dict(RowPlan=-23961, Checked=12862, Sealed=2177)),
                ("BothWaiting", 1562648, dict(RowPlan=-23536, Checked=12519, Sealed=1970))):
            lines, summary = coverage_comparison(self.rows[name], self.controls[name], name)
            self.assertEqual(summary["quote_control"], total)
            self.assertEqual(summary["control_by_kind"], differences)
            self.assertEqual(summary["control_minus_prediction"], total - summary["predicted"][1])
            self.assertIsNone(summary["settled"])
            self.assertIsNone(summary["quote_fee"])
            self.assertTrue(all(new == old + 2 and paid is None for new, old, _, _, _, paid in lines))
            self.assertEqual(lines[0][:3], (28, 26, "RowPlan"))
            self.assertEqual(lines[-1][:3], (summary["batches"] + 27, summary["batches"] + 25, "RowPlan"))
            if name == "BothWaiting":
                self.assertEqual(lines[1:3], [(29, 27, "c", 80949, 82977, None),
                                              (29, 27, "d", 80949, 83037, None)])

    def test_settled_charges_from_both_stops_through_recovery(self):
        report = QUOTE.with_name("claude_shard_runs_of_coverage.md").read_text()
        for name, first, second, by_kind, deltas, total in (
                ("FirstGap", (219160, 581024), (94277, 189686, 1663149, 1852835),
                 dict(RowPlan=-24439, Checked=12719, Sealed=2045), (-753, 1355, 284565), 5710828),
                ("BothWaiting", (219282, 581088), (94378, 188657, 1564204, 1752861),
                 dict(RowPlan=-22723, Checked=12861, Sealed=2371), (1556, 1109, 285700), 5731336)):
            scenario = "Coverage" + name
            _, rows = observations(scenario, text=report)
            self.assertEqual(observations(scenario, reverse=True, text=report)[1], rows)
            self.assertEqual((len(rows), sum(r[3] for r in rows)), (51, total))
            self.assertEqual((sum(r[3] for r in rows if r[0] == 16),
                              sum(r[3] for r in rows if 17 <= r[0] <= 21)), first)
            lines, summary = coverage_comparison(rows, self.controls[name], name)
            self.assertEqual(tuple(summary[k] for k in ("stopped_plan", "quote_fee", "settled", "after_stop")),
                             second)
            self.assertEqual(summary["fee_27_minus_16"], second[1] - first[0])
            self.assertEqual(summary["settled_by_kind"], by_kind)
            self.assertEqual(tuple(summary[k] for k in ("work_delta", "outside_delta", "whole_run_delta")),
                             deltas)
            if name == "BothWaiting":
                self.assertEqual(lines[1:3], [(29, 27, "c", 80949, 82977, 83026),
                                              (29, 27, "d", 80949, 83037, 83086)])

    def test_two_extra_reads_do_not_absorb_cost_changes_on_shared_submissions(self):
        for name, rows in self.rows.items():
            control = self.controls[name]
            # Start at the control prices. Change the first fee, fresh
            # plan, c, d and the last retirement independently of 26–27.
            charges = iter(r[3] for r in control)
            priced = []
            for batch, writer, reply, _ in rows:
                if batch in (26, 27):
                    cost = 110 if batch == 26 else 220000
                else:
                    cost = next(charges)
                    if batch == 16:
                        cost = 219000
                    elif batch == 28:
                        cost -= 100
                    elif reply["kind"] == "Checked" and batch >= 29:
                        cost += {"c": 200, "d": 300}.get(reply["details"][1], 0)
                    elif batch == rows[-1][0]:
                        cost += 400
                priced.append((batch, writer, reply, cost))
            lines, actual = coverage_comparison(priced, control, name)
            self.assertEqual(actual["fee_27_minus_16"], 1000)
            self.assertEqual(actual["work_delta"], 400)
            self.assertEqual(actual["after_stop"], actual["quote_control"] + 400 + 220000)
            outside = 400 + 219000 - (219022 if name == "FirstGap" else 218998)
            self.assertEqual(actual["outside_delta"], outside)
            self.assertEqual(actual["whole_run_delta"], outside + 110 + 220000 + 400)
            self.assertEqual(sum(r[-1] for r in lines), actual["settled"])
            self.assertEqual(actual["settled_minus_prediction"], actual["settled"] - actual["predicted"][1])
            self.assertEqual(sum(actual["settled_by_kind"].values()), actual["settled_minus_prediction"])
            with self.assertRaisesRegex(ValueError, "incomplete Coverage"):
                coverage_comparison(priced[:-1] + rows[-1:], control, name)

    def test_matching_kinds_cannot_replace_the_fresh_reader_or_swap_the_retired_writers(self):
        for name, rows in self.rows.items():
            changed = deepcopy(rows)
            stopped, fresh = [r for r in changed if r[0] in (26, 28)]
            fresh[2]["details"][0] = stopped[1]
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                coverage_comparison(changed, self.controls[name], name)
            changed = deepcopy(rows)
            saved = changed[-2][2]["details"][3][0]
            saved[5], saved[6] = saved[6], saved[5]
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                coverage_comparison(changed, self.controls[name], name)

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the two price intervals")
    def test_recovery_alone_cannot_distinguish_the_two_plans_after_ab(self):
        name = "BothWaiting"
        direct = recoveries(self.controls[name])[-1]
        ticket = self.tickets[name]
        # Both Coverage cuts fit the two spans. An ordinary PriceFrom
        # match can start at 26 even though the quote only prices 28 on.
        runs = [next(cases([direct], cut=4)), next(cases([ticket], cut=4)), next(cases([ticket], cut=6))]
        self.assertEqual(runs[1][1], runs[2][1])
        facts, decision = coverage_continuation(ticket, name)
        mark, *rest = facts
        runs.append((facts, decision))
        wrong_cut = (*mark[:4], "4", *mark[5:7], "w4")
        runs.append(([wrong_cut, *rest], None))
        # Even with both schedules in the same run, the c and d replies
        # of one view cannot stand in for the other's missing member.
        for original, other in ((runs[0], runs[2]), (runs[2], runs[0])):
            for key in "cd":
                prefix = ("Verified", "w0", "Checked", key)
                source, = [f for f in other[0] if f[:4] == prefix]
                runs.append(([source if f[:4] == prefix else f for f in original[0]], None))
        self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", runs),
                         dict(Recovered=3, Continued=1, withheld=5))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the two writers at the second stop")
    def test_work_counts_cannot_authenticate_a_and_b_even_with_three_matching_reads(self):
        mork = Path(os.environ["MORK_BIN"])
        for name, ticket in self.tickets.items():
            audit, work = quote_evidence(ticket[:6], name, coverage=True)
            self.assertEqual(audit[1], ("Quoted", "w0", "w4", "w5", "w1", "w2"))
            for filename, (facts, action) in (("row_cost.mm2", audit), ("row_remaining.mm2", work)):
                controls = [(facts[:i] + facts[i + 1:], None) for i in range(len(facts))]
                self.assertEqual(compare_actions(mork, filename, [(facts, action), *controls]),
                                 {action[0]: 1, "withheld": len(facts)})
            checks = [coverage_continuation(ticket, name)]
            for swaps in product((False, True), repeat=3):
                if not any(swaps):
                    continue
                changed = deepcopy(ticket)
                for i, swap in enumerate(swaps, 4):
                    if swap:
                        book = changed[i][2]["details"][2][3]
                        book["a"], book["b"] = book["b"], book["a"]
                checks.append((coverage_continuation(changed, name)[0], None))
                if all(swaps):
                    (facts, _), current = quote_evidence(changed[:6], name, coverage=True)
                    self.assertEqual(current, work)
                    checks.append((facts, None))
            self.assertEqual(compare_actions(mork, "row_cost.mm2", checks), dict(Continued=1, withheld=8))

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the price boundary")
    def test_a_complete_long_path_needs_both_spans_and_the_exact_unpaid_boundary(self):
        for name, ticket in self.tickets.items():
            facts, decision = coverage_continuation(ticket, name)
            mark, *rest = facts
            self.assertEqual(mark[3:], ("5", "6", "w4", "w5", "w6"))
            controls = []
            for field in (3, 4):
                for pos in range(len(ticket) + 1):
                    if str(pos) != mark[field]:
                        moved = (*mark[:field], str(pos), *mark[field + 1:])
                        controls.append(([moved, *rest], None))
            for fact in facts:
                if fact[0] in ("Posted", "Verified", "WaitingForCD") or fact in (
                        ("OpenPlan", "w0", "w4"), ("OpenPlan", "w0", "w6")):
                    controls.append(([f for f in facts if f != fact], None))
            # Ordinary recovery also matches a later plan after the first
            # group. Only position 6 starts the work priced by this quote.
            later = next(i for i, row in enumerate(ticket) if row[0] == 30)
            controls.extend(next(cases([ticket], cut=i)) for i in (6, later))
            result = compare_actions(Path(os.environ["MORK_BIN"]), "row_cost.mm2", [(facts, decision), *controls])
            self.assertEqual(result, dict(Continued=1, Recovered=2, withheld=4 * len(ticket) + 4))
