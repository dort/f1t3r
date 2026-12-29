"""Two unsigned schedules use the same protected examples and replace the reader after each group."""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from . import activation_race, activation_replay, evidence, gslt, one_pass, row_bounds, row_cells, row_forecast, row_quote
from .test_activation_race import RUN, URI
from .test_row_bounds import ORIGINAL_BOUNDS
from .test_row_forecast import ORIGINAL_FORECAST
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class ForecastFixture(TrialFixture):
    def __init__(self, scenario, reverse=False):
        super().__init__(reverse=reverse)
        self.quote = scenario in activation_race.QUOTE_SCENARIOS or scenario in activation_race.COVERAGE_SCENARIOS
        self.one_pass = (self.quote or scenario in activation_race.ONE_PASS_SCENARIOS
                         or scenario in activation_race.RESUME_SCENARIOS)
        self.bounds = scenario in activation_race.BOUNDS_SCENARIOS or self.one_pass
        self.strategy = activation_race.PLAN_SCENARIOS[scenario]
        self.state = [], []

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == row_cells.install(RUN, evidence.KEYS, "RowCells",
                                                        strategy=self.strategy, forecast=not self.bounds,
                                                        bounds=self.bounds, one_pass=self.one_pass, cost=self.quote)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        assert run == RUN and request["term"] == gslt.Call(signal).term(run, URI)
        if self.quote and signal[0] == "RowQuote":
            live, past = self.state
            after, result = row_quote.transition(live, request["role"], signal, deploy,
                                                 run=run, strategy=self.strategy, one_pass=True)
            self.state = after, past
            return result
        model = row_bounds if self.bounds else row_forecast
        if self.one_pass:
            model = one_pass
        self.state, result = model.transition(self.state, request["role"], signal, deploy,
                                              run=run, strategy=self.strategy)
        return result


