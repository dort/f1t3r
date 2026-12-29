"""F5 at an outstanding model question. Simulated reads, no outside effects."""
from copy import deepcopy
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (gslt, learn, learn_probe, package_worker, pending_query, pending_query_worker,
               task_package, task_tool, task_worker)
from .test_task_package import control, ready


def publish(run, state, controller=task_package):
    for name in task_package.WORKERS[:2]:
        kind, state, *_ = controller.transition(state, name, ready(state, name),
                                               name + state[1][1], run=run)
        if kind != "Reported":
            raise AssertionError("failed to publish the fixture")
    return state


class PendingQueryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run, state, _, actors, rows = control()
        cls.run_id = run
        state = publish(run, state)
        cls.first = state
        # Follow the original Replace branch through confirmation, AddD,
        # rollback and another comparison of the very same candidate.
        for row in rows[95:178]:
            kind, state, *_ = pending_query.transition(state, actors[row["signer"]], row["signal"],
                                                      row["deploy"], run=run)
            if kind != row["receipt"]["kind"]:
                raise AssertionError(row["deploy"])
        cls.second = publish(run, state)
        cls.old_answer = rows[103]["signal"]

    def issue(self, state, actor, signal, writer):
        return pending_query.transition(state, actor, signal, writer, run=self.run_id)

    def ask(self, start, mode):
        ticket, check = start[2][2][1:3]
        cmd = ["Decide", ticket, check, mode]
        kind, active, *_ = self.issue(start, "owner", cmd, "adopt")
        self.assertEqual(kind, "Kept" if mode == "Keep" else "Adopted")
        event = ["Event", active[0][2][1], active[1][1], "query-send"]
        kind, heard, *_ = self.issue(active, "agent", event, "event")
        self.assertEqual(kind, "Hear")
        kind, asked, request, _ = self.issue(heard, "agent", ["Step"], "ask")
        self.assertEqual(kind, "Ask")
        return asked, request

    def peek(self, state, read="read"):
        before = deepcopy(state)
        kind, same, effect, details = self.issue(state, "runner", ["PendingQuery"], read)
        self.assertEqual((kind, same, effect, details[0]), ("PendingQuery", before, ["Quiet"], read))
        return dict(run=self.run_id, kind=kind, effect=effect, details=details)

    def test_one_extra_peek_and_no_change_to_the_mutating_route(self):
        original = task_package.install(self.run_id, task_package.KEYS)
        source = pending_query.install(self.run_id, task_package.KEYS)
        start = source.index(f'            ["{self.run_id}", ["PendingQuery"]]')
        end = source.index(f'            ["{self.run_id}", ["Decision", ticket]]')
        self.assertEqual(source[:start] + source[end:], original)
        route = source[start:end]
        self.assertEqual(route.count("<<- cell"), 1)
        self.assertIn('if (actor == "runner")', route)
        self.assertIn('command == ["Decide", ticket, check, mode]', route)
        self.assertNotRegex(route, r'cell!|AskModel|govern!|RUN_ID')
        gslt.Call(["PendingQuery"]).term(self.run_id, "rho:id:" + "a" * 54)

    def test_empty_worker_recovers_the_ask_and_both_original_files(self):
        for start in (self.first, self.second):
            _, base, comparison, _ = start[2]
            scope = [base, *comparison[1:3]]
            for mode in ("Augment", "Replace"):
                asked, request = self.ask(start, mode)
                self.assertEqual(self.issue(asked, "runner", ["Refresh"], "idle")[0], "Ignored")
                payload = dict(run=self.run_id, read="read", receipt=self.peek(asked))
                with TemporaryDirectory() as root:
                    response = subprocess.run([sys.executable, "-IBS", pending_query_worker.__file__],
                                              input=json.dumps(payload), text=True, cwd=root, env={},
                                              capture_output=True, check=True, timeout=15)
                    result = json.loads(response.stdout)
                    self.assertEqual(list(Path(root).iterdir()), [])
                self.assertEqual(result["wait"], ["AwaitAnswer", *request[1:]])
                for part, term in (("candidate", [self.run_id, scope, comparison[4]]),
                                   ("rollback", [self.run_id, start[1][2]])):
                    self.assertEqual(package_worker.encode(result[part]), package_worker.encode(term))
                # Compare with the old two observations independently of the new read.
                kind, _, effect, details = self.issue(asked, "runner", ["Inspect"], "inspection")
                view = dict(run=self.run_id, kind=kind, effect=effect, details=details, state=asked[:3])
                self.assertEqual(task_worker.inspect(view, self.run_id, "inspection"), result["wait"])
                kind, _, effect, details = self.issue(asked, "runner", ["Decision", scope[1]], "lookup")
                choice = dict(run=self.run_id, kind=kind, effect=effect, details=details)
                self.assertEqual(task_worker.decision(choice, self.run_id, "lookup", scope[1:])[1][3][1], base)
                self.assertEqual(base, "local-20" if start is self.first else "local-134")
                self.assertEqual(result["rollback"][1][2], "local-20")

                rows = result["wait"][2][1][4]
                revised = task_tool.select(result["candidate"][2][3], rows)
                original = task_tool.select(result["rollback"][1][4][3], rows)
                self.assertEqual(revised, ["Ids", ["A", "C"] if start is self.first else ["A", "C", "D"]])
                self.assertEqual(original, ["Ids", ["A"] if start is self.first else ["A", "D"]])
                answer = ["Answer", request[1], ["Wants", "open_tasks"]]
                kind, noted, effect, details = self.issue(asked, "helper", answer, "note")
                value, prediction = (original, revised) if mode == "Augment" else (revised, [])
                self.assertEqual((kind, effect, details), ("Note", ["Quiet"], ["adopt", value, prediction]))
                self.assertEqual(noted[2], ["Offered", ["send.0", "fixture", "event", "ask",
                                                       request[1], "adopt", "note", value]])
                self.assertEqual(noted[0][3][1][1], ["Did", "open_tasks", value])
                self.assertEqual(self.peek(noted)["details"][1], [])

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_mork_checks_both_programs_on_the_observed_rows(self):
        for start in (self.first, self.second):
            asked, _ = self.ask(start, "Augment")
            result = pending_query_worker.recover(self.peek(asked), self.run_id, "read")
            rows = result["wait"][2][1][4]
            with patch.object(learn, "CASES", [(key, status, "NA") for key, status in rows]):
                for program in (result["candidate"][2][3], result["rollback"][1][4][3]):
                    learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)

    def test_reads_can_straddle_one_note_without_reopening_the_wait(self):
        # The earlier Replace answer is genuine but belongs to the
        # question before rollback. The two current replies are identical.
        for mode in ("Replace", "Augment"):
            asked, request = self.ask(self.second, mode)
            answer = ["Answer", request[1], ["Wants", "open_tasks"]]
            self.assertNotEqual(answer, self.old_answer)
            for order in permutations(("left", "right", "answer", "copy", "late")):
                state = asked
                winner = None
                for name in order:
                    if name in ("left", "right"):
                        view = self.peek(state, name)
                        if winner is None:
                            seen = pending_query_worker.recover(view, self.run_id, name)
                            self.assertEqual(seen["wait"][1:], request[1:])
                        else:
                            self.assertEqual(view["details"][1], [])
                        continue
                    cmd = self.old_answer if name == "late" else answer
                    kind, after, effect, _ = self.issue(state, "helper", cmd, name)
                    self.assertEqual(effect, ["Quiet"])
                    if winner is None and name != "late":
                        self.assertEqual(kind, "Note")
                        winner = name
                    else:
                        self.assertEqual((kind, after), ("Ignored", state))
                    state = after
                self.assertEqual(state[2][1][6], winner)
                self.assertEqual(state[0][3][1][2], asked[0][3][1])
                for before in (asked, state):
                    for actor, cmd in (("owner", ["Rollback", "adopt"]), ("agent", ["Step"])):
                        self.assertEqual(self.issue(before, actor, cmd, "blocked"),
                                         ("Ignored", before, ["Quiet"], []))

    def test_no_repair_no_pending_package_and_only_the_runner_can_read(self):
        kept, request = self.ask(self.first, "Keep")
        self.assertEqual(self.peek(kept)["details"][1], [])
        kind, after, *_ = self.issue(kept, "helper", ["Answer", request[1], ["Wants", "open_tasks"]], "note")
        self.assertEqual((kind, after[2][1][-1]), ("Note", ["Ids", ["A"]]))
        asked, _ = self.ask(self.second, "Replace")
        for actor in task_package.KEYS.keys() - {"runner"}:
            self.assertEqual(self.issue(asked, actor, ["PendingQuery"], "other"),
                             ("Ignored", asked, ["Quiet"], []))
        for state in (self.first, self.second, kept, after):
            with self.assertRaises(ValueError):
                pending_query_worker.recover(self.peek(state), self.run_id, "read")

    def test_a_mismatched_decision_or_read_cannot_identify_the_repair(self):
        asked, _ = self.ask(self.second, "Replace")
        ticket, check, *_ = asked[1][2]
        for i, wrong in enumerate((["Decide", ticket, check, "Augment"], "other", "Kept",
                                   [3, "local-20"], [2, "adopt"])):
            broken = deepcopy(asked)
            broken[3][ticket][i] = wrong
            self.assertEqual(self.peek(broken)["details"][1], ["Incomplete"])
        del asked[3][ticket]
        with self.assertRaises(ValueError):
            pending_query_worker.recover(self.peek(asked), self.run_id, "read")

        asked, _ = self.ask(self.first, "Augment")
        receipt = self.peek(asked)
        for view in (dict(receipt, run="other"), dict(receipt, effect=["RunTool"]),
                     dict(receipt, details=["other", receipt["details"][1]]),
                     dict(receipt, details=["read", ["other", receipt["details"][1][1]]])):
            with self.assertRaises(ValueError):
                pending_query_worker.recover(view, self.run_id, "read")
        # A repeated writer cannot stand for both the Event and its Step.
        _, (_, wait) = receipt["details"]
        question = wait[2][2]
        question[2] = "event"
        with self.assertRaisesRegex(ValueError, "writer"):
            pending_query_worker.recover(receipt, self.run_id, "read")
