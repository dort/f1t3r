"""Replace the reader at each settlement. A read alone never determines what is in flight."""
from copy import deepcopy
from itertools import product
import unittest
from unittest.mock import patch

from . import evidence, mm2, ordered_rows, row_cells, row_strategy, row_worker
from .test_row_cells import RUN, command, start
from .row_race import ACTIVE, CORRECT, NOW


def plan(state, ticket="draft", strategy="BothWaiting", role="runner"):
    same, receipt = row_strategy.transition(state, role, ["RowPlan", ticket], "read", run=RUN, strategy=strategy)
    assert same == state
    return receipt


def after(keys):
    state, journal, replies = start(ACTIVE), {}, {}
    for key in keys:
        writer = "by-" + key
        journal[writer] = ["CheckRow", "draft", key]
        state, replies[writer] = command(state, journal[writer], writer)
    return state, journal, replies


def audit(state, journal, replies, **kwargs):
    return row_strategy.checkpoint(plan(state), "read", run=RUN, ticket="draft", program=ACTIVE,
                                   strategy="BothWaiting", journal=journal, replies=replies, **kwargs)


class StrategyTests(unittest.TestCase):
    def test_one_snapshot_and_no_new_permission(self):
        original = row_cells.install(RUN, evidence.KEYS, "RowCells")
        self.assertNotIn("rowPlan", original)
        for name in row_cells.STRATEGIES:
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name)
            self.assertNotRegex(term, r"ROW_|EXTENSION_|_PK|Reviewed|Adopted")
            self.assertIn(f'out!("RowPlan", [read, "{name}", details.nth(1), keys])', term)
            self.assertEqual(term.count(" & "), 8)
            self.assertEqual(term.count(" <<- cell"), 1)
            reader = term.split("contract rowPlan(")[1].split("contract entry(")[0]
            self.assertEqual(reader.count("snapshot!(actor, identity, *view)"), 1)
            self.assertNotRegex(reader, r"cell!|checkOne!|govern!|requestRow!|evaluateRow!|<- slot")
        with self.assertRaises(ValueError):
            row_cells.install(RUN, evidence.KEYS, "RowCells", strategy="DifferentTeacher")

    def test_two_orders_one_capacity_and_both_serial_successors(self):
        for draft, selected, successor in ((ACTIVE, "c", NOW), (ACTIVE + NOW, "d", CORRECT)):
            for strategy, capacity, reverse in (("FirstGap", 2, False), ("BothWaiting", 1, False),
                                                ("BothWaiting", 2, False), ("BothWaiting", 2, True)):
                result = row_strategy.exercise(draft, strategy, capacity=capacity, reverse=reverse)
                paired = strategy == "BothWaiting" and capacity == 2
                expected = ["cd"] if paired else list("c" if draft == ACTIVE else "cd")
                self.assertEqual(result["groups"], expected)
                stops = result["stops"]
                self.assertEqual((result["outcome"], result["successor"]), (selected, mm2.source(successor)))
                self.assertEqual([s["step"] for s in stops[-2:]], ["SealRows", "Teach"])
                self.assertEqual(stops[1]["rows"], ["d" if reverse else "c"])
                self.assertEqual(stops[1]["missing"], (["c"] if reverse else ["d"]) if paired else [])
                self.assertEqual(stops[1]["evaluations"], 2 if paired else 1)
                self.assertEqual(stops[1]["step"], "SealRows" if draft == ACTIVE and not reverse else "Suggest")
                self.assertEqual(stops[-1]["evaluations"], len("".join(expected)))
                self.assertEqual(stops[-1]["rows"], list("".join(expected)))
        covered = row_strategy.exercise(CORRECT, "BothWaiting", reverse=True)
        self.assertEqual((covered["groups"], covered["outcome"]), (["cd", "e", "f", "g", "h"], "Covered"))

    def test_same_read_with_or_without_c_in_flight(self):
        state, journal, replies = after("abd")
        with self.assertRaisesRegex(ValueError, "missing submission records"):
            audit(state, None, replies)
        fresh = audit(state, journal, replies)
        self.assertEqual(fresh["commands"], [["CheckRow", "draft", "c"]])
        journal["by-c"] = fresh["commands"][0]
        pending = audit(state, journal, replies)
        self.assertEqual(pending, dict(step=fresh["step"], missing=["by-c"], commands=[]))
        # A completed c is visible. Losing its own reply still stops this comparison.
        state, received = command(state, journal["by-c"], "by-c")
        pending = audit(state, journal, replies)
        self.assertEqual(pending, dict(step=["SealRows", "draft"], missing=["by-c"], commands=[]))
        replies["by-c"] = received
        journal["seal"], = audit(state, journal, replies)["commands"]
        for now in (state, command(state, journal["seal"], "seal")[0]):
            pending = audit(now, journal, replies)
            self.assertEqual((pending["missing"], pending["commands"]), (["seal"], []))
        self.assertEqual(pending["step"][:4], ["Teach", "draft", "seal", "by-c"])

    def test_each_subset_of_verdicts_before_and_after_the_seal(self):
        # Replay the same four settled histories with different deliveries.
        # Lose any of the c, d and seal replies. The journal stays intact.
        stops = blocked = seals = 0
        for draft, order in product((ACTIVE, ACTIVE + NOW), ("cd", "dc")):
            state = start(draft)
            journal = {k: ["CheckRow", "draft", k] for k in "abcd"}
            replies = {}
            for key in "ab":
                state, replies[key] = command(state, journal[key], key)
            for writer in ("", *order, "seal"):
                if writer == "seal":
                    journal[writer] = ["SealRows", "draft"]
                if writer:
                    state, replies[writer] = command(state, journal[writer], writer)
                arrived = [k for k in reversed(replies) if k not in ("a", "b")]
                for mask in product((False, True), repeat=len(arrived)):
                    seen = {k: replies[k] for k in "ab"}
                    seen.update((k, replies[k]) for k, keep in zip(arrived, mask, strict=True) if keep)
                    result = row_strategy.checkpoint(plan(state), "read", run=RUN, ticket="draft",
                                                     program=draft, strategy="BothWaiting",
                                                     journal=journal, replies=seen)
                    self.assertEqual(set(result["missing"]), journal.keys() - seen.keys())
                    ready = writer == order[-1] and all(mask)
                    self.assertEqual(result["commands"], [["SealRows", "draft"]] if ready else [])
                    stops += 1
                    blocked += bool(result["missing"])
                    seals += ready
        self.assertEqual((stops, blocked, seals), (60, 52, 4))

    def test_decisive_c_while_d_is_unresolved_and_the_late_private_failure(self):
        state, journal, replies = after("ab")
        with patch.object(ordered_rows, "verdict", wraps=ordered_rows.verdict) as evaluate:
            journal["by-c"], journal["by-d"] = [["CheckRow", "draft", k] for k in "cd"]
            c, d = [row_cells.prepare_check(state, "runner", journal[w], w, run=RUN) for w in ("by-c", "by-d")]
            state, replies["by-c"] = c(state)
            self.assertEqual(evaluate.call_count, 2)
        self.assertEqual(audit(state, journal, replies),
                         dict(step=["SealRows", "draft"], missing=["by-d"], commands=[]))
        # Counterfactual on an independent copy. The controller can already
        # seal c even though the comparison is waiting for d's own reply.
        sealed, _ = command(state, ["SealRows", "draft"], "seal")
        self.assertEqual(sealed[4], ["Teach", "c", "seal"])
        completed, _ = d(state)
        self.assertEqual(completed[3]["d"][1][0], "Witness")
        again = command([], ["Begin", "genesis", "Open", ACTIVE], "new", "agent")[0]
        for current in (sealed, completed, [], again):
            same, late = d(current)
            self.assertEqual((same, late["kind"]), (current, "Ignored"))
            self.assertIsNone(row_cells.prepare_check(current, "runner", journal["by-d"], "extra", run=RUN))

    def test_wrong_strategy_book_or_journal_cannot_supply_a_check(self):
        state, journal, replies = after("ab")
        for receipt in (plan([]), plan(state, role="helper"), plan(state, ticket="old")):
            self.assertEqual(receipt["kind"], "Ignored")
        correct = plan(state)
        for index, value in ((0, "other"), (1, "FirstGap"), (3, ["c"]), (3, ["d", "c"]), (3, [])):
            bad = deepcopy(correct)
            bad["details"][index] = value
            with self.assertRaises(ValueError):
                row_worker.resume(bad, "read", row_cells.scope(RUN), "draft", "BothWaiting")
        with self.assertRaises(ValueError):
            row_worker.resume(correct, "read", row_cells.scope(RUN), "draft")
        altered = deepcopy(state)
        altered[3]["b"][1] = ["Witness", "b", "Active", "Later", "Yes", "No"]
        for book, sent, seen in ((altered, journal, replies), (state, {}, {}),
                                 (state, dict(journal, other=journal["by-a"]), replies),
                                 (state, dict(journal, read=["CheckRow", "draft", "c"]), replies),
                                 (state, dict(journal, extra=["CheckRow", "old", "c"]), replies),
                                 (state, journal, {"by-a": replies["by-b"]}),
                                 (state, dict(journal, seal=["SealRows", "draft"]), replies)):
            with self.assertRaises(ValueError):
                audit(book, sent, seen)
