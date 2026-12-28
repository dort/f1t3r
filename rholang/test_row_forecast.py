"""Forecasting a lesson neither supplies a row nor closes a missing verdict."""
from copy import deepcopy
from unittest import TestCase

from . import evidence, row_cells, row_forecast, row_strategy
from .deploy import digest
from .row_race import ACTIVE, CORRECT, NOW
from .test_activation_race import RUN

# Rendered at f08f782 with RUN and evidence.KEYS.
ORIGINAL_FORECAST = {
    "FirstGap": "fb5d7d51a9c6b1a1dd65f695bcbc80a2123d01634b83e9b8eb64fb38f632b309",
    "BothWaiting": "9901bbf0de12b3bed0c2dbcba65db4f84273531ff26392d953964f3793f2fd59",
}


def step(state, signal, writer, role="runner"):
    return row_forecast.transition(state, role, signal, writer, run=RUN, strategy="BothWaiting")


def begin(past, program, ticket, keys):
    state, _ = step(([], past), ["Begin", "genesis", "Open", program], ticket, "agent")
    for key in keys:
        state, result = step(state, ["CheckRow", ticket, key], ticket + key)
        assert result["kind"] == "Checked"
    return state


def retire(state, *, seal=True):
    ticket = state[0][0]
    if seal:
        state, reply = step(state, ["SealRows", ticket], ticket + "-seal")
        assert reply["kind"] == "Sealed"
    after, result = step(state, ["RetireTest", ticket], ticket + "-retire", "owner")
    assert result["kind"] == "Retired"
    return after[1]


def read(state):
    ticket = state[0][0]
    same, receipt = step(state, ["RowForecast", ticket], "read")
    assert same == state
    return row_forecast.observe(receipt, "read", run=RUN, ticket=ticket)


