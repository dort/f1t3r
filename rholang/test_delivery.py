"""Challenge both the Open parent and newest-row selection across interrupted Attention trials."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from . import debits, delivery, evidence, learn, linked, mm2, trial_worker
from .test_activation_race import RUN, URI
from .test_debits import DebitFixture
from .test_linked import run_copy
from .test_trial_check import receipt, row


class DeliveryFixture(DebitFixture):
    active_delivery = True

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == delivery.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        return super().reply(request, deploy)


def any_match(facts, program, goal):
    """Fault from the review. A newer nonmatch fails to hide a previous match."""
    ids = []
    history = facts[3][1]
    while history != ["Nil"]:
        _, entry, history = history
        if entry[:2] == ["Did", "ledger"]:
            _, key, status, due = entry[2]
            if key not in ids and (goal, "Yes") in mm2.derive(program, status, due):
                ids.append(key)
    return ["Ids", ids]


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.control = DebitFixture()
        cls.baseline = cls.control.run("Debits")
        cls.fixture = DeliveryFixture()
        cls.result = cls.fixture.run("Delivery")
        cls.trace = cls.fixture.trace
        cls.snapshot = receipt(cls.trace, 63)["state"]

    def test_changed_history_survives_three_interruptions_with_its_original_writers(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result, dict(self.baseline, scenario="Delivery"))
        self.assertEqual(self.fixture.journal, self.control.journal)
        self.assertEqual(self.result["observations"], 138)
        self.assertEqual(self.result["lessons"][1]["answer"], ["Ids", ["A"]])
        self.assertEqual(len(self.fixture.executed), 3)
        self.assertEqual(self.trace[1:68], self.control.trace[1:68])
        self.assertEqual(self.trace[122:], self.control.trace[122:])
        pairs = receipt(self.trace, 106)["details"][1][2]
        _, slots, allowance = receipt(self.trace, 122)["details"][1]
        for mode, first, last in zip(learn.MODES, (69, 83, 97), (111, 113, 120), strict=True):
            origin, _, writer, _, result = receipt(self.trace, first)["details"]
            pair = result[2]
            self.assertEqual(pair, delivery.expected(self.snapshot, mode))
            self.assertEqual(pair[3], linked.branch(mode, "Waiting"))
            self.assertNotEqual(pair[4], linked.branch(mode, "Delivered"))
            self.assertEqual(pairs[mode], [origin, writer, pair])
            stored = receipt(self.trace, last)["details"]
            self.assertEqual(stored[5], ["Reused", origin, writer])
            self.assertEqual(stored[4][2], pair)
            self.assertEqual(slots[mode], [row(self.trace, last)["deploy"], stored[4]])
            self.assertEqual(allowance[3][mode], slots[mode][0])
            for branch, answers in zip(pair[3:], (([], ["B"]), (["B"], [])), strict=True):
                _, calls, facts = branch
                _, newest, history = facts[3][1][2]  # after Pause
                oldest = history[2][1]
                self.assertEqual([oldest, newest], [["Did", "Attention", ["Ids", ids]] for ids in answers])
                self.assertEqual([calls[i][1] for i in (0, 2)],
                                 [[], []] if mode == "Keep" else [["Ids", ids] for ids in answers])

    def test_first_question_exposes_missing_active_second_exposes_a_resurrected_row(self):
        broken = deepcopy(self.snapshot)
        parent = broken[1][0][2]
        parent[:] = [clause for clause in parent if clause[1] != [["Status", "Active"]]]
        self.assertEqual(len(parent), 1)
        for mode in ("Augment", "Replace"):
            for fault, snapshot, query, call in (("missing Active", broken, learn.query, 0),
                                                  ("old match", self.snapshot, any_match, 2)):
                with self.subTest(mode=mode, fault=fault), patch.object(learn, "query", query):
                    # Both earlier histories passed despite the fault.
                    for status in ("Waiting", "Delivered"):
                        self.assertEqual(run_copy(snapshot, mode, status), linked.branch(mode, status))
                    _, calls, after = run_copy(snapshot, mode, "Delivered", active_delivery=True)
                    _, expected, final = delivery.expected(self.snapshot, mode)[4]
                    self.assertEqual(calls[:call], expected[:call])
                    self.assertNotEqual(calls[call][1], expected[call][1])
                    # The helper can mask a bad Augment prediction in the final history.
                    self.assertEqual(after == final, mode == "Augment")

    def test_changing_the_history_under_the_same_ids_fails_replay(self):
        # The worker sees the slot format but lacks the installed test inputs.
        old = receipt(self.control.trace, 122)
        self.assertEqual(trial_worker.next_trial(old, old["details"][0], RUN, funded=True,
                                                 suggested=True, tracked=True)[0], "Ready")
        for batch in (69, 83, 97, 106, 111, 113, 120, 122):
            with self.subTest(batch=batch):
                trace = deepcopy(self.trace)
                row(trace, batch)["views"] = row(self.control.trace, batch)["views"]
                with self.assertRaises(ValueError):
                    self.fixture.replay(self.result, trace)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(self.baseline, self.trace)

    def test_installation_changes_only_the_copy_script(self):
        original = debits.installation(RUN, evidence.KEYS)
        term = delivery.installation(RUN, evidence.KEYS)
        end = "contract linkedTrial("
        self.assertEqual(original.split("contract branchCopy(")[0], term.split("// Test both directions.")[0])
        self.assertEqual(original.split(end)[1], term.split(end)[1])
        self.assertIn('fixture!(["Row", "B", "Active", "Now"], ["Ids", ["B"]], ["Ids", []])', term)
        self.assertIn('fixture!(["Row", "B", "Waiting", "Later"], ["Ids", []], ["Ids", ["B"]])', term)
