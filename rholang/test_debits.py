"""Distinguish admission, slot writer and grant when a trial's verdict is missing."""
from copy import deepcopy
import unittest

from . import debits, evidence, learn, next_trial, trial_collection, trial_worker
from .test_activation_race import RUN, URI
from .test_next_trial import NextFixture
from .test_trial_check import receipt, row


class DebitFixture(NextFixture):
    def __init__(self):
        super().__init__()
        self.debits = {}

    def record(self):
        book = super().record()
        if book:
            book[2].append(self.debits.copy())
        return book

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == debits.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        reply = super().reply(request, deploy)
        if reply["kind"] in ("Reviewed", "Stale", "Kept", "Adopted", "Retired", "Hear"):
            self.debits = {}
        if reply["kind"] in ("Stored", "Complete"):
            self.debits[reply["details"][1]] = deploy
        return reply


class DebitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = DebitFixture()
        cls.result = cls.fixture.run("Debits")
        cls.trace = cls.fixture.trace

    def branch(self, batch):
        f = DebitFixture()
        f.batch = batch
        f.snapshot, f.slots, allowance = deepcopy(receipt(self.trace, batch)["details"][1])
        f.epoch, f.writer, units, f.debits = allowance
        f.balance = len(units)
        f.state = f.snapshot
        return f

    def test_only_the_allowance_changes_in_the_serial_schedule(self):
        term = debits.installation(RUN, evidence.KEYS)
        base = next_trial.installation(RUN, evidence.KEYS)
        self.assertEqual(term.count("[identity, identity, [], {}]"), 2)
        self.assertIn("book!([snapshot, slots, [epoch, identity, units, debits]])", term)
        self.assertIn("book!([snapshot, slots, [epoch, identity, tail, debits.set(mode, identity)]])", term)
        self.assertIn("book!([snapshot, next, current.nth(2)])", term)
        self.assertNotIn("debits", base)
        self.assertEqual(term.split("contract entry(")[1], base.split("contract entry(")[1])
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        control = NextFixture()
        self.assertEqual(control.run("NextTrial"), dict(self.result, scenario="NextTrial"))
        self.assertEqual(self.fixture.journal, control.journal)
        for n in range(2, 139):
            observed = deepcopy(receipt(self.trace, n))
            if observed["kind"] in ("Trials", "NextTrial") or observed["details"][:1] == ["Cleared"]:
                book = observed["details"][1]
                if book:
                    writers = book[2].pop()
                    self.assertEqual(writers, {m: slot[0] for m, slot in book[1].items()})
            self.assertEqual(observed, receipt(control.trace, n), n)

    def test_same_command_before_and_after_the_slot_write(self):
        f = self.branch(68)
        command = ["Trial", f.epoch, "Keep", f.writer]
        f.command("runner", command, "debit")
        # Pause the fixture after admission, before the final slot write.
        slot = f.slots.pop("Keep")
        self.assertEqual(f.command("runner", command, "early")["details"][3], ["Moved", "debit"])
        read = f.command("runner", ["NextTrial"], "before")
        self.assertEqual(trial_collection.resume(read, "before", RUN, funded=True, suggested=True, tracked=True),
                         ["Check", f.epoch, f.epoch, [["Keep", "debit", []]]])
        f.slots["Keep"] = slot
        self.assertEqual(f.command("runner", command, "late")["details"][3], ["Duplicate", f.epoch, "debit"])
        read = f.command("runner", ["NextTrial"], "after")
        self.assertEqual(trial_collection.resume(read, "after", RUN, funded=True, suggested=True, tracked=True),
                         ["Wait", f.epoch, "Augment", "debit"])

    def test_what_the_debit_map_adds_after_the_grant_at_117(self):
        # Compare the same two admissions with either, both or neither
        # result missing. Only the complete pair occurred in the serial run.
        for missing in ((), ("Keep",), ("Augment",), ("Keep", "Augment")):
            f = self.branch(115)
            f.archive = deepcopy(receipt(self.trace, 106)["details"][1])
            for mode in missing:
                del f.slots[mode]
            grant = row(self.trace, 117)["deploy"]
            funded = f.command("owner", ["Fund", f.epoch, f.writer, ["Unit"]], grant)
            self.assertEqual(funded["kind"], "Funded")
            suggestion = f.command("runner", ["NextTrial"], "choice")
            if not missing:
                self.assertEqual(suggestion["details"][1:], receipt(self.trace, 119)["details"][1:])
            choice = missing[0] if missing else "Replace"
            self.assertEqual(suggestion["details"][2], choice)
            trial = ["Trial", f.epoch, choice, grant]
            check = ["Check", f.epoch, f.epoch, [[m, f.debits[m], []] for m in missing]]
            for tracked in (True, False):
                # NextTrial's earlier wire format omits the debit map.
                view = deepcopy(suggestion)
                book = f.command("runner", ["Trials"], "book")
                if not tracked:
                    for reply in (view, book):
                        reply["details"][1][2].pop()
                action = trial_collection.resume(view, "choice", RUN, funded=True, suggested=True, tracked=tracked)
                self.assertEqual(action, check if tracked and missing else trial)
                for mode, base, writer in (("Keep", 109, 111), ("Augment", 111, 113)):
                    command = ["Trial", f.epoch, mode, row(self.trace, base)["deploy"]]
                    credit = trial_worker.spend_trace(book, "book", RUN, command,
                                                      row(self.trace, writer)["deploy"], tracked=tracked)
                    expected = "Admitted" if tracked else "Unknown"
                    self.assertEqual(credit, expected if mode in missing else "Recorded")

    def test_lost_result_remains_attributable_after_a_grant_and_another_mode(self):
        f = self.branch(68)
        ticket = f.epoch
        first = ["Trial", ticket, "Keep", f.writer]
        f.command("runner", first, "first")
        original = f.slots.pop("Keep")
        f.command("owner", ["Fund", ticket, "first", ["Unit", "Unit"]], "more")
        f.command("runner", ["Trial", ticket, "Augment", "more"], "second")
        self.assertEqual(f.record()[2], [ticket, "second", ["Unit"], {"Keep": "first", "Augment": "second"}])
        read = f.command("runner", ["Trials"], "read")
        self.assertEqual(trial_collection.resume(read, "read", RUN, funded=True, tracked=True),
                         ["Check", ticket, ticket, [["Keep", "first", []]]])
        self.assertEqual(trial_worker.spend_trace(read, "read", RUN, first, "first", tracked=True), "Admitted")
        with self.assertRaisesRegex(ValueError, "another mode"):
            trial_worker.spend_trace(read, "read", RUN, ["Trial", ticket, "Replace", first[3]],
                                     "first", tracked=True)
        # A later admission for the same mode displaces the earlier debit.
        # Whichever result wins the slot, the two identities are independent.
        f.command("runner", ["Trial", ticket, "Keep", "second"], "third")
        read = f.command("runner", ["Trials"], "later")
        self.assertEqual(trial_collection.resume(read, "later", RUN, funded=True, tracked=True),
                         ["Wait", ticket, "Replace", "third"])
        self.assertEqual(trial_worker.spend_trace(read, "later", RUN, first, "first", tracked=True), "Unknown")
        f.slots["Keep"] = original
        read = f.command("runner", ["Trials"], "race")
        self.assertEqual(trial_collection.resume(read, "race", RUN, funded=True, tracked=True),
                         ["Check", ticket, ticket, [["Keep", "third", "first"]]])
        self.assertEqual(trial_worker.spend_trace(read, "race", RUN, first, "first", tracked=True), "Recorded")

    def test_stale_resets_debits_even_when_proposal_and_snapshot_survive(self):
        f = self.branch(122)
        snapshot = deepcopy(f.snapshot)
        f.state = receipt(self.trace, 126)["state"]
        self.assertEqual(set(f.debits), set(learn.MODES))
        signal = ["Activate", row(self.trace, 126)["deploy"], evidence.BUILD, []]
        self.assertEqual(f.command("runner", signal, "reset")["kind"], "Stale")
        self.assertEqual(f.record(), [snapshot, {}, ["reset", "reset", [], {}]])
        read = f.command("runner", ["NextTrial"], "again")
        self.assertEqual(trial_collection.resume(read, "again", RUN, funded=True, suggested=True, tracked=True),
                         ["Wait", row(self.trace, 107)["deploy"], "Keep", "reset"])

    def test_two_missing_results_and_a_refill_leave_no_automatic_command(self):
        f = self.branch(110)
        for mode in ("Replace", "Augment"):
            f.command("runner", ["Trial", f.epoch, mode, f.writer], mode)
            del f.slots[mode]
        f.command("owner", ["Fund", f.epoch, f.writer, ["Unit"]], "grant")
        read = f.command("runner", ["NextTrial"], "read")
        self.assertEqual(read["details"][2], "Keep")
        self.assertEqual(trial_collection.resume(read, "read", RUN, funded=True, suggested=True, tracked=True),
                         ["Check", f.epoch, f.epoch, [["Augment", "Augment", []], ["Replace", "Replace", []]]])
        # A grant is never an admission, even when the book has open slots.
        control = f.command("runner", ["Trials"], "control")
        job = ["Trial", f.epoch, "Keep", "previous"]
        self.assertEqual(trial_worker.spend_trace(control, "control", RUN, job, "grant", tracked=True), "Unknown")

    def test_reject_unrelated_debits_and_a_change_to_all_four_readers(self):
        observed = receipt(self.trace, 119)
        read, (_, _, (epoch, grant, units, writers)), _ = observed["details"]
        self.assertEqual(units, ["Unit"])
        for change in ({}, dict(writers, Other="x"), dict(writers, Keep=writers["Augment"]),
                       dict(writers, Replace=epoch), dict(writers, Replace=read), dict(writers, Keep="")):
            bad = deepcopy(observed)
            bad["details"][1][2][3] = change
            with self.subTest(change=change), self.assertRaises(ValueError):
                trial_worker.next_trial(bad, read, RUN, funded=True, suggested=True, tracked=True)
        with self.assertRaises(ValueError):
            trial_worker.next_trial(observed, read, RUN, funded=True, suggested=True)
        for writer, balance in ((epoch, units), (grant, []), (writers["Keep"], ["Unit"] * 2)):
            bad = deepcopy(observed)
            bad["details"][1][2][1:3] = [writer, balance]
            with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "inconsistent debit"):
                trial_worker.next_trial(bad, read, RUN, funded=True, suggested=True, tracked=True)
        trace = deepcopy(self.trace)
        for view in row(trace, 119)["views"].values():
            view["receipts"][0]["details"][1][2][3]["Keep"] = grant
        with self.assertRaisesRegex(ValueError, "trial balance"):
            self.fixture.replay(self.result, trace)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="NextTrial"), self.trace)
