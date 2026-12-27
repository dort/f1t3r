"""Intersection of the change and interrupted-tool schedules proposed by Iterfly."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import task_changes as changes, tool_recovery as tool
from .importance_component import NOTICE_HELD_FOR_TOOL


class InterruptedChangeTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.state = changes.initial()
        self.state["rows"].append(["C", "waiting"])
        # Revision two has a real rollback target. Revision three is only a candidate.
        for name, statuses in (("a", ("open",)), ("b", ("open", "waiting")),
                               ("c", ("waiting", "open"))):
            request = "create" if name == "a" else "include-waiting"
            changes.propose(self.state, name, self.state["revision"], request, changes.draft(*statuses))
            changes.test_draft(self.state, name)
            for replica in ("one", "two", "three"):
                changes.publish(self.state, name, self.root, replica)
            if name != "c":
                changes.activate(self.state, name, self.root)
        changes.begin(self.state, "s")
        self.call = dict(request="request.1", model_call=2, depends="input.1", route="chat.1",
                         position=1, tool_revision="shell.v1", arguments={"fixture": "opaque"})
        self.action = tool.offer(self.state, "s", 2, **self.call)
        self.invocations = []

    def invoke(self, start="start.1", revision="shell.v1"):
        if tool.start(self.state, self.action, start, revision):
            # Separate synthetic receipt recorder, never consulted by the controller.
            self.invocations.append((self.action, start))

    def test_lost_worker_during_call_and_late_result(self):
        self.invoke()
        self.assertEqual(changes.activate(self.state, "c", self.root), "queued")
        for _ in range(2):
            self.state = changes.snapshot(self.state)
            before = changes.snapshot(self.state)
            self.assertEqual(tool.notice(self.state),
                             dict(id=self.action, route="chat.1", text=NOTICE_HELD_FOR_TOOL))
            self.assertEqual(tool.offer(self.state, "s", 2, **self.call), self.action)
            self.invoke()
            self.invoke("another")
            with self.assertRaisesRegex(ValueError, "unsafe rollback"):
                changes.rollback(self.state, "undo", 2, self.root)
            with self.assertRaisesRegex(ValueError, "outstanding tool"):
                changes.finish(self.state, "s", 2, self.root, "two")
            with self.assertRaisesRegex(ValueError, "step unavailable"):
                changes.begin(self.state, "later", self.root)
            for action, start, role in [("other", "start.1", "helper"), (self.action, "other", "owner"),
                                        (self.action, "start.1", "agent")]:
                self.assertFalse(tool.resolve(self.state, action, start, role, "ran"))
            self.assertEqual(self.state, before)
        self.assertEqual(len(self.invocations), 1)
        self.assertTrue(tool.resolve(self.state, self.action, "start.1", "helper", "saved result"))
        self.state = changes.snapshot(self.state)
        self.assertFalse(tool.resolve(self.state, self.action, "start.1", "helper", "other"))
        self.invoke()
        self.assertIsNone(tool.notice(self.state))
        self.assertEqual(changes.finish(self.state, "s", 2, self.root, "three"), ["A", "C"])
        changes.begin(self.state, "later", self.root)
        self.assertEqual((self.state["revision"], self.state["active"]), (3, "c"))
        self.assertEqual(self.state["results"]["s"]["tool"]["result"], "saved result")
        self.assertEqual(len(self.invocations), 1)

    def test_owner_statement_then_rollback(self):
        self.invoke()
        self.state = changes.snapshot(self.state)
        self.assertEqual(changes.activate(self.state, "c", self.root), "queued")
        self.assertFalse(tool.resolve(self.state, self.action, "start.1", "owner", "did-not-run"))
        self.assertTrue(tool.resolve(self.state, self.action, "start.1", "owner", "ran"))
        changes.finish(self.state, "s", 2, self.root, "two")
        changes.rollback(self.state, "undo", 2, self.root)
        self.state = changes.snapshot(self.state)
        self.assertEqual(self.state["changes"]["c"]["status"], "stale")
        self.assertEqual((self.state["revision"], self.state["active"]), (3, "a"))
        saved = self.state["results"]["s"]["tool"]
        self.assertEqual((saved["evidence"], saved["result"]), ("owner-ran", None))
        self.invoke()
        self.assertEqual(len(self.invocations), 1)

    def test_unclaimed_offer_and_changed_call(self):
        self.state = changes.snapshot(self.state)
        self.assertIsNone(tool.notice(self.state))
        for field in (dict(model_call=1), dict(depends="input.2"), dict(position=0),
                      dict(arguments={"fixture": "different"}), dict(tool_revision="shell.v2")):
            with self.assertRaisesRegex(ValueError, "conflicting call"):
                tool.offer(self.state, "s", 2, **dict(self.call, **field))
        self.invoke(revision="shell.v2")
        self.assertFalse(self.invocations)
        self.invoke()
        self.assertEqual(len(self.invocations), 1)

    def test_crash_after_start_before_external_effect(self):
        self.assertTrue(tool.start(self.state, self.action, "start.1", "shell.v1"))
        # Stop before appending to the independent recorder. The survivor sees
        # the same started state as it would after an unacknowledged execution.
        self.state = changes.snapshot(self.state)
        self.assertEqual(changes.activate(self.state, "c", self.root), "queued")
        self.invoke("another")
        self.assertEqual(self.invocations, [])
        self.assertEqual(tool.notice(self.state)["route"], "chat.1")
        self.assertEqual(self.state["revision"], 2)
        with self.assertRaisesRegex(ValueError, "outstanding tool"):
            changes.finish(self.state, "s", 2, self.root, "two")

    def test_owner_nonexecution_requires_retirement_then_a_new_start(self):
        self.assertTrue(tool.start(self.state, self.action, "start.1", "shell.v1"))
        self.assertEqual(changes.activate(self.state, "c", self.root), "queued")
        self.assertTrue(tool.resolve(self.state, self.action, "start.1", "owner", "did-not-run",
                                     statement="decision.1"))
        self.state = changes.snapshot(self.state)
        before = changes.snapshot(self.state)
        self.assertEqual(tool.notice(self.state)["route"], "chat.1")
        for start, revision, decision, retired in (
            ("start.2", "shell.v1", None, None),
            ("start.2", "shell.v1", "other", "start.1"),
            ("start.2", "shell.v1", "decision.1", None),
            ("start.2", "shell.v1", "decision.1", "other"),
            ("start.2", "shell.v2", "decision.1", "start.1"),
            ("start.1", "shell.v1", "decision.1", "start.1"),
        ):
            self.assertFalse(tool.start(self.state, self.action, start, revision,
                                        statement=decision, retired_start=retired))
        with self.assertRaisesRegex(ValueError, "unsafe rollback"):
            changes.rollback(self.state, "undo", 2, self.root)
        with self.assertRaisesRegex(ValueError, "outstanding tool"):
            changes.finish(self.state, "s", 2, self.root, "two")
        self.assertEqual(self.state, before)
        for _ in range(2):
            if tool.start(self.state, self.action, "start.2", "shell.v1",
                          statement="decision.1", retired_start="start.1"):
                self.invocations.append((self.action, "start.2"))
            self.state = changes.snapshot(self.state)
        self.assertEqual(self.invocations, [(self.action, "start.2")])
        self.assertFalse(tool.resolve(self.state, self.action, "start.1", "helper", "old"))
        self.assertFalse(tool.resolve(self.state, self.action, "start.2", "owner", "did-not-run",
                                      statement="decision.1"))
        self.assertTrue(tool.resolve(self.state, self.action, "start.2", "helper", "done"))
        self.assertEqual(changes.finish(self.state, "s", 2, self.root, "three"), ["A", "C"])
        changes.begin(self.state, "next", self.root)
        self.assertEqual(self.state["revision"], 3)
        saved = self.state["results"]["s"]["tool"]
        self.assertEqual(saved["prior"], [dict(start="start.1", statement="decision.1", outcome="did-not-run")])
        self.assertEqual((saved["start"], saved["result"]), ("start.2", "done"))

    def test_late_evidence_blocks_an_owner_authorized_retry(self):
        self.invoke()
        self.assertTrue(tool.resolve(self.state, self.action, "start.1", "owner", "did-not-run",
                                     statement="decision.1"))
        self.assertTrue(tool.resolve(self.state, self.action, "start.1", "helper", "actual result"))
        self.state = changes.snapshot(self.state)
        self.assertEqual(self.state["step"]["tool"]["status"], "disputed")
        self.assertEqual(self.state["step"]["tool"]["conflicting_result"], "actual result")
        self.assertEqual(tool.notice(self.state)["text"], NOTICE_HELD_FOR_TOOL)
        self.assertFalse(tool.start(self.state, self.action, "start.2", "shell.v1",
                                    statement="decision.1", retired_start="start.1"))
        self.assertEqual(len(self.invocations), 1)
        with self.assertRaisesRegex(ValueError, "outstanding tool"):
            changes.finish(self.state, "s", 2, self.root, "two")
