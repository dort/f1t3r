"""Read delivery order and private work are independent of committed rows."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from . import activation_race, admitted_rows, evidence, gslt, ordered_rows, row_recovery
from .deploy import digest
from .test_activation_race import FINAL, URI
from .test_admitted_rows import ACTIVE, NOW, RUN, admit, begin, complete, observation

RUNNER = evidence.KEYS["runner"]
FINISH = ["FinishRows", "draft", "claim", "c"]


def waiting(program):
    return admit(complete(complete(begin(program), "ab", "pair"), "d", "early"), "c", "claim")


def view(state, read):
    term = gslt.Call(["RowAdmissions"]).term(RUN, URI)
    reply = observation(state, read)["receipt"]
    record = dict(deploy=read, block="block-" + read, state=FINAL, signer=RUNNER,
                  term_sha256=digest(term), receipts=[reply])
    return dict(deploy=read, views={node: deepcopy(record) for node in activation_race.READERS})


BOUNDARIES = {"held": ("block-held", 12), "fresh": ("block-fresh", 15)}


def audit(prior, *reads, attempts=None, settled=BOUNDARIES):
    return row_recovery.recover(RUN, URI, RUNNER, prior, "held",
                                {"late": FINISH} if attempts is None else attempts, "fresh", reads,
                                settled=settled)


class RecoveryTests(TestCase):
    def test_late_delivery_cannot_undo_a_lesson_or_resolve_a_missing_verdict(self):
        for program, selected, witness in ((ACTIVE, "c", "late"), (ACTIVE + NOW, "d", "early")):
            prior = waiting(program)
            held = view(prior, "held")
            done, _ = admitted_rows.transition(prior, "runner", FINISH, "late", run=RUN)
            for state in (done, prior):
                fresh = view(state, "fresh")
                report = audit(prior, fresh)
                self.assertEqual(audit(prior, fresh, held), report)
                self.assertEqual(audit(prior, held, fresh), report)
                self.assertEqual(report["unresolved"], ["late"])
                if state == done:
                    self.assertEqual((report["writer"], report["new_rows"]), ("late", 1))
                    self.assertEqual(report["action"], ["Teach", "draft", "late", witness,
                                                        ordered_rows.verdict(program, selected)])
                else:
                    self.assertEqual((report["writer"], report["new_rows"]), (None, 0))
                    self.assertEqual(report["action"], ["Await", "draft", "claim", ["c"]])
            with self.assertRaisesRegex(ValueError, "missing fresh"):
                audit(prior, held)

    def test_two_private_checks_one_slot_and_no_third_evaluation_on_replay(self):
        prior = waiting(ACTIVE + NOW)
        for first, second in (("one", "two"), ("two", "one")):
            with patch.object(ordered_rows, "verdict", wraps=ordered_rows.verdict) as checks:
                one, two = [admitted_rows.prepare_finish(prior, FINISH, deploy, run=RUN)
                            for deploy in (first, second)]
                done, accepted = one(prior)
                self.assertEqual(accepted["kind"], "Checked")
                for settle in (one, two):
                    same, refused = settle(done)
                    self.assertEqual((same, refused["kind"]), (done, "Ignored"))
                self.assertIsNone(admitted_rows.prepare_finish(done, FINISH, "again", run=RUN))
                self.assertEqual(checks.call_count, 2)
            report = audit(prior, view(done, "fresh"), view(prior, "held"), attempts={"one": FINISH, "two": FINISH})
            self.assertEqual((report["writer"], report["new_rows"]), (first, 1))
            self.assertEqual(report["unresolved"], ["one", "two"])

    def test_waiting_on_private_checks_never_revives_retired_or_overwritten_state(self):
        prior = waiting(ACTIVE)
        settle = admitted_rows.prepare_finish(prior, FINISH, "late", run=RUN)
        for state in ([], begin(ACTIVE, "new"), waiting(ACTIVE + NOW)):
            same, reply = settle(state)
            self.assertEqual((same, reply["kind"]), (state, "Ignored"))
        other = complete(prior, "f", "parallel")
        done, _ = settle(other)
        self.assertEqual(done[0][3]["f"], other[0][3]["f"])

    def test_wrong_read_or_unrelated_completion_stops_even_when_four_readers_agree(self):
        prior = waiting(ACTIVE + NOW)
        done, _ = admitted_rows.transition(prior, "runner", FINISH, "late", run=RUN)
        fresh, held = view(done, "fresh"), view(prior, "held")
        for reads in ((fresh, fresh), (fresh, view(done, "held")), (fresh, view(prior, "other")),
                      (dict(held, deploy="fresh"),), (view(waiting(ACTIVE), "fresh"),)):
            with self.assertRaises(ValueError):
                audit(prior, *reads)
        for attempts in ({}, {"other": FINISH}, {"held": FINISH}, {"pair": FINISH},
                         {"late": ["FinishRows", "another", "claim", "c"]}):
            with self.assertRaises(ValueError):
                audit(prior, fresh, attempts=attempts)
        for field, value in (("signer", evidence.KEYS["helper"]), ("term_sha256", "wrong"),
                             ("block", "block-held"), ("state", "DEPLOY_STATE_PENDING")):
            altered = deepcopy(fresh)
            for record in altered["views"].values():
                record[field] = value
            with self.assertRaises(ValueError):
                audit(prior, altered, held)
        for key, value in ((0, "other"), (2, ACTIVE), (3, {**done[0][3], "d": ["foreign", done[0][3]["d"][1]]})):
            altered = deepcopy(done)
            altered[0][key] = value
            with self.assertRaises(ValueError):
                audit(prior, view(altered, "fresh"), held)

    def test_separate_settlement_boundaries_and_another_writer_on_the_same_ticket(self):
        prior = waiting(ACTIVE + NOW)
        fresh, held = view(prior, "fresh"), view(prior, "held")
        for settled in ({}, {"fresh": BOUNDARIES["fresh"]},
                        dict(BOUNDARIES, held=("first-carrier", 12)),
                        dict(BOUNDARIES, fresh=("block-fresh", 12)),
                        dict(BOUNDARIES, fresh=("block-fresh", 11)),
                        dict(BOUNDARIES, fresh=("block-held", 16))):
            with self.assertRaisesRegex(ValueError, "settlement"):
                audit(prior, fresh, held, settled=settled)
        other = complete(prior, "f", "outside")
        with self.assertRaises(ValueError):
            audit(prior, view(other, "fresh"), held)
        # An unknown finish on the outstanding c claim is visible too.
        done, _ = admitted_rows.transition(prior, "runner", FINISH, "outside", run=RUN)
        with self.assertRaisesRegex(ValueError, "unrecorded completion"):
            audit(prior, view(done, "fresh"), held)