class ForecastScheduleTests(TestCase):
    def test_replay_requires_all_four_readers_to_identify_the_same_installation(self):
        # Both revisions give identical receipts on the valid schedules.
        # Even one reader identifying a different term must stop replay.
        for family, hashes in (("Forecast", ORIGINAL_FORECAST), ("Bounds", ORIGINAL_BOUNDS)):
            for strategy, earlier in hashes.items():
                scenario = family + strategy
                host = ForecastFixture(scenario)
                result = host.run(scenario)
                views = row(host.trace, 1)["views"]
                current = views["observer"]["term_sha256"]
                self.assertNotEqual(earlier, current)
                for terms in product((current, earlier), repeat=4):
                    with self.subTest(scenario=scenario, terms=terms):
                        for view, term in zip(views.values(), terms, strict=True):
                            view["term_sha256"] = term
                        if len(set(terms)) == 1:
                            self.assertEqual(host.replay(result, host.trace), result)
                        else:
                            with self.assertRaisesRegex(ValueError, "signed term"):
                                host.replay(result, host.trace)

    def test_both_orders_learn_the_same_lessons_and_displace_the_oldest_sample(self):
        comparisons = []
        for scenario, counts, batches, retirements, groups in (
                ("ForecastFirstGap", (50, 55), (5, 19, 30, 49), (11, 27, 46),
                 [["c"], ["c", "d"], list("cdefgh")]),
                ("ForecastBothWaiting", (46, 54), (5, 19, 28, 45), (11, 25, 42),
                 [["cd"], ["cd"], ["cd", *"efgh"]])):
            for reverse in (False, True):
                host = ForecastFixture(scenario, reverse=reverse)
                report = host.run(scenario)
                self.assertEqual(host.replay(report, host.trace), report)
                self.assertEqual((host.batch, report["observations"]), counts)
                self.assertEqual([item["groups"] for item in report["lessons"]], groups)
                self.assertEqual([item["outcome"] for item in report["lessons"]], ["c", "d", "Covered"])
                self.assertEqual(receipt(host.trace, 3)["kind"], "Ignored")
                # An unsealed failure on d was retired before a new Begin
                # for the same clauses. The history still has just c.
                self.assertEqual(receipt(host.trace, 14)["details"][2][1][:2], ["Witness", "d"])
                self.assertEqual(receipt(host.trace, 15)["details"][-1], ["c"])
                self.assertEqual(receipt(host.trace, 12)["state"][2][2], receipt(host.trace, 17)["state"][2][2])
                lessons = report["lessons"]
                forecasts = [lesson["forecast"] for lesson in lessons] + [report["after"]]
                self.assertEqual([r["samples"] for r in forecasts], [0, 1, 2, 2])
                self.assertEqual(forecasts[2]["totals"], [["FirstGap", 3, 3, 1], ["BothWaiting", 4, 2, 2]])
                self.assertEqual(forecasts[3]["totals"], [["FirstGap", 8, 8, 0], ["BothWaiting", 8, 6, 1]])
                # Reconstruct the full samples independently from the seal
                # and retirement receipts. Retirement 16 must never enter.
                samples = []
                for lesson, batch in zip(lessons, retirements, strict=True):
                    retired = receipt(host.trace, batch)
                    self.assertEqual((retired["kind"], retired["details"]), ("Retired", [lesson["ticket"]]))
                    sealed = receipt(host.trace, batch - 2)
                    self.assertEqual(sealed["kind"], "Sealed")
                    ticket, seal, _ = sealed["details"]
                    self.assertEqual((ticket, seal[-1]), (lesson["ticket"], lesson["seal"]))
                    samples.append([ticket, seal, row(host.trace, batch)["deploy"]])
                for index, batch in enumerate(batches):
                    self.assertEqual(receipt(host.trace, batch)["details"][3], samples[:index][::-1][:2])
                comparisons.append((forecasts, [item.get("successor") for item in lessons]))
        self.assertTrue(all(c == comparisons[0] for c in comparisons))

    def test_reversing_the_two_samples_preserves_every_score_but_fails_replay(self):
        for scenario, batches in (("ForecastFirstGap", (30, 49)), ("ForecastBothWaiting", (28, 45))):
            host = ForecastFixture(scenario)
            result = host.run(scenario)
            for batch in batches:
                trace = deepcopy(host.trace)
                for view in row(trace, batch)["views"].values():
                    reply, = view["receipts"]
                    reply["details"][3].reverse()
                read, ticket = reply["details"][:2]
                before = row_forecast.observe(receipt(host.trace, batch), read, run=RUN, ticket=ticket)
                self.assertEqual(row_forecast.observe(reply, read, run=RUN, ticket=ticket), before)
                with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                    host.replay(result, trace)

    def test_a_plausible_substitution_in_all_four_forecasts_stops_replay(self):
        host = ForecastFixture("ForecastBothWaiting")
        result = host.run("ForecastBothWaiting")
        for batch, path, value in ((19, (3, 0, 2), row(host.trace, 16)["deploy"]),
                                   (28, (3, 0, 0), row(host.trace, 12)["deploy"]),
                                   (28, (4, 1, 3), 1), (45, (4, 1, 3), True)):
            trace = deepcopy(host.trace)
            for view in row(trace, batch)["views"].values():
                reply, = view["receipts"]
                target = reply["details"]
                for index in path[:-1]:
                    target = target[index]
                target[path[-1]] = value
            if path[0] == 3:
                # Unique synthetic IDs pass the isolated reader. The
                # coordinator has the actual Begin and retirement records.
                read, ticket = reply["details"][:2]
                self.assertFalse(row_forecast.observe(reply, read, run=RUN, ticket=ticket)["commands"])
            with self.assertRaises(ValueError):
                host.replay(result, trace)

    def test_missing_check_forecast_or_seal_stops_before_another_group(self):
        scenario = "ForecastBothWaiting"
        for stop, queues in ((7, (1, 2)), (21, (1, 2)), (23, (1,)), (28, (1,)), (30, (1, 2))):
            for missing in queues:
                host = ForecastFixture(scenario)

                def submit(requests):
                    return host.submit(requests, pending_queue=missing if host.batch + 1 == stop else None)

                with self.assertRaisesRegex(ValueError, "PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
                self.assertEqual(host.batch, stop)
                with TemporaryDirectory() as tmp:
                    path = Path(tmp)
                    host.save(path, host.trace, scenario=scenario, refused="pending")
                    result = activation_replay.diagnose(path)
                    self.assertEqual(result["last_complete_batch"], stop - 1)
                    self.assertNotIn("lessons", result)
                    if len(queues) == 2:
                        survivor = result["queues"][2 - missing]
                        self.assertEqual(survivor["key"], "d" if missing == 1 else "c")
                        self.assertEqual(survivor["writer"], row(host.trace, stop, 3 - missing)["deploy"])


class BoundsScheduleTests(TestCase):
    def test_same_commands_and_lessons_but_the_window_includes_retirement_16(self):
        for strategy, third, last, d_batch, queue in (("FirstGap", 30, 49, 23, 1), ("BothWaiting", 28, 45, 21, 2)):
            control = ForecastFixture("Forecast" + strategy)
            original = control.run("Forecast" + strategy)
            for reverse in (False, True):
                scenario = "Bounds" + strategy
                host = ForecastFixture(scenario, reverse=reverse)
                result = host.run(scenario)
                self.assertEqual(host.replay(result, host.trace), result)
                self.assertEqual(result["observations"], original["observations"])
                for lesson, before in zip(result["lessons"], original["lessons"], strict=True):
                    self.assertEqual(lesson, dict(before, forecast=lesson["forecast"]))
                # Only installation and the four reads plus the refused
                # helper read differ. Even the ticket numbers are identical.
                for current, earlier in zip(host.trace, control.trace, strict=True):
                    if current["batch"] not in (1, 3, 5, 19, third, last):
                        self.assertEqual(current, earlier)

                at_stop, first = receipt(host.trace, 19)["details"][3]
                self.assertEqual(first[2], row(host.trace, 11)["deploy"])
                self.assertEqual(at_stop[:3], [row(host.trace, 12)["deploy"], [], row(host.trace, 16)["deploy"]])
                self.assertEqual(at_stop[5:7], [["Gap"], ["Differs", row(host.trace, 14)["deploy"]]])
                again, prior = receipt(host.trace, third)["details"][3]
                self.assertEqual(prior, at_stop)
                self.assertEqual(again[0], row(host.trace, 17)["deploy"])
                self.assertEqual(again[6], ["Differs", row(host.trace, d_batch, queue)["deploy"]])
                covered, prior = receipt(host.trace, last)["details"][3]
                self.assertEqual(prior, again)
                self.assertEqual(covered[1], ["Covered", result["lessons"][2]["seal"]])
                readings = [lesson["forecast"] for lesson in result["lessons"]] + [result["after"]]
                self.assertEqual([r["attempts"] for r in readings], [0, 2, 2, 2])
                self.assertEqual([r["sealed"] for r in readings], [0, 1, 1, 2])
                self.assertEqual([r["ranges"]["FirstGap"] for r in readings], [[0, 0], [1, 2], [0, 1], [0, 0]])
                self.assertEqual([r["ranges"]["BothWaiting"] for r in readings], [[0, 0], [2, 2], [2, 2], [1, 1]])

    def test_d_writer_swap_between_identical_drafts_escapes_the_reader_but_fails_replay(self):
        host = ForecastFixture("BoundsBothWaiting")
        result = host.run("BoundsBothWaiting")
        trace = deepcopy(host.trace)
        for view in row(trace, 28)["views"].values():
            reply, = view["receipts"]
            current, stopped = reply["details"][3]
            current[6], stopped[6] = stopped[6], current[6]
        read, ticket = reply["details"][:2]
        self.assertEqual(row_bounds.observe(reply, read, run=RUN, ticket=ticket),
                         result["lessons"][2]["forecast"])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            host.replay(result, trace)

    def test_missing_verdict_stops_even_if_the_control_already_retired(self):
        scenario = "BoundsBothWaiting"
        for stop in (14, 16, 19):
            host = ForecastFixture(scenario)

            def submit(requests):
                results = host.submit(requests)
                if host.batch == stop:
                    # The simulated controller ran the command. The host
                    # obtained no finalized view of it on any reader.
                    raw, = results
                    for view in raw["views"].values():
                        view.clear()
                        view.update(state="DEPLOY_STATE_PENDING", deploy=raw["deploy"])
                return results

            with self.assertRaisesRegex(ValueError, "PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
            self.assertEqual(host.batch, stop)
            if stop == 16:
                self.assertEqual(host.state[0], [])
                self.assertEqual(host.state[1][0][2], row(host.trace, 16)["deploy"])
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                host.save(path, host.trace, scenario=scenario, refused="pending")
                diagnosis = activation_replay.diagnose(path)
                self.assertEqual(diagnosis["last_complete_batch"], stop - 1)
                self.assertNotIn("lessons", diagnosis)
