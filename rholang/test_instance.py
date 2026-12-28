"""A fresh worker, a settled profile and an MM2 rule that can come and go."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, evidence, gslt, instance, instance_worker, learn_probe, search, trial_collection
from .test_activation_race import RUN, URI
from .test_trial_check import CheckedFixture


CUSTOM = "I am Rowan. I use they and them."


class InstanceFixture(CheckedFixture):
    """Keep the instance data independent of the worker and of the mutable lesson state."""

    def __init__(self, installation, context):
        super().__init__()
        self.saved = ["Profile", installation, context]
        self.batch = 1

    def issue(self, role, signal):
        self.batch += 1
        deploy = f"request.{self.batch}"
        request = dict(role=role, term=gslt.Call(signal).term(RUN, URI))
        if signal == ["ReadProfile"]:
            if role != "agent":
                return dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]), deploy
            return dict(run=RUN, kind="Profile", effect=["Quiet"], details=[deploy, deepcopy(self.saved)]), deploy
        reply = super().reply(request, deploy)
        if reply["kind"] == "Ask":
            _, number, history = reply["effect"]
            reply["effect"] = ["AskModel", number, ["Context", deepcopy(self.saved), history]]
        return reply, deploy


def replacement(reply, read, installation, *, prompts=False, pending=False):
    # Supply just a verified read and its identities, with no earlier worker files.
    program = Path(instance_worker.__file__).resolve()
    with TemporaryDirectory() as directory:
        args = ["--pending"] if pending else ["--prompts"] if prompts else []
        result = subprocess.run([sys.executable, "-IBS", str(program), *args],
                                cwd=directory, env={}, input=json.dumps([reply, read, RUN, installation]),
                                capture_output=True, text=True, timeout=10, check=True)
        return json.loads(result.stdout)


class InstanceTests(unittest.TestCase):
    def test_one_profile_and_only_peeks_outside_the_ordinary_route(self):
        base = trial_collection.install(RUN, evidence.KEYS, checked=True)
        default = instance.install(RUN, evidence.KEYS)
        custom = instance.install(RUN, evidence.KEYS, context=CUSTOM)
        self.assertEqual(default.count(instance.DEFAULT_CONTEXT), 1)
        self.assertEqual(default.replace(instance.DEFAULT_CONTEXT, CUSTOM), custom)
        self.assertIn('profile!(["Profile", *installed.toString(), "' + CUSTOM + '"])', custom)
        self.assertEqual(custom.count("profile!("), 1)
        self.assertEqual(custom.count("<<- profile"), 2)
        self.assertNotIn(" <- profile", custom)
        self.assertIn('receipt.set("effect", ["AskModel", number, ["Context", saved, history]])', custom)
        self.assertNotIn("RUN_ID", custom)
        read = custom.split("contract request(")[1].split('["agent", ["Step"]]')[0]
        self.assertIn('["agent", ["ReadProfile"]]', read)
        self.assertIn('"details": [identity, saved]', read)
        self.assertNotRegex(read, "book|cell!|<- cell|route!")
        self.assertIn("request!(actor, signal, *actual.toString(), *reply)", custom)
        # The live cell, comparison book and gate on authorized activation stay intact.
        prefix = custom.split("    // One installation")[0]
        self.assertEqual(prefix.replace("changeBook, profile, request in {", "changeBook in {"),
                         base.split("    contract entry(")[0])
        for bad in ("", "  ", None, [], 'bad"text', "line\nbreak", "bad\\text"):
            with self.subTest(text=bad), self.assertRaises(ValueError):
                instance.install(RUN, evidence.KEYS, context=bad)

    def test_default_and_customized_workers_keep_the_profile_across_tool_rollback(self):
        for text in (instance.DEFAULT_CONTEXT, CUSTOM):
            with self.subTest(text=text):
                self.check_lesson(text)

    def check_lesson(self, text):
        installation = "installed"
        fixture = InstanceFixture(installation, text)
        ledger = learn_probe.Ledger()

        def expect(role, signal, kind):
            reply, deploy = fixture.issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        def restart():
            profile = replacement(*expect("agent", ["ReadProfile"], "Profile"), installation)
            self.assertEqual(profile, ["Profile", installation, text])
            return profile

        def issue(role, signal):
            before = fixture.state
            reply, deploy = fixture.issue(role, signal)
            if reply["kind"] == "Ask":
                reply = instance.check_ask(reply, RUN, before, profile)
            return reply, deploy

        profile = restart()
        state = fixture.state
        for row in race.ROWS:
            state, _ = race.checked_turn(issue, ledger, row, row[0], state)
        review, ticket = expect("agent", ["Propose", "genesis", "Open", race.OPEN], "Reviewed")
        snapshot = review["state"]
        search.trials(expect, snapshot, race.OPEN_ANSWER, linked=False, checked=True)
        profile = restart()
        report = race.comparison(RUN, ledger, inspect, snapshot)
        _, activation = race.authorize(expect, inspect, snapshot, report)
        adopted, _ = expect("runner", activation, "Adopted")
        profile = restart()
        used, local = race.checked_turn(issue, ledger, "Open", "local", adopted["state"])
        self.assertFalse(local["invoked"])
        self.assertEqual(local["result"], race.OPEN_ANSWER)
        retired, _ = expect("owner", ["Retire", ticket], "Retired")
        self.assertEqual(retired["state"], [used[0], [], []])
        profile = restart()
        final, external = race.checked_turn(issue, ledger, "Open", "external", retired["state"])
        self.assertTrue(external["invoked"])
        self.assertEqual(external["result"], race.OPEN_ANSWER)
        self.assertNotIn(text, json.dumps(final))
        restart()

    def test_recovery_never_substitutes_the_local_default_for_missing_or_unrelated_data(self):
        fixture = InstanceFixture("original", CUSTOM)
        view, read = fixture.issue("agent", ["ReadProfile"])
        for changes in (dict(run="other"), dict(kind="Ignored"), dict(effect=["AskModel"]),
                        dict(details=["old", fixture.saved]), dict(details=[read, ["Profile", "other", CUSTOM]]),
                        dict(details=[read, ["Profile", "original", ""]]), dict(details=[read]), dict(state=[])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                instance_worker.recover(dict(view, **changes), read, RUN, "original")
        for bad_read in ("", "original"):
            with self.assertRaises(ValueError):
                instance_worker.recover(dict(view, details=[bad_read, *view["details"][1:]]),
                                        bad_read, RUN, "original")
        del view["details"]
        with self.assertRaises(ValueError):
            instance_worker.recover(view, read, RUN, "original")

    def test_read_with_a_pending_question_or_tool_has_no_effect(self):
        fixture = InstanceFixture("original", CUSTOM)
        fixture.issue("agent", ["Event", "count"])
        ask, _ = fixture.issue("agent", ["Step"])
        number = ask["effect"][1]
        for kind, answer in (("Act", ["Answer", number, ["Wants", "count"]]),
                             ("Note", ["Result", number, "count", ["Count", "0"]])):
            pending = deepcopy(fixture.state)
            busy, _ = fixture.issue("agent", ["Inspect"])
            self.assertEqual(busy["kind"], "Ignored")
            for _ in range(2):
                saved = replacement(*fixture.issue("agent", ["ReadProfile"]), "original")
                self.assertEqual(saved, ask["effect"][2][1])
                self.assertEqual(fixture.state, pending)
            accepted, _ = fixture.issue("helper", answer)
            self.assertEqual(accepted["kind"], kind)
            duplicate, _ = fixture.issue("helper", answer)
            self.assertEqual(duplicate["kind"], "Ignored")

    def test_history_cannot_supply_the_profile_or_replace_the_pending_question(self):
        fixture = InstanceFixture("original", CUSTOM)
        profile = instance_worker.recover(*fixture.issue("agent", ["ReadProfile"]), RUN, "original")
        for role in ("owner", "runner", "helper"):
            reply, _ = fixture.issue(role, ["ReadProfile"])
            self.assertEqual(reply, dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[]))
        fixture.issue("agent", ["Event", ["Profile", "original", "different"]])
        before = fixture.state
        reply, _ = fixture.issue("agent", ["Step"])
        self.assertEqual(instance.check_ask(reply, RUN, before, profile)["effect"][2], before[0][3][1])
        for path, value in (((1,), ["Next", ["Zero"]]), ((2, 1, 1), "other"),
                            ((2, 1, 2), instance.DEFAULT_CONTEXT), ((2, 2), ["Nil"])):
            altered = deepcopy(reply)
            target = altered["effect"]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                instance.check_ask(altered, RUN, before, profile)
