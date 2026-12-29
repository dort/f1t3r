"""F5 at Rest. The published files predate the choice of which program to use."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from . import (gslt, idle_package, idle_package_worker, learn, learn_probe, package_worker,
               task_package, task_tool, task_worker)
from .test_pending_query import publish
from .test_query_start import fresh
from .test_task_package import control


class IdlePackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run, state, _, actors, rows = control()
        cls.run_id = run
        cls.first = state = publish(run, state)
        # Original Replace, AddD, rollback, identical draft under a new base.
        for row in rows[95:178]:
            kind, state, effect, details = idle_package.transition(
                state, actors[row["signer"]], row["signal"], row["deploy"], run=run)
            expected = row["receipt"]
            if (kind, effect, details) != (expected["kind"], expected["effect"], expected["details"]):
                raise AssertionError(row["deploy"])
        cls.second = publish(run, state)
        cls.old_answer = rows[103]["signal"]

    def issue(self, state, actor, cmd, writer):
        return idle_package.transition(state, actor, cmd, writer, run=self.run_id)

    def choose(self, start, mode):
        cmd = ["Decide", *start[2][2][1:3], mode]
        kind, state, *_ = self.issue(start, "owner", cmd, "choice-" + mode)
        self.assertEqual(kind, "Kept" if mode == "Keep" else "Adopted")
        return state

    def peek(self, state, cmd=None, read="peek"):
        before = deepcopy(state)
        kind, same, effect, details = self.issue(state, "runner", cmd or ["IdlePackage"], read)
        self.assertEqual((same, effect), (before, ["Quiet"]))
        receipt = dict(kind=kind, run=self.run_id, effect=effect, details=details)
        return dict(receipt=receipt, run=self.run_id, read=read)

    def test_empty_worker_matches_the_two_existing_reads_and_both_publications(self):
        for start in (self.first, self.second):
            _, base, comparison, _ = start[2]
            files = dict(candidate=[self.run_id, [base, *comparison[1:3]], comparison[4]],
                         rollback=[self.run_id, start[1][2]])
            for mode in ("Augment", "Replace"):
                active = self.choose(start, mode)
                recovered = fresh(self.peek(active), idle_package_worker.__name__)
                for part, term in files.items():
                    self.assertEqual(package_worker.encode(recovered[part]), package_worker.encode(term))

                # A replacement with no ticket must ask Refresh first.
                view = fresh(dict(self.peek(active, ["Refresh"], "refresh"), cached=None), task_worker.__name__)
                ticket, check, owner, selected, draft = view["manifest"]
                lookup = self.peek(active, ["Decision", ticket], "lookup")
                kind, decision = fresh(dict(lookup, comparison=[ticket, check]), task_worker.__name__)
                self.assertEqual((kind, decision[1], decision[0][3], decision[4]),
                                 ("Decided", owner, selected, [view["revision"], view["base"]]))
                self.assertEqual(recovered, dict(
                    counter=view["counter"], revision=view["revision"], writer=owner, mode=selected,
                    candidate=[self.run_id, [decision[3][1], ticket, check], draft],
                    rollback=[self.run_id, view["fallback"]]))
                self.assertEqual(recovered["candidate"][1][0], "local-20" if start is self.first else "local-134")
                self.assertEqual(recovered["rollback"][1][2], "local-20")
                self.use(active, recovered, ["A"] if start is self.first else ["A", "D"])

    def use(self, active, recovered, original):
        event = ["Event", recovered["counter"], recovered["writer"], "query"]
        kind, heard, *_ = self.issue(active, "agent", event, "hear")
        self.assertEqual(kind, "Hear")
        self.finish(heard, recovered, original)

    def finish(self, heard, recovered, original):
        kind, asked, request, _ = self.issue(heard, "agent", ["Step"], "ask")
        self.assertEqual(kind, "Ask")
        self.assertEqual(self.peek(asked, read="busy")["receipt"]["details"], ["busy", []])
        rows = request[2][1][4]
        old = task_tool.select(recovered["rollback"][1][4][3], rows)
        revised = task_tool.select(recovered["candidate"][2][3], rows)
        self.assertEqual(old, ["Ids", original])
        self.assertEqual(revised, ["Ids", ["A", "C", *original[1:]]])
        value, prediction = (old, revised) if recovered["mode"] == "Augment" else (revised, [])
        if recovered["revision"] == 4:
            self.assertEqual(self.issue(asked, "helper", self.old_answer, "late"),
                             ("Ignored", asked, ["Quiet"], []))
        answer = ["Answer", request[1], ["Wants", "open_tasks"]]
        kind, noted, effect, details = self.issue(asked, "helper", answer, "note")
        self.assertEqual((kind, effect, details), ("Note", ["Quiet"], [recovered["writer"], value, prediction]))
        self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", value], asked[0][3][1]])
        self.assertEqual(self.issue(noted, "helper", answer, "duplicate"), ("Ignored", noted, ["Quiet"], []))

    def test_rollback_between_refresh_and_decision_leaves_a_genuine_stale_pair(self):
        for start in (self.first, self.second):
            active = self.choose(start, "Replace")
            payload = self.peek(active)
            old = idle_package_worker.recover(**payload)
            before = task_worker.refresh(**self.peek(active, ["Refresh"], "refresh"), cached=None)
            ticket, check = before["manifest"][:2]
            cmd = ["Decision", ticket]
            kind, rolled, *_ = self.issue(active, "owner", ["Rollback", old["writer"]], "rollback")
            self.assertEqual(kind, "Restored")
            lookup = self.peek(rolled, cmd, "late")
            _, record = task_worker.decision(**lookup, comparison=[ticket, check])
            self.assertEqual(record, self.peek(active, cmd, "early")["receipt"]["details"][2])
            self.assertEqual(record[4], [before["revision"], before["base"]])
            self.assertEqual(self.peek(rolled, read="later")["receipt"]["details"], ["later", []])
            # Even the single peek can have been overtaken by rollback.
            stale = ["Event", old["counter"], old["writer"], "query"]
            self.assertEqual(self.issue(rolled, "agent", stale, "late-event"), ("Ignored", rolled, ["Quiet"], []))

    def test_read_and_use_racing_add_d_and_rollback(self):
        for mode in ("Augment", "Replace"):
            active = self.choose(self.first, mode)
            payload = self.peek(active)
            saved = idle_package_worker.recover(**payload)
            writer = saved["writer"]
            commands = {
                "add": ("agent", ["AddD", writer]),
                "rollback": ("owner", ["Rollback", writer]),
                "hear": ("agent", ["Event", saved["counter"], writer, "query"]),
            }
            for order in permutations(("read", "add", "rollback", "hear")):
                state = active
                first = min(order.index("hear"), order.index("rollback"))
                for action in order:
                    if action == "read":
                        view = self.peek(state, read="second")["receipt"]["details"][1]
                        expected = payload["receipt"]["details"][1] if order.index("read") < first else []
                        self.assertEqual(view, expected, order)
                        continue
                    actor, cmd = commands[action]
                    kind, after, effect, _ = self.issue(state, actor, cmd, action)
                    if order.index(action) > first:
                        self.assertEqual((kind, after), ("Ignored", state), order)
                    else:
                        self.assertEqual(kind, {"add": "Added", "rollback": "Restored", "hear": "Hear"}[action])
                    self.assertEqual(effect, ["Quiet"])
                    state = after
                added = order.index("add") < first
                self.assertEqual(state[1][4], active[1][4] + ([["D", "open"]] if added else []))
                if order[first] == "hear":
                    self.finish(state, saved, ["A", "D"] if added else ["A"])
                else:
                    self.assertEqual(state[1][:2], [3, "rollback"])
                    self.assertEqual(state[0], active[0])

    def test_two_reads_alone_cannot_establish_the_fallback_decision(self):
        active = self.choose(self.second, "Replace")
        damaged = deepcopy(active)
        del damaged[3]["local-7"]
        for cmd in (["Refresh"], ["Decision", "local-169"]):
            self.assertEqual(self.peek(active, cmd), self.peek(damaged, cmd))
        self.assertEqual(self.peek(damaged)["receipt"]["details"][1], ["Incomplete"])
        # The original routes can recover the same evidence with a third read.
        cmd = ["Decision", "local-7"]
        self.assertNotEqual(self.peek(active, cmd), self.peek(damaged, cmd))

    def test_inconsistent_creation_or_repair_is_incomplete(self):
        active = self.choose(self.second, "Augment")
        for ticket in ("local-7", "local-169"):
            for field, change in enumerate((["Decide", ticket, "other", "Replace"], "other", "Kept",
                                            [3, "local-20"], [4, "other"], None)):
                state = deepcopy(active)
                if change is None:
                    del state[3][ticket]
                else:
                    state[3][ticket][field] = change
                payload = self.peek(state)
                self.assertEqual(payload["receipt"]["details"], ["peek", ["Incomplete"]])
                with self.assertRaises(ValueError):
                    idle_package_worker.recover(**payload)

    def test_worker_rejects_wrong_read_reused_writers_and_invalid_terms(self):
        payload = self.peek(self.choose(self.second, "Augment"))
        for name in ("read", "run"):
            with self.assertRaises(ValueError):
                idle_package_worker.recover(**{**payload, name: "other"})
        for field, wrong in enumerate((["Next"], True, "peek", "Extend", ["local-20", "a", "b"], [], [])):
            bad = deepcopy(payload)
            bad["receipt"]["details"][1][field] = wrong
            with self.assertRaises(ValueError):
                idle_package_worker.recover(**bad)

    def test_only_an_idle_runner_gets_a_repair_and_the_other_routes_are_unchanged(self):
        active = self.choose(self.first, "Replace")
        for actor in task_package.KEYS.keys() - {"runner"}:
            self.assertEqual(self.issue(active, actor, ["IdlePackage"], "other"),
                             ("Ignored", active, ["Quiet"], []))
        for state in (idle_package.initial(), self.first, self.choose(self.first, "Keep")):
            self.assertEqual(self.peek(state)["receipt"]["details"], ["peek", []])
        gslt.Call(["IdlePackage"]).term(self.run_id, "rho:id:" + "a" * 54)
        source = idle_package.install(self.run_id, task_package.KEYS)
        start = source.index(f'            ["{self.run_id}", ["IdlePackage"]]')
        end = source.index(f'            ["{self.run_id}", ["Inspect"]]')
        self.assertEqual(source[:start] + source[end:], task_package.install(self.run_id, task_package.KEYS))
        arm = source[start:end]
        self.assertEqual(arm.count("<<- cell"), 1)
        self.assertIn('if (actor == "runner")', arm)
        self.assertIn('decisions.get(created) == [["Decide", created, tested, "Extend"]', arm)
        self.assertIn('command == ["Decide", ticket, check, mode]', arm)
        self.assertNotRegex(arm, r"cell!|govern!|AskModel|RUN_ID")

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_mork_checks_both_recovered_programs_on_each_set_of_rows(self):
        for start in (self.first, self.second):
            active = self.choose(start, "Augment")
            files = idle_package_worker.recover(**self.peek(active))
            rows = active[1][4]
            with patch.object(learn, "CASES", [(key, status, "NA") for key, status in rows]):
                for program in (files["candidate"][2][3], files["rollback"][1][4][3]):
                    learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)
