"""F5. What survives when the publication job and its workers are gone?"""
from copy import deepcopy
from itertools import combinations, permutations, product
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions

from . import (gslt, idle_package, idle_package_worker, learn, learn_probe, package_worker,
               published_package as controller, published_package_worker as worker, task_package, task_tool)
from .test_query_start import fresh
from .test_task_package import control, ready


class PublishedPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run, first, _, actors, rows = control()
        cls.run_id = run
        cls.states = {}
        state = controller.initial()
        for i, row in enumerate(rows[1:], 2):
            if i == 96:
                if state != [*first, []]:
                    raise AssertionError("unexpected first publication")
                state = cls.report(state, "one", "two")
            actor, signal, deploy = actors[row["signer"]], row["signal"], row["deploy"]
            kind, state, effect, details = controller.transition(state, actor, signal, deploy, run=run)
            receipt = row["receipt"]
            if (kind, effect, details) != (receipt["kind"], receipt["effect"], receipt["details"]):
                raise AssertionError(i)
            cls.states[i] = state
        cls.first, cls.second = cls.states[95], cls.states[178]

    @classmethod
    def report(cls, state, *names):
        for name in names:
            writer = name + "-" + state[1][1]
            kind, state, *_ = controller.transition(state, name, ready(state, name), writer, run=cls.run_id)
            if kind != "Reported":
                raise AssertionError((name, kind))
        return state

    def issue(self, state, actor, cmd, deploy):
        return controller.transition(state, actor, cmd, deploy, run=self.run_id)

    def choose(self, state, mode):
        signal = ["Decide", *state[2][2][1:3], mode]
        kind, active, *_ = self.issue(state, "owner", signal, "owner")
        self.assertEqual(kind, "Kept" if mode == "Keep" else "Adopted")
        self.assertEqual(self.issue(active, "owner", signal, "retry")[:2], ("Recalled", active))
        return active

    def peek(self, state, read="peek"):
        before = deepcopy(state)
        kind, same, effect, details = self.issue(state, "runner", ["PublishedPackage"], read)
        self.assertEqual((kind, same, effect, details[0]), ("PublishedPackage", before, ["Quiet"], read))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, run=self.run_id, read=read)

    def test_the_same_adoption_can_have_three_different_pairs_of_reporters(self):
        for start in (self.first, self.second):
            for mode in ("Augment", "Replace"):
                controls = []
                for pair in combinations(task_package.WORKERS, 2):
                    published = self.report(start, *pair)
                    active = self.choose(published, mode)
                    controls.append(active[:4])
                    seen = fresh(self.peek(active), worker.__name__)
                    self.assertEqual(seen["reports"], published[2][3])
                    ready_names = {name for name, (status, _) in seen["reports"].items() if status == "Ready"}
                    self.assertEqual(ready_names, set(pair))
                    _, base, comparison, _ = published[2]
                    candidate = [self.run_id, [base, *comparison[1:3]], comparison[4]]
                    self.assertEqual(package_worker.encode(seen["candidate"]), package_worker.encode(candidate))
                    self.assertEqual(seen["rollback"], [self.run_id, published[1][2]])
                    self.assertEqual((seen["mode"], seen["writer"]), (mode, "owner"))
                    self.assertNotIn("command", seen)
                self.assertEqual(controls[0], controls[1])
                self.assertEqual(controls[1], controls[2])

    def test_only_the_reports_at_adoption_survive_a_withdrawal(self):
        for names in (("one", "two"), task_package.WORKERS):
            start = self.report(self.first, *names)
            ops = {
                "withdraw": ("two", ["Missing", "local-20", "local-84", "local-88", "two-local-20"]),
                "adopt": ("owner", ["Decide", "local-84", "local-88", "Replace"]),
            }
            for order in permutations(("withdraw", "adopt", "peek")):
                state = start
                withdrew = order.index("withdraw") < order.index("adopt")
                adopted = not withdrew or len(names) == 3
                for name in order:
                    if name == "peek":
                        view = worker.recover(**self.peek(state))
                        if adopted and order.index("adopt") < order.index("peek"):
                            self.assertEqual(view["reports"]["two"][0], "Missing" if withdrew else "Ready")
                        else:
                            self.assertEqual(view, [])
                    else:
                        kind, state, *_ = self.issue(state, *ops[name], name)
                        if name == "adopt":
                            self.assertEqual(kind, "Adopted" if adopted else "Ignored")
                        else:
                            self.assertEqual(kind, "Reported" if withdrew else "Ignored")
                if not adopted:
                    self.assertEqual(state[4], [])
                    self.assertEqual(self.issue(state, "two", ready(self.first, "two"), "late")[0], "Ignored")
                    _, state, *_ = self.issue(state, "two", ready(state, "two"), "restored")
                    state = self.choose(state, "Replace")
                    expected = ["Ready", "restored"]
                elif withdrew:
                    expected = ["Missing", "withdraw"]
                else:
                    expected = ["Ready", "two-local-20"]
                self.assertEqual(worker.recover(**self.peek(state, "after"))["reports"]["two"], expected)

    def test_a_new_turn_advances_the_counter_but_only_adoption_replaces_the_pair(self):
        saved = self.states[97][4]
        for i in range(97, 190):
            self.assertEqual(self.states[i][4], saved)
        initial = worker.recover(**self.peek(self.states[97]))
        self.assertEqual(worker.recover(**self.peek(self.states[101])), [])
        later = worker.recover(**self.peek(self.states[131]))
        self.assertNotEqual(initial["counter"], later["counter"])
        self.assertEqual(dict(initial, counter=later["counter"]), later)
        self.assertEqual(worker.recover(**self.peek(self.states[133])), later)
        for i in (134, 136, 178, 189):
            self.assertEqual(worker.recover(**self.peek(self.states[i])), [])
        stale = ["Event", later["counter"], later["writer"], "query"]
        self.assertEqual(self.issue(self.states[134], "agent", stale, "late")[0], "Ignored")
        published = self.report(self.second, "two", "three")
        self.assertEqual(self.choose(published, "Keep")[4], saved)
        active = self.choose(published, "Replace")
        new = worker.recover(**self.peek(active))
        self.assertEqual(new["candidate"][2], initial["candidate"][2])
        self.assertEqual(new["candidate"][1], ["local-134", "local-169", "local-173"])
        self.assertEqual(new["reports"], published[2][3])
        self.assertEqual(worker.recover(**self.peek([*active[:4], saved])), ["Incomplete"])

    def test_recovered_writer_racing_rollback_on_the_second_repair(self):
        published = self.report(self.second, "two", "three")
        for mode in ("Augment", "Replace"):
            active = self.choose(published, mode)
            seen = fresh(self.peek(active), worker.__name__)
            writer = seen["writer"]
            ops = {"input": ("agent", ["Event", seen["counter"], writer, "query"]),
                   "rollback": ("owner", ["Rollback", writer])}
            for order in permutations(("read", "input", "rollback")):
                state = active
                winner = next(action for action in order if action != "read")
                for action in order:
                    if action == "read":
                        view = worker.recover(**self.peek(state, "later"))
                        self.assertEqual(view, seen if order[0] == "read" else [])
                        continue
                    kind, after, *_ = self.issue(state, *ops[action], action)
                    if action == winner:
                        self.assertEqual(kind, "Hear" if winner == "input" else "Restored")
                    else:
                        self.assertEqual((kind, after), ("Ignored", state))
                    state = after
                if winner == "rollback":
                    self.assertEqual(state[1][:2], [5, "rollback"])
                    continue
                kind, asked, request, _ = self.issue(state, "agent", ["Step"], "ask")
                self.assertEqual(kind, "Ask")
                answer = ["Answer", request[1], ["Wants", "open_tasks"]]
                kind, noted, effect, details = self.issue(asked, "helper", answer, "note")
                revised, original = ["Ids", ["A", "C", "D"]], ["Ids", ["A", "D"]]
                value, prediction = (original, revised) if mode == "Augment" else (revised, [])
                self.assertEqual((kind, effect, details), ("Note", ["Quiet"], [writer, value, prediction]))
                self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", value], asked[0][3][1]])
                self.assertEqual(self.issue(noted, "helper", answer, "repeat")[:2], ("Ignored", noted))

    def test_exact_files_even_when_the_mm2_answer_is_unchanged(self):
        active = self.choose(self.report(self.second, "two", "three"), "Replace")
        for fault in ("base", "order", "fallback", "mode", "missing"):
            state = deepcopy(active)
            if fault == "base":
                state[3]["local-169"][3][1] = "local-97"
            elif fault == "order":
                state[1][2][4][3].reverse()
            elif fault == "fallback":
                state[1][3][4][3][0][1][0][1] = "done"
            elif fault == "mode":
                state[1][2][3] = state[3]["local-169"][0][3] = "Augment"
            else:
                state[4] = []
            kind, _, effect, details = idle_package.transition(state[:4], "runner", ["IdlePackage"],
                                                               "old", run=self.run_id)
            old = dict(kind=kind, run=self.run_id, effect=effect, details=details)
            files = idle_package_worker.recover(old, self.run_id, "old")
            self.assertEqual(task_tool.select(files["candidate"][2][3], state[1][4]), ["Ids", ["A", "C", "D"]])
            self.assertEqual(worker.recover(**self.peek(state)), ["Incomplete"], fault)

    def test_a_matching_publication_still_requires_both_endpoint_decisions(self):
        active = self.choose(self.report(self.second, "one", "three"), "Augment")
        for ticket in ("local-7", "local-169", "local-84"):
            state = deepcopy(active)
            del state[3][ticket]
            seen = worker.recover(**self.peek(state))
            # An intervening adoption is outside this bounded comparison.
            expected = worker.recover(**self.peek(active)) if ticket == "local-84" else ["Incomplete"]
            self.assertEqual(seen, expected)

    def test_the_worker_checks_the_receipt_and_each_report_writer(self):
        payload = self.peek(self.states[97])
        for key in ("run", "read"):
            with self.assertRaises(ValueError):
                worker.recover(**{**payload, key: "other"})
        for bad in (["Unknown", []], ["Ready", "peek"], ["Ready", "local-97"], ["Missing", "new"],
                    ["Ready", "local-20"], ["Ready", "two-local-20"], ["Unknown", "by-one"], None):
            altered = deepcopy(payload)
            altered["receipt"]["details"][1][1]["one"] = bad
            with self.assertRaises(ValueError):
                worker.recover(**altered)

    def test_only_the_runner_peeks_at_both_channels_together(self):
        cmd = ["PublishedPackage"]
        gslt.Call(cmd).term(self.run_id, "rho:id:" + "a" * 54)
        active = self.states[97]
        for actor in task_package.KEYS.keys() - {"runner"}:
            self.assertEqual(self.issue(active, actor, cmd, "other"), ("Ignored", active, ["Quiet"], []))
        source = controller.install(self.run_id, task_package.KEYS)
        self.assertEqual(source.count("<<- cell & @saved <<- archive"), 1)
        self.assertEqual((source.count("archive!("), source.count(" <- archive)")), (2, 1))
        self.assertIn('["Adopted", ["Publication", base, ["Compared", ticket, check, _, draft, _], reports]]', source)
        self.assertIn("publishedPair == [revision, writer, mode, scope, draft, fallback]", source)
        self.assertIn("savePublication!(kind, job, store.nth(0), store.nth(2), signal.nth(3)", source)
        self.assertIn("for (_ <- retained)", source)
        self.assertNotRegex(source, "RUN_ID|IDLE_READ|DECISION")

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both clause orders")
    def test_mork_agrees_on_both_orders_despite_different_bytes(self):
        for start in (self.first, self.second):
            state = self.choose(self.report(start, "one", "two"), "Augment")
            files = worker.recover(**self.peek(state))
            program = files["candidate"][2][3]
            self.assertNotEqual(program, program[::-1])
            with patch.object(learn, "CASES", [(key, status, "NA") for key, status in state[1][4]]):
                for clauses in (program, program[::-1], files["rollback"][1][4][3]):
                    learn_probe.check_mork(Path(os.environ["MORK_BIN"]), clauses)

    def reports_and_journal(self, state, statuses):
        """Keep each original Ready for MORK, even if the worker withdrew it."""
        _, base, comparison, _ = state[2]
        scope = [base, *comparison[1:3]]
        journal = []
        for name, status in zip(task_package.WORKERS, statuses, strict=True):
            if status == "Unknown":
                continue
            cmd = ready(state, name)
            self.assertEqual(cmd[5:], [comparison[4], state[1][2]])
            ref = "ready-" + name
            kind, state, *_ = self.issue(state, name, cmd, ref)
            self.assertEqual(kind, "Reported")
            # These symbols stand for the two exact terms above.
            journal.append(("Ready", name, ref, *cmd[1:4], "draft", "original"))
            if status == "Missing":
                kind, state, *_ = self.issue(state, name, ["Missing", *scope, ref], "lost-" + name)
                self.assertEqual(kind, "Reported")
        return state, scope, journal

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the recovered report writers")
    def test_mork_matches_recovered_writers_against_the_original_ready_commands(self):
        cases = []
        for start in (self.first, self.second):
            for statuses in product(("Unknown", "Ready", "Missing"), repeat=3):
                state, scope, journal = self.reports_and_journal(start, statuses)
                count = statuses.count("Ready")
                for mode in ("Augment", "Replace"):
                    cmd = ["Decide", *scope[1:], mode]
                    kind, active, *_ = self.issue(state, "owner", cmd, "adopt")
                    view = worker.recover(**self.peek(active))
                    self.assertEqual(kind, "Adopted" if count >= 2 else "Ignored")
                    if count >= 2:
                        self.assertEqual(view["reports"], state[2][3])
                        self.assertEqual(view["candidate"][1], scope)
                        reports = view["reports"]
                    else:
                        self.assertEqual(view, [])
                        reports = state[2][3]  # publication still open
                    latest = [("Latest", name, ref) for name, (_, ref) in reports.items() if ref]
                    facts = [("Require", "Reports"), ("Paused", *scope, "draft", "original"), *journal, *latest]
                    cases.append((facts, ("Pair",) if count >= 2 else None))
                    if count < 2:
                        continue
                    # A different base invalidates every report. Losing one
                    # writer still leaves a pair when all three were Ready.
                    cases.append(([facts[0], ("Paused", "other", *facts[1][2:]), *facts[2:]], None))
                    for name, (status, ref) in reports.items():
                        if status == "Ready":
                            fewer = [fact for fact in facts if fact != ("Latest", name, ref)]
                            cases.append((fewer, ("Pair",) if count == 3 else None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "task_package.mm2", cases)
        self.assertEqual(counts, dict(Pair=40, withheld=156))
