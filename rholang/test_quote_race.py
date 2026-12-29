"""Price recovery from a separate observation, without treating it as a plan."""
from copy import deepcopy
from unittest import TestCase

from . import activation_race, evidence, row_cells, row_worker
from .test_activation_race import RUN
from .test_forecast_race import ForecastFixture
from .test_trial_check import receipt, row


class QuoteScheduleTests(TestCase):
    def test_only_one_new_read_route_and_one_copy_of_the_evidence_check(self):
        for name in row_cells.STRATEGIES:
            options = dict(strategy=name, bounds=True, one_pass=True)
            original = row_cells.install(RUN, evidence.KEYS, "RowCells", **options)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", **options, cost=True)
            self.assertNotIn("rowQuote", original)
            self.assertNotRegex(term, r'\$|ROW_|_PARTS|\["RowRemaining", ref\]')
            self.assertEqual(term.count('["RowQuote", ref]'), 1)
            self.assertEqual(term.count('contract rowEvidence('), 1)
            self.assertEqual(term.count(' <<- cell'), original.count(' <<- cell'))
            self.assertEqual(term.count('snapshot!(actor, identity, *view)'), 1)
            for contract in ("rowPlan", "rowEvidence", "recordBounds", "snapshot", "govern", "decideRows"):
                start = f"contract {contract}("
                self.assertEqual(original.split(start)[1].split("\n  } |")[0],
                                 term.split(start)[1].split("\n  } |")[0])

    def test_the_quote_and_fresh_read_have_distinct_ids_and_the_same_book(self):
        for scenario, name in activation_race.QUOTE_SCENARIOS.items():
            control = ForecastFixture("Resume" + name)
            expected = control.run("Resume" + name)
            for reverse in (False, True):
                host = ForecastFixture(scenario, reverse=reverse)
                result = host.run(scenario)
                self.assertEqual(host.replay(result, host.trace), result)
                self.assertEqual((host.batch, result["observations"]), (45 if name == "FirstGap" else 43, 49))
                self.assertEqual(result["quote"], dict(checks=[1, 1], batches=[5, 5], phlo=[575442]*2, commands=[]))
                self.assertEqual([r for r in host.trace if 1 < r["batch"] <= 15],
                                 [r for r in control.trace if 1 < r["batch"] <= 15])
                stopped, quote, fresh = (receipt(host.trace, b) for b in (15, 16, 17))
                self.assertEqual([r["kind"] for r in (stopped, quote, fresh)], ["RowPlan", "RowQuote", "RowPlan"])
                for b, reply in enumerate((stopped, quote, fresh), 15):
                    self.assertEqual(reply["details"][0], row(host.trace, b)["deploy"])
                    self.assertEqual(reply["details"][1:3], stopped["details"][1:3])
                self.assertEqual(fresh["details"][-1], ["c"])
                ticket = row(host.trace, 12)["deploy"]
                with self.assertRaisesRegex(ValueError, "expected strategy read"):
                    row_worker.resume(quote, quote["details"][0], row_cells.scope(RUN), ticket, name)
                self.assertEqual(receipt(host.trace, 18)["details"][:2], [ticket, "c"])
                self.assertEqual(receipt(host.trace, 21)["details"][2][3]["d"][0], row(host.trace, 14)["deploy"])
                self.assertEqual(result["lessons"][1]["witness"], expected["lessons"][1]["witness"])
                for actual, prior in zip(result["lessons"], expected["lessons"], strict=True):
                    for field in ("groups", "outcome", "successor", "forecast"):
                        self.assertEqual(actual.get(field), prior.get(field))
                self.assertEqual(result["after"], expected["after"])

    def test_reader_agreement_cannot_change_the_quote_or_reuse_it_as_a_plan(self):
        for scenario in activation_race.QUOTE_SCENARIOS:
            host = ForecastFixture(scenario)
            result = host.run(scenario)
            for change in ("old read", "writer", "amount", "work", "plan"):
                changed = deepcopy(host.trace)
                for view in row(changed, 17 if change == "plan" else 16)["views"].values():
                    details = view["receipts"][0]["details"]
                    if change == "old read":
                        details[0] = row(host.trace, 15)["deploy"]
                    elif change == "writer":
                        details[2][3]["d"][0] = row(host.trace, 14)["deploy"] + "0"
                    elif change == "amount":
                        details[-1][0] += 1
                    elif change == "work":
                        details[3][0] = True
                    else:
                        view["receipts"] = [receipt(host.trace, 16)]
                with self.subTest(change=change), self.assertRaises(ValueError):
                    host.replay(result, changed)

    def test_every_missing_reply_blocks_the_next_batch(self):
        for scenario in activation_race.QUOTE_SCENARIOS:
            for stop in range(14, 22):
                host = ForecastFixture(scenario)

                def submit(requests):
                    return host.submit(requests, pending_queue=1 if host.batch + 1 == stop else None)

                with self.assertRaisesRegex(ValueError, "PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
                self.assertEqual(host.batch, stop)
                self.assertEqual("c" in host.state[0][3], stop > 18)
