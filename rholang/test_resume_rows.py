"""Resume the OnePass draft after plan 15. Keep the coordinator and replace the reader."""
from copy import deepcopy
from unittest import TestCase

from . import activation_race, evidence
from .test_activation_race import RUN
from .test_forecast_race import ForecastFixture
from .test_trial_check import receipt, row


class ResumeRowsTests(TestCase):
    def test_same_prefix_and_lesson_but_three_fewer_checks_and_a_different_window(self):
        for scenario, strategy in activation_race.RESUME_SCENARIOS.items():
            old = ForecastFixture("OnePass" + strategy)
            control = old.run("OnePass" + strategy)
            for reverse in (False, True):
                host = ForecastFixture(scenario, reverse=reverse)
                result = host.run(scenario)
                self.assertEqual(host.replay(result, host.trace), result)
                self.assertEqual((host.batch, result["observations"]), (44 if strategy == "FirstGap" else 42, 48))
                prefix = [r for r in old.trace if r["batch"] <= 15]
                self.assertEqual(host.trace[:len(prefix)], prefix)
                stopped, fresh = (receipt(host.trace, i)["details"] for i in (15, 16))
                self.assertNotEqual(stopped[0], fresh[0])
                self.assertEqual(stopped[1:], fresh[1:])
                self.assertEqual(fresh[-1], ["c"])
                ticket, _, _, book, seal = fresh[2]
                self.assertEqual(ticket, row(host.trace, 12)["deploy"])
                self.assertEqual((set(book), seal), (set("abd"), []))
                writer = row(host.trace, 14)["deploy"]
                self.assertEqual(book["d"][0], writer)
                self.assertEqual(receipt(host.trace, 17)["details"][:2], [ticket, "c"])
                filled = dict(book, c=[row(host.trace, 17)["deploy"], ["Agreed"]])
                closer = row(host.trace, 19)["deploy"]
                decision = ["Teach", "d", closer]
                self.assertEqual(receipt(host.trace, 18)["details"][2][3:], [filled, []])
                self.assertEqual(receipt(host.trace, 19)["details"], [ticket, decision, book["d"]])
                self.assertEqual(receipt(host.trace, 20)["details"][2][3:], [filled, decision])

                first, second, third = result["lessons"]
                self.assertEqual([item["outcome"] for item in (first, second, third)], ["c", "d", "Covered"])
                self.assertEqual(second, dict(ticket=ticket, witness=writer, seal=closer, outcome="d",
                                              successor=control["lessons"][1]["successor"],
                                              groups=["d", "c"], forecast=None))
                self.assertNotEqual(control["lessons"][1]["witness"], writer)
                # The c lesson still fits beside d. The control displaced
                # c with the retirement of the unsealed attempt.
                latest, prior = receipt(host.trace, 24)["details"][3]
                self.assertEqual(latest[:3], [ticket, decision, row(host.trace, 21)["deploy"]])
                self.assertEqual(latest[6], ["Differs", writer])
                self.assertEqual(prior[0], first["ticket"])
                self.assertEqual(third["forecast"]["sealed"], 2)
                self.assertEqual(control["lessons"][2]["forecast"]["sealed"], 1)
                self.assertEqual(result["after"], control["after"])

    def test_even_four_readers_cannot_substitute_the_later_d_or_reuse_the_stopped_read(self):
        for scenario, strategy in activation_race.RESUME_SCENARIOS.items():
            other = ForecastFixture("OnePass" + strategy)
            foreign = other.run("OnePass" + strategy)["lessons"][1]["witness"]
            host = ForecastFixture(scenario)
            result = host.run(scenario)
            for batch in (15, 16, 18, 19, 20, 24):
                changed = deepcopy(host.trace)
                for view in row(changed, batch)["views"].values():
                    details = view["receipts"][0]["details"]
                    if batch == 19:
                        details[2][0] = foreign
                    elif batch == 24:
                        details[3][0][6][1] = foreign
                    else:
                        details[2][3]["d"][0] = foreign
                with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                    host.replay(result, changed)
            changed = deepcopy(host.trace)
            for view in row(changed, 16)["views"].values():
                view["receipts"] = [receipt(host.trace, 15)]
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                host.replay(result, changed)

    def test_missing_verdict_stops_before_any_more_work_even_when_a_write_survives(self):
        for scenario in activation_race.RESUME_SCENARIOS:
            for stop in range(14, 21):
                host = ForecastFixture(scenario)

                def submit(requests):
                    results = host.submit(requests)
                    if host.batch == stop:
                        raw, = results
                        for view in raw["views"].values():
                            view.clear()
                            view.update(state="DEPLOY_STATE_PENDING", deploy=raw["deploy"])
                    return results

                with self.assertRaisesRegex(ValueError, "PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
                self.assertEqual(host.batch, stop)
                live, _ = host.state
                self.assertEqual(live[0], row(host.trace, 12)["deploy"])
                self.assertEqual(live[3]["d"][0], row(host.trace, 14)["deploy"])
                self.assertEqual("c" in live[3], stop >= 17)
                self.assertEqual(bool(live[4]), stop >= 19)
