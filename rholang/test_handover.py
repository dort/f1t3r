"""Ordered transitions of a synthetic MM2 review. No signing or Rholang runtime."""
from copy import deepcopy
from itertools import permutations
import unittest

from . import debits, evidence, gslt, handover, learn
from .test_debits import DebitFixture
from .test_trial_check import RUN, URI, receipt, row


class HandoverFixture(DebitFixture):
    """Keep Debits' actual copy calculations. Model the extra guards separately."""

    def __init__(self, snapshot, archive):
        super().__init__()
        self.state = self.snapshot = deepcopy(snapshot)
        self.archive = deepcopy(archive)
        self.ticket = self.epoch = self.writer = self.snapshot[2][0]
        self.holder, self.assignment = [], self.epoch

    def record(self):
        book = super().record()
        if book:
            book[2].append([self.holder, self.assignment])
        return book

    def command(self, actor, signal, deploy):
        gslt.Call(signal).term(RUN, URI)
        quiet = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        if signal[0] in ("Assign", "Assignment", "Trial"):
            if not self.snapshot or signal[1] != self.ticket:
                return quiet
            if signal[0] == "Assign":
                _, _, previous, target = signal
                if (actor != "owner" or previous != self.assignment or target == self.holder
                        or target not in ("A", "B")):
                    return quiet
                self.holder, self.assignment = target, deploy
                return dict(quiet, kind="Assigned", details=[deploy, self.record()])
            if signal[0] == "Assignment":
                if actor in ("owner", self.holder):
                    return dict(quiet, kind="Assignment", details=[deploy, self.record()])
                return quiet
            if (actor != self.holder or len(signal) != 5 or signal[4] != self.assignment
                    or signal[3] != self.writer or signal[2] not in learn.MODES or signal[2] in self.debits):
                return quiet
            return super().command("runner", signal[:4], deploy)
        if actor in ("A", "B"):
            return quiet
        reply = super().command(actor, signal, deploy)
        if reply["kind"] in ("Reviewed", "Stale"):
            self.holder, self.assignment = [], deploy
            self.ticket = self.snapshot[2][0]
        return reply

    def move(self, target, deploy):
        return self.command("owner", ["Assign", self.ticket, self.assignment, target], deploy)

    def fresh(self, read):
        view = self.command(self.holder, ["Assignment", self.ticket], read)
        return handover.resume(view, read, RUN, self.ticket, self.holder)

    def finish(self, epoch, mode, slot):
        """Model the internal return after a cut, never a caller-supplied command."""
        if (not self.snapshot or self.epoch != epoch or self.debits.get(mode) != slot[0]
                or mode in self.slots):
            return False
        self.slots[mode] = slot
        return True


def funded_review(trace):
    """Replay the first two trials under assignment a1 using Debits' synthetic IDs."""
    f = HandoverFixture(receipt(trace, 107)["state"], receipt(trace, 106)["details"][1])
    t = f.ticket
    assigned = f.move("A", "a1")
    assert assigned["kind"] == "Assigned"
    for n, actor, signal in (
        (109, "owner", ["Fund", t, t, ["Unit", "Unit"]]),
        (111, "A", ["Trial", t, "Keep", row(trace, 109)["deploy"], "a1"]),
        (113, "A", ["Trial", t, "Augment", row(trace, 111)["deploy"], "a1"]),
        (117, "owner", ["Fund", t, row(trace, 113)["deploy"], ["Unit"]]),
    ):
        result = f.command(actor, signal, row(trace, n)["deploy"])
        assert result == receipt(trace, n)
    return f


class HandoverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        control = DebitFixture()
        control.run("Debits")
        cls.trace = control.trace

    def setUp(self):
        self.f = f = funded_review(self.trace)
        self.ticket = f.ticket
        book = f.record()
        self.assertEqual(book[2].pop(), ["A", "a1"])
        self.assertEqual(book, receipt(self.trace, 119)["details"][1])
        self.earlier = deepcopy(f.slots)
        self.old = ["Trial", f.ticket, "Replace", f.writer, "a1"]

    def test_last_spend_before_or_after_transfer_and_receipt_loss(self):
        for first in ("A", "B"):
            with self.subTest(first=first):
                f = deepcopy(self.f)
                self.assertEqual(f.fresh("original"), self.old)
                if first == "A":
                    self.assertEqual(f.command("A", self.old, "spent")["kind"], "Complete")
                assigned = f.move("B", "b1")
                self.assertEqual(assigned["details"], ["b1", f.record()])
                self.assertEqual(f.command("A", ["Assignment", self.ticket], "late")["kind"], "Ignored")
                # The successor receives no submission journal, transfer receipt or earlier verdict.
                action = f.fresh("successor")
                before = f.record()
                self.assertEqual(f.command("A", self.old, "late-spend")["kind"], "Ignored")
                self.assertEqual(f.record(), before)
                if first == "B":
                    self.assertEqual(action, [*self.old[:-1], "b1"])
                    self.assertEqual(f.command("B", action, "spent")["kind"], "Complete")
                else:
                    self.assertEqual(action, ["Ready", self.ticket])
                self.assertEqual(f.fresh("again"), ["Ready", self.ticket])
                self.assertEqual((f.balance, f.writer, f.debits["Replace"]), (0, "spent", "spent"))
                self.assertEqual(f.slots["Replace"], ["spent", receipt(self.trace, 120)["details"][4]])
                self.assertEqual({m: f.slots[m] for m in self.earlier}, self.earlier)
                self.assertEqual((f.state, f.trace, f.journal), (f.snapshot, [], []))

    def test_missing_result_survives_a_transfer_and_a_refill(self):
        f = self.f
        f.command("A", self.old, "admission")
        # Model the cut between admission and recordTrial. No shard run made this cut.
        result = f.slots.pop("Replace")
        self.assertEqual(f.move("B", "b1")["details"][1][2][1:3], ["admission", []])
        check = ["Check", self.ticket, f.epoch, [["Replace", "admission", []]]]
        self.assertEqual(f.fresh("before"), check)
        self.assertEqual(f.command("owner", ["Fund", self.ticket, "admission", ["Unit"]], "grant")["kind"],
                         "Funded")
        self.assertEqual(f.fresh("funded"), check)
        prior = f.record()
        retry = ["Trial", self.ticket, "Replace", "grant", "b1"]
        self.assertEqual(f.command("B", retry, "retry")["kind"], "Ignored")
        self.assertEqual(f.record(), prior)
        self.assertFalse(f.finish("other-epoch", "Replace", result))
        self.assertFalse(f.finish(f.epoch, "Replace", ["retry", result[1]]))
        self.assertTrue(f.finish(f.epoch, "Replace", result))
        self.assertFalse(f.finish(f.epoch, "Replace", result))
        self.assertEqual(f.fresh("finished"), ["Ready", self.ticket])
        self.assertEqual(f.record()[2], prior[2])

    def test_all_orders_of_two_spends_and_two_transfers(self):
        t, writer = self.ticket, self.f.writer
        actions = {"old": ("A", self.old), "new": ("B", ["Trial", t, "Replace", writer, "b1"]),
                   "b1": ("owner", ["Assign", t, "a1", "B"]), "a2": ("owner", ["Assign", t, "b1", "A"])}
        outcomes = {"old": 0, "new": 0, "neither": 0}
        for order in permutations(actions):
            with self.subTest(order=order):
                f = deepcopy(self.f)
                winners = []
                for deploy in order:
                    prior = f.record()
                    result = f.command(*actions[deploy], deploy)
                    if result["kind"] == "Complete":
                        winners.append(deploy)
                    elif result["kind"] == "Assigned":
                        self.assertEqual(result["details"][1], f.record())
                        self.assertEqual(f.record()[2][:-1], prior[2][:-1])
                    else:
                        self.assertEqual(result["kind"], "Ignored")
                        self.assertEqual(f.record(), prior)
                moved, returned = order.index("b1"), order.index("a2")
                expected = (["old"] if order.index("old") < moved else
                            ["new"] if moved < order.index("new") and
                            (returned < moved or order.index("new") < returned) else [])
                self.assertEqual(winners, expected)
                self.assertEqual(f.balance, 1 - len(expected))
                self.assertEqual(f.assignment, "a2" if moved < returned else "b1")
                outcomes[winners[0] if winners else "neither"] += 1
                # Only after both refusals are known. The book by itself
                # cannot exclude an outstanding request of its current holder.
                if not winners:
                    fresh = f.fresh("recovery")
                    self.assertEqual(fresh, ["Trial", t, "Replace", writer, f.assignment])
                    self.assertEqual(f.command(f.holder, fresh, "last")["kind"], "Complete")
                self.assertEqual(f.balance, 0)
                self.assertEqual({m: f.slots[m] for m in self.earlier}, self.earlier)
        self.assertEqual(outcomes, dict(old=12, new=5, neither=7))

    def test_returning_to_a_with_same_balance_needs_new_assignment(self):
        f = self.f
        f.move("B", "b1")
        f.move("A", "a2")
        current = f.fresh("fresh")
        self.assertEqual(current, [*self.old[:-1], "a2"])
        for actor, signal in (("A", self.old), ("B", current), ("runner", current[:-1]),
                              ("A", [*current[:3], "other", "a2"]), ("A", ["Trial", "other", *current[2:]]),
                              ("owner", ["Assign", self.ticket, "a1", "B"])):
            self.assertEqual(f.command(actor, signal, "refused")["kind"], "Ignored")
        self.assertEqual(f.command("A", current, "new")["kind"], "Complete")

    def test_signers_cannot_expand_scope_and_review_reset_clears_assignment(self):
        f, t = self.f, self.ticket
        body = receipt(self.trace, 125)["state"][2][3]
        report = ["Report", f.snapshot, body, f.epoch]
        f.command("A", self.old, "done")
        before = f.record()
        for signal in (["Assign", t, "a1", "B"], ["Fund", t, "done", ["Unit"]], report,
                       ["Decide", t, "Keep"], ["Activate", "decision", evidence.BUILD, []],
                       ["Event", "input"], ["Trials"], ["Scripts"], ["Draft"]):
            self.assertEqual(f.command("A", signal, "out-of-scope")["kind"], "Ignored")
        self.assertEqual(f.record(), before)
        self.assertEqual(f.command("runner", report, "report")["kind"], "Compared")
        decision = ["Decide", t, "Replace", "report", body[2]]
        self.assertEqual(f.command("owner", decision, "decision")["kind"], "Authorized")
        activate = ["Activate", "decision", evidence.BUILD, []]
        self.assertEqual(f.command("runner", activate, "reset")["kind"], "Stale")
        self.assertEqual(f.record(), [f.snapshot, {}, ["reset", "reset", [], {}, [[], "reset"]]])
        self.assertEqual(f.command("owner", ["Assign", t, "a1", "B"], "late")["kind"], "Ignored")
        self.assertEqual(f.command("A", ["Assignment", t], "old")["kind"], "Ignored")
        self.assertEqual(f.move("B", "b2")["kind"], "Assigned")
        self.assertEqual(f.fresh("reset-read"), ["Wait", t, "Keep", "reset"])
        before = f.record()
        self.assertEqual(f.command("agent", ["Event", "count"], "input")["details"], ["Cleared", before])
        self.assertEqual(f.move("A", "gone")["kind"], "Ignored")

    def test_read_must_belong_to_this_holder_proposal_and_installation(self):
        view = self.f.command("A", ["Assignment", self.ticket], "read")
        for args in (("past", RUN, self.ticket, "A"), ("read", "other", self.ticket, "A"),
                     ("read", RUN, "other", "A"), ("read", RUN, self.ticket, "B")):
            with self.assertRaises(ValueError):
                handover.resume(view, *args)
        view["details"][1][2][-1][1] = self.f.writer
        with self.assertRaises(ValueError):
            handover.resume(view, "read", RUN, self.ticket, "A")

    def test_rendered_authority_and_book_routes(self):
        term = handover.installation(RUN, handover.KEYS)
        for role, key in handover.KEYS.items():
            self.assertEqual(term.count(f'"{key}" => role!("{role}")'), 1)
        for key in ("bad", evidence.KEYS["runner"], handover.KEYS["A"]):
            with self.assertRaises(ValueError):
                handover.installation(RUN, dict(handover.KEYS, B=key))
        self.assertNotIn('["runner", ["Trial",', term)
        self.assertIn('if (actor == "A" or actor == "B") {\n                      bookReply!(', term)
        self.assertEqual(term.count("[identity, identity, [], {}, [[], identity]]"), 2)
        self.assertIn('["owner", ["Assign", ticket, previous, target]]', term)
        self.assertIn('previous == assignment', term)
        self.assertIn('current.nth(2).nth(3).get(mode) == identity', term)
        self.assertIn('book!([snapshot, next, current.nth(2)])', term)
        collect = term.split("contract collect(")[1].split("// Only Hear")[0]
        self.assertEqual(collect.count("<- book"), 1)
        self.assertNotIn("<<- book", collect)
        self.assertIn("mandate == [actor, assignment] and writer == base", collect)
        self.assertIn('check == ["Matched", ticket] and not debits.contains(mode)', collect)
        self.assertIn("debits.set(mode, identity), mandate", collect)
        self.assertEqual(collect.count("runTrial!("), 1)
        original = debits.installation(RUN, evidence.KEYS)
        self.assertEqual(term.partition("new book,")[0], original.partition("new book,")[0])
