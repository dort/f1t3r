"""Interrupt an isolated MM2 check before c. No signing, node or dispatch."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
import unittest

from . import evidence, gslt, learn, learn_probe, mm2, ordered_rows as rows
from . import recover, recover_probe, row_worker, task_probe
from .deferred_batch import contract
from .protocol import check_receipt
from .test_search import candidates

RUN = "8" * 32
ACTIVE = [["Open", [["Status", "Active"]]]]
NOW = [["Open", [["Due", "Now"]]]]
CORRECT = ACTIVE + [["Open", [["Status", "Waiting"]]]]


def begin(program, ticket="draft"):
    return rows.transition([], "agent", ["Begin", "genesis", "Open", program], ticket, run=RUN)[0]


def check(progress, keys, writer):
    signal = ["CheckRows", progress[0], list(keys)]
    return rows.transition(progress, "runner", signal, writer, run=RUN)


def observe(progress, read):
    same, reply = rows.transition(progress, "runner", ["RowBook"], read, run=RUN)
    assert same == progress
    return dict(receipt=reply, read=read, scope=rows.scope(RUN))


class OrderedRowsTests(unittest.TestCase):
    def test_private_checks_take_only_installed_rows_and_the_peek_preserves_the_book(self):
        source = rows.install(RUN, evidence.KEYS)
        self.assertNotRegex(source, r"ROW_|RUN_ID|_PK|PROTECTED_CASES|EXTENSION_|Reviewed|Adopted")
        for name in ("derive", "checkRows"):
            self.assertIn(contract("learn.rho", name), source)
        self.assertIn('checkRows!(program, "Open", [row], *tested)', source)
        self.assertIn("for (@key <- permit; @verdict <- tested)", source)
        self.assertIn("for (@one, @first <- left; @two, @second <- right)", source)
        self.assertEqual(source.count(" <<- cell"), 1)
        self.assertEqual(source.count(" <- cell"), 1)
        self.assertEqual(source.count("cell!("), 2)
        self.assertIn(rows.VERSION, source)

    def test_open_requires_string_values_even_inside_a_conjunction(self):
        source = rows.install(RUN, evidence.KEYS)
        self.assertIn('["Open", [[p, String]]]', source)
        self.assertIn('["Open", [[p, String], [q, String]]]', source)
        for program in ([], ACTIVE * 3, [["Open", [["Status", []]]]],
                        [["Open", [["Status", "Active"], ["Due", ["Now"]]]]],
                        [["Open", [["Want", "Yes"]]]], [["Attention", [["Due", "Now"]]]]):
            self.assertEqual(begin(program), [])

    def test_lose_the_worker_after_d_and_resume_only_c(self):
        for program, chosen, source, next_program in (
            (ACTIVE, "c", "late", NOW),
            (ACTIVE + NOW, "d", "early", CORRECT),
        ):
            progress, _ = check(begin(program), "ab", "pair")
            progress, _ = check(progress, "d", "early")
            self.assertEqual(progress[3]["d"], ["early", ["Witness", "d", "Waiting", "Later", "Yes", "No"]])
            request = task_probe.isolated(row_worker, **observe(progress, "after-loss"))
            self.assertEqual(request, ["CheckRows", "draft", ["c"]])
            done, reply = rows.transition(progress, "runner", request, "late", run=RUN)
            self.assertEqual(reply["details"], ["Teach", chosen, "late"])
            self.assertEqual(done[3], {**progress[3], "c": ["late", rows.verdict(program, "c")]})
            lesson = task_probe.isolated(row_worker, **observe(done, "after-close"))
            self.assertEqual(lesson, ["Teach", "draft", "late", source, learn.example(program, "Open")])
            # Give the isolated learner only the same example as serial Revise.
            _, key, status, due, want, _ = lesson[-1]
            state = [gslt.initial(), [], ["Learning", {key: [status, due, want]}]]
            signal = ["Propose", "genesis", "Open", program]
            kind, serial, effect, witness = recover.transition([gslt.initial(), [], []], "agent", signal, "draft")
            self.assertEqual((kind, serial, effect, witness), ("Revise", state, ["Quiet"], lesson[-1]))
            view = dict(kind="Observed", effect=["Quiet"], state=state, details=["read", "Open", recover.SEED])
            self.assertEqual(recover_probe.disposable(view), ["Propose", "genesis", "Open", mm2.source(next_program)])

    def test_each_order_stops_on_the_first_failure_in_the_installed_order(self):
        for program in (ACTIVE, ACTIVE + NOW):
            for order in permutations("abcd"):
                progress = begin(program)
                for key in order:
                    before = progress
                    progress, result = check(progress, key, "test-" + key)
                    if before[4][0] == "Teach":
                        self.assertEqual((result["kind"], progress), ("Ignored", before))
                    self.assertEqual(result["effect"], ["Quiet"])
                lesson = row_worker.resume(**observe(progress, "read"))
                self.assertEqual(lesson[-1], learn.example(program, "Open"))
                self.assertEqual(lesson[3], "test-" + lesson[-1][1])

    def test_all_open_drafts_in_both_pair_orders_and_the_complete_pass(self):
        for schedule, batches, evaluations in (
            ("a b c d e f g h", 63, 63), ("ab cd ef gh", 46, 92), ("hg fe dc ba", 144, 288),
        ):
            groups = schedule.split()
            runs = commands = checked = passed = 0
            for program in candidates("Open"):
                runs += 1
                progress = begin(program)
                for keys in groups:
                    progress, reply = check(progress, keys, "pair-" + keys)
                    self.assertEqual(reply["state"][:2], [gslt.initial(), []])
                    self.assertEqual(reply["kind"], "Checked")
                    commands += 1
                    checked += len(keys)
                    if progress[4][0] != "Resume":
                        break
                result = row_worker.resume(**observe(progress, "read"))
                serial = learn.example(program, "Open")
                if serial[0] == "Passed":
                    passed += 1
                    self.assertEqual(result, ["Covered", "draft", "pair-" + groups[-1]])
                    self.assertEqual(set(progress[3]), set(rows.TABLE))
                else:
                    self.assertEqual(result[-1], serial)
            self.assertEqual((runs, passed, commands, checked), (36, 1, batches, evaluations))
        progress, _ = check(begin(CORRECT), "cd", "first")
        for keys in ("ab", "ef", "gh"):
            progress, _ = check(progress, keys, keys)
        self.assertEqual(task_probe.isolated(row_worker, **observe(progress, "final")), ["Covered", "draft", "gh"])

    def test_a_duplicate_or_stale_command_cannot_complete_a_later_evaluation(self):
        first, _ = check(begin(ACTIVE), "d", "early")
        for actor, command in (
            ("agent", ["CheckRows", "draft", ["a"]]),
            ("runner", ["CheckRows", "draft", ["d", "c"]]),
            ("runner", ["CheckRows", "draft", ["a", "a"]]),
            ("runner", ["CheckRows", "draft", ["x"]]),
            ("runner", ["CheckRows", "draft", [["c", "Agreed"]]]),
            ("runner", ["CheckRows", "draft", ["c"], ["Agreed"]]),
            ("runner", ["RetireTest", "draft"]),
            ("owner", ["Decide", "draft", "Replace"]),
            ("agent", ["Begin", "genesis", "Open", ACTIVE]),
        ):
            same, reply = rows.transition(first, actor, command, "copy", run=RUN)
            self.assertEqual((same, reply["kind"], reply["effect"]), (first, "Ignored", ["Quiet"]))
        old = row_worker.resume(**observe(first, "read"))
        empty, _ = rows.transition(first, "owner", ["RetireTest", "draft"], "retired", run=RUN)
        self.assertEqual(empty, [])
        current = begin(ACTIVE, "again")
        same, reply = rows.transition(current, "runner", old, "stale", run=RUN)
        self.assertEqual((same, reply["kind"], same[3]), (current, "Ignored", {}))

    def test_a_read_cannot_move_a_later_witness_across_a_gap(self):
        progress, _ = check(begin(ACTIVE), "ab", "pair")
        progress, _ = check(progress, "d", "failure")
        job = observe(progress, "read")
        for wrong in (["Teach", "d", "failure"], ["Resume", "e"], ["Covered", "pair"]):
            altered = deepcopy(job)
            altered["receipt"]["details"][1][4] = wrong
            with self.assertRaises(ValueError):
                row_worker.resume(**altered)
        with self.assertRaises(ValueError):
            row_worker.resume(**dict(job, scope=rows.scope("7" * 32)))
        # A plausible substituted writer still needs a checked receipt.
        altered = deepcopy(job)
        altered["receipt"]["details"][1][3]["d"][0] = "different"
        self.assertEqual(row_worker.resume(**altered), row_worker.resume(**job))
        with self.assertRaises(ValueError):
            check_receipt(altered["receipt"], job["receipt"])

    @unittest.skipUnless(os.environ.get("MORK_BIN"), "set MORK_BIN for the ground checks")
    def test_mork_agrees_on_the_interrupted_and_successor_programs(self):
        for program in (ACTIVE, ACTIVE + NOW, NOW, CORRECT):
            learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)
