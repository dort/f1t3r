"""Check the evidence a new holder can recover from one vacant trial slot."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest

from rholang.test_debits import DebitFixture
from rholang.test_trial_check import receipt
from rholang.test_trial_outcomes import discrepancy, interrupted
from .check_row_evidence import compare_actions


def cases():
    control = DebitFixture()
    control.run("Debits")
    snapshot = receipt(control.trace, 63)["state"]
    # Use opaque, distinct names for long IDs and whole script terms.
    names = {}

    def ref(value):
        return names.setdefault(json.dumps(value), f"r{len(names)}")

    for mode in ("Augment", "Replace"):
        base, good = interrupted(snapshot, mode)
        for result in (None, [], discrepancy(snapshot, mode), good):
            f = deepcopy(base)
            if result is not None and not f.return_copy(f.epoch, mode, "spent", result):
                raise AssertionError("the current admission refused its first return")
            for actor, assignment in (("A", "a1"), ("B", "b1"), ("A", "a2")):
                if assignment != "a1":
                    f.move(actor, assignment)
                live, slots, (epoch, _, _, debits, (holder, current)) = f.record()
                t, e = ref(live[2][0]), ref(epoch)
                debit = debits[mode]
                if isinstance(debit, str):
                    note = ("Bare", t, e, mode, debit)
                else:
                    writer, evidence = debit
                    if evidence == ["Unverified"]:
                        body = "(Unverified)"
                    else:
                        outer, branch, (inner, step, want, got) = evidence
                        body = f"({outer} {branch} ({inner} {ref(step)} {ref(want)} {ref(got)}))"
                    note = ("Returned", t, e, mode, writer, body)
                view = [("Read", t, actor, assignment), ("Holder", t, e, holder, current),
                        ("Slot" if mode in slots else "Vacant", t, e, mode),
                        ("Debit", t, e, mode, note[4]), note]
                match f.fresh("read"):
                    case ["Ready", _]:
                        yield view, None
                        continue
                    case ["Check", _, _, [[name, by, []]]]:
                        expected = ("Check", name, by)
                    case ["Outcomes", _, _, [[name, by, ["Unverified"]]]]:
                        expected = ("Unverified", name, by)
                    case ["Outcomes", _, _, [[name, by, ["Witness", arm, ["Witness", call, a, b]]]]]:
                        expected = ("Diverged", name, by, arm, ref(call), ref(a), ref(b))
                    case _:
                        raise AssertionError("unexpected trial advice")
                yield view, expected
                for i in range(len(view)):
                    yield view[:i] + view[i + 1:], None
                for i in (1, 2, 3, 4):  # foreign proposal, epoch, mode, admission
                    yield [*view[:-1], (*note[:i], "other", *note[i + 1:])], None
                for i in (2, 3):
                    read = view[0]
                    yield [(*read[:i], "other", *read[i + 1:]), *view[1:]], None
                if expected[0] == "Diverged":
                    yield [*view[:-1], (*note[:-1], "(Witness Waiting)")], None


class OutcomeEvidenceTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check returned trial evidence")
    def test_three_distinct_explanations_for_a_vacant_slot(self):
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "trial_outcomes.mm2", cases())
        self.assertEqual(counts, dict(Check=6, Diverged=6, Unverified=6, withheld=210))
