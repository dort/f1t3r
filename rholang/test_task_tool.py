"""Check the scripted open_tasks changes, recovery cuts and negative controls."""
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt import task_changes
from . import evidence, gslt, gslt_probe, helpers, learn, learn_probe, mm2, task_model, task_tool, task_worker


def definition(*statuses):
    return ["open_tasks", "NoArgs", "Ids", [["Include", [["Status", s]]] for s in statuses]]


FIRST = definition("open")
SECOND = definition("open", "waiting")


def programs():
    for n in (1, 2, 3):
        for statuses in permutations(task_changes.STATUSES, n):
            yield statuses, definition(*statuses)[-1]


class LanguageTests(unittest.TestCase):
    def test_installation_has_the_checker_but_no_task_program(self):
        source = task_tool.install("0" * 32, evidence.KEYS)
        self.assertNotRegex(source, r"BASE_RULES|INITIAL_FACTS|RUN_ID|\w+_PK|EXTENSION_")
        self.assertIn("@pending <<- cell", source)
        self.assertEqual(source.count("cell!("), 2)
        self.assertIn('["Tool", n, "propose"]', source)
        for rule in gslt.RULES:
            self.assertIn(gslt.compile_rule(rule), source)
        for _, program in programs():
            self.assertNotIn(json.dumps(program), source)
        self.assertIn("invokeTask!(ask.nth(1)", source)
        self.assertIn("invokeTask!(facts, n", source)
        self.assertIn('["Diverged"]', source)

    def test_all_programs_against_the_stage_four_specification(self):
        prior = ["draft", "check", "owner", "Extend", FIRST]
        accepted = []
        for statuses, program in programs():
            rule = dict(name="open_tasks", include=list(statuses))
            self.assertTrue(task_tool.legal(program))
            self.assertEqual(mm2.compile_program(mm2.source(program)), program)
            for request, active in (("create", []), ("include-waiting", prior)):
                reference = task_changes.examine(rule, request)
                result = task_tool.examine(program, active, [])
                self.assertEqual("error" in reference, result[0] == "Witness")
                if "error" not in reference:
                    accepted.append(statuses)
            for length in range(5):
                for order in product(task_changes.STATUSES, repeat=length):
                    rows = [[str(i), s] for i, s in enumerate(order)]
                    self.assertEqual(task_tool.select(program, rows), ["Ids", task_changes.select(rule, rows)])
        self.assertEqual(accepted, [("open",), ("open", "waiting"), ("waiting", "open")])

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 check")
    def test_mork_task_statuses(self):
        rows = [(key, s, "NA") for key, s in zip("abc", task_changes.STATUSES, strict=True)]
        with patch.object(learn, "CASES", rows):
            for _, program in programs():
                learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)


class TaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as root:
            path = Path(root) / "run"
            cls.result = gslt_probe.drive(path, "Replace", protocol="tasks")
            cls.header, *cls.trace = helpers.read(path / "trace.jsonl")

    def receipt(self, index):
        return deepcopy(self.trace[index - 1]["receipt"])

    def state(self, index):
        return self.receipt(index)["state"]

    def refused(self, state, actor, *commands):
        before = deepcopy(state)
        for cmd in commands:
            self.assertEqual(task_tool.transition(state, actor, cmd, "late"),
                             ("Ignored", before, ["Quiet"], []), cmd)

    def test_only_an_answer_to_the_current_question_can_introduce_code(self):
        state = self.state(4)
        valid = ["Define", "genesis", [], FIRST]
        for role in ("agent", "runner", "owner"):
            self.refused(state, role, ["Answer", ["Zero"], valid])
        self.refused(state, "helper", ["Answer", ["Next", ["Zero"]], valid],
                     ["Answer", ["Zero"], ["Define", "other", [], FIRST]], ["Propose", FIRST])
        for program in ([], FIRST[-1] * 2, SECOND[-1] * 2, [["Include", []]],
                        [["Include", [["Status", []]]]], [["Include", [["Status", "unknown"]]]],
                        [["Include", [["Due", "Now"]]]], [["Write", [["Status", "open"]]]]):
            self.refused(state, "helper", ["Answer", ["Zero"], [*valid[:3], [*FIRST[:3], program]]])
        for draft in (["shell", *FIRST[1:]], [FIRST[0], "Path", *FIRST[2:]], FIRST + ["extra"]):
            self.refused(state, "helper", ["Answer", ["Zero"], [*valid[:3], draft]])

    def test_worker_recovers_draft_without_authority_to_supply_a_verdict(self):
        r = self.receipt(48)
        run = self.header["run"]
        self.assertEqual(task_worker.inspect(r, run, "local-48"), ["Check", "local-46"])
        for other, read in (("wrong", "local-48"), (run, "local-47")):
            with self.assertRaises(ValueError):
                task_worker.inspect(r, other, read)
        state = r["state"]
        self.refused(state, "runner", ["Check", "local-36"], ["Check", "local-46", "Passed"])
        self.refused(state, "helper", ["Result", state[0][4][1], "propose", "Compared"])
        self.refused(state, "owner", ["Decide", "local-46", "local-40", "Replace"])
        for n in (5, 25, 44, 64, 80):
            offer = task_worker.inspect(self.receipt(n), run, f"local-{n}")
            self.assertEqual(offer, ["AwaitAnswer", *self.receipt(n-1)["effect"][1:]])

    def test_repair_requires_the_witness_from_this_specific_draft(self):
        for field, value in ((1, "other"), (-1, ["Witness", "waiting", "Yes", "No"])):
            offer = self.receipt(43)["effect"]
            offer[2][3][1][2][field] = value
            with self.assertRaisesRegex(ValueError, "counterexample"):
                task_model.propose(offer)

    def test_every_admitted_program_finishes_check_and_can_ask_again(self):
        for index in (4, 34, 43):
            state = self.state(index)
            facts, store, (_, parent) = state
            for statuses, program in programs():
                with self.subTest(index=index, statuses=statuses):
                    draft = ["Define", store[1], parent, [*FIRST[:3], program]]
                    answer = ["Answer", facts[4][1], draft]
                    kind, testing, *_ = task_tool.transition(state, "helper", answer, "ticket")
                    self.assertEqual(kind, "Proposed")
                    check = ["Check", "ticket"]
                    kind, after, effect, record = task_tool.transition(testing, "runner", check, "check")
                    want = {"open"} if index == 4 else {"open", "waiting"}
                    self.assertEqual(kind, "Compared" if set(statuses) == want else "Revise")
                    self.assertEqual(record[:4], [kind, "ticket", "check", parent])
                    self.assertEqual((after[1], effect), (store, ["Quiet"]))
                    self.assertEqual(after[0][3][1], ["Add", ["Did", "propose", record], facts[3][1]])
                    self.refused(after, "runner", check)
                    self.assertEqual(task_tool.transition(after, "agent", ["Step"], "ask")[0], "Ask")

    def test_hear_can_displace_compared_only_at_rest(self):
        for before, paused, events in ((11, 17, ("query", "create")), (50, 56, ("query", "include-waiting"))):
            for index in (before, paused):
                state = self.state(index)
                facts, store, record = state
                self.assertEqual(record[0], "Compared")
                for event in events:
                    signal = ["Event", facts[2][1], store[1], event]
                    if index == before:
                        self.refused(state, "agent", signal)
                        continue
                    kind, after, *_ = task_tool.transition(state, "agent", signal, "input")
                    self.assertEqual((kind, after[2]), ("Hear", [] if event == "query" else ["Lesson", []]))
                    self.assertEqual(after[0][3][1], ["Add", ["User", event], facts[3][1]])
                    self.refused(after, "owner", ["Decide", record[1], record[2], "Keep"])

    def test_repair_and_isolated_comparison_keep_the_original_until_pause(self):
        self.assertEqual(self.receipt(40)["details"][-1], ["Witness", "done", "No", "Yes"])
        for n in (36, 40, 46, 50, 56, 58):
            self.assertEqual(self.state(n)[1], self.state(34)[1])
        self.assertEqual(self.state(40)[2], ["Lesson", "local-36"])
        comparison = self.receipt(50)["details"]
        self.assertEqual(comparison[:5], ["Compared", "local-46", "local-50", "local-36", SECOND])
        a, ac = ["Ids", ["A"]], ["Ids", ["A", "C"]]
        self.assertEqual(comparison[-1], [["Keep", a, []], ["Augment", a, ac], ["Replace", ac, []]])
        self.assertEqual(self.state(50)[0][3][1], ["Add", ["Did", "propose", comparison],
                                                  self.state(46)[0][3][1]])
        decision = self.result["decisions"][1]
        self.refused(self.state(50), "owner", decision)
        self.refused(self.state(56), "owner", ["Decide", "local-36", "local-50", "Replace"],
                     ["Decide", "local-46", "local-40", "Replace"], [*decision[:3], "Extend"])

    def test_input_and_competing_decisions_consume_the_same_review_once(self):
        state = self.state(57)
        decision = self.result["decisions"][1]
        event = ["Event", state[0][2][1], "local-20", "query"]
        kind, changed, *_ = task_tool.transition(state, "agent", event, "new")
        self.assertEqual((kind, changed[2]), ("Hear", []))
        self.refused(changed, "owner", decision)
        for mode in ("Keep", "Augment", "Replace"):
            kind, chosen, *_ = task_tool.transition(state, "owner", [*decision[:3], mode], "winner")
            self.assertEqual(kind, "Kept" if mode == "Keep" else "Adopted")
            self.refused(chosen, "owner", *self.result["decisions"])
            if mode != "Keep":
                self.refused(chosen, "agent", event)

    def test_each_decision_and_rollback_of_an_augmentation(self):
        self.assertEqual(self.result["queries"], [[1, ["A"]], [2, ["A", "C"]], [3, ["A", "D"]]])
        with TemporaryDirectory() as root:
            for mode in ("Keep", "Augment"):
                path = Path(root) / mode
                result = gslt_probe.drive(path, mode, protocol="tasks")
                if mode == "Keep":
                    self.assertEqual(result["queries"], [[1, ["A"]], [1, ["A"]]])
                else:
                    self.assertEqual(result["queries"], [[1, ["A"]], [2, ["A"]], [3, ["A", "D"]]])
                    rows = helpers.read(path / "trace.jsonl")
                    self.assertEqual(rows[66]["receipt"]["details"][2], ["Ids", ["A", "C"]])
                    self.assertEqual(rows[66]["receipt"]["state"][0][3][1][1][-1], ["Ids", ["A"]])

    def test_rollback_preserves_rows_history_and_original_manifest_under_new_writer(self):
        self.assertEqual(self.state(73)[0], self.state(71)[0])
        self.assertEqual(self.state(73)[1], [3, "local-73", self.state(20)[1][2], [], self.state(71)[1][4]])
        self.assertEqual(self.state(73)[1][4][-2:], [["C", "waiting"], ["D", "open"]])
        state = self.state(87)
        self.refused(state, "owner", *self.result["decisions"], ["Rollback", "local-59"])
        event = ["Event", state[0][2][1], "local-73", "include-waiting"]
        _, heard, *_ = task_tool.transition(state, "agent", event, "restart")
        _, asked, offer, _ = task_tool.transition(heard, "agent", ["Step"], "ask")
        self.assertEqual(offer[2][1], state[1])

        def draft(base):
            return ["Answer", offer[1], ["Define", base, [], SECOND]]

        self.refused(asked, "helper", draft("local-20"), draft("local-59"))
        kind, proposed, *_ = task_tool.transition(asked, "helper", draft("local-73"), "fresh")
        self.assertEqual(kind, "Proposed")
        _, compared, *_ = task_tool.transition(proposed, "runner", ["Check", "fresh"], "new-check")
        self.assertEqual(compared[2][-1][-1], ["Replace", ["Ids", ["A", "C", "D"]], []])

    def test_replay_rejects_a_boolean_or_float_for_a_nested_revision(self):
        for value in (True, 1.0):
            for pos in (20, 24):
                changed = deepcopy(self.trace)
                receipt = changed[pos - 1]["receipt"]
                store = receipt["state"][1] if pos == 20 else receipt["effect"][2][1]
                self.assertEqual(store[0], 1)
                store[0] = value
                with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                    gslt_probe.execute(None, self.header, saved=iter(changed))

    def test_replay_requires_the_full_history(self):
        def replay(trace):
            return gslt_probe.execute(None, self.header, saved=iter(trace))
        self.assertEqual(replay(self.trace), self.result)
        for pos in (7, 20, 40, 46, 50, 59, 66, 73, 82):
            with self.assertRaises(ValueError):
                replay(self.trace[:pos-1])
            changed = deepcopy(self.trace)
            changed[pos-1]["receipt"]["details"] = []
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                replay(changed)
        for pos in (11, 50, 59, 73):
            changed = deepcopy(self.trace)
            changed[pos-1]["status"] = "pending"
            with self.assertRaises(ValueError):
                replay(changed)
