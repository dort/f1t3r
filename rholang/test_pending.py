"""A lost Act and a malformed ledger reply in the separate Pending installation."""
from copy import deepcopy
import unittest

from . import activation_race as race, compare_worker, evidence, gslt, instance, instance_worker, learn, learn_probe
from . import learn_worker, search
from .test_activation_race import RUN, URI
from .test_instance import CUSTOM, InstanceFixture, replacement
from .test_prompt import INSTALL, TRY, PromptFixture


class PendingFixture(PromptFixture):
    """Reference the Step and Act that made the offer. A refusal leaves the Tool fact in place."""

    def __init__(self, text=CUSTOM):
        super().__init__(text)
        self.writers = []

    def issue(self, role, signal):
        gslt.Call(signal).term(RUN, URI)
        facts = self.state[0]
        if signal == ["ReadPrompt"]:
            return InstanceFixture.issue(self, role, signal)
        if signal == ["ReadPending"]:
            reply, read = super().issue(role, ["ReadPrompt"])
            if role == "agent":
                reply["kind"] = "Pending"
                if self.writers:
                    reply["details"][3] = deepcopy(["Tool", self.writers, *facts[4][1:], facts[3][1]])
            return reply, read

        # Check a ledger value only if the base rule would actually consume it.
        kind, _, effect, _ = gslt.reduce(role, facts, signal)
        if kind == "Act" and not isinstance(effect[2], str):
            kind = "Ignored"
        elif kind == "Note" and signal[2] == "ledger" and not instance_worker.supported_row(signal[3]):
            kind = "InvalidRow"
        else:
            question = self.question
            reply, deploy = super().issue(role, signal)
            if reply["kind"] == "Act":
                self.writers = [question, deploy, []]
            if reply["kind"] == "Note":
                self.writers = []
            return reply, deploy

        self.batch += 1
        deploy = f"request.{self.batch}"
        if kind == "InvalidRow":
            self.writers = [*self.writers[:2], deploy]
        return dict(run=RUN, kind=kind, state=deepcopy(self.state), effect=["Quiet"],
                    details=self.writers if kind == "InvalidRow" else []), deploy

    def restart(self):
        return replacement(*self.issue("agent", ["ReadPending"]), INSTALL, pending=True)


