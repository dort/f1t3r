"""Ordered cuts in a private Attention trial. No shard, signing or tool calls."""
from copy import deepcopy
from itertools import permutations
import unittest
from unittest.mock import patch

from . import gslt, handover, learn, trial_outcomes
from .test_debits import DebitFixture
from .test_handover import HandoverFixture
from .test_trial_check import RUN, receipt


def discrepancy(snapshot, mode):
    """Inject a prediction that ignores Later on the first Waiting query in linked.rho."""
    _, active, proposal = snapshot
    facts = gslt.initial()
    first = ["Row", "B", "Waiting", "Later"]
    facts[3] = ["Past", ["Add", ["Did", "ledger", first], ["Nil"]]]
    state = [facts, active + [[*proposal, mode]], []]
    _, state, _, _ = learn.transition(state, "agent", ["Event", "linked"], "copy")
    _, state, prompt, _ = learn.transition(state, "agent", ["Step"], "copy")

    def call():
        signal = ["Answer", prompt[1], ["Wants", "Attention"]]
        kind, after, effect, details = learn.transition(state, "helper", signal, "copy")
        return [kind, *after, effect, details]

    want = call()
    with patch.object(learn, "query", return_value=["Ids", ["B"]]):
        got = call()
    assert want[-1] == ["Ids", []] and got[-1] == ["Ids", ["B"]]
    return ["Witness", "Waiting", ["Witness", ["Call", "Attention", want[-1]], want, got]]


class OutcomeFixture(HandoverFixture):
    def fresh(self, read):
        view = self.command(self.holder, ["Assignment", self.ticket], read)
        return trial_outcomes.resume(view, read, RUN, self.ticket, self.holder)

    def return_copy(self, epoch, mode, writer, result):
        """Only the model's private callback can deliver this result."""
        if (not self.snapshot or self.epoch != epoch or mode in self.slots
                or self.debits.get(mode) != writer):
            return False
        if result[:1] == ["Witness"] or not result:
            self.debits[mode] = [writer, deepcopy(result) or ["Unverified"]]
            return True
        return self.finish(epoch, mode, [writer, result])


def interrupted(snapshot, mode):
    # Use the first Attention proposal, before any scripts have been cached.
    f = OutcomeFixture(snapshot, [])
    f.move("A", "a1")
    f.command("owner", ["Fund", f.ticket, f.writer, ["Unit", "Unit"]], "grant")
    for other in learn.MODES:
        if other != mode:
            f.command("A", ["Trial", f.ticket, other, f.writer, "a1"], "w" + other)
    f.command("owner", ["Fund", f.ticket, f.writer, ["Unit"]], "last")
    f.command("A", ["Trial", f.ticket, mode, f.writer, "a1"], "spent")
    # Stop between admission and recordTrial. Keep the good result as a control.
    _, good = f.slots.pop(mode)
    return f, good


class OutcomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        control = DebitFixture()
        control.run("Debits")
        cls.snapshot = receipt(control.trace, 63)["state"]
        cls.body = receipt(control.trace, 125)["state"][2][3]

    def test_return_transfer_and_refill_in_every_order(self):
        for mode in ("Augment", "Replace"):
            witness = discrepancy(self.snapshot, mode)
            _, _, (_, _, want, got) = witness
            # Augment's bad prediction is visible even with an identical next state.
            self.assertEqual(want[1] == got[1], mode == "Augment")
            start, good = interrupted(self.snapshot, mode)
            t = start.ticket
            self.assertEqual(start.fresh("before"), ["Check", t, t, [[mode, "spent", []]]])
            for result in (witness, []):
                for order in permutations(("move", "refill", "return")):
                    with self.subTest(mode=mode, order=order, diverged=bool(result)):
                        f = deepcopy(start)
                        for event in order:
                            if event == "move":
                                self.assertEqual(f.move("B", "b1")["details"], ["b1", f.record()])
                            elif event == "refill":
                                grant = ["Fund", t, "spent", ["Unit"]]
                                self.assertEqual(f.command("owner", grant, "more")["kind"], "Funded")
                            else:
                                self.assertTrue(f.return_copy(t, mode, "spent", result))
                        # Discard all replies. B receives one new read.
                        expected = ["Outcomes", t, t, [[mode, "spent", result or ["Unverified"]]]]
                        self.assertEqual(f.fresh("after"), expected)
                        self.assertEqual(f.slots, start.slots)
                        self.assertEqual((f.writer, f.balance, f.assignment), ("more", 1, "b1"))
                        before = f.record()
                        for late in (witness, [], good):
                            self.assertFalse(f.return_copy(t, mode, "spent", late))
                        for actor, signal in (("B", ["Trial", t, mode, "more", "b1"]),
                                              ("runner", ["Report", f.snapshot, self.body, t])):
                            self.assertEqual(f.command(actor, signal, "late")["kind"], "Ignored")
                        self.assertEqual(f.record(), before)
                        self.assertEqual(f.state, self.snapshot)

    def test_only_success_can_fill_the_missing_slot(self):
        for mode in learn.MODES:
            f, good = interrupted(self.snapshot, mode)
            before = f.record()
            for epoch, writer in (("old", "spent"), (f.epoch, "wrong")):
                self.assertFalse(f.return_copy(epoch, mode, writer, []))
            self.assertEqual(f.record(), before)
            self.assertTrue(f.return_copy(f.epoch, mode, "spent", good))
            self.assertFalse(f.return_copy(f.epoch, mode, "spent", []))
            f.move("B", "b1")
            self.assertEqual(f.fresh("read"), ["Ready", f.ticket])

    def test_two_missing_returns_and_a_cancelled_review(self):
        f, _ = interrupted(self.snapshot, "Replace")
        del f.slots["Augment"]
        t, witness = f.ticket, discrepancy(self.snapshot, "Augment")
        self.assertTrue(f.return_copy(t, "Augment", "wAugment", witness))
        self.assertEqual(f.fresh("one"), ["Outcomes", t, t,
                         [["Augment", "wAugment", witness], ["Replace", "spent", []]]])
        self.assertTrue(f.return_copy(t, "Replace", "spent", []))
        f.move("B", "b1")
        self.assertEqual(f.fresh("two"), ["Outcomes", t, t,
                         [["Augment", "wAugment", witness], ["Replace", "spent", ["Unverified"]]]])
        before = f.record()
        self.assertEqual(f.command("agent", ["Event", "count"], "input")["details"], ["Cleared", before])
        self.assertEqual(f.record(), [])
        self.assertEqual(set(f.archive[2]), {"Keep"})
        self.assertFalse(f.return_copy(t, "Augment", "wAugment", witness))

    def test_malformed_conflicting_and_relabelled_returns(self):
        f, good = interrupted(self.snapshot, "Replace")
        witness = discrepancy(self.snapshot, "Replace")
        same = deepcopy(witness)
        same[2][3] = same[2][2]
        for entry in (["spent"], ["spent", []], ["spent", ["Unverified", "extra"]], ["spent", same],
                      ["spent", discrepancy(self.snapshot, "Augment")], ["a1", witness]):
            view = f.command("A", ["Assignment", f.ticket], "read")
            view["details"][1][2][3]["Replace"] = entry
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                trial_outcomes.resume(view, "read", RUN, f.ticket, "A")
        f.return_copy(f.ticket, "Replace", "spent", witness)
        f.slots["Replace"] = ["spent", good]
        with self.assertRaisesRegex(ValueError, "conflicting"):
            f.fresh("both")

    def test_only_the_two_private_refusals_change(self):
        term = trial_outcomes.installation(RUN, handover.KEYS)
        old = handover.installation(RUN, handover.KEYS)
        self.assertEqual(term.count("contract noteReturn("), 1)
        self.assertEqual(term.count("noteReturn!("), 2)
        def remainder(source):
            return [line for line in source.split("contract assign(")[1].splitlines()
                    if not line.lstrip().startswith("//")]

        self.assertEqual(remainder(term), remainder(old))
        gate = term.split("contract recordTrial(")[1].split("match result {")[0]
        self.assertIn("current.nth(2).nth(3).get(mode) == identity", gate)
        self.assertIn("debits.set(mode, [identity, result]), mandate", term)
        self.assertIn('debits.set(mode, [identity, ["Unverified"]]), mandate', term)
        self.assertIn("book!([snapshot, next, current.nth(2)])", term)
