"""Fault schedules for the bounded open_tasks change protocol."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import task_changes as model


class ChangeTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.state = model.initial()

    def prepare(self, change, version=0):
        request = "create" if version == 0 else "include-waiting"
        args = model.draft("open") if version == 0 else model.draft("open", "waiting")
        model.propose(self.state, change, version, request, args)
        model.test_draft(self.state, change)
        for worker in ("one", "two"):
            model.publish(self.state, change, self.root, worker)

    def test_surviving_workers_improve_and_rollback(self):
        state = model.demonstration(self.root)
        self.assertEqual(state["results"], {
            "before": {"revision": 1, "value": ["A"]},
            "after": {"revision": 2, "value": ["A", "C"]},
            "restored": {"revision": 3, "value": ["A", "D"]}})
        self.assertIn(["C", "waiting"], state["rows"])
        self.assertEqual(state["changes"]["bad"]["evidence"]["rows"], [["0", "done"]])
        self.assertEqual(state["changes"]["c2"]["evidence"],
                         {"checked": 121, "changed_from_open": 90})
        self.assertEqual(state["changes"]["c2"]["replicas"], ["two", "three"])
        self.assertEqual(state["changes"]["c3"]["draft"]["base"], 3)
        original = model.snapshot(state)
        for change in ("c2", "c1"):
            self.assertEqual(model.activate(state, change, self.root), "activated")
        self.assertEqual(model.rollback(state, "restore", 2, self.root), 3)
        self.assertEqual(state, original)

    def test_restart_at_each_boundary(self):
        for cut in range(6):
            with self.subTest(cut=cut), TemporaryDirectory() as workspace:
                root, s = Path(workspace), model.initial()
                operations = [
                    lambda: model.propose(s, "c", 0, "create", model.draft("open")),
                    lambda: model.test_draft(s, "c"),
                    lambda: model.publish(s, "c", root, "one"),
                    lambda: model.publish(s, "c", root, "two"),
                    lambda: model.activate(s, "c", root),
                ]
                for operation in operations[:cut]:
                    operation()
                s = model.snapshot(s)
                if cut == 1:
                    self.assertEqual(model.activate(s, "c", root), "needs-test")
                if cut in (2, 3):
                    self.assertEqual(model.activate(s, "c", root), "incomplete")
                for operation in operations:
                    operation()
                self.assertEqual((s["revision"], s["active"]), (1, "c"))

    def test_interrupted_or_corrupt_publication(self):
        self.prepare("a")
        model.activate(self.state, "a", self.root)
        self.prepare("b", 1)
        for key in ("a", "b"):
            target = self.root / "two" / self.state["changes"][key]["digest"]
            target.write_bytes(target.read_bytes()[:10])
            self.assertEqual(model.activate(self.state, "b", self.root), "incomplete")
            self.assertEqual(self.state["active"], "a")
            model.publish(self.state, "b", self.root, "two")
        self.assertEqual(model.activate(self.state, "b", self.root), "activated")

    def test_race_and_lost_acknowledgement(self):
        self.prepare("a")
        self.prepare("b")
        for first, second in (("a", "b"), ("b", "a")):
            s = model.snapshot(self.state)
            model.activate(s, first, self.root)
            s = model.snapshot(s)
            self.assertEqual(model.activate(s, second, self.root), "stale")
            self.assertEqual(model.activate(s, first, self.root), "activated")
            self.assertEqual((s["revision"], s["active"]), (1, first))
            with self.assertRaisesRegex(ValueError, "reused"):
                model.propose(s, first, 0, "create", model.draft("done"))

    def test_step_binding_and_stale_worker(self):
        self.prepare("a")
        s = self.state
        model.activate(s, "a", self.root)
        s["rows"].append(["C", "waiting"])
        model.begin(s, "old")
        self.prepare("b", 1)
        self.assertEqual(model.activate(s, "b", self.root), "busy")
        s = model.snapshot(s)
        self.assertEqual(model.finish(s, "old", 1, self.root, "two"), ["A"])
        model.activate(s, "b", self.root)
        model.begin(s, "new")
        with self.assertRaises(ValueError):
            model.finish(s, "new", 1, self.root, "one")
        with self.assertRaises(ValueError):
            model.rollback(s, "early", 2, self.root)
        with self.assertRaises(FileNotFoundError):
            model.finish(s, "new", 2, self.root, "three")
        model.publish(s, "b", self.root, "three")
        self.assertEqual(model.finish(s, "new", 2, self.root, "three"), ["A", "C"])
        with self.assertRaises(ValueError):
            model.finish(s, "new", 2, self.root, "one")
        with self.assertRaises(ValueError):
            model.begin(s, "old")

    def test_bad_draft_cannot_change_the_checker(self):
        for rule in ({"name": "open_tasks", "include": ["open"], "send": True},
                     {"name": "open_tasks", "include": ["open"], "test": "always-pass"},
                     {"name": "open_tasks", "include": ["missing"]}, None):
            s = model.initial()
            model.propose(s, "bad", 0, "create", json.dumps(rule))
            self.assertIn("error", model.test_draft(s, "bad"))
            self.assertEqual(model.activate(s, "bad", self.root), "rejected")
            self.assertIsNone(s["active"])
        self.prepare("a")
        self.state["changes"]["a"]["draft"]["rule"]["include"].append("done")
        with self.assertRaisesRegex(ValueError, "changed"):
            model.activate(self.state, "a", self.root)
