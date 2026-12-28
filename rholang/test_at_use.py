"""An independent Augment prediction and synthetic four-reader evidence for AtUse."""
from copy import deepcopy
from itertools import count
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import activation_race as race, activation_replay, at_use, compare_worker, evidence, learn_probe, learn_worker
from . import mm2, recover_probe, trial_collection
from .test_activation_race import RUN, URI
from .test_trial_check import CheckedFixture, receipt, row


class UseFixture(CheckedFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == at_use.install(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        facts, active, _ = self.state
        reply = super().reply(request, deploy)
        if reply["kind"] == "Note" and facts[4][2] == "Open":
            (ticket, goal, program, mode), = active
            assert goal == "Open" and mode == "Augment"
            # Predict from the state before Note. The Rholang instead
            # recovers that input from the accepted successor's history.
            predicted = learn_worker.predict(facts[3][1], program, goal)
            observed = reply["state"][0][3][1][1][2]
            comparison = "Equal" if predicted == observed else "Different"
            reply["details"] = [ticket, facts[4][1], deploy, predicted, observed, comparison]
        return reply


class AtUseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = UseFixture()
        cls.result = cls.fixture.run("AtUse")
        cls.trace = cls.fixture.trace

    def test_only_the_authenticated_entry_changes(self):
        original = trial_collection.install(RUN, evidence.KEYS, checked=True)
        term = at_use.install(RUN, evidence.KEYS)
        start = "for (@actor <- role) {"
        self.assertEqual(term.split(start)[0], original.split(start)[0])
        wrapper = "\n".join(line.split("//")[0] for line in term.split(start)[1].splitlines())
        self.assertNotRegex(wrapper, r"\b(cell|book|govern|admit|publish|rewrite)\b")
        self.assertIn('["helper", ["Result", number, "Open", _]]', wrapper)
        self.assertIn('["Did", "Open", value], earlier', wrapper)
        self.assertIn('selectRows!(program, "Open", earlier, {}, [], *calculated)', wrapper)
        self.assertIn("prediction == value", wrapper)
        self.assertNotIn(json.dumps(race.OPEN_ANSWER), wrapper)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="TrialCheck"), self.trace)

    def test_an_earlier_service_change_stops_before_activation(self):
        fixture = UseFixture()
        ledger = learn_probe.Ledger()
        pages = ledger.pages

        def read(size):
            if fixture.batch == 28:  # Inspect following authorization
                ledger.update("A", "Delivered", "Now")
            return pages(size)

        with patch.object(ledger, "pages", read), patch.object(learn_probe, "Ledger", return_value=ledger):
            with self.assertRaisesRegex(ValueError, "before Augment"):
                fixture.run("AtUse")
        self.assertEqual(fixture.batch, 28)
        self.assertEqual(fixture.state[1], [])
        self.assertEqual(fixture.state[2][4], [row(fixture.trace, 27)["deploy"], "Augment"])

    def test_outstanding_tool_keeps_the_act_history_until_one_matching_result(self):
        ticket = row(self.trace, 20)["deploy"]
        for act, note in ((33, 34), (40, 41), (47, 50)):
            state = receipt(self.trace, act)["state"]
            facts, active, _ = state
            number = facts[4][1]
            answer = receipt(self.trace, note)["details"][4]
            result = ["Result", number, "Open", answer]
            # Include a real report and approval from this installation.
            signals = [
                ["Event", "new"], ["Step"], ["Inspect"], ["Retire", ticket],
                ["Propose", ticket, "Attention", [["Attention", [["Due", "Now"]]]]],
                ["Report", receipt(self.trace, 20)["state"], receipt(self.trace, 26)["state"][2][3]],
                ["Decide", ticket, "Keep"], ["Activate", row(self.trace, 27)["deploy"], evidence.BUILD, race.ROWS],
                ["Answer", number, ["Wants", "Open"]], ["Answer", number, ["Says", "new"]],
                ["Answer", number, ["Rests"]], ["Result", ["Zero"], "Open", answer],
                ["Result", number, "ledger", ["Row", "A", "Delivered", "Now"]], result,
            ]
            for actor in evidence.KEYS:
                for signal in signals:
                    if actor == "helper" and signal == result:
                        continue
                    with self.subTest(act=act, actor=actor, signal=signal[0]):
                        self.assertEqual(evidence.transition(state, actor, signal, "other"),
                                         ("Ignored", state, ["Quiet"], []))
            kind, after, _, _ = evidence.transition(state, "helper", result, "winner")
            self.assertEqual(kind, "Note")
            self.assertEqual(after, receipt(self.trace, note)["state"])
            self.assertEqual(after[0][3][1], ["Add", ["Did", "Open", answer], facts[3][1]])
            self.assertEqual(after[1:], [active, []])
            for actor, signal in (("agent", ["Inspect"]), ("helper", ["Result", number, "Open", ["Ids", []]])):
                self.assertEqual(evidence.transition(after, actor, signal, "late"),
                                 ("Ignored", after, ["Quiet"], []))

    def test_result_wins_even_when_order_alone_changed(self):
        trace = self.trace
        self.assertEqual(self.fixture.replay(self.result, trace), self.result)
        self.assertEqual(self.result["observations"], 54)
        self.assertEqual(self.result["offers"], {"AskModel": 12, "RunTool": 6})
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=1, Adopted=1, Kept=0))
        ticket = row(trace, 20)["deploy"]
        self.assertEqual(receipt(trace, 29)["state"][1], [[ticket, "Open", race.OPEN, "Augment"]])
        self.assertEqual(receipt(trace, 30)["details"][1], [])
        for index, (act, note, ask, ids, verdict) in enumerate((
            (33, 34, 35, ["B", "A"], "Equal"),
            (40, 41, 42, ["A", "B"], "Different"),
            (47, 50, 52, ["B"], "Different"),
        )):
            prediction = receipt(trace, act)
            self.assertEqual(prediction["details"], race.OPEN_ANSWER)
            number = prediction["effect"][1]
            result = ["Ids", ids]
            details = [ticket, number, row(trace, note)["deploy"], race.OPEN_ANSWER, result, verdict]
            self.assertEqual(receipt(trace, note)["details"], details)
            self.assertEqual(self.result["comparisons"][index], details)
            self.assertEqual(receipt(trace, ask)["effect"][2][1], ["Did", "Open", result])
            self.assertEqual(receipt(trace, ask + 1)["state"], receipt(trace, ask + 2)["state"])
        for batch, prior in [(48, 47), (49, 47), (51, 50)]:
            refused = receipt(trace, batch)
            self.assertEqual((refused["kind"], refused["details"]), ("Ignored", []))
            self.assertEqual(refused["state"], receipt(trace, prior)["state"])
        history = receipt(trace, 54)["state"][0][3][1]
        self.assertEqual(list(learn_worker.latest_rows(history)), ["C", "B", "A"])
        self.assertEqual(learn_worker.predict(history, race.OPEN, "Open"), race.OPEN_ANSWER)

    def test_naming_the_open_ticket_is_not_enough_to_recover_the_program(self):
        action = recover_probe.disposable(receipt(self.trace, 54))
        header = ["Propose", row(self.trace, 20)["deploy"], "Attention"]
        self.assertEqual(action[:3], header)
        child = mm2.compile_program(action[3])[len(race.OPEN):]
        for program in (None, child, race.OPEN[::-1] + child, race.OPEN, race.OPEN + race.OPEN[:1]):
            draft = header if program is None else [*header, mm2.source(program)]
            with self.subTest(program=program), patch.object(recover_probe, "disposable", return_value=draft):
                with self.assertRaises(ValueError):
                    self.fixture.replay(self.result, self.trace)

    def test_identical_open_receipts_can_hide_different_attention_answers(self):
        class OtherLedger(learn_probe.Ledger):
            def update(self, key, status, due):
                # Substitute two outside events for delivery after Act at 47.
                if (key, status) == ("A", "Delivered"):
                    super().update("B", "Waiting", "Now")
                    status = "Superseded"
                return super().update(key, status, due)

        original, other = learn_probe.Ledger(), OtherLedger()
        for ledger in (original, other):
            fixture = UseFixture()
            with patch.object(learn_probe, "Ledger", return_value=ledger):
                self.assertEqual(fixture.run("AtUse"), self.result)
            self.assertEqual(fixture.trace, self.trace)
            self.assertEqual(fixture.journal, self.fixture.journal)
        self.assertEqual(original.answer("Attention"), ["Ids", []])
        self.assertEqual(other.answer("Attention"), ["Ids", ["B"]])

        # Continue from Inspect alone. The same child can pass the installed
        # examples, but neither service now matches the historical ledger.
        state = receipt(self.trace, 54)["state"]
        ids = count()

        def issue(actor, signal):
            nonlocal state
            deploy = f"draft.{next(ids)}"
            kind, state, effect, details = evidence.transition(state, actor, signal, deploy)
            return dict(run=RUN, kind=kind, state=state, effect=effect, details=details), deploy

        review, drafts = learn_probe.propose(issue, state[1], "Attention")
        self.assertEqual(drafts[0]["report"], ["Witness", "b", "Active", "Later", "No", "Yes"])
        view, read = issue("agent", ["Inspect"])
        self.assertEqual(view["state"][:2], receipt(self.trace, 54)["state"][:2])
        job = dict(run=RUN, deploy=read, ticket=review[2][0], receipt=view, attest=True)
        unchanged = learn_probe.Ledger()
        for entry in race.ROWS:
            unchanged.update(*entry)
        report = compare_worker.compare(**job, pages=unchanged.pages(1))["signal"]
        self.assertEqual(report[2][4], ["Ids", ["A"]])
        for ledger in (original, other):
            with self.assertRaisesRegex(ValueError, "history disagree"):
                compare_worker.compare(**job, pages=ledger.pages(1))

    def test_same_comparison_different_decisions_after_an_unseen_delivery(self):
        # Replace has no external request window. For this control let
        # the service change after activation but before any mode is used.
        compared = receipt(self.trace, 26)["state"]
        ticket = row(self.trace, 20)["deploy"]
        proof = row(self.trace, 26)["deploy"]
        turns = {}
        for mode in ("Keep", "Augment", "Replace"):
            decision = ["Decide", ticket, mode]
            if mode != "Keep":
                decision.extend([proof, race.OPEN])
            kind, state, _, _ = evidence.transition(compared, "owner", decision, "choice")
            if mode == "Keep":
                self.assertEqual(kind, "Kept")
            else:
                self.assertEqual(kind, "Authorized")
                activate = ["Activate", "choice", evidence.BUILD, race.ROWS]
                kind, state, _, _ = evidence.transition(state, "runner", activate, "use")
                self.assertEqual(kind, "Adopted")

            def issue(actor, signal):
                nonlocal state
                kind, state, effect, details = evidence.transition(state, actor, signal, "copy")
                return dict(kind=kind, state=state, effect=effect, details=details), "copy"

            ledger = learn_probe.Ledger()
            for entry in race.ROWS:
                ledger.update(*entry)
            ledger.update("A", "Delivered", "Now")
            final, turn = learn_probe.turn(issue, ledger, "Open", "delivered")
            self.assertEqual(final[0][1], ["Turn", ["Rest"]])
            self.assertEqual(turn["invoked"], mode != "Replace")
            self.assertEqual(turn["result"], race.OPEN_ANSWER if mode == "Replace" else ["Ids", ["B"]])
            self.assertEqual(turn["evidence"], [] if mode == "Keep" else race.OPEN_ANSWER)
            turns[mode] = (final[0], turn["prompts"])
        self.assertEqual(turns["Keep"], turns["Augment"])
        self.assertNotEqual(turns["Keep"][0], turns["Replace"][0])
        self.assertNotEqual(turns["Keep"][1][-1], turns["Replace"][1][-1])

    def test_four_agreeing_views_cannot_relabel_a_prediction_or_a_result(self):
        for batch, path, value in (
            (33, ["details"], []), (40, ["details"], ["Ids", ["A", "B"]]),
            (41, ["details", 5], "Equal"), (48, ["details"], ["Different"]),
            (49, ["kind"], "Note"), (50, ["details", 0], row(self.trace, 27)["deploy"]),
            (50, ["details", 1], receipt(self.trace, 41)["details"][1]),
            (50, ["details", 2], row(self.trace, 47)["deploy"]),
            (50, ["details", 3], ["Ids", ["B"]]), (50, ["details", 4], race.OPEN_ANSWER),
            (50, ["state", 0, 3, 1, 1, 2], race.OPEN_ANSWER),
            (51, ["details"], receipt(self.trace, 50)["details"]),
            (52, ["effect", 2, 1, 2], race.OPEN_ANSWER), (54, ["state", 1, 0, 3], "Replace"),
        ):
            altered = deepcopy(self.trace)
            for view in row(altered, batch)["views"].values():
                target = view["receipts"][0]
                for field in path[:-1]:
                    target = target[field]
                target[path[-1]] = value
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                self.fixture.replay(self.result, altered)

    def test_missing_result_stops_with_one_adoption_and_no_inferred_answer(self):
        for batch in (34, 41, 50):
            fixture = UseFixture()

            def submit(requests):
                return fixture.submit(requests, pending_queue=1 if fixture.batch + 1 == batch else None)

            with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                race.exercise(RUN, evidence.KEYS, "AtUse", submit)
            self.assertEqual(fixture.state[0][4][0], "Tool")
            with TemporaryDirectory() as tmp:
                fixture.save(Path(tmp), fixture.trace, scenario="AtUse", refused="pending")
                stopped = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stopped["last_complete_batch"], batch - 1)
            self.assertEqual(stopped["prefix_receipts"]["Adopted"], 1)
            self.assertNotIn("receipt_kind", stopped["queues"][0])
        missing = deepcopy(self.trace)
        for view in row(missing, 50)["views"].values():
            view["receipts"] = []
        with self.assertRaisesRegex(ValueError, "exactly one receipt"):
            self.fixture.replay(self.result, missing)
