"""Exercise the prompt experiment with synthetic observations. No helper dispatch."""
from copy import deepcopy
import unittest

from . import activation_race as race, evidence, gslt, instance, instance_worker, learn_probe, search
from .test_activation_race import RUN, URI
from .test_instance import CUSTOM, InstanceFixture, replacement


INSTALL = "installed"
TRY = ["ChangePrompt", INSTALL, "Try"]


class PromptFixture(InstanceFixture):
    """Reference for the live cell. Leave the MM2 trial copies on the ordinary six rules."""

    def __init__(self, text):
        super().__init__(INSTALL, text)
        self.prompt = ["Prompt", "1", INSTALL, instance.BASE_TEXT]
        self.question = None

    def issue(self, role, signal):
        if signal[0] not in ("ChangePrompt", "ReadPrompt"):
            reply, deploy = super().issue(role, signal)
            if reply["kind"] == "Ask":
                context = reply["effect"][2]
                context[2] = ["WithPrompt", self.prompt, context[2]]
                self.question = deploy
            if self.state[0][4][0] != "Model":
                self.question = None
            return reply, deploy

        gslt.Call(signal).term(RUN, URI)
        self.batch += 1
        deploy = f"request.{self.batch}"
        reply = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        facts, _, progress = self.state
        if role == "agent" and signal == ["ReadPrompt"]:
            pending = ["Waiting", self.question, facts[4][1], facts[3][1]] if self.question else []
            reply.update(kind="Prompt", details=[deploy, self.saved, self.prompt, pending])
        if role == "owner" and len(signal) == 3 and signal[0] == "ChangePrompt":
            prior = self.prompt
            if facts[1] == ["Turn", ["Rest"]] and not progress and signal[1] == prior[2]:
                if prior[1] == "1" and signal[2] == "Try":
                    self.prompt = ["Prompt", "2", deploy, instance.TRIAL_TEXT]
                    reply["kind"] = "Selected"
                elif prior[1] == "2" and signal[2] == "Rollback":
                    self.prompt = ["Prompt", "3", deploy, instance.BASE_TEXT]
                    reply["kind"] = "Restored"
            reply["details"] = [deploy, prior, self.prompt]
        return deepcopy(reply), deploy

    def restart(self):
        return replacement(*self.issue("agent", ["ReadPrompt"]), INSTALL, prompts=True)


