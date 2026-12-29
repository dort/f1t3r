"""Only the number of occupied slots and the two possible paths price a live read."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from . import evidence, row_cells, row_quote
from .row_race import ACTIVE, NOW
from .test_row_bounds import begin
from .test_row_cells import RUN, command
from .test_row_remaining import abstract_book, count_work
from .test_row_strategy import after, audit


def quote(live, name="BothWaiting", role="runner", ticket="draft", *, one_pass=False):
    same, reply = row_quote.transition(live, role, ["RowQuote", ticket], "read", run=RUN,
                                       strategy=name, one_pass=one_pass)
    assert same == live
    return reply


class QuoteTests(TestCase):
    def test_one_pass_copy_uses_the_same_planner_and_a_separate_read_for_prices(self):
        for name in row_cells.STRATEGIES:
            original = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name, bounds=True, one_pass=True)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name,
                                     remaining=True, cost=True, one_pass=True)
            self.assertNotRegex(term, r"\$|ROW_|_PARTS|RowBounds|RowForecast")
            for contract in ("planParts", "rowPlan"):
                start = f"contract {contract}("
                self.assertEqual(term.split(start)[1].split("\n  } |")[0],
                                 original.split(start)[1].split("\n  } |")[0])
            reader = term.split("contract countGaps(")[1].split("contract entry(")[0]
            self.assertEqual(reader.count("snapshot!(actor, identity, *view)"), 1)
            self.assertNotRegex(reader, r"rowPlan!|requestRow!|govern!|slot|cell!")
            self.assertIn("77621 + (7836 * filled)", reader)
            self.assertIn("(2 * price) + 1020 + 120634 + (13445 * filled)", reader)
            self.assertIn("spent + price + (2 * 80949)", reader)
            self.assertIn("spent + price + 80949", reader)

    def test_the_same_estimate_leaves_the_lesson_open_until_c_arrives(self):
        for name in row_cells.STRATEGIES:
            for draft, key in ((ACTIVE, "c"), (ACTIVE + NOW, "d")):
                live, _ = begin([], "draft", draft, "abd")
                options = dict(run=RUN, strategy=name, one_pass=True)
                reply = quote(live, name, one_pass=True)
                result = row_quote.observe(reply, "read", live=live, **options)
                self.assertEqual(result, dict(checks=[1, 1], batches=[5, 5], phlo=[575442, 575442], commands=[]))
                with self.assertRaises(ValueError):
                    row_quote.observe(reply, "read", live=live, run=RUN, strategy=name)
                _, plan = row_quote.transition(live, "runner", ["RowPlan", "draft"], "fresh", **options)
                self.assertEqual(plan["details"][-1], ["c"])
                filled, _ = command(live, ["CheckRow", "draft", "c"], "writer")
                with self.assertRaises(ValueError):
                    row_quote.observe(reply, "read", live=filled, **options)
                sealed, _ = command(filled, ["SealRows", "draft"], "seal")
                self.assertEqual(sealed[-1], ["Teach", key, "seal"])
                self.assertEqual(quote(sealed, name, one_pass=True)["kind"], "Ignored")

    def test_one_view_no_work_or_history(self):
        for name in row_cells.STRATEGIES:
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name, remaining=True, cost=True)
            self.assertEqual(term.count(" <<- cell"), 1)
            self.assertIn('["RowQuote", ref]', term)
            self.assertNotRegex(term, r"ROW_|RowForecast|RowCost|RowBounds")
            reader = term.split("contract countFilled(")[1].split("contract entry(")[0]
            self.assertEqual(reader.count("rowRemaining!(actor, ref, identity, *view)"), 1)
            self.assertNotRegex(reader, "snapshot!|requestRow!|govern!|cell|slot|rowPlan!")
            self.assertIn("lo == 2", reader)
            self.assertIn("78998 + (11489 * filled)", reader)
            self.assertIn("(2 * price) + 1518 + 119528 + (13745 * filled)", reader)
            for options in (dict(remaining=True), dict(forecast=True, cost=True)):
                self.assertNotIn("RowQuote", row_cells.install(RUN, evidence.KEYS, "RowCells",
                                                             strategy=name, **options))

    def test_every_completion_priced_at_the_book_size_of_each_command(self):
        draft = after("ab")[0][:3]
        for rest in product((True, False, None), repeat=6):
            known = dict(zip(row_cells.ORDER, (True, True, *rest), strict=True))
            book = abstract_book(known)
            state = [*draft, book, []]
            for name in row_cells.STRATEGIES:
                costs, one_pass_costs = [], []
                for checks, batches in count_work(known, name):
                    groups = (batches - 3) // 2
                    occupied = len(book)
                    paid = single = 0
                    for group in range(groups):
                        width = 2 if group == 0 and checks > groups else 1
                        paid += 78998 + 11489 * occupied + width * 80917
                        single += 77621 + 7836 * occupied + width * 80949
                        occupied += width
                    costs.append(paid + 2 * (78998 + 11489 * occupied) + 1518 + 119528 + 13745 * occupied)
                    one_pass_costs.append(single + 2 * (77621 + 7836 * occupied) + 1020 + 120634 + 13445 * occupied)
                self.assertEqual(quote(state, name)["details"][-1], [min(costs), max(costs)], (name, rest))
                self.assertEqual(quote(state, name, one_pass=True)["details"][-1],
                                 [min(one_pass_costs), max(one_pass_costs)], (name, rest))

    def test_later_results_raise_prices_without_changing_which_lesson_can_win(self):
        for name in row_cells.STRATEGIES:
            for keys, price in (("abd", 620316), ("abdh", 668528)):
                state, _, _ = after(keys)
                result = row_quote.observe(quote(state, name), "read", run=RUN, strategy=name, live=state)
                self.assertEqual(result, dict(checks=[1, 1], batches=[5, 5], phlo=[price, price], commands=[]))
            self.assertEqual(quote(after("abc")[0], name)["details"][-1], [389211, 389211])
            self.assertEqual(quote(after("abcd")[0], name)["details"][-1], [425934, 425934])

    def test_price_cannot_supply_a_lost_submission_receipt(self):
        live, journal, replies = after("abd")
        before = quote(live)
        journal["by-c"], = audit(live, journal, replies)["commands"]
        self.assertEqual(quote(live), before)
        self.assertEqual(audit(live, journal, replies)["commands"], [])
        settled, _ = command(live, journal["by-c"], "by-c")
        result = row_quote.observe(quote(settled), "read", run=RUN, strategy="BothWaiting", live=settled)
        self.assertEqual((result["checks"], result["commands"]), ([0, 0], []))
        self.assertEqual(audit(settled, journal, replies)["commands"], [])

    def test_refusal_and_tampering(self):
        live, _, _ = after("abcd")
        damaged = deepcopy(live)
        damaged[3]["h"] = ["by-h", ["Invalid"]]
        sealed, _ = command(live, ["SealRows", "draft"], "seal")
        for reply in (quote([]), quote(damaged), quote(sealed), quote(after("a")[0]),
                      quote(live, role="helper"), quote(live, ticket="old")):
            self.assertEqual(reply, dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
        for field, index, value in ((3, 0, False), (4, 0, 0), (4, 1, 1)):
            damaged = quote(live)
            damaged["details"][field][index] = value
            with self.assertRaises(ValueError):
                row_quote.observe(damaged, "read", run=RUN, strategy="BothWaiting", live=live)
        with self.assertRaises(ValueError):
            row_quote.observe(quote(live), "read", run=RUN, strategy="BothWaiting", live=after("abc")[0])
