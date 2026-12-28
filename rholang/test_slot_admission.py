"""Recover the c claim separately from the result, seal and unobservable submissions."""
from copy import deepcopy
from itertools import permutations
from unittest import TestCase
from unittest.mock import patch

from . import evidence, learn, ordered_rows, row_cells, row_worker, slot_admission
from .row_race import ACTIVE, CORRECT, NOW
from .test_row_cells import RUN, start
from .test_search import candidates

ADMIT = ["AdmitRow", "draft", "c"]
FINISH = ["FinishRow", "draft", "c", "claim"]
SEAL = ["SealRows", "draft"]


def step(state, signal, writer, role="runner"):
    return slot_admission.transition(state, role, signal, writer, run=RUN)


def filled(program, keys):
    state = start(program), None
    for key in keys:
        state, reply = step(state, ["CheckRow", "draft", key], "by-" + key)
        assert reply["kind"] == "Checked"
    return state


def read(state):
    same, reply = step(state, ["SlotSnapshot"], "read")
    assert same == state
    return reply


def observe(state):
    return slot_admission.observe(read(state), "read", run=RUN, ticket="draft", program=state[0][2])


class SlotAdmissionTests(TestCase):
    def test_only_the_private_c_route_changes_and_the_peek_is_atomic(self):
        term = row_cells.install(RUN, evidence.KEYS, "RowCells", split_c=True)
        self.assertNotRegex(term, r"ROW_|_PARTS|WAITING_ROW|SNAPSHOT_|RowSnapshot|RowPlan|Adopted|Reviewed")
        self.assertEqual(term.count(" & "), 8)
        self.assertEqual(term.count(" <<- cell"), 1)
        self.assertIn("@part2 <<- slotC", term)
        self.assertIn("slotView!(identity, [ticket, scope, program, book, seal], part2, *out)", term)
        self.assertNotIn('["runner", "c"] => checkOne!', term)
        self.assertIn('["runner", "d"] => checkOne!', term)
        checks = term.split("contract admitOne(")[1].split("contract slotView(")[0]
        self.assertNotRegex(checks, r"slot[A-BD-H]|cell")
        self.assertIn('slotC!(job, {"claim": identity})', checks)
        self.assertIn('for (@checked, @entry <- result; @current, @book <- slotC)', checks)
        self.assertIn('current == job and book == part and checked == "c"', checks)
        self.assertIn('slotC!(current, book.set(checked, entry))', checks)
        self.assertIn('slotC!(current, book) | out!("Ignored", [])', checks)
        with self.assertRaises(ValueError):
            row_cells.install(RUN, evidence.KEYS, "RowShared", split_c=True)

    def test_discard_both_replies_and_all_submission_records(self):
        for draft, key in ((ACTIVE, "c"), (ACTIVE + NOW, "d")):
            before = filled(draft, "abd")
            # No read can see a submission before settlement. Even a
            # private evaluation in progress leaves the claim unchanged.
            self.assertEqual(observe(before), dict(slot=["Free"], prefix=["Gap", "c"], commands=[]))
            admitted, _ = step(before, ADMIT, "claim")
            self.assertEqual(read(before)["details"][:2], read(admitted)["details"][:2])
            self.assertEqual(observe(admitted), dict(slot=["Admitted", "claim"], prefix=["Gap", "c"], commands=[]))
            finish = slot_admission.prepare_finish(admitted, "runner", FINISH, "by-c", run=RUN)
            gap, reply = step(admitted, SEAL, "early")
            self.assertEqual((gap, reply["kind"]), (admitted, "Gap"))
            self.assertEqual(observe(gap), observe(admitted))
            done, _ = finish(gap)
            completed = ["Completed", "claim", "by-c"]
            self.assertEqual(observe(done), dict(slot=completed, prefix=["Ready"], commands=[]))
            sealed, _ = step(done, SEAL, "seal")
            lesson = ["Teach", "draft", "seal", "by-" + key, learn.example(draft, "Open")]
            self.assertEqual(observe(sealed), dict(slot=completed, prefix=lesson, commands=[]))

    def test_admission_and_completion_each_commute_with_d(self):
        for pair in permutations((ADMIT, ["CheckRow", "draft", "d"])):
            state = filled(ACTIVE, "ab")
            for signal in pair:
                state, _ = step(state, signal, "claim" if signal == ADMIT else "by-d")
            self.assertEqual(state, (filled(ACTIVE, "abd")[0], "claim"))
        for draft in (ACTIVE, ACTIVE + NOW):
            state, _ = step(filled(draft, "ab"), ADMIT, "claim")
            c = slot_admission.prepare_finish(state, "runner", FINISH, "by-c", run=RUN)

            def d(current):
                return step(current, ["CheckRow", "draft", "d"], "by-d")

            for first, second in permutations((c, d)):
                partial, _ = first(state)
                final, _ = second(partial)
                self.assertEqual(set(final[0][3]), set("abcd"))
                self.assertEqual(final[0][3]["d"][0], "by-d")
                self.assertEqual(observe(final)["slot"], ["Completed", "claim", "by-c"])

    def test_a_discarded_sibling_with_no_retry_leaves_the_same_read_as_a_refusal(self):
        base = filled(ACTIVE, "abd")
        # Two private proposals can each see a free slot. Pick one history
        # to keep. No assumption that the node carries the other deploy again.
        proposals = {writer: step(base, ADMIT, writer) for writer in ("left", "right")}
        for winner, rival in permutations(proposals):
            kept, accepted = proposals[winner]
            self.assertEqual(accepted["details"], ["draft", "c", winner])
            self.assertEqual(proposals[rival][1]["kind"], "Admitted")
            retried, refused = step(kept, ADMIT, rival)
            self.assertEqual(refused["kind"], "Ignored")
            self.assertEqual(read(retried), read(kept))
            self.assertEqual(observe(kept), dict(slot=["Admitted", winner], prefix=["Gap", "c"], commands=[]))
            for state in (kept, retried):
                wrong = ["FinishRow", "draft", "c", rival]
                same, reply = step(state, wrong, "wrong")
                self.assertEqual((same, reply["kind"]), (state, "Ignored"))
                complete, _ = step(state, ["FinishRow", "draft", "c", winner], "done")
                self.assertEqual(observe(complete), dict(slot=["Completed", winner, "done"],
                                                         prefix=["Ready"], commands=[]))

    def test_no_bypass_or_relabelling_and_one_writer_after_two_private_evaluations(self):
        before = filled(ACTIVE, "abd")
        for first, rival in permutations(("claim", "rival")):
            state, reply = step(before, ADMIT, first)
            self.assertEqual(reply["details"], ["draft", "c", first])
            for signal, role in ((ADMIT, "runner"), (["FinishRow", "draft", "c", rival], "runner"),
                                 (["CheckRow", "draft", "c"], "runner"), (["SlotSnapshot"], "helper"),
                                 (["FinishRow", "draft", "c", first, ["Agreed"]], "runner")):
                same, reply = step(state, signal, rival, role)
                self.assertEqual((same, reply["kind"]), (state, "Ignored"))
        state, _ = step(before, ADMIT, "claim")
        for signal in (ADMIT, FINISH):
            for role in ("agent", "owner", "helper"):
                current = before if signal == ADMIT else state
                self.assertEqual(step(current, signal, "other", role)[1]["kind"], "Ignored")
        for signal in (FINISH, ["AdmitRow", "draft", "d"], ["AdmitRow", "old", "c"],
                       ["CheckRow", "draft", "c"], ["RowSnapshot"]):
            self.assertEqual(step(before, signal, "other")[1]["kind"], "Ignored")
        with patch.object(ordered_rows, "verdict", wraps=ordered_rows.verdict) as evaluate:
            copies = [slot_admission.prepare_finish(state, "runner", FINISH, w, run=RUN) for w in ("one", "two")]
            self.assertEqual(evaluate.call_count, 2)
        for winner, late in permutations(copies):
            done, checked = winner(state)
            self.assertEqual(checked["details"], ["draft", "c", "claim", done[0][3]["c"]])
            sealed, _ = step(done, SEAL, "seal")
            retired, _ = step(state, ["RetireTest", "draft"], "retired", "owner")
            self.assertEqual(read(retired)["details"], ["read", []])
            again, _ = step(retired, ["Begin", "genesis", "Open", ACTIVE], "new", "agent")
            again, _ = step(again, ["AdmitRow", "new", "c"], "new-claim")
            for current in (done, sealed, retired, again):
                same, reply = late(current)
                self.assertEqual((same, reply["kind"]), (current, "Ignored"))
                self.assertIsNone(slot_admission.prepare_finish(current, "runner", FINISH, "extra", run=RUN))

    def test_an_earlier_lesson_closes_c_without_erasing_its_admission(self):
        admitted, _ = step(filled(NOW, "ab"), ADMIT, "claim")
        late = slot_admission.prepare_finish(admitted, "runner", FINISH, "by-c", run=RUN)
        sealed, _ = step(admitted, SEAL, "seal")
        same, reply = late(sealed)
        self.assertEqual((same, reply["kind"]), (sealed, "Ignored"))
        self.assertEqual(observe(same), dict(slot=["Admitted", "claim"], commands=[],
                                             prefix=["Teach", "draft", "seal", "by-b", learn.example(NOW, "Open")]))

    def test_every_full_book_selects_the_serial_example_or_coverage(self):
        for program in candidates("Open"):
            state, _ = step(filled(program, "hgfedba"), ADMIT, "claim")
            state, _ = step(state, FINISH, "by-c")
            state, _ = step(state, SEAL, "seal")
            serial = learn.example(program, "Open")
            result = observe(state)
            self.assertEqual(result["slot"], ["Completed", "claim", "by-c"])
            if program == CORRECT:
                self.assertEqual(result["prefix"], ["Covered", "draft", "seal"])
            else:
                self.assertEqual(result["prefix"], ["Teach", "draft", "seal", "by-" + serial[1], serial])

    def test_reject_unbound_admissions_and_substituted_results_even_past_the_lesson(self):
        state, _ = step(filled(ACTIVE, "abd"), ADMIT, "claim")
        state, _ = step(state, FINISH, "by-c")
        state, _ = step(state, SEAL, "seal")
        good = read(state)
        with self.assertRaises(ValueError):
            row_worker.resume(good, "read", row_cells.scope(RUN), "draft")
        for path, value in (
            (("kind",), "RowSnapshot"), (("run",), "other"), (("effect",), ["RunTool"]),
            (("details", 0), "other"), (("details", 1, 0), "other"), (("details", 1, 2), CORRECT),
            (("details", 1, 1, 4), "other"), (("details", 1, 3, "d", 1), ["Agreed"]),
            (("details", 1, 4, 1), "d"), (("details", 2), []), (("details", 2), ["Free"]),
            *((("details", 2, 1), i) for i in ("", "draft", "read", "seal", "by-c", "by-d")),
        ):
            altered = deepcopy(good)
            obj = altered
            for field in path[:-1]:
                obj = obj[field]
            obj[path[-1]] = value
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                slot_admission.observe(altered, "read", run=RUN, ticket="draft", program=ACTIVE, isolated=False)
