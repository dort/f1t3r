"""Remaining work on a live ticket differs from work after retirement of the same clauses."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from . import evidence, row_cells, row_remaining, row_strategy
from .row_race import ACTIVE, CORRECT, NOW
from .test_row_bounds import begin
from .test_row_cells import RUN, command
from .test_row_strategy import after, audit


def read(live, strategy="BothWaiting", ticket="draft", role="runner"):
    same, receipt = row_remaining.transition(live, role, ["RowRemaining", ticket], "read",
                                             run=RUN, strategy=strategy)
    assert same == live
    return receipt


def abstract_book(known):
    return {k: [k, ["Agreed"] if ok else ["Witness", k, "s", "d", "Yes", "No"]]
            for k, ok in known.items() if ok is not None}


def count_work(statuses, strategy):
    """Replay RowPlan on abstract rows. Fill gaps only when the plan asks for them."""
    missing = [k for k, status in statuses.items() if status is None]
    for results in product((True, False), repeat=len(missing)):
        completion = dict(zip(missing, results, strict=True))
        known = statuses.copy()
        checks, batches = 0, 0
        for _ in range(7):
            state = ["draft", row_cells.scope(RUN), ACTIVE, abstract_book(known), []]
            _, plan = row_strategy.transition(state, "runner", ["RowPlan", "draft"], "plan",
                                              run=RUN, strategy=strategy)
            batches += 1
            group = plan["details"][-1]
            if not group:
                yield checks, batches + 2  # seal and recovery read
                break
            batches += 1
            for key in group:
                known[key] = completion.pop(key)
                checks += 1
        else:
            raise AssertionError("plan failed to reach a seal")


class RemainingTests(TestCase):
    def test_read_is_separate_from_both_history_copies_and_uses_one_snapshot(self):
        for name in row_cells.STRATEGIES:
            options = dict(strategy=name)
            for extra in ({}, {"bounds": True}, {"forecast": True}, {"forecast": True, "cost": True}):
                term = row_cells.install(RUN, evidence.KEYS, "RowCells", **options, **extra)
                self.assertNotIn("RowRemaining", term)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", **options, remaining=True)
            self.assertEqual(term.count(" <<- cell"), 1)
            self.assertEqual(term.count(" & "), 8)
            self.assertIn('["RowRemaining", ref]', term)
            reader = term.split("contract countGaps(")[1].split("contract entry(")[0]
            self.assertEqual(reader.count("snapshot!(actor, identity, *view)"), 1)
            self.assertIn(f'out!("RowRemaining", [read, "{name}", details.nth(1), limits])', reader)
            self.assertNotRegex(reader, r"ROW_|cell!|slot|govern!|requestRow!|evaluateRow!|rowPlan!")
        for options in ({}, dict(strategy="FirstGap", bounds=True), dict(strategy="BothWaiting", forecast=True)):
            with self.assertRaises(ValueError):
                row_cells.install(RUN, evidence.KEYS, "RowCells", **options, remaining=True)

    def test_extrema_over_every_completion_without_evaluating_the_draft(self):
        # All abstract statuses, even when the current seven programs cannot realize them.
        for rest in product((True, False, None), repeat=6):
            statuses = dict(zip(row_cells.ORDER, (True, True, *rest), strict=True))
            for name in row_cells.STRATEGIES:
                checks, batches = zip(*count_work(statuses, name))
                self.assertEqual(row_remaining.limits(abstract_book(statuses), name),
                                 [min(checks), max(checks), min(batches), max(batches)], (statuses, name))

    def test_live_d_shortens_the_range_but_retired_d_cannot_help_a_new_ticket(self):
        for name, fresh in (("FirstGap", [1, 6, 5, 15]), ("BothWaiting", [2, 6, 5, 13])):
            for program, winner in ((ACTIVE, "c"), (ACTIVE + NOW, "d")):
                old, _ = begin([], "draft", program, "abd")
                quote = read(old, name)
                self.assertEqual(quote["details"][-1], [1, 1, 5, 5])
                self.assertEqual(row_remaining.observe(quote, "read", run=RUN, strategy=name, live=old)["commands"], [])
                complete, _ = command(old, ["CheckRow", "draft", "c"], "c")
                self.assertEqual(read(complete, name)["details"][-1], [0, 0, 3, 3])
                sealed, _ = command(complete, ["SealRows", "draft"], "seal")
                self.assertEqual(sealed[-1], ["Teach", winner, "seal"])
                self.assertEqual(read(sealed, name)["kind"], "Ignored")
                empty, _ = command(old, ["RetireTest", "draft"], "owner", "owner")
                self.assertEqual(read(empty, name)["kind"], "Ignored")
                new, _ = begin([], "new", program, "ab")
                self.assertEqual(read(new, name, "new")["details"][-1], fresh)
                self.assertEqual(read(new, name)["kind"], "Ignored")
                with self.assertRaises(ValueError):
                    row_remaining.observe(quote, "read", run=RUN, strategy=name, live=new)

    def test_no_retry_even_if_only_one_check_remains(self):
        live, journal, replies = after("abd")
        before = read(live)
        journal["by-c"], = audit(live, journal, replies)["commands"]
        self.assertEqual(read(live), before)
        self.assertEqual(audit(live, journal, replies)["commands"], [])
        settled, _ = command(live, journal["by-c"], "by-c")
        self.assertEqual(read(settled)["details"][-1], [0, 0, 3, 3])
        self.assertEqual(audit(settled, journal, replies)["commands"], [])

    def test_refuse_ineligible_or_damaged_books_and_reject_changed_observations(self):
        for program, keys in ((ACTIVE, "a"), (ACTIVE, "bd"), (NOW, "abcd")):
            self.assertEqual(read(begin([], "draft", program, keys)[0])["kind"], "Ignored")
        state, _ = begin([], "draft", CORRECT, "abcdefgh")
        for role in ("helper", "owner", "agent"):
            self.assertEqual(read(state, role=role)["kind"], "Ignored")
        for key in row_cells.ORDER:
            damaged = deepcopy(state)
            damaged[3][key] = ["by", ["Unknown"]]
            self.assertEqual(read(damaged)["kind"], "Ignored")
        live, _, _ = after("abd")
        for reused in ("draft", "by-d"):
            with self.assertRaises(ValueError):
                row_remaining.observe(read(live), reused, run=RUN, strategy="BothWaiting", live=live)
        for path, value in (((0,), "other"), ((1,), "FirstGap"), ((2, 3, "d", 0), "another"),
                            ((3, 0), True), ((3, 1), 2), ((3, 2), 3), ((3, 3), 7)):
            bad = deepcopy(read(live))
            part = bad["details"]
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.assertRaises(ValueError):
                row_remaining.observe(bad, "read", run=RUN, strategy="BothWaiting", live=live)
