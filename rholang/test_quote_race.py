"""Price recovery from a separate observation, without treating it as a plan."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from . import activation_race, activation_replay, evidence, row_cells, row_quote, row_strategy, row_worker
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

    def test_late_d_on_the_coverage_ticket_needs_its_own_verdict(self):
        scenario = "QuoteBothWaiting"
        host = ForecastFixture(scenario)

        def submit(requests):
            return host.submit(requests, pending_queue=2 if host.batch + 1 == 27 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
        self.assertEqual(host.batch, 27)
        live, _ = host.state
        ticket, _, program, book, _ = live
        self.assertEqual(ticket, row(host.trace, 23)["deploy"])
        self.assertEqual(set(book), set("abc"))
        with TemporaryDirectory() as tmp:
            host.save(Path(tmp), host.trace, scenario=scenario, refused="pending")
            stopped = activation_replay.diagnose(Path(tmp))
        self.assertEqual(stopped["last_complete_batch"], 26)
        c, d = stopped["queues"]
        self.assertEqual((c["ticket"], c["key"], c["writer"]), (ticket, "c", book["c"][0]))
        self.assertEqual(d, dict(queue=2, state="DEPLOY_STATE_PENDING"))

        # Compare a copy where the very same submission settles. Neither
        # the first gap nor a later book showing d replaces d's reply.
        settled = ForecastFixture(scenario)
        settled.run(scenario)
        self.assertEqual(host.journal, [r for r in settled.journal if r["batch"] <= 27])
        journal, replies = {}, {}
        for batch, queue, key in ((24, 1, "a"), (24, 2, "b"), (27, 1, "c"), (27, 2, "d")):
            writer = row(host.trace, batch, queue)["deploy"]
            journal[writer] = ["CheckRow", ticket, key]
            if key != "d":
                replies[writer] = receipt(host.trace, batch, queue)
        late = row(host.trace, 27, 2)["deploy"]
        options = dict(run=RUN, strategy="BothWaiting")
        _, early = row_quote.transition(live, "runner", ["RowPlan", ticket], "peek", one_pass=True, **options)
        plan = receipt(settled.trace, 28)

        def audit(reply):
            return row_strategy.checkpoint(reply, reply["details"][0], ticket=ticket, program=program,
                                           journal=journal, replies=replies, **options)

        for read, gap in ((early, "d"), (plan, "e")):
            self.assertEqual(read["details"][-1], [gap])
            self.assertEqual(audit(read), dict(step=["Suggest", ticket, [gap]], missing=[late], commands=[]))
        replies[late] = receipt(settled.trace, 27, 2)
        self.assertEqual(audit(plan)["commands"], [["CheckRow", ticket, "e"]])
        self.assertEqual(receipt(settled.trace, 42)["details"][3][0][6], ["Agreed", late])


class CoverageScheduleTests(TestCase):
    def test_a_second_interruption_prices_six_gaps_on_the_same_installation(self):
        for scenario, name in activation_race.COVERAGE_SCENARIOS.items():
            control = ForecastFixture("Quote" + name)
            original = control.run("Quote" + name)
            pair = name == "BothWaiting"
            end = 40 if pair else 42
            for reverse in (False, True):
                host = ForecastFixture(scenario, reverse=reverse)
                result = host.run(scenario)
                self.assertEqual(host.replay(result, host.trace), result)
                self.assertEqual((host.batch, result["observations"]), (end + 5, 51))
                self.assertEqual([r for r in host.trace if r["batch"] <= 26],
                                 [r for r in control.trace if r["batch"] <= 26])
                self.assertEqual(result["quote"], original["quote"])
                self.assertEqual(result["coverage_quote"], dict(
                    checks=[2 if pair else 1, 6], batches=[5, end - 27], commands=[],
                    phlo=[648555, 1571695] if pair else [538489, 1672824]))
                self.assertEqual(result["lessons"][:2], original["lessons"][:2])
                self.assertEqual(result["after"], original["after"])
                stopped, quote, fresh = (receipt(host.trace, b) for b in (26, 27, 28))
                self.assertEqual([r["kind"] for r in (stopped, quote, fresh)], ["RowPlan", "RowQuote", "RowPlan"])
                for b, reply in enumerate((stopped, quote, fresh), 26):
                    self.assertEqual(reply["details"][0], row(host.trace, b)["deploy"])
                    self.assertEqual(reply["details"][1:3], stopped["details"][1:3])
                ticket, _, _, book, seal = fresh["details"][2]
                self.assertEqual((ticket, set(book), seal), (row(host.trace, 23)["deploy"], set("ab"), []))
                self.assertEqual(fresh["details"][-1], list("cd" if pair else "c"))
                with self.assertRaisesRegex(ValueError, "expected strategy read"):
                    row_worker.resume(quote, quote["details"][0], row_cells.scope(RUN), ticket, name)
                final = receipt(host.trace, end)["details"][2]
                self.assertEqual(final[-1], ["Covered", row(host.trace, end - 1)["deploy"]])
                self.assertEqual(result["lessons"][2], dict(original["lessons"][2], seal=final[-1][1]))
                for queue, key in enumerate("ab", 1):
                    self.assertEqual(final[3][key], [row(host.trace, 24, queue)["deploy"], ["Agreed"]])

    def test_unanimous_wrong_writers_or_a_reused_quote_cannot_start_the_group(self):
        for scenario in activation_race.COVERAGE_SCENARIOS:
            host = ForecastFixture(scenario)
            result = host.run(scenario)
            for change in ("writers", "price", "old quote", "old plan"):
                changed = deepcopy(host.trace)
                for batch in (26, 27, 28):
                    for view in row(changed, batch)["views"].values():
                        details = view["receipts"][0]["details"]
                        if change == "writers":
                            book = details[2][3]
                            book["a"], book["b"] = book["b"], book["a"]
                        elif change == "price" and batch == 27:
                            details[-1][1] -= 1
                        elif change == "old quote" and batch == 27:
                            view["receipts"] = [receipt(host.trace, 16)]
                        elif change == "old plan" and batch == 28:
                            view["receipts"] = [receipt(host.trace, 26)]
                with self.subTest(scenario=scenario, change=change), self.assertRaises(ValueError):
                    host.replay(result, changed)

    def test_the_new_plan_and_every_member_of_the_first_group_must_settle(self):
        for scenario, name in activation_race.COVERAGE_SCENARIOS.items():
            stops = [(27, 1), (28, 1), (29, 1)]
            if name == "BothWaiting":
                stops.append((29, 2))
            for stop, missing in stops:
                host = ForecastFixture(scenario, reverse=True)

                def submit(requests):
                    return host.submit(requests, pending_queue=missing if host.batch + 1 == stop else None)

                with self.assertRaisesRegex(ValueError, "PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, scenario, submit)
                self.assertEqual(host.batch, stop)
                with TemporaryDirectory() as tmp:
                    host.save(Path(tmp), host.trace, scenario=scenario, refused="pending")
                    report = activation_replay.diagnose(Path(tmp))
                self.assertEqual(report["last_complete_batch"], stop - 1)
                self.assertNotIn("lessons", report)
                if len(report["queues"]) == 2:
                    self.assertEqual(report["queues"][2 - missing]["writer"], row(host.trace, 29, 3 - missing)["deploy"])
