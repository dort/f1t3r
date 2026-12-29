"""F2 at the second decision. Synthetic identities and local temporary files only."""
from copy import deepcopy
from itertools import combinations, permutations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt, gslt_probe, helpers, package_worker, task_decision, task_package
from .task_package import WORKERS


def ready(state, worker):
    _, base, comparison, reports = state[2]
    return ["Ready", base, *comparison[1:3], reports[worker][1], comparison[4], state[1][2]]


def control():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "control"
        result = gslt_probe.drive(path, "Replace", protocol="task-decision")
        header, *rows = helpers.read(path / "trace.jsonl")
    actors = {key: role for role, key in evidence.KEYS.items()}
    state = task_package.initial()
    for row in rows[1:95]:
        _, state, *_ = task_package.transition(state, actors[row["signer"]], row["signal"],
                                               row["deploy"], run=header["run"])
    return header["run"], state, result["decisions"][1], actors, rows


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_id, cls.start, cls.replace, cls.actors, cls.rows = control()
        cls.scope = ["local-20", "local-84", "local-88"]

    def apply(self, state, actor, signal, writer="late"):
        gslt.Call(signal).term(self.run_id, "rho:id:" + "a" * 54)
        return task_package.transition(state, actor, signal, writer, run=self.run_id)

    def refuse(self, state, actor, signal):
        before = deepcopy(state)
        self.assertEqual(self.apply(state, actor, signal), ("Ignored", before, ["Quiet"], []))

    def report(self, state, actor, signal, writer):
        kind, after, effect, details = self.apply(state, actor, signal, writer)
        self.assertEqual((kind, effect, details), ("Reported", ["Quiet"], [actor, signal[0], writer, signal[1:5]]))
        self.assertEqual((after[:2], after[3]), (state[:2], state[3]))
        return after

    def observed(self, state):
        kind, same, effect, details = self.apply(state, "runner", ["Inspect"], "read")
        self.assertEqual(same, state)
        return dict(kind=kind, run=self.run_id, effect=effect, details=details, state=deepcopy(same[:3]))

    def verify(self, state, worker, directory):
        payload = dict(run=self.run_id, receipt=self.observed(state), read="read", worker=worker)
        result = subprocess.run([sys.executable, "-IBS", package_worker.__file__], input=json.dumps(payload),
                                cwd=directory, env={}, capture_output=True, text=True, check=True, timeout=15)
        view = json.loads(result.stdout)
        self.assertEqual(view["reports"], state[2][3])
        return view

    def test_interrupt_the_rollback_copy_then_finish_the_original_lesson(self):
        state = self.start
        parts = {"candidate": [self.run_id, self.scope, state[2][2][4]], "rollback": [self.run_id, state[1][2]]}
        with TemporaryDirectory() as tmp:
            # Worker one is absent. Two and three start with complementary files.
            for worker, part in zip(WORKERS[1:], parts, strict=True):
                root = Path(tmp) / worker
                root.mkdir()
                (root / part).write_bytes(package_worker.encode(parts[part]))
                view = self.verify(state, worker, root)
                other, = parts.keys() - {part}
                self.assertEqual((view["missing"], view["command"]), ([other], []))
            self.refuse(state, "owner", self.replace)
            for worker, part in (("three", "candidate"), ("two", "rollback")):
                root = Path(tmp) / worker
                data = package_worker.encode(parts[part])
                (root / part).write_bytes(data[:-1])
                view = self.verify(state, worker, root)
                self.assertEqual((view["missing"], view["command"]), ([part], []))
                self.refuse(state, "owner", self.replace)
                (root / part).write_bytes(data)
                cmd = self.verify(state, worker, root)["command"]
                self.assertEqual(cmd, ready(state, worker))
                state = self.report(state, worker, cmd, "by-" + worker)
                # Lose the notification. A new process must observe its own writer.
                self.assertEqual(self.verify(state, worker, root)["command"], [])
            root = Path(tmp) / "two"
            (root / "rollback").write_bytes(b"")
            lost = self.verify(state, "two", root)
            self.assertEqual(lost["command"], ["Missing", *self.scope, "by-two"])
            # Control: losing the file alone cannot change the shard.
            self.assertEqual(self.apply(state, "owner", self.replace)[0], "Adopted")
            self.assertEqual([w for w in WORKERS if (Path(tmp) / w).is_dir()
                              and not self.verify(state, w, Path(tmp) / w)["missing"]], ["three"])
            withdrawn = self.report(state, "two", lost["command"], "lost")
            self.refuse(withdrawn, "two", cmd)
            self.refuse(withdrawn, "owner", self.replace)
            (root / "rollback").write_bytes(package_worker.encode(parts["rollback"]))
            restored = self.verify(withdrawn, "two", root)["command"]
            self.assertEqual(restored[4], "lost")
            state = self.report(withdrawn, "two", restored, "repaired")
            self.refuse(state, "two", lost["command"])

            again = self.finish(state)
            # The first manifest is back, the repair text is identical,
            # but this file was checked against a different base.
            view = self.verify(again, "two", root)
            self.assertEqual((view["missing"], view["command"]), (["candidate"], []))
            self.assertEqual(view["scope"], ["local-134", "local-169", "local-173"])
            fresh = [self.run_id, view["scope"], parts["candidate"][2]]
            (root / "candidate").write_bytes(package_worker.encode(fresh))
            self.assertEqual(self.verify(again, "two", root)["command"], ready(again, "two"))

    def finish(self, state):
        # Compare every action through local use and rollback with the control.
        for i, row in enumerate(self.rows[95:], 96):
            kind, state, effect, details = self.apply(state, self.actors[row["signer"]], row["signal"], row["deploy"])
            control = row["receipt"]
            self.assertEqual((kind, effect, details), (control["kind"], control["effect"], control["details"]), i)
            if 97 <= i < 178 and "state" in control:
                self.assertEqual(state[:3], control["state"], i)
        self.assertEqual(state[1][:2], [3, "local-134"])
        self.assertEqual(state[2][2][4], self.start[2][2][4])
        self.assertEqual(state[1][2], self.start[1][2])
        self.refuse(state, "one", ready(self.start, "one"))
        self.refuse(state, "owner", ["Decide", *state[2][2][1:3], "Replace"])
        self.assertEqual(self.apply(state, "owner", self.replace), ("Recalled", state, ["Quiet"], state[3]["local-84"]))
        return state

    def test_reports_bind_both_programs_and_all_writers(self):
        state = self.start
        cmd = ready(state, "one")
        for i in range(1, len(cmd)):
            self.refuse(state, "one", [*cmd[:i], "other", *cmd[i+1:]])
        self.refuse(state, "one", cmd[:-1])
        other = deepcopy(cmd)
        other[5][3].reverse()  # Same IDs on these rows, different program.
        self.refuse(state, "one", other)
        for actor in evidence.KEYS:
            self.refuse(state, actor, cmd)
        state = self.report(state, "one", cmd, "first")
        self.refuse(state, "one", cmd)
        self.refuse(state, "one", ready(state, "one"))
        self.refuse(state, "two", ["Missing", *self.scope, "first"])
        self.refuse(state, "owner", self.replace)
        state = self.report(state, "two", cmd, "second")
        for actor in (*WORKERS, "runner", "helper", "agent"):
            self.refuse(state, actor, self.replace)
        for i in range(1, 4):
            self.refuse(state, "owner", [*self.replace[:i], "other", *self.replace[i+1:]])

    def test_each_subset_and_mode(self):
        for n in range(4):
            for workers in combinations(WORKERS, n):
                state = self.start
                for name in workers:
                    state = self.report(state, name, ready(state, name), "by-" + name)
                for mode in ("Keep", "Augment", "Replace"):
                    cmd = [*self.replace[:3], mode]
                    if n < 2 and mode != "Keep":
                        self.refuse(state, "owner", cmd)
                        continue
                    kind, after, *_ = self.apply(state, "owner", cmd, "owner")
                    self.assertEqual((kind, after[2]), ("Kept" if mode == "Keep" else "Adopted", []))
                    self.assertEqual(self.apply(after, "owner", cmd), ("Recalled", after, ["Quiet"], after[3][cmd[1]]))
                    self.refuse(after, "three", ready(state, "three"))

    def test_withdrawal_decision_and_new_input_in_all_orders(self):
        state = self.start
        for worker in WORKERS[:2]:
            state = self.report(state, worker, ready(state, worker), "by-" + worker)
        cmds = {"lost": ("two", ["Missing", *self.scope, "by-two"]),
                "adopt": ("owner", self.replace),
                "query": ("agent", ["Event", state[0][2][1], state[1][1], "query"])}
        for order in permutations(cmds):
            with self.subTest(order=order):
                after = state
                for name in order:
                    kind, after, *_ = self.apply(after, *cmds[name], name)
                    if name == "lost":
                        self.assertEqual(kind, "Reported" if order[0] == name else "Ignored")
                    if name == "adopt":
                        self.assertEqual(kind, "Adopted" if order[0] == name else "Ignored")
                    if name == "query":
                        self.assertEqual(kind, "Ignored" if order[0] == "adopt" else "Hear")
                # If adoption won, the old writer cannot start the next question.
                adopted = order[0] == "adopt"
                if adopted:
                    event = [*cmds["query"][1][:2], "adopt", "query"]
                    kind, after, *_ = self.apply(after, "agent", event, "new")
                    self.assertEqual(kind, "Hear")
                self.assertEqual(after[2], [])
                self.refuse(after, "two", ready(state, "two"))
                _, asked, offer, _ = self.apply(after, "agent", ["Step"], "ask")
                answer = ["Answer", offer[1], ["Wants", "open_tasks"]]
                kind, noted, effect, details = self.apply(asked, "helper", answer, "use")
                value = ["Ids", ["A", "C"] if adopted else ["A"]]
                self.assertEqual((kind, effect, details), ("Note", ["Quiet"], [after[1][1], value, []]))
                self.assertEqual(noted[0][3][1][1], ["Did", "open_tasks", value])
                self.refuse(noted, "helper", answer)

    def test_inspection_binds_the_comparison_and_each_worker(self):
        state = self.report(self.start, "one", ready(self.start, "one"), "first")
        state = self.report(state, "two", ready(state, "two"), "second")
        view = self.observed(state)
        for run, read in (("other", "read"), (self.run_id, "other")):
            with self.assertRaises(ValueError):
                package_worker.inspect(view, run, read)
        for index, value in ((1, "wrong"), (3, {}), (3, dict(state[2][3], one=["Unknown", "first"])),
                             (3, dict(state[2][3], one=["Ready", "second"]))):
            wrong = deepcopy(view)
            wrong["state"][2][index] = value
            with self.assertRaises(ValueError):
                package_worker.inspect(wrong, self.run_id, "read")
        # Replace the comparison alone, leaving the earlier Did intact.
        view["state"][2][2] = [*state[2][2][:2], "other", *state[2][2][3:]]
        with self.assertRaises(ValueError):
            package_worker.inspect(view, self.run_id, "read")

    def test_separate_rendering_reuses_the_decision_log_and_the_only_cell(self):
        control = task_decision.install(self.run_id, evidence.KEYS)
        term = task_package.install(self.run_id, task_package.KEYS)
        self.assertNotIn('"Publication"', control)
        for role, key in task_package.KEYS.items():
            self.assertEqual(term.count(f'"{key}" => role!("{role}")'), 1)
        for key in ("invalid", task_package.KEYS["runner"], task_package.KEYS["two"]):
            with self.assertRaises(ValueError):
                task_package.install(self.run_id, dict(task_package.KEYS, one=key))
        self.assertEqual((term.count("cell!("), term.count(" <- cell)"), term.count(" <<- cell)")), (2, 1, 3))
        self.assertEqual(term.split("match envelope {")[1], control.split("match envelope {")[1])
        self.assertIn("reports.set(actor, [signal.nth(0), identity])", term)
        self.assertIn("lessonStep!(actor, signal, identity, facts, store, comparison, *decision)", term)
        self.assertNotRegex(term, r"RUN_ID|EXTENSION_|[A-Z]+_PK")
