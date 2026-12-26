"""A fresh learner must get its entire lesson from the controller."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import deploy, gslt, gslt_probe, helpers, learn, learn_worker, mm2, recover, recover_probe
from .bound import LOCAL_KEYS
from .test_learn import OPEN, ATTENTION, RULES


def inspect(state):
    kind, state, effect, details = recover.transition(state, "agent", ["Inspect"], "read")
    return dict(kind=kind, state=state, effect=effect, details=details)


class ProgressTests(unittest.TestCase):
    def test_each_witness_survives_and_guides_the_next_process(self):
        initial = [gslt.initial(), [], []]
        first = learn_worker.plan(inspect(initial))
        bad = [*first[:3], mm2.compile_program(first[3])]
        _, state, _, _ = recover.transition(initial, "agent", bad, "1")
        self.assertEqual(state[2], ["Learning", {"c": ["Waiting", "Now", "Yes"]}])
        self.assertEqual(initial[2], [])
        self.assertEqual(recover.transition(state, "agent", bad, "2")[1], state)
        self.assertNotEqual(learn_worker.plan(inspect(state)), first)
        # Lose the previous planner. Retaining only its installed rules would repeat draft one.
        self.assertEqual(learn_worker.plan(inspect([*state[:2], []])), first)
        ignored = recover.transition(state, "owner", ["Decide", "1", "Replace"], "3")
        self.assertEqual(ignored[:2], ("Ignored", state))
        busy = recover.transition(state, "agent", ["Event", "side"], "4")[1]
        self.assertEqual(busy[2], state[2])
        self.assertEqual(inspect(busy)["kind"], "Ignored")

    def test_recover_review_then_require_use_before_next_lesson(self):
        initial = [gslt.initial(), [], []]
        _, review, _, _ = recover.transition(initial, "agent", ["Propose", "genesis", "Open", OPEN], "p")
        self.assertEqual(learn_worker.plan(inspect(review)), ["Compare", "p"])
        self.assertEqual(recover.transition(review, "agent", ["Decide", "p", "Replace"], "d")[0], "Ignored")
        _, state, _, _ = recover.transition(review, "owner", ["Decide", "p", "Replace"], "d")
        self.assertEqual(learn_worker.plan(inspect(state)), ["Use", "Open", ["Ids", []]])
        premature = ["Propose", "p", "Attention", ATTENTION]
        self.assertEqual(recover.transition(state, "agent", premature, "e")[:2], ("Ignored", state))
        self.assertEqual(recover.transition(state, "owner", ["Retire", "p"], "r")[1], initial)

        def turn(state, tool):
            n = state[0][2][1]
            for role, signal in (("agent", ["Event", "input"]), ("agent", ["Step"]),
                                 ("helper", ["Answer", n, ["Wants", tool]])):
                kind, state, _, _ = recover.transition(state, role, signal, "event")
            if kind == "Act":
                _, state, _, _ = recover.transition(state, "helper", ["Result", n, tool, "ok"], "result")
            _, asked, effect, _ = recover.transition(state, "agent", ["Step"], "step")
            return recover.transition(asked, "helper", ["Answer", effect[1], ["Rests"]], "pause")[1]

        state = turn(state, "count")
        self.assertEqual(state[2], ["Practice", "Open"])
        state = turn(state, "Open")
        self.assertEqual(state[2], [])
        self.assertEqual(learn_worker.plan(inspect(state))[:3], ["Propose", "p", "Attention"])
        bad = [["Attention", [["Due", "Now"]]]]
        _, revising, _, _ = recover.transition(state, "agent", [*premature[:3], bad], "b")
        self.assertEqual(revising[2], ["Learning", {"e": ["Delivered", "Now", "No"]}])
        retired = recover.transition(revising, "owner", ["Retire", "p"], "r")[1]
        self.assertEqual(retired, [state[0], [], []])

    def test_reconstructs_the_actual_installed_program_order(self):
        active = [["parent", "Open", OPEN[::-1], "Augment"]]
        state = [gslt.initial(), active, ["Learning", {
            "b": ["Active", "Later", "No"], "c": ["Waiting", "Now", "Yes"],
            "e": ["Delivered", "Now", "No"]}]]
        proposal = learn_worker.plan(inspect(state))
        self.assertEqual(proposal[:3], ["Propose", "parent", "Attention"])
        self.assertEqual(mm2.compile_program(proposal[3]), OPEN[::-1] + ATTENTION)


class RecoveryTests(unittest.TestCase):
    def test_discard_directory_after_every_step_then_replay_without_workers(self):
        dirs = []
        run = subprocess.run

        def launch(*args, **kwargs):
            self.assertFalse(any(path.exists() for path in dirs))
            directory = Path(kwargs["cwd"])
            self.assertEqual({p.name for p in directory.iterdir()}, {"learn_worker.py", "mm2.py"})
            self.assertEqual(kwargs["env"], {})
            observation = json.loads(kwargs["input"])
            self.assertEqual(set(observation), {"kind", "run", "state", "effect", "details"})
            self.assertEqual(observation["kind"], "Observed")
            dirs.append(directory)
            return run(*args, **kwargs)

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "recovery"
            with patch.object(subprocess, "run", launch):
                result = gslt_probe.drive(path, "Replace", protocol="recover")
            self.assertEqual(len(dirs), 12)
            self.assertFalse(any(path.exists() for path in dirs))
            self.assertEqual(result["observations"], 44)
            self.assertEqual(result["installed"], RULES)
            first, second = result["lessons"]
            self.assertEqual((first["outcome"], second["outcome"]), (["Ids", ["B", "A"]], ["Ids", ["A"]]))
            self.assertEqual([len(row["drafts"]) for row in result["lessons"]], [3, 4])
            with patch.object(recover_probe, "disposable", side_effect=AssertionError("started new worker")):
                self.assertEqual(gslt_probe.verify(path), result)
            trace = path / "trace.jsonl"
            rows = helpers.read(trace)
            views = [r for r in rows[1:] if r["signal"] == ["Inspect"]]
            self.assertEqual(len(views), 12)
            self.assertEqual([r["deploy"] for r in views],
                             [r["observation"] for r in result["observations_used"]])
            # Drop the planner's answer before submission at each of the 12
            # boundaries. A new read has its own ID and the same settled state.
            for row in views:
                old = row["receipt"]
                fresh = inspect(old["state"])
                self.assertNotEqual(fresh["details"][0], old["details"][0])
                self.assertEqual(recover_probe.disposable(fresh), learn_worker.plan(old))
            views[1]["receipt"]["state"][2] = []
            trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                gslt_probe.verify(path)

    def test_keep_and_augment(self):
        with TemporaryDirectory() as tmp:
            for choice in ("Keep", "Augment"):
                result = gslt_probe.drive(Path(tmp) / choice, choice, protocol="recover")
                if choice == "Keep":
                    self.assertEqual(result["installed"], "")
                    self.assertEqual(len(result["lessons"]), 1)
                else:
                    self.assertEqual(result["installed"], RULES)
                    self.assertTrue(all(r["external_query"] for r in result["lessons"]))

    def test_retired_parent_never_regains_authority_on_identical_readoption(self):
        with TemporaryDirectory() as tmp:
            for mode in ("Augment", "Replace"):
                path = Path(tmp) / mode
                result = gslt_probe.drive(path, mode, protocol="parent")
                self.assertEqual(gslt_probe.verify(path), result)
                self.assertEqual(result["installed"], RULES)
                first, second = result["parents"]
                self.assertNotEqual(first, second)
                rows = helpers.read(path / "trace.jsonl")[1:]
                refused = [row["signal"] for row in rows if row["receipt"]["kind"] == "Ignored"]
                self.assertEqual([s[0] for s in refused],
                                 ["Decide", "Propose", "Propose", "Propose", "Decide"])
                self.assertEqual(refused[0], refused[-1])
                self.assertEqual(refused[1], refused[3])
                self.assertEqual(refused[1][1], first)
                self.assertEqual(refused[2][1], second)
                self.assertEqual(refused[1][2:], refused[2][2:])
                active = rows[-1]["receipt"]["state"][1]
                self.assertEqual(active[0][0], second)
                self.assertNotEqual(active[1][0], refused[0][1])

    def test_all_variants_render_the_same_term_across_the_adapter(self):
        run = "3" * 32
        for protocol, module in (("gslt", gslt), ("learn", learn), ("recover", recover)):
            expected = module.install(run, LOCAL_KEYS)
            request = dict(role="owner", run=run, keys=LOCAL_KEYS, event=None, expected_term=deploy.digest(expected))
            request[protocol] = True
            self.assertEqual(deploy.render(json.loads(json.dumps(request))), expected)
            self.assertNotRegex(expected, "SEED_ROW|PROTECTED_CASES|EXTENSION_|RUN_ID|BASE_RULES")
            with self.assertRaisesRegex(ValueError, "before submission"):
                deploy.render(dict(request, expected_term=deploy.digest(expected + " ")))
            call = gslt.Call(["Inspect"])
            uri = "rho:id:" + "a"*54
            term = call.term(run, uri)
            request.update(role="agent", event=dict(signal=call.signal), uri=uri, expected_term=deploy.digest(term))
            self.assertEqual(deploy.render(json.loads(json.dumps(request))), term)
