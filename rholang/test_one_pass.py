"""The new reader changes only the private work of a RowPlan."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from . import activation_race, evidence, one_pass, row_cells, row_strategy
from .row_race import ACTIVE, CORRECT
from .test_activation_race import RUN
from .test_forecast_race import ForecastFixture
from .test_row_bounds import begin
from .test_row_remaining import abstract_book
from .test_trial_check import receipt, row


def read(live, strategy="BothWaiting", role="runner", ticket="draft"):
    return one_pass.transition((live, []), role, ["RowPlan", ticket], "read", run=RUN, strategy=strategy)[1]


class OnePassTests(TestCase):
    def test_only_the_plan_combines_gathering_and_prefix_selection(self):
        for strategy in row_cells.STRATEGIES:
            control = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=strategy, bounds=True)
            term = row_cells.install(RUN, evidence.KEYS, "RowCells", strategy=strategy, bounds=True, one_pass=True)
            self.assertNotIn("planParts", control)
            self.assertNotRegex(term, r"ROW_|_PARTS|_PK")
            plan = term.split("contract planParts(")[1].split("contract rowEvidence(")[0]
            slots = " & ".join(f"_, @part{i} <<- slot{k}" for i, k in enumerate("ABCDEFGH"))
            self.assertIn(f"for (_, _, @progress <<- cell & {slots})", plan)
            self.assertEqual(plan.count(" <<- cell"), 1)
            self.assertNotRegex(plan, r"snapshot!|gather!|lesson!|govern!|cell!|slot[A-H]!| <- slot|evaluateRow!")
            self.assertIn('if (actor == "runner")', plan)
            self.assertIn('if (ref == ticket)', plan)
            self.assertIn('key == "c" and not book.contains("d")', plan)
            self.assertIn(f'out!("RowPlan", [identity, "{strategy}", [ticket, scope, program, book, seal], keys])', plan)
            # Sealing and retirement retain the original contracts.
            for name in ("lesson", "gather", "govern", "decideRows"):
                start = f"contract {name}("
                self.assertEqual(term.split(start)[1].split("\n  } |")[0],
                                 control.split(start)[1].split("\n  } |")[0])
            self.assertEqual(term.split("contract rowEvidence(")[1], control.split("contract rowEvidence(")[1])
        with self.assertRaises(ValueError):
            row_cells.install(RUN, evidence.KEYS, "RowCells", strategy="FirstGap", one_pass=True)

    def test_all_gap_agreement_and_discrepancy_patterns_keep_the_whole_book(self):
        base = ["draft", row_cells.scope(RUN), ACTIVE]
        for statuses in product((True, False, None), repeat=8):
            book = abstract_book(dict(zip(row_cells.ORDER, statuses, strict=True)))
            live = [*base, book, []]
            for name in row_cells.STRATEGIES:
                _, control = row_strategy.transition(live, "runner", ["RowPlan", "draft"], "read",
                                                     run=RUN, strategy=name)
                self.assertEqual(read(live, name), control, (name, statuses))

    def test_d_after_a_gap_and_faults_after_a_witness(self):
        gap, _ = begin([], "draft", ACTIVE, "abd")
        self.assertEqual(read(gap)["details"][2:], [gap, ["c"]])
        ignored = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        for bad in (read([]), read(gap, role="helper"), read(gap, ticket="retired")):
            self.assertEqual(bad, ignored)
        for keys in ("abd", "abcd"):
            live, _ = begin([], "draft", ACTIVE, keys)
            for entry in ([], ["", ["Agreed"]], ["w", ["Unknown"]], live[3]["d"]):
                # A witness for d is not a valid result in slot h.
                live[3]["h"] = entry
                before = deepcopy(live)
                self.assertEqual(read(live), ignored)
                self.assertEqual(live, before)
        self.assertIsNone(one_pass.assemble([{}] * 7 + [{"g": ["w", ["Agreed"]]}], [], "FirstGap"))
        gap[3]["unknown"] = ["w", ["Agreed"]]
        with self.assertRaisesRegex(ValueError, "unassigned"):
            read(gap)

    def test_the_same_seven_rows_do_not_settle_an_outstanding_h(self):
        state = begin([], "draft", CORRECT, "abcdefg")
        journal = {"draft" + k: ["CheckRow", "draft", k] for k in "abcdefg"}
        replies = {writer: dict(run=RUN, effect=["Quiet"], kind="Checked",
                                details=["draft", key, state[0][3][key]])
                   for writer, (_, _, key) in journal.items()}

        def audit():
            return row_strategy.checkpoint(read(state[0]), "read", run=RUN, ticket="draft", program=CORRECT,
                                           strategy="BothWaiting", journal=journal, replies=replies)

        journal["h"], = audit()["commands"]
        self.assertEqual(audit()["commands"], [])
        state, result = one_pass.transition(state, "runner", journal["h"], "h", run=RUN, strategy="BothWaiting")
        self.assertEqual(audit(), dict(step=["SealRows", "draft"], missing=["h"], commands=[]))
        replies["h"] = result
        self.assertEqual(audit()["commands"], [["SealRows", "draft"]])

    def test_both_orders_preserve_every_receipt_but_replay_requires_the_new_reader(self):
        for scenario, name in activation_race.ONE_PASS_SCENARIOS.items():
            control = ForecastFixture("Bounds" + name)
            expected = control.run("Bounds" + name)
            for reverse in (False, True):
                host = ForecastFixture(scenario, reverse=reverse)
                result = host.run(scenario)
                self.assertEqual(result, dict(expected, scenario=scenario))
                self.assertEqual(host.trace[1:], control.trace[1:])
                self.assertEqual(host.replay(result, host.trace), result)
                with self.assertRaisesRegex(ValueError, "signed term"):
                    host.replay(result, control.trace)

                start = 41 if name == "FirstGap" else 37
                self.assertEqual(receipt(host.trace, start)["details"][-1], ["h"])
                # The verdict and suggestions still look right. Even four
                # agreeing readers cannot substitute a different h writer.
                for batch in (start + 2, start + 4):
                    damaged = deepcopy(host.trace)
                    for view in row(damaged, batch)["views"].values():
                        view["receipts"][0]["details"][2][3]["h"][0] = row(host.trace, 14)["deploy"]
                    with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                        host.replay(result, damaged)