class ForecastTests(TestCase):
    def test_unknown_seal_refuses_the_entire_read_even_after_a_valid_sample(self):
        valid = ["one", ["Teach", "d", "seal"], "owner"]
        for invalid in (["old", ["Teach", "i", "other"], "retired"],
                        ["old", ["Other", "other"], "retired"], ["old"]):
            for past in ([invalid], [valid, invalid], [invalid, valid]):
                state = begin(past, ACTIVE, "new", "ab")
                same, reply = step(state, ["RowForecast", "new"], "read")
                self.assertEqual(same, state)
                self.assertEqual(reply, dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
                with self.assertRaises(ValueError):
                    row_forecast.observe(reply, "read", run=RUN, ticket="new")

    def test_only_the_exact_earlier_forecast_term_can_replay(self):
        for name, earlier in ORIGINAL_FORECAST.items():
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name, forecast=True)
            self.assertEqual(row_forecast.replay_installation(term, digest(term)), term)
            self.assertIn("_ => more!(0)", term)
            self.assertIn("if (n == 0) { out!([]) }", term)
            self.assertIn('if (scores == []) { out!("Ignored", []) }', term)
            previous = row_forecast.replay_installation(term, earlier)
            self.assertEqual(digest(previous), earlier)
            self.assertNotIn("_ => more!(0)", previous)
            with self.assertRaisesRegex(ValueError, "unknown signed term"):
                row_forecast.replay_installation(term, digest(term.replace("_ => more!(0)", "")))

    def test_rendering_isolates_training_and_peeks_at_ticket_and_history_together(self):
        for name in row_cells.STRATEGIES:
            original = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name)
            self.assertNotIn("samples", original)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name, forecast=True)
            self.assertNotRegex(term, r"ROW_|_PARTS|_PK|Adopted|Reviewed")
            self.assertIn("\n  samples!([]) |\n  cell!([", term)
            self.assertEqual(term.count(" <- samples"), 1)
            self.assertEqual(term.count("sampleSeal!("), 1)
            self.assertIn("if (ref == ticket) { sampleSeal!(ticket, progress.nth(3), identity, *out) }", term)
            self.assertIn("for (_, _, @progress <<- cell & @past <<- samples)", term)
            reader = term.split("contract rowForecast(")[1].split("contract entry(")[0]
            self.assertNotRegex(reader, "samples!|cell!|slot|govern!|requestRow!|rowPlan!")
            self.assertEqual(term.split("contract checkOne")[1].split("contract decideRows")[0],
                             original.split("contract checkOne")[1].split("contract decideRows")[0])
        with self.assertRaises(ValueError):
            row_cells.install(RUN, evidence.KEYS, "RowCells", forecast=True)

    def test_cost_and_opportunity_change_when_coverage_displaces_c(self):
        first = begin([], ACTIVE, "one", "abdc")
        self.assertEqual(read(first), dict(samples=0, totals=[["FirstGap", 0, 0, 0], ["BothWaiting", 0, 0, 0]],
                                           commands=[]))
        past = retire(first)
        self.assertEqual(past, [["one", ["Teach", "c", "one-seal"], "one-retire"]])
        second = begin(past, ACTIVE + NOW, "two", "abdc")
        self.assertEqual(read(second)["totals"], [["FirstGap", 1, 1, 1], ["BothWaiting", 2, 1, 1]])
        past = retire(second)
        third = begin(past, CORRECT, "three", "ab")
        forecast = read(third)
        self.assertEqual(forecast, dict(samples=2, totals=[["FirstGap", 3, 3, 1], ["BothWaiting", 4, 2, 2]],
                                        commands=[]))
        # The current book cannot improve its own prediction, even when decisive.
        for key in "dcefgh":
            third, _ = step(third, ["CheckRow", "three", key], "three" + key)
            self.assertEqual(read(third), forecast)
        past = retire(third)
        self.assertEqual(past, [["three", ["Covered", "three-seal"], "three-retire"],
                                ["two", ["Teach", "d", "two-seal"], "two-retire"]])
        fourth = begin(past, CORRECT, "four", "ab")
        self.assertEqual(read(fourth)["totals"], [["FirstGap", 8, 8, 0], ["BothWaiting", 8, 6, 1]])

    def test_unsealed_retirements_and_earlier_witnesses_never_displace_a_sample(self):
        past = retire(begin([], ACTIVE, "one", "abc"))
        for keys in ("", "ab", "abd", "abc", "abcd"):
            state = begin(past, ACTIVE, "again", keys)
            self.assertEqual(retire(state, seal=False), past)
        for draft in (NOW, [["Open", [["Status", "Waiting"]]]]):
            self.assertEqual(retire(begin(past, draft, "early", "abcd")), past)
        # Identical clauses tried again under a new Begin count separately.
        again = begin(past, ACTIVE, "again", "abc")
        self.assertEqual([t for t, *_ in retire(again)], ["again", "one"])

    def test_retirement_racing_seal_and_old_commands(self):
        ready = begin([], ACTIVE, "one", "abcd")
        seal = ["SealRows", "one"]
        retired = ["RetireTest", "one"]
        for first, second in ((seal, retired), (retired, seal)):
            state = ready
            for writer, command in enumerate((first, second, retired)):
                state, reply = step(state, command, str(writer), "owner" if command == retired else "runner")
            self.assertEqual(reply["kind"], "Ignored")
            self.assertEqual(state, ([], [["one", ["Teach", "c", "0"], "1"]] if first == seal else []))
            state = begin(state[1], ACTIVE, "new", "ab")
            for role, signal in (("runner", ["RowForecast", "one"]), ("helper", ["RowForecast", "new"]),
                                 ("owner", retired), ("runner", seal), ("runner", ["RetireTest", "new"])):
                same, reply = step(state, signal, "late", role)
                self.assertEqual((same, reply["kind"]), (state, "Ignored"))

    def test_a_seal_can_train_without_settling_the_missing_reply(self):
        ready = begin([], ACTIVE, "one", "abc")
        journal = {"one" + k: ["CheckRow", "one", k] for k in "abc"}
        replies = {writer: step(begin([], ACTIVE, "one", ""), cmd, writer)[1] for writer, cmd in journal.items()}
        journal["seal"] = ["SealRows", "one"]
        sealed, _ = step(ready, journal["seal"], "seal")
        _, plan = step(sealed, ["RowPlan", "one"], "read")
        audit = row_strategy.checkpoint(plan, "read", run=RUN, ticket="one", program=ACTIVE,
                                        strategy="BothWaiting", journal=journal, replies=replies)
        self.assertEqual((audit["missing"], audit["commands"]), (["seal"], []))
        self.assertEqual(step(sealed, ["RowForecast", "one"], "forecast")[1]["kind"], "Ignored")
        # Independent owner action on a copy. The stopped coordinator sends nothing.
        past = retire(sealed, seal=False)
        self.assertEqual(past, [["one", ["Teach", "c", "seal"], "one-retire"]])
        self.assertEqual(read(begin(past, ACTIVE, "next", "ab"))["commands"], [])

    def test_wrong_scope_writer_selection_and_counts_are_refused(self):
        past = retire(begin([], ACTIVE, "one", "abc"))
        state = begin(past, ACTIVE, "two", "ab")
        _, receipt = step(state, ["RowForecast", "two"], "read")
        for path, value in (((0,), "stale"), ((1,), "other"), ((2, 4), "OtherPolicy"), ((3, 0, 0), "two"),
                            ((3, 0, 2), "one-seal"), ((3, 0, 1, 1), "b"), ((3,), past * 3),
                            ((4, 0, 1), True), ((4, 1, 2), 2), ((4, 0, 3), 0)):
            bad = deepcopy(receipt)
            field = bad["details"]
            for index in path[:-1]:
                field = field[index]
            field[path[-1]] = value
            with self.assertRaises(ValueError):
                row_forecast.observe(bad, "read", run=RUN, ticket="two")
