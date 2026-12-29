"""An interruption after ab can still lead to different lessons and opposite cost rankings."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from unittest import TestCase, skipUnless

from rholang import learn, row_cells, row_quote
from rholang.search import candidates
from .check_one_pass import coverage_continuation, coverage_prices, prices, quote_evidence, recoveries
from .check_row_cost import cases, observations
from .check_row_evidence import RUN, compare_actions
from .check_row_remaining import resume
from .check_row_seal import snapshot


class CoverageComparisonTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tickets = {name: recoveries(observations("Coverage" + name)[1])[-1]
                       for name in row_cells.STRATEGIES}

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
