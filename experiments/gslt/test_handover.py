"""Compare the last MM2 admission and the successor's advice against positive evidence."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import unittest

from rholang import learn
from rholang.test_debits import DebitFixture
from rholang.test_handover import funded_review
from .check_row_evidence import compare_actions


def facts(f):
    snapshot, slots, (epoch, writer, units, debits, (holder, assignment)) = f.record()
    ticket = snapshot[2][0]
    yield "Holder", ticket, epoch, holder, assignment
    if units:
        yield "Credit", ticket, epoch, writer
    for mode in learn.MODES:
        if mode in slots:
            yield "Slot", ticket, epoch, mode, slots[mode][0]
        else:
            yield "Vacant", ticket, epoch, mode
        if mode in debits:
            yield "Debit", ticket, epoch, mode, debits[mode]
        else:
            yield "Unspent", ticket, epoch, mode


def scenarios():
    control = DebitFixture()
    control.run("Debits")
    current = funded_review(control.trace)
    t = current.ticket
    for actor, assignment in (("A", "a1"), ("B", "b1"), ("A", "a2")):
        if assignment != "a1":
            current.move(actor, assignment)
        pending = deepcopy(current)
        pending.command(actor, current.fresh("start"), "spent")
        complete = deepcopy(pending)
        del pending.slots["Replace"]
        extra = deepcopy(pending)
        extra.command("owner", ["Fund", t, "spent", ["Unit"]], "extra")
        for f in (current, pending, extra, complete):
            # Supply one command at a time, independently varying all four guards.
            book = list(facts(f))
            for who, job, writer, base in product(("A", "B", "runner"), (t, "other"),
                                                  (f.writer, "old"), ("a1", "b1", "a2")):
                signal = ["Trial", job, "Replace", writer, base]
                reply = deepcopy(f).command(who, signal, "attempt")
                answer = ("Admit", who, job, writer, base) if reply["kind"] == "Complete" else None
                view = [*book, ("Request", who, *signal[1:])]
                yield view, answer
                if answer:
                    for index, fact in enumerate(view):
                        if fact[0] in ("Holder", "Credit", "Vacant", "Unspent", "Request"):
                            yield view[:index] + view[index + 1:], None

            action = f.fresh("replacement")
            if action[0] == "Check":
                action = [*action[:3], action[3][0][1]]
            # An unspent unit cannot resolve a debit with no slot.
            view = [*book, ("Read", actor, t)]
            yield view, tuple(action)
            for index, fact in enumerate(view):
                if action[0] == "Check" and fact[0] == "Credit":
                    continue
                yield view[:index] + view[index + 1:], None
                if fact[0] == "Slot":
                    yield [*view[:index], (*fact[:-1], "other-writer"), *view[index + 1:]], None


def cases():
    # MORK symbols have a 63-byte limit. Preserve equality across all
    # views without truncating the common prefix of synthetic deploy IDs.
    aliases = {}

    def encode(fact):
        return tuple(aliases.setdefault(x, f"id{len(aliases)}") if len(x) == 128 else x for x in fact)

    for view, result in scenarios():
        yield [encode(fact) for fact in view], encode(result) if result else None


class HandoverEvidenceTests(unittest.TestCase):
    def test_only_current_holder_and_assignment_can_use_the_last_credit(self):
        counts = Counter(answer[0] for _, answer in cases() if answer)
        self.assertEqual(counts, dict(Admit=3, Trial=3, Check=6, Ready=3))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent handover comparison")
    def test_mm2_needs_an_explicit_vacancy_and_no_debit_to_start(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "handover.mm2", cases())
        self.assertEqual(counts, dict(Admit=3, Trial=3, Check=6, Ready=3, withheld=570))
