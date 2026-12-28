"""One trial per interrupted review. Only the simulated shard keeps prior work."""
from copy import deepcopy
import unittest

from . import activation_race as race, carry, evidence, gslt, learn, learn_probe, linked
from . import next_trial, trial_collection, trial_worker
from .test_activation_race import RUN, URI
from .test_carry import CarryFixture
from .test_trial_check import receipt


class NextFixture(CarryFixture):
    def reply(self, request, deploy):
        if request["term"] != gslt.Call(["NextTrial"]).term(RUN, URI):
            return super().reply(request, deploy)
        if request["role"] != "runner":
            return dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        record = self.record()
        missing = [m for m in learn.MODES if record and m not in self.slots]
        # The first missing pair wins. Break ties in the usual mode order.
        choice = min(missing, key=lambda m: bool(self.cached(m)), default=[])
        return dict(run=RUN, kind="NextTrial", effect=["Quiet"], details=[deploy, record, choice])


class NextTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = CarryFixture()
        source.run("Carry")
        cls.start = receipt(source.trace, 63)["state"]

    def setUp(self):
        f = self.f = NextFixture()
        f.batch = 63
        f.state = f.snapshot = deepcopy(self.start)
        f.epoch = f.writer = f.snapshot[2][0]
        self.sequence = 0
        self.ledger = learn_probe.Ledger()
        for values in race.ROWS:
            self.ledger.update(*values)

    def issue(self, role, command):
        self.sequence += 1
        deploy = f"step.{self.sequence}"
        return self.f.command(role, command, deploy), deploy

    def expect(self, role, command, kind):
        reply, deploy = self.issue(role, command)
        self.assertEqual(reply["kind"], kind)
        return reply, deploy

    def read(self, suggested=True):
        tag = "NextTrial" if suggested else "Trials"
        before = self.f.record()
        reply, read = self.expect("runner", [tag], tag)
        self.assertEqual(reply["details"][1], before)
        self.assertEqual(self.f.record(), before)
        return trial_collection.resume(reply, read, RUN, funded=True, suggested=suggested)

    def interrupt(self, number):
        book = self.f.record()

        def turn(role, signal):
            reply, deploy = self.issue(role, signal)
            if signal[0] == "Event":
                self.assertEqual(reply["details"], ["Cleared", book])
                reply = dict(reply, details=[])
            return reply, deploy

        after, result = race.checked_turn(turn, self.ledger, "count", number, [*self.f.state[:2], []])
        self.assertEqual(result["result"], ["Count", "3"])
        self.assertEqual(after[1:], [self.start[1], []])
        self.assertEqual(self.f.record(), [])
        scripts, read = self.expect("agent", ["Scripts"], "Scripts")
        proposal = trial_collection.worker_request(dict(receipt=scripts, read=read, run=RUN))
        review, ticket = self.expect("agent", proposal, "Reviewed")
        self.assertEqual(review["state"], [*after[:2], [ticket, *self.start[2][1:]]])
        self.assertEqual(self.f.record(), [review["state"], {}, [ticket, ticket, []]])

    def one_unit(self, mode, *, suggested=True, kind="Stored"):
        ticket = self.f.epoch
        _, grant = self.expect("owner", ["Fund", ticket, self.f.writer, ["Unit"]], "Funded")
        command = self.read(suggested)
        self.assertEqual(command, ["Trial", ticket, mode, grant])
        stored, writer = self.expect("runner", command, kind)
        self.assertEqual(self.f.record()[2], [ticket, writer, []])
        return stored, writer

    def test_unchanged_read_order_repeats_keep(self):
        for turn in range(25):
            self.one_unit("Keep", suggested=False)
            self.interrupt(turn)
        self.assertEqual(set(self.f.archive[2]), {"Keep"})
        self.assertEqual(self.f.executed, [(self.start[2][0], "Keep")])

    def test_one_unit_between_turns_completes_the_fixed_work_then_a_quiet_interval_allows_adoption(self):
        pairs = {}
        for turn in range(25):
            mode = learn.MODES[turn] if turn < 3 else "Keep"
            ticket = self.f.epoch
            stored, writer = self.one_unit(mode)
            if mode not in pairs:
                self.assertEqual(len(stored["details"]), 5)
                pairs[mode] = [ticket, writer, linked.expected(self.f.snapshot, mode)]
            else:
                self.assertEqual(stored["details"][5], ["Reused", *pairs[mode][:2]])
            self.interrupt(turn)
            self.assertEqual(self.f.archive, [self.start[1], self.start[2][2], pairs])

        # All fixed examples exist, yet the new book is empty and has no grant.
        snapshot = self.f.snapshot
        ticket = self.f.epoch
        self.assertEqual(self.read(), ["Wait", ticket, "Keep", ticket])
        for mode in learn.MODES:
            kind = "Complete" if mode == "Replace" else "Stored"
            stored, _ = self.one_unit(mode, kind=kind)
            self.assertEqual(stored["details"][5], ["Reused", *pairs[mode][:2]])
        self.assertEqual(self.f.executed, [(entry[0], mode) for mode, entry in pairs.items()])
        self.assertEqual(self.read(), ["Ready", ticket])

        def inspect():
            return self.expect("agent", ["Inspect"], "Observed")

        report = [*race.comparison(RUN, self.ledger, inspect, snapshot), ticket]
        _, activate = race.authorize(self.expect, inspect, snapshot, report)
        adopted, _ = self.expect("runner", activate, "Adopted")
        self.assertEqual(self.read(), ["Idle"])
        _, result = race.checked_turn(self.issue, self.ledger, "Attention", "use", adopted["state"])
        self.assertEqual((result["invoked"], result["result"]), (False, ["Ids", ["A"]]))

    def test_order_is_advisory_and_a_delayed_suggestion_cannot_spend(self):
        for role in ("helper", "agent", "owner"):
            self.expect(role, ["NextTrial"], "Ignored")
        ticket = self.f.epoch
        _, grant = self.expect("owner", ["Fund", ticket, ticket, ["Unit", "Unit"]], "Funded")
        job = self.read()
        self.assertEqual(job, ["Trial", ticket, "Keep", grant])
        _, winner = self.expect("runner", ["Trial", ticket, "Replace", grant], "Stored")
        late, _ = self.expect("runner", job, "Ignored")
        self.assertEqual(late["details"][3], ["Moved", winner])
        self.assertEqual(self.f.balance, 1)
        self.interrupt(1)
        self.expect("owner", ["Fund", self.f.epoch, self.f.epoch, ["Unit"]], "Funded")
        late, _ = self.expect("runner", job, "Ignored")
        self.assertEqual(late["details"][3], ["Other", self.f.epoch])
        self.assertEqual(self.f.balance, 1)

    def test_peek_after_the_last_debit_before_the_slot_write_waits(self):
        self.one_unit("Keep")
        self.interrupt(1)
        self.one_unit("Augment")
        self.interrupt(2)
        ticket = self.f.epoch
        self.expect("owner", ["Fund", ticket, ticket, ["Unit"]], "Funded")
        command = self.read()
        self.assertEqual(command[2], "Replace")
        # Split the other worker's admission and write in the fixture.
        # Between them the book has its debit but no result for Replace.
        before = deepcopy(self.f)
        stored, writer = self.expect("runner", command, "Stored")
        completed = self.f
        self.f = before
        self.f.writer, self.f.balance = writer, 0
        self.assertEqual(self.read(), ["Wait", ticket, "Replace", writer])
        self.f = completed
        self.assertEqual(self.read(), ["Wait", ticket, "Keep", writer])
        duplicate, _ = self.expect("runner", command, "Ignored")
        self.assertEqual(duplicate["details"][3], ["Duplicate", ticket, writer])
        self.assertEqual(self.f.slots["Replace"], [writer, stored["details"][4]])

    def test_replacement_checks_the_current_book_before_using_a_suggestion(self):
        self.one_unit("Keep")
        observed, deploy = self.expect("runner", ["NextTrial"], "NextTrial")
        self.assertEqual(trial_worker.next_trial(observed, deploy, RUN, funded=True, suggested=True),
                         ["Wait", self.f.epoch, "Augment", self.f.writer])
        for mode in ([], "Keep", "Other", ["Fund"]):
            bad = dict(observed, details=[*observed["details"][:2], mode])
            with self.assertRaisesRegex(ValueError, "suggestion"):
                trial_worker.next_trial(bad, deploy, RUN, funded=True, suggested=True)
        for read, funded, suggested in (("old", True, True), (deploy, False, True), (deploy, True, False)):
            with self.assertRaisesRegex(ValueError, "observation"):
                trial_worker.next_trial(observed, read, RUN, funded=funded, suggested=suggested)

    def test_render_adds_only_a_runner_read(self):
        original = carry.installation(RUN, evidence.KEYS)
        term = next_trial.installation(RUN, evidence.KEYS)
        self.assertNotIn("NextTrial", original)
        self.assertIn('["runner", ["NextTrial"]] => suggestTrial!(identity, *out)', term)
        self.assertIn('signal.nth(0) == "NextTrial"', term)
        self.assertEqual(term.split("contract entry(")[1], original.split("contract entry(")[1])
        self.assertEqual(term.split("contract fund(")[1].split("    // Separate observation")[0],
                         original.split("contract fund(")[1].split("    // Separate observation")[0])
        reads = term.split("contract pickTrial(")[1].split("contract inspectBook(")[0]
        self.assertIn("for (@record <<- book)", reads)
        self.assertIn("for (@saved <<- archive)", reads)
        self.assertIn("lookupScripts!(snapshot, saved, *matching)", reads)
        self.assertNotRegex(reads, r"\b(?:book|archive|cell|fund|collect|govern|admit|recordTrial)!")
