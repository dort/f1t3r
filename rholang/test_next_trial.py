"""One trial per interrupted review. Only the simulated shard keeps prior work."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, carry, evidence, gslt, learn, learn_probe, linked
from . import next_trial, trial_collection, trial_worker
from .test_activation_race import RUN, URI
from .test_carry import CarryFixture
from .test_trial_check import receipt, row


class NextFixture(CarryFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == next_trial.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        if request["term"] != gslt.Call(["NextTrial"]).term(RUN, URI):
            return super().reply(request, deploy)
        if request["role"] != "runner":
            return dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        record = self.record()
        missing = [m for m in learn.MODES if record and m not in self.slots]
        # The first missing pair wins. Break ties in the usual mode order.
        choice = min(missing, key=lambda m: bool(self.cached(m)), default=[])
        return dict(run=RUN, kind="NextTrial", effect=["Quiet"], details=[deploy, record, choice])


class NextTrialReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = NextFixture()
        cls.result = cls.fixture.run("NextTrial")
        cls.trace = cls.fixture.trace

    def test_three_distinct_origins_and_three_fresh_samples_on_one_installation(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["observations"], 138)
        self.assertEqual(self.result["offers"], dict(AskModel=16, RunTool=6))
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        lesson = self.result["lessons"][1]
        ticket = row(self.trace, 107)["deploy"]
        self.assertEqual(lesson["ticket"], ticket)
        self.assertEqual(lesson["answer"], ["Ids", ["A"]])
        self.assertEqual(receipt(self.trace, 108)["details"][1][1:], [{}, [ticket, ticket, []]])
        _, (current, slots, allowance), choice = receipt(self.trace, 122)["details"]
        self.assertEqual((allowance, choice), ([ticket, row(self.trace, 120)["deploy"], []], []))
        pairs = {}
        for mode, first, last in zip(learn.MODES, (69, 83, 97), (111, 113, 120), strict=True):
            control = receipt(self.trace, first - 2)["details"][1]
            _, book, suggestion = receipt(self.trace, first - 1)["details"]
            self.assertEqual((book, suggestion), (control, mode))
            origin, _, writer, _, result = receipt(self.trace, first)["details"]
            self.assertEqual(origin, book[0][2][0])
            reason = ["Duplicate", origin, writer] if mode == "Keep" else ["Moved", writer]
            self.assertEqual(receipt(self.trace, first + 1)["details"][3], reason)
            pairs[mode] = [origin, writer, result[2]]
            self.assertEqual(receipt(self.trace, first + 9)["details"][1][2], pairs)
            source = ["Reused", origin, writer]
            self.assertEqual(lesson["scripts"][mode], source)
            self.assertEqual(receipt(self.trace, last)["details"][5], source)
            fresh, sample = slots[mode]
            self.assertEqual(fresh, row(self.trace, last)["deploy"])
            self.assertNotEqual(fresh, writer)
            self.assertEqual(sample[2], result[2])
            if mode != "Replace":
                self.assertEqual(sample[1], ["RunTool", current[0][2][1], "Attention"])
                self.assertNotEqual(sample[1], result[1])
        self.assertEqual(self.fixture.executed, [(entry[0], mode) for mode, entry in pairs.items()])

    def test_agreement_on_a_vacant_slot_does_not_prove_priority(self):
        # A disposable worker sees no archive. The serial replay has also
        # checked the earlier cancellations and Scripts receipts.
        trace = deepcopy(self.trace)
        for view in row(trace, 96)["views"].values():
            view["receipts"][0]["details"][2] = "Keep"
        reply = receipt(trace, 96)
        read, (snapshot, _, (_, grant, _)), _ = reply["details"]
        self.assertEqual(trial_worker.next_trial(reply, read, RUN, funded=True, suggested=True),
                         ["Trial", snapshot[2][0], "Keep", grant])
        with self.assertRaisesRegex(ValueError, "suggestion"):
            self.fixture.replay(self.result, trace)

    def test_four_identical_report_bodies_require_both_the_current_snapshot_and_epoch(self):
        # The refusal at 124 changes both fields together. Separate the two guards.
        book = receipt(self.trace, 122)["details"][1]
        body = receipt(self.trace, 125)["state"][2][3]
        reviews = [receipt(self.trace, n)["state"] for n in (63, 79, 93, 107)]
        for snapshot in reviews:
            self.assertTrue(evidence.matches(snapshot, body))
            for _, _, (epoch, _, _) in reviews:
                f = NextFixture()
                f.batch = 123
                f.snapshot, f.slots, (f.epoch, f.writer, _) = deepcopy(book)
                f.state = f.snapshot
                f.archive = deepcopy(receipt(self.trace, 106)["details"][1])
                reply = f.command("runner", ["Report", snapshot, body, epoch], "proof")
                current = snapshot == f.snapshot and epoch == f.epoch
                self.assertEqual(reply["kind"], "Compared" if current else "Ignored")
                self.assertEqual(f.record(), book)
                if not current:
                    self.assertEqual(f.state, book[0])

    def test_replay_rejects_unanimous_changes_to_writers_and_history(self):
        for batch, path, value in (
            (82, [1, 2, 1], row(self.trace, 66)["deploy"]),
            (84, [3], ["Duplicate", row(self.trace, 79)["deploy"], row(self.trace, 83)["deploy"]]),
            (99, [1, 1, "Replace", 1, 2, 4], []),
            (106, [1, 2, "Keep", 0], row(self.trace, 93)["deploy"]),
            (108, [1, 2, 2], ["Unit"]),
            (113, [5, 2], row(self.trace, 69)["deploy"]),
            (120, [5, 1], row(self.trace, 107)["deploy"]),
            (122, [2], "Keep"),
        ):
            trace = deepcopy(self.trace)
            for view in row(trace, batch)["views"].values():
                target = view["receipts"][0]["details"]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                self.fixture.replay(self.result, trace)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="Carry"), self.trace)

    def test_missing_third_verdict_cannot_count_as_a_saved_pair(self):
        fixture = NextFixture()

        def submit(requests):
            return fixture.submit(requests, pending_queue=1 if fixture.batch == 96 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "NextTrial", submit)
        for state in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            for view in row(fixture.trace, 97)["views"].values():
                view["state"] = state
            with TemporaryDirectory() as tmp:
                fixture.save(Path(tmp), fixture.trace, scenario="NextTrial", refused=state)
                stop = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stop["checked_deploys"], 96)
            self.assertEqual(stop["prefix_receipts"]["Scripts"], 2)
            self.assertEqual(stop["queues"], [dict(queue=1, state=state)])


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
