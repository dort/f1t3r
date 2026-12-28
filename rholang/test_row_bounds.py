"""A stopped inspection can constrain work without selecting an example."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from . import evidence, row_bounds, row_cells
from .row_race import ACTIVE, CORRECT, NOW
from .test_activation_race import RUN


def step(state, command, writer, role="runner", strategy="BothWaiting"):
    return row_bounds.transition(state, role, command, writer, run=RUN, strategy=strategy)


def begin(past, ticket, program, keys):
    state, _ = step(([], past), ["Begin", "genesis", "Open", program], ticket, "agent")
    for key in keys:
        state, reply = step(state, ["CheckRow", ticket, key], ticket + key)
        assert reply["kind"] == "Checked"
    return state


def retire(state, seal=False):
    ticket = state[0][0]
    if seal:
        state, reply = step(state, ["SealRows", ticket], ticket + "-seal")
        assert reply["kind"] == "Sealed"
    state, reply = step(state, ["RetireTest", ticket], ticket + "-retire", "owner")
    assert reply["kind"] == "Retired"
    return state[1]


def read(past, strategy="BothWaiting"):
    state = begin(past, "current", CORRECT, "")
    same, reply = step(state, ["RowBounds", "current"], "read", strategy=strategy)
    assert same == state
    return reply


def observe(reply):
    return row_bounds.observe(reply, "read", run=RUN, ticket="current")


class BoundsTests(TestCase):
    def test_only_retirement_writes_history_and_the_reader_peeks_atomically(self):
        for strategy in row_cells.STRATEGIES:
            original = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=strategy)
            self.assertNotIn("recent", original)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=strategy, bounds=True)
            self.assertNotRegex(term, r"ROW_|_PARTS|_PK|Adopted|Reviewed|samples")
            self.assertIn("\n  recent!([]) |\n  cell!([", term)
            self.assertEqual(term.count("recordBounds!("), 1)
            self.assertIn("if (ref == ticket) { recordBounds!(ticket, progress.nth(3), identity, parts, *out) }", term)
            self.assertEqual(term.count(" <- recent"), 1)
            self.assertIn("for (@answer <- result; @past <- recent)", term)
            self.assertIn("for (_, _, @progress <<- cell & @past <<- recent)", term)
            reader = term.split("contract rowBounds(")[1].split("contract entry(")[0]
            self.assertNotRegex(reader, r"cell!|recent!|slot|govern!|requestRow!|rowPlan!")
            for index, key in enumerate("abcd"):
                self.assertIn(f'rowEvidence!(parts.nth({index}), "{key}",', term)
        for options in ({}, {"strategy": "FirstGap", "forecast": True}):
            with self.assertRaises(ValueError):
                row_cells.install(RUN, evidence.KEYS, "RowCells", bounds=True, **options)

    def test_distinct_lessons_have_the_same_unsealed_abd_evidence(self):
        stopped, taught = [], []
        for program in (ACTIVE, ACTIVE + NOW):
            state = begin([], "t", program, "abd")
            same, gap = step(state, ["SealRows", "t"], "early")
            self.assertEqual((same, gap["kind"]), (state, "Gap"))
            stopped.append(retire(state))
            done, _ = step(state, ["CheckRow", "t", "c"], "tc")
            taught.append(retire(done, seal=True)[0][1][1])
        self.assertEqual(stopped[0], stopped[1])
        self.assertEqual(taught, ["c", "d"])
        self.assertEqual(stopped[0][0], ["t", [], "t-retire", "ta", "tb", ["Gap"], ["Differs", "td"],
                                         ["Unknown", "Fits"]])
        self.assertEqual(observe(read(stopped[0])), dict(attempts=1, sealed=0, commands=[],
                                                        ranges={"FirstGap": [0, 1], "BothWaiting": [1, 1]}))

    def test_one_group_bounds_are_tight_over_all_completions_of_missing_rows(self):
        for c, d in product(("Agreed", "Differs", "Gap"), repeat=2):
            def choices(status):
                return (True, False) if status == "Gap" else (status == "Differs",)

            possible = list(product(choices(c), choices(d)))
            for name, width in zip(row_cells.STRATEGIES, (1, 2), strict=True):
                fits = [any(pair[:width]) for pair in possible]
                expected = "Fits" if all(fits) else "Longer" if not any(fits) else "Unknown"
                self.assertEqual(row_bounds.one_group(*(c, d)[:width]), expected, (name, c, d))

    def test_the_two_latest_eligible_retirements_include_stops(self):
        first = retire(begin([], "one", ACTIVE, "abc"), seal=True)
        for key in ("", "a", "bd", "acd"):
            self.assertEqual(retire(begin(first, "stop", CORRECT, key)), first)
        self.assertEqual(retire(begin(first, "bad", NOW, "abcd"), seal=True), first)
        past = retire(begin(first, "stop", ACTIVE + NOW, "abd"))
        for strategy in row_cells.STRATEGIES:
            self.assertEqual(observe(read(past, strategy)), dict(attempts=2, sealed=1, commands=[],
                                                               ranges={"FirstGap": [1, 2], "BothWaiting": [2, 2]}))
        past = retire(begin(past, "two", ACTIVE + NOW, "abcd"), seal=True)
        self.assertEqual([entry[0] for entry in past], ["two", "stop"])
        self.assertEqual(observe(read(past))["ranges"], {"FirstGap": [0, 1], "BothWaiting": [2, 2]})
        past = retire(begin(past, "three", CORRECT, "abcdefgh"), seal=True)
        self.assertEqual([entry[0] for entry in past], ["three", "two"])
        self.assertEqual(observe(read(past)), dict(attempts=2, sealed=2, commands=[],
                                                  ranges={"FirstGap": [0, 0], "BothWaiting": [1, 1]}))
        # The same conclusions about logical work can accompany zero seals.
        past = retire(begin([], "pass", CORRECT, "abcd"))
        past = retire(begin(past, "fail", ACTIVE + NOW, "abcd"))
        self.assertEqual(observe(read(past)), dict(attempts=2, sealed=0, commands=[],
                                                  ranges={"FirstGap": [0, 0], "BothWaiting": [1, 1]}))

    def test_retirement_excludes_a_late_completion_or_seal_and_refuses_a_duplicate(self):
        ready = begin([], "old", ACTIVE, "abd")
        finish = row_cells.prepare_check(ready[0], "runner", ["CheckRow", "old", "c"], "oldc", run=RUN)
        past = retire(ready)
        current = begin(past, "new", ACTIVE, "abd")
        self.assertEqual(finish(current[0])[1]["kind"], "Ignored")
        for role, cmd in (("runner", ["SealRows", "old"]), ("owner", ["RetireTest", "old"]),
                          ("runner", ["RetireTest", "new"]), ("helper", ["RowBounds", "new"]),
                          ("runner", ["RowBounds", "old"])):
            same, reply = step(current, cmd, "late", role)
            self.assertEqual((same, reply["kind"]), (current, "Ignored"))
        # Let the same private evaluation settle before retirement instead.
        completed = finish(ready[0])[0], []
        sealed, _ = step(completed, ["SealRows", "old"], "seal")
        self.assertEqual(step(sealed, ["RowBounds", "old"], "read")[1]["kind"], "Ignored")
        for state, count in ((completed, 0), (sealed, 1)):
            report = observe(read(retire(state)))
            self.assertEqual((report["sealed"], report["ranges"]["FirstGap"], report["commands"]),
                             (count, [1, 1], []))

    def test_inconsistent_prefix_duplicate_ids_and_false_claims_are_rejected(self):
        past = retire(begin([], "one", ACTIVE, "abc"), seal=True)
        past = retire(begin(past, "two", ACTIVE + NOW, "abd"))
        for path, bad in (((1,), "other"), ((2, 4), "other"), ((3,), past * 2),
                          ((3, 0, 2), "one-retire"), ((3, 0, 5), ["Gap", "writer"]),
                          ((3, 0, 6, 1), "read"), ((3, 0, 1), ["Teach", "d", "seal"]),
                          ((3, 0, 7, 0), "Fits"), ((3, 1, 1, 1), "b"), ((3, 1, 1), ["Covered", "seal"])):
            reply = deepcopy(read(past))
            target = reply["details"]
            for i in path[:-1]:
                target = target[i]
            target[path[-1]] = bad
            with self.assertRaises(ValueError):
                observe(reply)