class PromptTests(unittest.TestCase):
    def test_prompt_selection_shares_the_turn_cell_and_leaves_the_trial_copies_alone(self):
        original = instance.install(RUN, evidence.KEYS)
        term = instance.install(RUN, evidence.KEYS, prompts=True)
        self.assertEqual(term.count("profile!("), 1)
        self.assertEqual(term.count("<<- profile"), 3)
        self.assertEqual(term.count(" <- cell"), 2)
        self.assertEqual(term.count("cell!("), 3)  # install, finishTurn, changePrompt
        self.assertEqual(term.count("<<- cell"), 1)
        self.assertIn('["owner", ["ChangePrompt", base, action]]', term)
        self.assertIn('["agent", ["ReadPrompt"]]', term)
        self.assertIn('promptRequest!(actor, signal, *actual.toString(), *reply)', term)
        self.assertIn('cell!(facts, active, progress, selected, question)', term)
        self.assertIn('cell!(after, chosen, waiting, prompt, step)', term)
        self.assertIn('bound!(identity, ["AskModel", number, ["WithPrompt", prompt, history]])', term)
        self.assertEqual(term.count(instance.BASE_TEXT), 2)
        self.assertEqual(term.count(instance.TRIAL_TEXT), 1)
        for placeholder in ("RUN_ID", "BASE_TEXT", "TRIAL_TEXT", "PROFILE_TEXT"):
            self.assertNotIn(placeholder, term)
        for start, end in (("contract rewrite(", "new book,"), ("contract baseline(", "contract route(")):
            self.assertEqual(original.split(start)[1].split(end)[0], term.split(start)[1].split(end)[0])

    def test_recover_question_and_keep_the_learned_rule_across_prompt_rollback(self):
        for text in (instance.DEFAULT_CONTEXT, CUSTOM):
            with self.subTest(text=text):
                self.check_lesson(text)

    def check_lesson(self, text):
        fixture = PromptFixture(text)
        profile = ["Profile", INSTALL, text]
        prompt = ["Prompt", "1", INSTALL, instance.BASE_TEXT]
        ledger = learn_probe.Ledger()
        prior_questions = []

        def expect(role, signal, kind):
            reply, deploy = fixture.issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        def issue(role, signal):
            before = fixture.state
            reply, step = fixture.issue(role, signal)
            if reply["kind"] == "Ask":
                if prompt[1] == "2":
                    # Lose the worker after Step. A refused rollback, Step or
                    # stale answer must leave exactly that question to reconcile.
                    waiting = ["Waiting", step, *reply["effect"][1:]]
                    self.assertEqual(fixture.restart(), waiting)
                    prior_questions.append(reply["effect"][1])
                    for actor, command in (("owner", rollback), ("agent", ["Step"]),
                                           ("helper", ["Answer", ["Zero"], ["Rests"]])):
                        refusal, _ = expect(actor, command, "Ignored")
                        self.assertEqual(refusal["effect"], ["Quiet"])
                    self.assertEqual(fixture.restart(), waiting)
                if prompt[1] == "3":
                    # Even an answer to the final question of the old turn
                    # cannot end either question in the restored turn.
                    expect("helper", ["Answer", prior_questions[-1], ["Rests"]], "Ignored")
                    self.assertEqual(fixture.restart(), ["Waiting", step, *reply["effect"][1:]])
                reply = instance.check_ask(reply, RUN, before, profile, prompt=prompt)
            return reply, step

        self.assertEqual(fixture.restart(), ["NoQuestion", profile, prompt])
        state = fixture.state
        for row in race.ROWS:
            state, _ = race.checked_turn(issue, ledger, row, row[0], state)
        selected, writer = expect("owner", TRY, "Selected")
        prompt = ["Prompt", "2", writer, instance.TRIAL_TEXT]
        self.assertEqual(selected["details"][2], prompt)
        rollback = ["ChangePrompt", writer, "Rollback"]
        reviewed, ticket = expect("agent", ["Propose", "genesis", "Open", race.OPEN], "Reviewed")
        snapshot = reviewed["state"]
        search.trials(expect, snapshot, race.OPEN_ANSWER, linked=False, checked=True)
        expect("owner", rollback, "Ignored")
        report = race.comparison(RUN, ledger, inspect, snapshot)
        _, activation = race.authorize(expect, inspect, snapshot, report)
        expect("owner", rollback, "Ignored")
        adopted, _ = expect("runner", activation, "Adopted")
        expect("owner", rollback, "Ignored")  # practice still due
        used, local = race.checked_turn(issue, ledger, "Open", "practice", adopted["state"])
        self.assertFalse(local["invoked"])
        self.assertEqual(local["result"], race.OPEN_ANSWER)
        self.assertEqual(fixture.restart(), ["NoQuestion", profile, prompt])

        restored, deploy = expect("owner", rollback, "Restored")
        prior, prompt = prompt, ["Prompt", "3", deploy, instance.BASE_TEXT]
        self.assertEqual(restored["details"], [deploy, prior, prompt])
        for old in (TRY, rollback, ["ChangePrompt", deploy, "Try"]):
            expect("owner", old, "Ignored")
        self.assertEqual(fixture.restart(), ["NoQuestion", profile, prompt])
        self.assertEqual(replacement(*fixture.issue("agent", ["ReadProfile"]), INSTALL), profile)
        self.assertEqual(inspect()[0]["state"], used)
        self.assertEqual(used[1], [[ticket, "Open", race.OPEN, "Replace"]])
        final, again = learn_probe.turn(issue, ledger, "Open", "after")
        self.assertFalse(again["invoked"])
        self.assertEqual(again["result"], race.OPEN_ANSWER)
        self.assertEqual(final[1:], used[1:])
        self.assertEqual(again["prompts"][0][2][2], used[0][3][1])

    def test_rollback_and_input_in_either_order_pin_one_version_until_pause(self):
        for first in (True, False):
            f = PromptFixture(CUSTOM)
            _, writer = f.issue("owner", TRY)
            rollback = ["ChangePrompt", writer, "Rollback"]
            event = ["Event", ["Prompt", "3", "fake", "user"]]
            if first:
                restored, deploy = f.issue("owner", rollback)
                self.assertEqual(restored["kind"], "Restored")
                f.issue("agent", event)
                expected = ["Prompt", "3", deploy, instance.BASE_TEXT]
            else:
                f.issue("agent", event)
                self.assertEqual(f.issue("owner", rollback)[0]["kind"], "Ignored")
                expected = ["Prompt", "2", writer, instance.TRIAL_TEXT]
            ask, step = f.issue("agent", ["Step"])
            _, number, context = ask["effect"]
            self.assertEqual(context[2][1], expected)
            self.assertEqual(f.restart(), ["Waiting", step, number, context])
            for command, kind in ((["Answer", number, ["Wants", "count"]], "Act"),
                                  (["Result", number, "count", ["Count", "0"]], "Note")):
                self.assertEqual(f.issue("helper", command)[0]["kind"], kind)
                self.assertEqual(f.issue("helper", command)[0]["kind"], "Ignored")
                self.assertEqual(f.issue("owner", rollback)[0]["kind"], "Ignored")
                self.assertEqual(f.restart(), ["NoQuestion", f.saved, expected])
            next_ask, _ = f.issue("agent", ["Step"])
            self.assertEqual(next_ask["effect"][2][2][1], expected)
            self.assertEqual(f.issue("helper", ["Answer", number, ["Rests"]])[0]["kind"], "Ignored")
            f.issue("helper", ["Answer", next_ask["effect"][1], ["Rests"]])
            self.assertEqual(f.issue("owner", rollback)[0]["kind"], "Ignored" if first else "Restored")

    def test_refuse_wrong_authority_bases_and_unrelated_reads(self):
        f = PromptFixture(CUSTOM)
        for role in ("agent", "runner", "helper"):
            self.assertEqual(f.issue(role, TRY)[0]["kind"], "Ignored")
        for role in ("runner", "owner", "helper"):
            self.assertEqual(f.issue(role, ["ReadPrompt"])[0]["kind"], "Ignored")
        for base, action in (("another", "Try"), (INSTALL, "Rollback"), (INSTALL, "arbitrary")):
            self.assertEqual(f.issue("owner", ["ChangePrompt", base, action])[0]["kind"], "Ignored")
        self.assertEqual(f.restart(), ["NoQuestion", f.saved, ["Prompt", "1", INSTALL, instance.BASE_TEXT]])
        _, writer = f.issue("owner", TRY)
        f.issue("agent", ["Event", "Open"])
        f.issue("agent", ["Step"])
        view, read = f.issue("agent", ["ReadPrompt"])
        for path, value in (((0,), writer), ((1, 1), "other"), ((2, 1), "1"), ((2, 2), read),
                            ((2, 3), ""), ((3, 1), writer), ((3, 2), ["Next"]), ((3, 3), []),
                            ((3, 3, 1), ["Profile", INSTALL, CUSTOM]), ((3, 3, 2), ["Add"])):
            altered = deepcopy(view)
            target = altered["details"]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                instance_worker.recover_prompt(altered, read, RUN, INSTALL)
        for change in (dict(kind="Ask"), dict(effect=["AskModel"]), dict(run="other"), dict(details=[])):
            with self.assertRaises(ValueError):
                instance_worker.recover_prompt(dict(view, **change), read, RUN, INSTALL)
