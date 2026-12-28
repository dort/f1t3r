"""Core rewrites, emitted match arms, isolated histories and review choices."""
import ast
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt import compare_agents
from . import gslt, gslt_probe, helpers
from .bound import LOCAL_KEYS

RULE = ["Rule", "Wants", "recall", ["Collect", "User"]]


def emitted(arm, actor, state, signal):
    """Read only the compiler's tiny list-pattern subset. No Rholang runtime is implied."""
    pattern, body = arm.split(" => { ")
    bindings = {}

    def bind(node, term):
        if isinstance(node, ast.Name):
            if node.id in bindings:
                raise ValueError("repeated binder")
            bindings[node.id] = term
            return True
        if isinstance(node, ast.Constant):
            return node.value == term
        return (isinstance(node, ast.List) and isinstance(term, list) and len(node.elts) == len(term)
                and all(bind(n, t) for n, t in zip(node.elts, term)))

    def read(node):
        if isinstance(node, ast.Name):
            return bindings[node.id]
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return read(node.left) + read(node.right)
        return [read(n) for n in node.elts]

    if not bind(ast.parse(pattern, mode="eval").body, [actor, state, signal]):
        return None
    if body.startswith("if"):
        guards = body.split(") {", 1)[0][4:].split(" and ")
        for equality in guards:
            a, b = equality.split(" == ")
            if bindings[a] != bindings[b]:
                return ["Ignored", state, ["Quiet"], []]
    expr = body.split("out!(", 1)[1].split(") }", 1)[0].replace(" ++ ", " + ")
    return read(ast.parse(expr, mode="eval").body)


class GrammarTests(unittest.TestCase):
    def test_compiled_reductions(self):
        source = gslt.install("1"*32, LOCAL_KEYS)
        self.assertFalse(re.search(r"BASE_RULES|INITIAL_FACTS|RUN_ID|\w+_PK", source))
        arms = source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        self.assertEqual(len(arms), 6)
        n = ["Zero"]
        k = ["Next", n]
        j = ["Next", k]
        state = gslt.initial()
        for actor, signal, expected in (
            ("agent", ["Event", "orchard"], "Hear"),
            ("agent", ["Step"], "Ask"),
            ("helper", ["Answer", k, ["Wants", "remember"]], "Ignored"),
            ("helper", ["Answer", n, ["Wants", "remember"]], "Act"),
            ("helper", ["Result", n, "unrelated", "saved"], "Ignored"),
            ("helper", ["Result", n, "remember", "saved"], "Note"),
            ("agent", ["Step"], "Ask"),
            ("helper", ["Answer", k, ["Says", "thinking"]], "Nag"),
            ("agent", ["Step"], "Ask"),
            ("helper", ["Answer", j, ["Rests"]], "Pause"),
        ):
            result = gslt.reduce(actor, state, signal)
            self.assertEqual(result[0], expected)
            matches = [r for arm in arms if (r := emitted(arm.strip(), actor, state, signal))]
            self.assertEqual(matches, [result])
            state = result[1]
        self.assertEqual(state[1], ["Turn", ["Rest"]])
        self.assertEqual(compare_agents.memories(state[3][1]), [
            ["Rested"], ["Nagged", "thinking"], ["Did", "remember", "saved"], ["User", "orchard"]])

    def test_only_bound_terms_of_the_right_sort_compile(self):
        for output in (["AskModel", "?missing", "?h"], ["AskModel", "?h", "?n"], ["Unknown"]):
            with self.assertRaises(ValueError):
                gslt.compile_rule(dict(gslt.RULES[1], output=output))

    def test_role_and_counter_are_part_of_the_rewrite(self):
        facts = compare_agents.input_step(gslt.initial(), "hello")
        for actor, n in [("agent", ["Zero"]), ("helper", ["Next", ["Zero"]])]:
            result = gslt.evaluate(actor, facts, ["Answer", n, ["Wants", "recall"]], [RULE, "Replace"])
            self.assertEqual(result, ["Ignored", facts, ["Quiet"], []])


class CopyTests(unittest.TestCase):
    def test_compare_all_histories(self):
        self.assertEqual(compare_agents.explore(), dict(histories=156, proposals=1404, copies=3744))

    def test_review_is_isolated_and_has_no_effect(self):
        snapshot = compare_agents.seed([["Says", "example"]])
        prior = deepcopy(snapshot)
        kind, state, output, report = gslt.transition([snapshot, [], []], "agent", ["Propose", RULE], "id")
        self.assertEqual((kind, state[0], state[1], output), ("Reviewed", prior, [], ["Quiet"]))
        self.assertEqual(report[0], "Overlap")
        old, aug, alt = report[2:]
        self.assertEqual(old[0][0], "Act")
        self.assertEqual(old[0][:3], aug[0][:3])
        self.assertEqual(alt[0][0], "Note")
        self.assertEqual(alt[0][2], ["Quiet"])
        self.assertEqual(alt[0][3], ["Collected", "User", ["sample", "event.0"]])
        self.assertEqual(old[1], aug[1])
        self.assertEqual(old[1], alt[1])
        aug[0][1][3].append("test-only")
        self.assertEqual(snapshot, prior)
        self.assertNotIn("test-only", json.dumps(old))

    def test_fault_in_copy_blocks_approval(self):
        original = gslt.evaluate

        def leak(actor, facts, signal, selection):
            output = original(actor, facts, signal, selection)
            if selection and selection[1] == "Augment" and output[0] == "Act":
                output[2] = ["Quiet"]
            return output

        with patch.object(gslt, "evaluate", leak):
            self.assertEqual(compare_agents.explore(1)["fault"], "trial violated the preservation conditions")

    def test_decision_bound_to_report_and_snapshot(self):
        state = [gslt.initial(), [], []]
        _, state, _, _ = gslt.transition(state, "agent", ["Propose", RULE], "test")
        for actor, decision in (("agent", ["Decide", "test", "Replace"]),
                                ("owner", ["Decide", "other", "Replace"]),
                                ("owner", ["Decide", "test", "Extend"])):
            self.assertEqual(gslt.transition(state, actor, decision, "d")[:2], ("Ignored", state))
        _, updated, _, _ = gslt.transition(state, "agent", ["Event", "new"], "e")
        self.assertEqual(updated[2], [])
        self.assertEqual(gslt.transition(updated, "owner", ["Decide", "test", "Replace"], "x")[0], "Ignored")

    def test_full_scenarios_and_audit(self):
        with TemporaryDirectory() as root:
            for choice in gslt_probe.CHOICES:
                path = Path(root) / choice
                summary = gslt_probe.drive(path, choice)
                self.assertEqual(gslt_probe.verify(path), summary)
                selected = summary["selected"]
                self.assertEqual(selected["effect"], "RunTool" if choice in ("Keep", "Augment") else "Quiet")
                self.assertEqual(selected["evidence"], [] if choice == "Keep" else
                                 ["Collected", "User", ["garden", "orchard"]])
                trace = path / "trace.jsonl"
                rows = helpers.read(trace)
                self.assertEqual(rows[-1]["receipt"]["state"][1:], [[], []])
                self.assertNotIn('"sample"', json.dumps(rows[-1]["receipt"]["state"]))
                review = next(row["receipt"] for row in rows[1:] if row["receipt"]["kind"] == "Reviewed")
                review["details"][-1][0][2] = ["RunTool", ["Zero"], "forged"]
                trace.write_text("".join(json.dumps(row)+"\n" for row in rows))
                with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                    gslt_probe.verify(path)
