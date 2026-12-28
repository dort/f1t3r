"""A settled row admission can outlive a missing worker or completion reply."""
from copy import deepcopy
from itertools import permutations
import unittest

from . import admitted_rows as rows, evidence, gslt, learn, ordered_rows, row_worker, task_probe
from .protocol import check_receipt
from .test_ordered_rows import ACTIVE, CORRECT, NOW, RUN
from .test_search import candidates


def begin(program, ticket="draft"):
    return rows.transition([], "agent", ["Begin", "genesis", "Open", program], ticket, run=RUN)[0]


def admit(state, keys, writer):
    return rows.transition(state, "runner", ["AdmitRows", state[0][0], list(keys)], writer, run=RUN)[0]


def finish(state, key, writer):
    admission, keys = state[1][key]
    command = ["FinishRows", state[0][0], admission, keys[0]]
    return rows.transition(state, "runner", command, writer, run=RUN)


def complete(state, keys, writer):
    return finish(admit(state, keys, "admit-" + writer), keys[0], writer)[0]


def observation(state, read="read"):
    same, receipt = rows.transition(state, "runner", ["RowAdmissions"], read, run=RUN)
    assert state == same
    return dict(receipt=receipt, read=read, scope=ordered_rows.scope(RUN), evaluation="draft")


