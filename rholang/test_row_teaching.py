"""The same slot results can justify different sealed lessons on separate copies."""
from copy import deepcopy
from itertools import permutations
import json
from unittest import TestCase

from . import evidence, gslt, mm2, recover, recover_probe, row_cells, row_teaching, row_worker
from .deploy import digest
from .row_race import ACTIVE, CORRECT, NOW
from .test_activation_race import RUN


def step(state, command, writer, role="runner", training="a"):
    return row_cells.transition(state, role, command, writer, run=RUN, training=training)


def start(keys, program=ACTIVE, training="a"):
    state, _ = step([], ["Begin", "genesis", "Open", program], "t", "agent", training)
    for key in keys:
        state, reply = step(state, ["CheckRow", "t", key], "by-" + key, training=training)
        assert reply["kind"] == "Checked"
    return state


def read(state, training="a"):
    same, reply = step(state, ["RowSnapshot"], "read", training=training)
    assert same == state
    return reply


def observe(state, training="a"):
    return row_teaching.observe(read(state, training), "read", run=RUN, ticket="t",
                                program=state[2], training=training)


class TeachingTests(TestCase):
    def test_only_the_new_copy_uses_the_frozen_scores_at_seal_time(self):
        original = row_cells.install(RUN, evidence.KEYS, "RowCells")
        self.assertEqual(digest(original), "54637ac21c529548b8810df3bfbb785c2cc67f2675f95513899252c968f5b7f5")
        term = row_cells.install(RUN, evidence.KEYS, "RowCells", training="a")
        self.assertNotRegex(term, r"FirstMismatch|LESSON_|ROW_|_PARTS|_PK|Reviewed|Adopted")
        self.assertIn(json.dumps(row_cells.scope(RUN, training="a")), term)
        self.assertIn('lesson!(scope.nth(4).nth(2), book, identity, 0, ["Covered", identity], *verdict)', term)
        self.assertIn('if (best < (score + 1))', term)
        selector = term.split("contract lesson(")[1].split("contract gather(")[0]
        self.assertIn('_ => out!([])', selector)
        self.assertEqual(selector.count('["Resume", key]'), 1)
        self.assertIn('[] => out!("Ignored", progress, [])', term.split("match action {")[1])
        self.assertEqual(term.split("contract checkOne(")[1].split("contract decideRows(")[0],
                         original.split("contract checkOne(")[1].split("contract decideRows(")[0])
        for bad in ("", "d", "aa", "ai", ["a"]):
            with self.assertRaises(ValueError):
                row_cells.install(RUN, evidence.KEYS, "RowCells", training=bad)
        for opts in (dict(strategy="FirstGap"), dict(retain=True), dict(split_c=True)):
            with self.assertRaises(ValueError):
                row_cells.install(RUN, evidence.KEYS, "RowCells", training="a", **opts)
        with self.assertRaises(ValueError):
            row_cells.install(RUN, evidence.KEYS, "RowShared", training="a")

    def test_same_book_different_seals_and_different_next_programs(self):
        self.assertEqual([n for _, n in row_teaching.policy("a")[2]], [0, 5, 5, 8, 7, 4, 7, 4])
        for order in permutations("abcd"):
            ranked, control = start(order), start(order, training=None)
            self.assertEqual(ranked[3], control[3])
            for state, training, chosen, successor in ((control, None, "c", NOW), (ranked, "a", "d", CORRECT)):
                sealed, _ = step(state, ["SealRows", "t"], "seal", training=training)
                if training:
                    decision = observe(sealed)
                else:
                    decision = row_worker.resume(read(sealed, None), "read", row_cells.scope(RUN), "t")
                self.assertEqual(decision[:4], ["Teach", "t", "seal", "by-" + chosen])
                _, key, status, due, label, _ = decision[-1]
                # Only the seal's example reaches an empty learner process.
                seen = ["Learning", {key: [status, due, label]}]
                view = dict(kind="Observed", effect=["Quiet"], state=[gslt.initial(), [], seen],
                            details=["read", "Open", recover.SEED])
                self.assertEqual(recover_probe.disposable(view), ["Propose", "genesis", "Open", mm2.source(successor)])

    def test_a_late_c_cannot_displace_d_or_cross_retirement(self):
        state = start("abd")
        self.assertEqual(observe(state), ["Ready"])
        finish = row_cells.prepare_check(state, "runner", ["CheckRow", "t", "c"], "late", run=RUN)
        for branch in (state, finish(state)[0]):
            sealed, reply = step(branch, ["SealRows", "t"], "seal")
            self.assertEqual(reply["details"], ["t", ["Teach", "d", "seal"], state[3]["d"]])
            self.assertEqual(observe(sealed), ["Teach", "t", "seal", *state[3]["d"]])
            self.assertEqual(finish(sealed)[1]["kind"], "Ignored")
            for role, signal in (("runner", ["SealRows", "t"]), ("owner", ["Decide", "t", "Replace"])):
                same, refusal = step(sealed, signal, "dup", role)
                self.assertEqual((same, refusal["kind"]), (sealed, "Ignored"))
        empty, _ = step(state, ["RetireTest", "t"], "retire", "owner")
        new, _ = step(empty, ["Begin", "genesis", "Open", ACTIVE], "other", "agent")
        self.assertEqual(finish(new)[1]["kind"], "Ignored")
        for role, signal in (("runner", ["SealRows", "t"]), ("agent", ["SealRows", "other"]),
                             ("runner", ["SealRows", "other", "d"]), ("runner", ["CheckRow", "other", "d", 8])):
            same, refusal = step(new, signal, "late", role)
            self.assertEqual((same, refusal["kind"]), (new, "Ignored"))

    def test_an_equal_score_requires_the_earlier_row_even_if_the_later_one_failed(self):
        # With b in training, c and d both eliminate four remaining programs.
        self.assertEqual(row_teaching.priority(row_teaching.policy("ab"))[:2], ["c", "d"])
        gap = start("abd", training="ab")
        self.assertEqual(observe(gap, "ab"), ["Gap", "c"])
        same, reply = step(gap, ["SealRows", "t"], "early", training="ab")
        self.assertEqual((same, reply["kind"], reply["details"]), (gap, "Gap", ["t", "c"]))
        for program, first in ((ACTIVE, "c"), (ACTIVE + NOW, "d")):
            done, _ = step(start("dc", program, "ab"), ["SealRows", "t"], "seal", training="ab")
            self.assertEqual(observe(done, "ab")[3], "by-" + first)

    def test_zero_scores_never_stand_in_for_results(self):
        training = "abce"
        self.assertTrue(all(n == 0 for _, n in row_teaching.policy(training)[2]))
        for missing in row_cells.ORDER:
            state = start([k for k in row_cells.ORDER if k != missing], CORRECT, training)
            self.assertEqual(observe(state, training), ["Gap", missing])
            self.assertEqual(step(state, ["SealRows", "t"], "early", training=training)[1]["kind"], "Gap")
        full = start("hgfedcba", CORRECT, training)
        done, _ = step(full, ["SealRows", "t"], "seal", training=training)
        self.assertEqual(observe(done, training), ["Covered", "t", "seal"])

    def test_an_occupied_malformed_slot_is_never_a_gap_or_a_lesson(self):
        # Inject a private fault. The runner cannot supply a row result.
        # h has lower priority than the earlier d witness or gap.
        for keys, bad, program in (("abd", "d", ACTIVE), ("abdh", "h", ACTIVE),
                                   ("abh", "h", ACTIVE), ("abcdefgh", "h", CORRECT)):
            for entry in ([], ["by", ["Unknown"]], ["by", ["Agreed", "extra"]],
                          ["by", ["Witness", bad]], ["by", ["Witness", "c", "Waiting", "Now", "Yes", "No"]],
                          ["by", ["Witness", bad, True, "Now", "Yes", "No"]],
                          [False, ["Agreed"]], ["", ["Agreed"]]):
                with self.subTest(keys=keys, entry=entry):
                    state = start(keys, program)
                    state[3][bad] = entry
                    original = deepcopy(state)
                    same, reply = step(state, ["SealRows", "t"], "seal")
                    self.assertEqual(same, original)
                    self.assertEqual(reply, dict(run=RUN, kind="Ignored", details=[], effect=["Quiet"],
                                                 state=[gslt.initial(), [], [*original[:3], []]]))
                    self.assertEqual(read(same)["details"], ["read", original])
                    with self.assertRaises(ValueError):
                        observe(same)
                    self.assertEqual(step(same, ["CheckRow", "t", bad], "retry")[1]["kind"], "Ignored")
                    self.assertEqual(step(same, ["RetireTest", "t"], "retire", "owner")[0], [])

    def test_a_real_failure_under_the_wrong_rule_is_not_a_valid_seal(self):
        done, _ = step(start("abcd"), ["SealRows", "t"], "seal")
        reply = read(done)
        with self.assertRaises(ValueError):
            row_worker.resume(reply, "read", done[1], "t")
        with self.assertRaises(ValueError):
            row_teaching.observe(reply, "read", run=RUN, ticket="t", program=ACTIVE, training="ab")
        for path, value in (((0,), "other"), ((1, 4, 2, 0, 1), False), ((1, 4, 1), ["a", "b"]),
                            ((1, 4, 2, 3, 1), 7), ((1, 5), list("abdcefgh")), ((2,), NOW),
                            ((3, "c", 1), ["Agreed"]), ((3, "c", 0), "by-d"), ((4, 1), "c"), ((4, 2), "by-d")):
            bad = deepcopy(reply)
            target = bad["details"][1]
            for item in path[:-1]:
                target = target[item]
            target[path[-1]] = value
            with self.assertRaises(ValueError):
                row_teaching.observe(bad, "read", run=RUN, ticket="t", program=ACTIVE, training="a")
