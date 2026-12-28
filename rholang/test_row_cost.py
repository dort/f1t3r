"""Historical work estimates are separate from live scheduling and recovery."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from . import activation_race, evidence, row_cells, row_cost
from .deploy import digest
from .row_race import ACTIVE, CORRECT, NOW
from .test_activation_race import RUN
from .test_forecast_race import ForecastFixture
from .test_row_forecast import begin, retire


def read(state, *, strategy="BothWaiting", role="runner", ticket="new"):
    same, reply = row_cost.transition(state, role, ["RowCost", ticket], "read", run=RUN, strategy=strategy)
    assert same == state
    return reply


class CostTests(TestCase):
    def test_separate_reader_uses_the_same_join_and_fixed_prices(self):
        # The repaired, unpriced Forecast installations at 7245365.
        hashes = {
            "FirstGap": "def3af159098ad742f675c295abbe63587837d2d514e3d16f11810494883fb33",
            "BothWaiting": "4db63db73b35e8ca5b6262e5738bbf3d313fde5f7f381fdfd209bf60161c582f",
        }
        for name, expected in hashes.items():
            original = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name, forecast=True)
            self.assertEqual(digest(original), expected)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=name, forecast=True, cost=True)
            self.assertIn('["RowCost", ref]', term)
            self.assertEqual(term.count("@past <<- samples"), 1)
            self.assertEqual(term.count(" <- samples"), 1)
            reader = term.split("contract priceGroups(")[1].split("contract entry(")[0]
            self.assertNotRegex(reader, r"cell|slot|samples!|requestRow!|rowPlan!|govern!")
            self.assertEqual(reader.count("rowForecast!(actor, ref, identity, *view)"), 1)
            for strategy, rates in row_cost.RATES.items():
                self.assertRegex(reader, f'priceGroups!\\("{strategy}", .*, ' + ", ".join(map(str, rates)) + ",")
        with self.assertRaises(ValueError):
            row_cells.install(RUN, evidence.KEYS, "RowCells", strategy="FirstGap", cost=True)

    def test_two_completed_lessons_price_the_same_window_even_when_the_live_book_changes(self):
        empty = read(begin([], ACTIVE, "new", "ab"))
        self.assertEqual(row_cost.observe(empty, "read", run=RUN, ticket="new")["costs"], [])
        past = retire(begin([], ACTIVE, "first", "abcd"))
        past = retire(begin(past, ACTIVE + NOW, "control", "abd"), seal=False)
        self.assertEqual(len(past), 1)
        past = retire(begin(past, ACTIVE + NOW, "second", "abdc"))
        for name in row_cells.STRATEGIES:
            for keys in ("", "ab", "abd", "abcdefgh"):
                view = read(begin(past, CORRECT, "new", keys), strategy=name)
                result = row_cost.observe(view, "read", run=RUN, ticket="new")
                self.assertEqual((result["samples"], result["commands"]), (2, []))
                self.assertEqual(result["costs"], [["FirstGap", 7, 2, 12, 1375199],
                                                   ["BothWaiting", 6, 2, 10, 1377544]])

    def test_every_supported_history_against_an_explicit_schedule(self):
        for n in (1, 2):
            for outcomes in product([*"cdefgh", "Covered"], repeat=n):
                past = []
                for i, key in enumerate(outcomes):
                    action = ["Covered"] if key == "Covered" else ["Teach", key]
                    past.append([f"t{i}", [*action, f"s{i}"], f"r{i}"])
                reply = read(begin(past, ACTIVE, "new", "ab"))
                result = row_cost.observe(reply, "read", run=RUN, ticket="new")
                for name, plans, seals, batches, estimate in result["costs"]:
                    check, plan, seal = row_cost.RATES[name]
                    charges = []
                    for key in outcomes:
                        prefix = "cdefgh" if key == "Covered" else "cdefgh"[:"cdefgh".index(key) + 1]
                        groups = ["cd", *prefix[2:]] if name == "BothWaiting" else list(prefix)
                        for group in groups:
                            charges.extend([plan, check * len(group)])
                        charges.extend([plan, seal, plan])
                    self.assertEqual((plans, seals, batches, estimate),
                                     (charges.count(plan), charges.count(seal), len(charges), sum(charges)))

    def test_refusal_and_tampering(self):
        past = retire(begin([], ACTIVE, "first", "abc"))
        open_job = begin(past, ACTIVE, "new", "abc")
        sealed, _ = row_cost.transition(open_job, "runner", ["SealRows", "new"], "seal",
                                        run=RUN, strategy="FirstGap")
        invalid = begin([*past, ["old", ["Other", "writer"], "retired"]], ACTIVE, "new", "ab")
        for bad in (read(open_job, role="owner"), read(open_job, ticket="first"), read(sealed),
                    read(([], past)), read(invalid)):
            self.assertEqual(bad, dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
        for index, field, value in ((4, 1, True), (5, 1, 2), (5, 2, True), (5, 3, 4), (5, 4, 0)):
            bad = deepcopy(read(open_job))
            bad["details"][index][0][field] = value
            with self.assertRaises(ValueError):
                row_cost.observe(bad, "read", run=RUN, ticket="new")

    def test_forecast_does_not_replace_the_seal_or_the_recovery_read(self):
        for name, last in (("FirstGap", 45), ("BothWaiting", 41)):
            scenario = "Forecast" + name
            for stop in (last - 1, last):
                host = ForecastFixture(scenario)

                def submit(batch):
                    results = host.submit(batch)
                    if host.batch == stop:
                        # The seal exists even when one of these replies never arrives.
                        raw, = results
                        for view in raw["views"].values():
                            view.clear()
                            view.update(deploy=raw["deploy"], state="DEPLOY_STATE_PENDING")
                    return results

                with self.assertRaisesRegex(ValueError, "PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
                self.assertEqual(host.batch, stop)
                self.assertEqual(host.state[0][-1][0], "Covered")
                self.assertEqual(len(host.state[1]), 2)
