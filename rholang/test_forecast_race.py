"""Two unsigned schedules use the same protected examples and replace the reader after each group."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from . import activation_race, activation_replay, evidence, gslt, row_cells, row_forecast
from .test_activation_race import RUN, URI
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class ForecastFixture(TrialFixture):
    def __init__(self, scenario, reverse=False):
        super().__init__(reverse=reverse)
        self.strategy = activation_race.FORECAST_SCENARIOS[scenario]
        self.state = [], []

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == row_cells.install(RUN, evidence.KEYS, "RowCells",
                                                        strategy=self.strategy, forecast=True)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        assert run == RUN and request["term"] == gslt.Call(signal).term(run, URI)
        self.state, result = row_forecast.transition(self.state, request["role"], signal, deploy,
                                                     run=run, strategy=self.strategy)
        return result


class ForecastScheduleTests(TestCase):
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