class AdmissionsTests(unittest.TestCase):
    def test_wait_for_the_private_check_before_taking_the_live_book(self):
        term = rows.install(RUN, evidence.KEYS)
        self.assertNotRegex(term, r"ROW_|RUN_ID|_PK|EXTENSION_|Adopted|Reviewed|RowBook")
        self.assertEqual(term.count(" <<- cell"), 2)
        self.assertEqual(term.count(" <- cell"), 1)
        self.assertEqual(term.count("cell!("), 2)
        self.assertNotIn('"CheckRows"', term)
        self.assertIn("collectRows!(program,", term)
        self.assertIn("for (@checked <- prepared; @facts, @active, @progress <- cell)", term)
        self.assertIn("claims.get(first) == [admission, keys]", term)
        self.assertIn("lesson!(", term)
        self.assertIn("for (@one, @first <- left; @two, @second <- right)", term)
        self.assertNotIn("AdmitRows", ordered_rows.install(RUN, evidence.KEYS))

    def test_interrupt_after_c_admission_then_lose_the_completion_reply(self):
        for program, chosen, witness in ((ACTIVE, "c", "late"), (ACTIVE + NOW, "d", "early")):
            prior = complete(complete(begin(program), "ab", "pair"), "d", "early")
            request = task_probe.isolated(row_worker, **observation(prior, "gap"))
            self.assertEqual(request, ["AdmitRows", "draft", ["c"]])
            pending, reply = rows.transition(prior, "runner", request, "claim-c", run=RUN)
            self.assertEqual(reply["details"], ["draft", "claim-c", ["c"]])
            self.assertEqual(pending[0], prior[0])
            self.assertEqual(task_probe.isolated(row_worker, **observation(pending, "before")),
                             ["Await", "draft", "claim-c", ["c"]])
            # Only the original outstanding completion is supplied, never a retry from Await.
            done, receipt = finish(pending, "c", "late")
            self.assertEqual(receipt["details"], ["Teach", chosen, "late"])
            self.assertEqual(done[1], pending[1])
            self.assertEqual(done[0][3]["d"], ["early", ordered_rows.verdict(program, "d")])
            self.assertEqual(task_probe.isolated(row_worker, **observation(done, "after")),
                             ["Teach", "draft", "late", witness, learn.example(program, "Open")])
            self.assertEqual(finish(done, "c", "again")[0], done)

    def test_lost_pair_versus_two_independent_settlements(self):
        prior = complete(begin(ACTIVE + NOW), "ab", "pair")
        pair = admit(prior, "dc", "both")
        single = admit(admit(prior, "d", "first"), "c", "second")
        single, _ = finish(single, "d", "early")
        # If the completion deploy rolls back, only the earlier cells remain.
        for at_risk, remaining, admission in ((pair, "dc", "both"), (single, "c", "second")):
            before = deepcopy(at_risk)
            settled, _ = finish(at_risk, "c", "late")
            self.assertEqual(at_risk, before)
            self.assertEqual(set(settled[0][3]) - set(before[0][3]), set(remaining))
            self.assertEqual(row_worker.resume(**observation(before)), ["Await", "draft", admission, list(remaining)])
            self.assertEqual(row_worker.resume(**observation(settled))[2:4],
                             ["late", "late" if at_risk == pair else "early"])
        self.assertEqual(set(pair[0][3]), set("ab"))
        self.assertEqual(set(single[0][3]), set("abd"))

    def test_missing_wrong_or_split_observations_never_request_work(self):
        state = admit(complete(begin(CORRECT), "ab", "pair"), "cd", "both")
        job = observation(state)
        for change in (dict(receipt=None), dict(receipt={}), dict(evaluation="another"), dict(read="old"),
                       dict(receipt=dict(job["receipt"], kind="RowBook")), dict(evaluation=None)):
            with self.assertRaises(ValueError):
                row_worker.resume(**dict(job, **change))
        for fault in ("claim", "completion", "writer", "alias", "partial", "unbound", "late"):
            changed = deepcopy(state)
            core, claimed = changed
            book = core[3]
            if fault == "claim":
                del claimed["d"]
            elif fault == "completion":
                del book["a"]
            elif fault == "writer":
                book["b"][0] = "other"
            elif fault == "alias":
                book["a"][0] = book["b"][0] = "both"
            elif fault == "partial":
                claimed["c"] = ["both", ["c"]]
            elif fault == "unbound":
                book["e"] = ["earlier", ["Agreed"]]
            else:
                book["c"] = book["d"] = ["later", ["Agreed"]]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                row_worker.resume(**observation(changed))

        # Wholesale loss can look like a valid earlier state. The caller must verify the read.
        stripped = observation([state[0], {k: state[1][k] for k in "ab"}])
        stale = row_worker.resume(**stripped)
        self.assertEqual(stale, ["AdmitRows", "draft", ["c"]])
        same, refused = rows.transition(state, "runner", stale, "delayed", run=RUN)
        self.assertEqual((same, refused["kind"]), (state, "Ignored"))
        with self.assertRaises(ValueError):
            check_receipt(stripped["receipt"], job["receipt"])

    def test_overlap_wrong_group_stale_and_bypass_leave_every_slot_unchanged(self):
        current = admit(begin(CORRECT), "cd", "both")
        finish_pair = ["FinishRows", "draft", "both", "c"]
        for actor, command in (
            ("owner", finish_pair), ("helper", ["AdmitRows", "draft", ["a"]]),
            ("runner", ["AdmitRows", "draft", ["a", "c"]]), ("runner", ["AdmitRows", "draft", ["a", "a"]]),
            ("runner", ["AdmitRows", "draft", ["x"]]), ("runner", ["AdmitRows", "draft", [["a", "Agreed"]]]),
            ("runner", ["FinishRows", "draft", "both", "d"]), ("runner", ["FinishRows", "draft", "other", "c"]),
            ("runner", finish_pair + [["Agreed"]]), ("runner", ["CheckRows", "draft", ["c"]]),
            ("runner", ["CheckRows", "draft", ["a"]]), ("runner", ["RetireTest", "draft"]),
        ):
            same, reply = rows.transition(current, actor, command, "copy", run=RUN)
            self.assertEqual((same, reply["kind"], reply["effect"]), (current, "Ignored", ["Quiet"]))
        done, _ = finish(current, "c", "result")
        self.assertEqual(admit(done, "c", "repeat"), done)
        self.assertEqual(finish(done, "c", "duplicate")[0], done)
        empty, _ = rows.transition(current, "owner", ["RetireTest", "draft"], "stop", run=RUN)
        self.assertEqual(empty, [])
        new = admit(begin(CORRECT, "again"), "cd", "new")
        for command in (finish_pair, ["FinishRows", "again", "both", "c"], ["AdmitRows", "draft", ["a"]]):
            self.assertEqual(rows.transition(new, "runner", command, "old", run=RUN)[0], new)

    def test_competing_finishes_and_observations_in_every_serial_order(self):
        ready = admit(admit(complete(begin(ACTIVE + NOW), "ab", "pair"), "c", "one"), "d", "two")
        for order in permutations(("c1", "c2", "d", "read")):
            state, winners = ready, []
            for writer in order:
                if writer == "read":
                    observed = row_worker.resume(**observation(state))
                    if len(winners) < 2:
                        self.assertEqual(observed[:2], ["Await", "draft"])
                    else:
                        self.assertEqual(observed[:4], ["Teach", "draft", winners[-1], "d"])
                    continue
                state, reply = finish(state, writer[0], writer)
                if reply["kind"] == "Checked":
                    winners.append(writer)
            self.assertEqual(len(winners), 2)
            self.assertEqual(state[0][3]["c"][0], next(w for w in order if w.startswith("c")))

    def test_private_d_failure_survives_only_if_committed_before_c_closes_the_prefix(self):
        state = admit(admit(complete(begin(ACTIVE), "ab", "pair"), "c", "one"), "d", "two")
        c = rows.prepare_finish(state, ["FinishRows", "draft", "one", "c"], "by-c", run=RUN)
        d = rows.prepare_finish(state, ["FinishRows", "draft", "two", "d"], "by-d", run=RUN)
        first, checked = d(state)
        self.assertEqual(checked["kind"], "Checked")
        self.assertEqual(first[0][3]["d"], ["by-d", ordered_rows.verdict(ACTIVE, "d")])
        both, _ = c(first)
        closed, _ = c(state)
        same, late = d(closed)
        self.assertEqual((same, late["kind"]), (closed, "Ignored"))
        self.assertNotIn("d", closed[0][3])
        self.assertEqual(both[0][3]["d"], first[0][3]["d"])
        for book in (closed, both):
            self.assertEqual(row_worker.resume(**observation(book)),
                             ["Teach", "draft", "by-c", "by-c", learn.example(ACTIVE, "Open")])

    def test_serial_lesson_and_full_pass_for_all_drafts_in_both_pair_orders(self):
        for program in candidates("Open"):
            for groups in (("ab", "cd", "ef", "gh"), ("hg", "fe", "dc", "ba")):
                state = begin(program)
                for keys in groups:
                    state = admit(state, keys, "admit-" + keys)
                for keys in groups:
                    state, reply = finish(state, keys[0], keys)
                    self.assertEqual((reply["state"][:2], reply["effect"]), ([gslt.initial(), []], ["Quiet"]))
                result = row_worker.resume(**observation(state))
                serial = learn.example(program, "Open")
                if serial[0] == "Passed":
                    self.assertEqual(result, ["Covered", "draft", groups[-1]])
                    self.assertEqual(set(state[0][3]), set(ordered_rows.TABLE))
                else:
                    self.assertEqual(result[-1], serial)
