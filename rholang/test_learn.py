"""The learned program, its adoption boundary and its effect on subsequent conversations."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import gslt, gslt_probe, helpers, learn, learn_probe, mm2
from .bound import LOCAL_KEYS

EXAMPLE = Path(__file__).resolve().parents[1] / "experiments/gslt/promises.mm2"
SOURCE = EXAMPLE.read_text()
RULES = SOURCE[SOURCE.index("(exec 0"):]
PROGRAM = mm2.compile_program(RULES)
OPEN, ATTENTION = PROGRAM[:2], PROGRAM[2:]


class LanguageTests(unittest.TestCase):
    def test_protected_table_covers_the_ledger_domain(self):
        # The learner and the MM2 example can agree even if both omit a case.
        # Check the domain and labels independently of either program.
        expected = []
        for status in ("Active", "Waiting", "Delivered", "Superseded"):
            opened = "Yes" if status in ("Active", "Waiting") else "No"
            for due in ("Now", "Later"):
                attention = opened if due == "Now" else "No"
                expected.append([status, due, opened, attention])
        self.assertCountEqual([row[1:] for row in learn.CASES], expected)
        # The controller saves counterexamples by key.
        self.assertEqual(len({row[0] for row in learn.CASES}), len(expected))

    def test_one_common_variable_and_ordered_join(self):
        rules = mm2.compile_program("; ignored\n" + RULES.replace("$p", "$promise"))
        self.assertEqual(mm2.source(rules), RULES)
        facts = mm2.expressions(SOURCE[:SOURCE.index("(exec 0")])
        self.assertEqual(facts, [term for k, s, d, *_ in learn.CASES
                                 for term in (["Status", k, s], ["Due", k, d])])
        for _, status, due, first, second in learn.CASES:
            derived = mm2.derive(rules, status, due)
            self.assertEqual(("Open", "Yes") in derived, first == "Yes")
            self.assertEqual(("Attention", "Yes") in derived, second == "Yes")
        self.assertNotIn(("Attention", "Yes"), mm2.derive(ATTENTION + OPEN, "Active", "Now"))

    def test_outside_the_fragment(self):
        for text in ("", RULES[:-2], RULES.replace("exec 1", "exec 2"),
                     RULES.replace("Due $p", "Due $q"), RULES.replace("Open $p Yes", "Open $q Yes"),
                     RULES.replace("Active", "$unbound"), RULES.replace("Active", "(Nested Name)"),
                     RULES.replace("(Open $p Yes)", "(Open $p Yes) (Other $p Yes)"),
                     RULES.replace("Yes", "No"), RULES + "(exec 3 (, ) (, ))"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                mm2.compile_program(text)

    def test_shared_compiler_installs_tests_and_no_learned_rules(self):
        source = learn.install("1"*32, LOCAL_KEYS)
        self.assertNotRegex(source, r"BASE_RULES|INITIAL_FACTS|RUN_ID|\w+_PK|PROTECTED_CASES|EXTENSION_")
        self.assertIn(json.dumps(learn.CASES), source)
        self.assertNotIn(json.dumps(OPEN), source)
        for rule in gslt.RULES:
            self.assertIn(gslt.compile_rule(rule), source)
        self.assertEqual(source.split("  contract entry(")[1],
                         gslt.install("1"*32, LOCAL_KEYS).split("  contract entry(")[1])


class AdoptionTests(unittest.TestCase):
    def setUp(self):
        self.initial = [gslt.initial(), [], []]

    def test_only_fresh_conclusions_and_one_counterexample(self):
        for delta in ([], OPEN * 2, ATTENTION, [["Open", [["Open", "Yes"]]]],
                      [["Open", [["RunTool", "Now"]]]]):
            result = learn.transition(self.initial, "agent", ["Propose", "genesis", "Open", delta], "x")
            self.assertEqual(result, ("Ignored", self.initial, ["Quiet"], []))
        bad = ["Propose", "genesis", "Open", OPEN[:1]]
        self.assertEqual(learn.transition(self.initial, "agent", bad, "x"),
                         ("Revise", self.initial, ["Quiet"], ["Witness", "c", "Waiting", "Now", "Yes", "No"]))

    def test_review_is_bound_to_parent_owner_and_idle_snapshot(self):
        proposal = ["Propose", "genesis", "Open", OPEN]
        _, pending, _, _ = learn.transition(self.initial, "agent", proposal, "one")
        decide = ["Decide", "one", "Replace"]
        for actor, signal in (("agent", decide), ("helper", decide), ("owner", ["Decide", "old", "Replace"])):
            self.assertEqual(learn.transition(pending, actor, signal, "x")[:2], ("Ignored", pending))
        _, changed, _, _ = learn.transition(pending, "agent", ["Event", "new"], "e")
        self.assertEqual(changed[2], [])
        self.assertEqual(learn.transition(changed, "owner", decide, "x")[0], "Ignored")
        _, first, _, _ = learn.transition(pending, "owner", decide, "d")
        stale = ["Propose", "genesis", "Attention", ATTENTION]
        self.assertEqual(learn.transition(first, "agent", stale, "x")[0], "Ignored")
        _, pending, _, _ = learn.transition(first, "agent", ["Propose", "one", "Attention", ATTENTION], "two")
        _, both, _, _ = learn.transition(pending, "owner", ["Decide", "two", "Augment"], "d2")
        self.assertEqual(learn.program(both[1]), OPEN + ATTENTION)
        self.assertEqual(learn.transition(both, "owner", ["Retire", "one"], "x")[0], "Ignored")
        self.assertEqual(learn.transition(both, "owner", ["Retire", "two"], "x")[:2], ("Retired", first))

    def test_divergent_copy_prevents_decision(self):
        with TemporaryDirectory() as tmp, patch.object(learn, "query", return_value=["Ids", []]):
            path = Path(tmp) / "bad"
            with self.assertRaisesRegex(ValueError, "disagreed with the service"):
                gslt_probe.drive(path, "Replace", protocol="learn")
            rows = helpers.read(path / "trace.jsonl")
            self.assertEqual(rows[-1]["receipt"]["kind"], "Reviewed")
            self.assertFalse(any((row.get("signal") or [""])[0] == "Decide" for row in rows))

    def test_unobserved_external_edit_invalidates_a_passing_rule(self):
        service = learn_probe.Ledger()
        facts = gslt.initial()
        row = service.update("A", "Active", "Now")
        facts[3][1] = ["Add", ["Did", "ledger", row], ["Nil"]]
        kind, pending, _, _ = learn.transition(
            [facts, [], []], "agent", ["Propose", "genesis", "Open", OPEN], "one")
        self.assertEqual(kind, "Reviewed")
        service.update("A", "Delivered", "Now")
        with self.assertRaisesRegex(ValueError, "disagreed with the service at turn 0"):
            learn_probe.trials(pending, service)
        self.assertEqual(service.answer("Open"), ["Ids", []])
        self.assertEqual(learn.query(facts, OPEN, "Open"), ["Ids", ["A"]])

    def test_failed_oracle_prevents_proposal(self):
        def mismatch(program):
            raise ValueError("MM2 mismatch")

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad"
            with self.assertRaisesRegex(ValueError, "MM2 mismatch"):
                gslt_probe.drive(path, "Replace", protocol="learn", check_program=mismatch)
            rows = helpers.read(path / "trace.jsonl")
            self.assertEqual(rows[-1]["receipt"]["kind"], "Pause")


class ExperimentTests(unittest.TestCase):
    def test_all_modes_and_replay(self):
        with TemporaryDirectory() as tmp:
            for choice in learn.MODES:
                path = Path(tmp) / choice
                report = gslt_probe.drive(path, choice, protocol="learn")
                self.assertEqual(gslt_probe.verify(path), report)
                self.assertEqual(report["installed"], "" if choice == "Keep" else RULES)
                lessons = report["lessons"]
                self.assertEqual(len(lessons), 1 if choice == "Keep" else 2)
                for i, lesson in enumerate(lessons):
                    self.assertEqual(lesson["outcome"], ["Ids", ["A"]])
                    self.assertEqual(lesson["external_query"], choice != "Replace")
                    self.assertEqual([d["verdict"] for d in lesson["drafts"]], ["Revise"]*(2+i) + ["Reviewed"])
                    before = 12 if i and choice == "Replace" else 13
                    for mode, count in zip(learn.MODES, (before, before, before - 7 + i)):
                        self.assertEqual(lesson["copies"][mode], dict(turns=13, model_requests=26,
                                                                     tool_requests=count))
                trace = path / "trace.jsonl"
                rows = helpers.read(trace)
                self.assertNotIn('"B"', json.dumps(rows[-1]["receipt"]["state"]))
                if choice != "Keep":
                    self.assertEqual(lessons[1]["drafts"][1]["report"],
                                     ["Witness", "e", "Delivered", "Now", "No", "Yes"])
                failed = next(row["receipt"] for row in rows[1:] if row["receipt"]["kind"] == "Revise")
                failed["details"][1] = "different"
                trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
                with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                    gslt_probe.verify(path)

    @unittest.skipUnless(os.environ.get("MORK_BIN"), "set MORK_BIN to run the native comparison")
    def test_every_draft_in_mork(self):
        checked = []

        def compare(program):
            learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)
            checked.append(mm2.source(program))

        with TemporaryDirectory() as tmp:
            report = gslt_probe.drive(Path(tmp) / "native", "Replace", protocol="learn", check_program=compare)
            drafts = [draft["source"] for lesson in report["lessons"] for draft in lesson["drafts"]]
            self.assertEqual(len(checked), 7)
            self.assertEqual(checked, drafts)
            self.assertEqual(checked[-1], RULES)