class PendingTests(unittest.TestCase):
    def setUp(self):
        self.f = PendingFixture()

    def expect(self, role, signal, kind):
        reply, deploy = self.f.issue(role, signal)
        self.assertEqual(reply["kind"], kind)
        return reply, deploy

    def begin(self, tool):
        self.expect("agent", ["Event", tool], "Hear")
        ask, step = self.expect("agent", ["Step"], "Ask")
        _, number, context = ask["effect"]
        waiting = ["Waiting", step, number, context]
        self.assertEqual(self.f.restart(), waiting)
        self.expect("helper", ["Answer", number, ["Wants", ["ledger"]]], "Ignored")
        self.assertEqual(self.f.restart(), waiting)
        offer, act = self.expect("helper", ["Answer", number, ["Wants", tool]], "Act")
        self.assertEqual(offer["effect"], ["RunTool", number, tool])
        pending = ["WaitingTool", [step, act, []], number, tool, context]
        self.assertEqual(self.f.restart(), pending)
        return pending

    def test_step_act_and_latest_refusal_survive_until_one_matching_note(self):
        _, writer = self.expect("owner", TRY, "Selected")
        rollback = ["ChangePrompt", writer, "Rollback"]
        wait = self.begin("ledger")
        _, (step, act, _), n, tool, context = wait
        before = deepcopy(self.f.state)
        bad = ["Result", n, tool, ["Count", "3"]]
        for value in (bad[3], ["Rows", "A", "Active", "Now"], ["Row", ["A"], "Active", "Now"],
                      ["Row", "A", "Active", "Tomorrow"], ["Row", "A", "Unknown", "Now"]):
            reply, rejected = self.expect("helper", ["Result", n, tool, value], "InvalidRow")
            self.assertEqual(reply["details"], [step, act, rejected])
            self.assertEqual(reply["effect"], ["Quiet"])
            wait[1] = [step, act, rejected]
            self.assertEqual(self.f.restart(), wait)

        for role, command in (("agent", bad), ("runner", bad), ("owner", bad), ("owner", rollback),
                              ("agent", ["Step"]), ("agent", ["Event", "late"]),
                              ("helper", ["Answer", n, ["Wants", tool]]),
                              ("helper", ["Result", ["Next", n], tool, bad[3]]),
                              ("helper", ["Result", n, "count", bad[3]])):
            self.expect(role, command, "Ignored")
            self.assertEqual(self.f.restart(), wait)
        self.assertEqual(self.f.state, before)
        result = ["Result", n, tool, ["Row", "A", "Waiting", "Now"]]
        note, _ = self.expect("helper", result, "Note")
        self.assertEqual(note["state"][0][3][1], ["Add", ["Did", tool, result[3]], context[2][2]])
        self.expect("helper", result, "Ignored")
        self.expect("helper", bad, "Ignored")
        self.assertEqual(self.f.restart(), ["NoCall", self.f.saved, self.f.prompt])
        ask, next_step = self.expect("agent", ["Step"], "Ask")
        self.assertEqual(self.f.restart(), ["Waiting", next_step, *ask["effect"][1:]])
        self.assertEqual(ask["effect"][2][2][2], note["state"][0][3][1])
        self.expect("helper", ["Answer", ask["effect"][1], ["Rests"]], "Pause")
        self.expect("owner", rollback, "Restored")
        self.assertEqual(self.f.restart()[2][1], "3")

    def test_other_tools_keep_their_own_result_language_and_reject_a_previous_number(self):
        first = self.begin("count")
        result = ["Result", first[2], "count", ["Count", "3"]]
        self.expect("helper", result, "Note")
        second = self.begin("count")
        self.assertNotEqual(first[1:3], second[1:3])
        self.expect("helper", result, "Ignored")
        self.assertEqual(self.f.restart(), second)
        self.expect("helper", ["Result", second[2], *result[2:]], "Note")
        self.assertEqual(self.f.restart()[0], "NoCall")

    def test_recovered_ledger_feeds_the_comparison_and_both_open_modes(self):
        for mode in ("Replace", "Augment"):
            self.f = PendingFixture(instance.DEFAULT_CONTEXT)
            ledger = learn_probe.Ledger()

            def turn(role, signal):
                before = self.f.state
                if signal[0] == "Result" and signal[2] == "ledger":
                    self.expect(role, [*signal[:3], ["Count", "3"]], "InvalidRow")
                    self.assertEqual(self.f.restart()[0], "WaitingTool")
                reply, deploy = self.f.issue(role, signal)
                if reply["kind"] == "Ask":
                    reply = instance.check_ask(reply, RUN, before, self.f.saved, prompt=self.f.prompt)
                if signal[0] == "Answer" and signal[2] == ["Wants", "Open"]:
                    recovered = self.f.restart()
                    if mode == "Replace":
                        self.assertEqual(recovered[0], "NoCall")
                    else:
                        self.assertEqual(recovered[0], "WaitingTool")
                        self.assertEqual(recovered[1][1], deploy)
                        self.assertEqual(recovered[2:4], reply["effect"][1:])
                return reply, deploy

            def inspect():
                return self.expect("agent", ["Inspect"], "Observed")

            for values in race.ROWS:
                race.checked_turn(turn, ledger, values, values[0], self.f.state)
            review, _ = self.expect("agent", ["Propose", "genesis", "Open", race.OPEN], "Reviewed")
            snapshot = review["state"]
            search.trials(self.expect, snapshot, race.OPEN_ANSWER, linked=False, checked=True)
            report = race.comparison(RUN, ledger, inspect, snapshot)
            _, activation = race.authorize(self.expect, inspect, snapshot, report, mode=mode)
            self.expect("runner", activation, "Adopted")
            _, result = learn_probe.turn(turn, ledger, "Open", "practice")
            self.assertEqual((result["invoked"], result["result"]), (mode == "Augment", race.OPEN_ANSWER))
            self.assertEqual(self.f.restart()[0], "NoCall")

    def test_every_supported_row_and_a_newer_nonmatching_row(self):
        ledger = learn_probe.Ledger()
        program = race.OPEN + [["Attention", [["Open", "Yes"], ["Due", "Now"]]]]
        for key, status, due, *_ in [*learn.CASES, ["a", "Delivered", "Later"]]:
            wait = self.begin("ledger")
            row = ledger.update(key, status, due)
            note, _ = self.expect("helper", ["Result", wait[2], "ledger", row], "Note")
            facts = note["state"][0]
            for goal in learn.TARGETS:
                answer = ledger.answer(goal)
                self.assertEqual(learn.query(facts, program, goal), answer)
                self.assertEqual(learn_worker.predict(facts[3][1], program, goal), answer)
        self.assertEqual(ledger.answer("Attention"), ["Ids", ["c"]])

    def test_a_well_formed_row_can_still_disagree_with_the_service(self):
        ledger = learn_probe.Ledger()
        ledger.update("A", "Delivered", "Now")
        n = self.begin("ledger")[2]
        self.expect("helper", ["Result", n, "ledger", ["Count", "1"]], "InvalidRow")
        self.expect("helper", ["Result", n, "ledger", ["Row", "A", "Active", "Now"]], "Note")
        ask, _ = self.expect("agent", ["Step"], "Ask")
        self.expect("helper", ["Answer", ask["effect"][1], ["Rests"]], "Pause")
        _, ticket = self.expect("agent", ["Propose", "genesis", "Open", race.OPEN], "Reviewed")
        receipt, read = self.expect("agent", ["Inspect"], "Observed")
        with self.assertRaisesRegex(ValueError, "history disagree"):
            compare_worker.compare(run=RUN, deploy=read, ticket=ticket, receipt=receipt, pages=ledger.pages(1))

    def test_wrong_role_legacy_read_and_inconsistent_provenance(self):
        for actor in ("helper", "runner", "owner"):
            self.expect(actor, ["ReadPending"], "Ignored")
        self.expect("agent", ["ReadPrompt"], "Ignored")
        old = PromptFixture(CUSTOM)
        with self.assertRaises(ValueError):
            instance_worker.recover_pending(*old.issue("agent", ["ReadPrompt"]), RUN, INSTALL)
        self.begin("ledger")
        view, read = self.expect("agent", ["ReadPending"], "Pending")
        with self.assertRaises(ValueError):
            instance_worker.recover_prompt(view, read, RUN, INSTALL)
        _, (step, act, _), number, tool, history = view["details"][3]
        invalid = ["Add", ["Did", "ledger", ["Count", "3"]], history]
        for writers, n, name, past in (
                ([step, step, []], number, tool, history), ([read, act, []], number, tool, history),
                ([step, INSTALL, []], number, tool, history), ([step, act, act], number, tool, history),
                ([step, act, "other"], number, "Open", history), ([step, act], number, tool, history),
                ([step, act, []], [], tool, history), ([step, act, []], number, [], history),
                ([step, act, []], number, tool, invalid)):
            altered = deepcopy(view)
            altered["details"][3] = ["Tool", writers, n, name, past]
            with self.subTest(writers=writers), self.assertRaises(ValueError):
                instance_worker.recover_pending(altered, read, RUN, INSTALL)

    def test_only_the_live_path_is_extended(self):
        old = instance.install(RUN, evidence.KEYS, prompts=True)
        term = instance.install(RUN, evidence.KEYS, pending=True)
        self.assertNotIn("ReadPending", old)
        self.assertNotIn("ReadPrompt", term)
        self.assertEqual(term.count("<<- cell"), 1)
        self.assertEqual(term.count("cell!("), 3)
        self.assertEqual(term.count("checkCall!("), 1)
        self.assertIn('["agent", ["ReadPending"]]', term)
        self.assertIn('bound!([question, identity, []], effect)', term)
        self.assertIn('["Tool", question, number, tool, history]', term)
        self.assertIn('["Row", String, status, due]', term)
        self.assertIn('publish!(actor, signal, identity, facts, active, progress, *out)', term)
        self.assertEqual(term.split("contract entry(")[1], old.split("contract entry(")[1])
        for start, end in (("contract rewrite(", "new book,"), ("contract baseline(", "contract route(")):
            self.assertEqual(term.split(start)[1].split(end)[0], old.split(start)[1].split(end)[0])
