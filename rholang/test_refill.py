"""Independent balance and linked trial reference. No node, secrets or outside effects."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, evidence, gslt, learn, linked
from . import learn_probe, trial_collection, trial_worker
from .test_activation_race import RUN, URI
from .test_linked import LinkedFixture
from .test_trial_check import receipt, row


def installation():
    return trial_collection.install(RUN, evidence.KEYS, search=True, linked=True, pruned=True, refill=True)


class RefillFixture(LinkedFixture):
    """Only the simulated shard keeps the budget and the results of the private scripts."""
    pruned = True
    snapshot = None
    balance = 0

    def record(self):
        if self.snapshot is None:
            return []
        return deepcopy([self.snapshot, self.slots, [self.epoch, self.writer, ["Unit"] * self.balance]])

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == installation()
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        assert run == RUN and request["term"] == gslt.Call(signal).term(RUN, URI)
        role = request["role"]
        quiet = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        ticket = self.snapshot[2][0] if self.snapshot else None
        if signal[0] == "Fund":
            _, ref, base, units = signal
            if (role == "owner" and ref == ticket and base == self.writer and self.balance == 0
                    and len(self.slots) < 3 and units in (["Unit"], ["Unit", "Unit"])):
                self.balance = len(units)
                self.writer = deploy
                return dict(quiet, kind="Funded", details=[ref, base, deploy, units])
            return quiet
        if signal == ["Trials"]:
            return dict(quiet, kind="Trials", details=[deploy, self.record()]) if role == "runner" else quiet
        if signal[0] == "Trial":
            if role != "runner" or len(signal) != 4:
                return quiet
            _, ref, mode, base = signal
            if ticket is None:
                reason = ["Closed"]
            elif ticket != ref:
                reason = ["Other", ticket]
            elif mode in self.slots:
                reason = ["Duplicate", ticket, self.slots[mode][0]]
            elif mode not in learn.MODES:
                reason = ["Unsupported", ticket]
            elif self.writer != base:
                reason = ["Moved", self.writer]
            elif self.balance == 0:
                quiet["kind"] = "Unfunded"
                reason = ["Empty", self.writer]
            else:
                self.balance -= 1
                self.writer = deploy
                term = gslt.Call(signal[:3]).term(RUN, URI)
                reply = super().reply(dict(request, term=term), deploy)
                reply["details"].insert(3, ["Matched", ticket])
                return reply
            return dict(quiet, details=[ref, mode, deploy, reason, []])

        before = self.record()
        reply = super().reply(request, deploy)
        if reply["kind"] in ("Reviewed", "Stale"):
            self.epoch = self.writer = deploy
            self.snapshot = reply["state"]
            self.slots, self.balance = {}, 0
        if reply["kind"] in ("Kept", "Retired", "Adopted", "Hear"):
            if before and reply["kind"] == "Hear":
                reply["details"] = ["Cleared", before]
            self.snapshot, self.slots, self.balance = None, {}, 0
        return reply

    def command(self, role, signal, deploy):
        return self.reply(dict(role=role, term=gslt.Call(signal).term(RUN, URI)), deploy)


class RefillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = RefillFixture()
        cls.result = cls.fixture.run("Refill")
        cls.trace = cls.fixture.trace

    def test_installation_separates_admission_from_copy_and_keeps_the_report_gate(self):
        term = installation()
        base = trial_collection.install(RUN, evidence.KEYS, search=True, linked=True, pruned=True)
        self.assertEqual(term.split("contract entry(")[1], base.split("contract entry(")[1])
        self.assertEqual(term.count("contract slotCheck("), 1)
        self.assertEqual(term.count("change!([[after, chosen, waiting], {}, [identity, identity, []]])"), 2)
        self.assertNotRegex(term, r"RUN_ID|AUTHENTICATED_ENTRY|for \([^)]*(?:&[^)]*<- book|<- book[^)]*&)")
        self.assertIn('["owner", ["Fund", ticket, base, units]]', term)
        self.assertNotIn('["Trial", ticket, mode]]', term)
        self.assertIn("book!([snapshot, next, current.nth(2)])", term)
        self.assertIn("current.nth(2).nth(0) == epoch", term)
        collect = term.split("contract collect(")[1].split("contract changeBook(")[0]
        self.assertIn('["Unit" ...tail] =>', collect)
        self.assertIn("book!([snapshot, slots, [epoch, identity, tail]])", collect)
        self.assertIn("for (@result <- computed) {", collect)
        self.assertEqual(collect.count("linkedTrial!("), 1)
        self.assertNotRegex(collect, r"\bcell\b")

        def gate(source):
            return source.split("contract publish(")[1].split("contract route(")[0]

        self.assertEqual(gate(term), gate(base).replace("[snapshot, slots]", "[snapshot, slots, _]"))
        with self.assertRaisesRegex(ValueError, "Pruned"):
            trial_collection.install(RUN, evidence.KEYS, refill=True)

    def test_resume_one_missing_copy_preserving_both_original_writers(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["observations"], 92)
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        self.assertEqual(self.result["offers"], dict(AskModel=10, RunTool=3))
        for lesson, start in zip(self.result["lessons"], (26, 63), strict=True):
            ticket = lesson["ticket"]
            self.assertEqual(lesson["reused"], [row(self.trace, start + i)["deploy"] for i in (4, 6)])
            first, renewed, complete = [receipt(self.trace, start + i)["details"][1] for i in (8, 12, 15)]
            self.assertEqual(first[:2], renewed[:2])
            self.assertEqual(first[2], [ticket, lesson["reused"][1], []])
            self.assertEqual(renewed[2], [ticket, row(self.trace, start + 10)["deploy"], ["Unit"]])
            self.assertEqual(complete[0], first[0])
            self.assertEqual(complete[2], [ticket, row(self.trace, start + 13)["deploy"], []])
            slots = complete[1]
            self.assertEqual(set(slots), set(learn.MODES))
            for mode, writer in zip(("Keep", "Augment"), lesson["reused"], strict=True):
                self.assertEqual(slots[mode], first[1][mode])
                self.assertEqual(slots[mode][0], writer)
            if lesson["goal"] == "Attention":
                for mode in learn.MODES:
                    self.assertEqual(slots[mode][1][2], linked.expected(complete[0], mode))
            self.assertEqual(receipt(self.trace, start + 21)["details"][1], [])
            self.assertEqual(receipt(self.trace, start + 25)["details"], lesson["answer"])

    def branch(self, batch):
        # Restore only the simulated shard. New workers get no old trace, journal or host state.
        fixture = RefillFixture()
        fixture.batch = batch
        fixture.snapshot, fixture.slots, budget = deepcopy(receipt(self.trace, batch)["details"][1])
        fixture.epoch, fixture.writer, units = budget
        fixture.balance = len(units)
        fixture.state = fixture.snapshot
        return fixture

    def test_replacement_after_loss_of_every_previous_reply(self):
        f = self.branch(71)
        ticket = f.snapshot[2][0]

        def fresh(read):
            return trial_collection.resume(f.command("runner", ["Trials"], read), read, RUN, funded=True)

        wait = fresh("stopped")
        self.assertEqual(wait, ["Wait", ticket, "Replace", f.writer])
        for number, (actor, ref, base, units) in enumerate((
            ("runner", ticket, f.writer, ["Unit"]), ("owner", "old", f.writer, ["Unit"]),
            ("owner", ticket, ticket, ["Unit"] * 2), ("owner", ticket, f.writer, ["Unit"] * 3),
        )):
            refused = f.command(actor, ["Fund", ref, base, units], f"refused.{number}")
            self.assertEqual(refused["kind"], "Ignored")
            self.assertEqual(fresh(f"again.{number}"), wait)
        funded = f.command("owner", ["Fund", ticket, wait[3], ["Unit"]], "topup")
        self.assertEqual(funded["kind"], "Funded")
        command = fresh("restart")
        self.assertEqual(command, ["Trial", ticket, "Replace", "topup"])
        self.assertEqual(f.command("runner", command, "winner")["kind"], "Complete")
        second = f.command("runner", command, "duplicate")
        self.assertEqual(second["details"][3], ["Duplicate", ticket, "winner"])
        self.assertEqual(fresh("finished"), ["Ready", ticket])
        self.assertEqual(f.state, f.snapshot)

        # A new Inspect supplies the actual clauses. The independent ledger
        # and both decision gates are still required after recovering the book.
        ledger = learn_probe.Ledger()
        for values in race.ROWS:
            ledger.update(*values)
        counter = 0

        def issue(role, signal):
            nonlocal counter
            counter += 1
            deploy = f"fresh.{counter}"
            return f.command(role, signal, deploy), deploy

        def expect(role, signal, kind):
            reply, deploy = issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        view, _ = inspect()
        snapshot = view["state"]
        report = race.comparison(RUN, ledger, inspect, snapshot)
        _, activate = race.authorize(expect, inspect, snapshot, report)
        adopted, _ = expect("runner", activate, "Adopted")
        self.assertEqual(adopted["state"][1][-1], [*snapshot[2], "Replace"])
        self.assertEqual(fresh("closed"), ["Idle"])
        _, outcome = race.checked_turn(issue, ledger, "Attention", "recovered", adopted["state"])
        self.assertEqual((outcome["invoked"], outcome["result"]), (False, ["Ids", ["A"]]))
        self.assertEqual((f.trace, f.journal), ([], []))

    def test_two_fresh_workers_choose_the_same_last_trial(self):
        # One runner role. The two workers receive separate reads before either
        # submission. Exercise both settled orders, without simulating a merge.
        for first, late in (("original", "successor"), ("successor", "original")):
            with self.subTest(first=first):
                f = self.branch(71)
                ticket = f.snapshot[2][0]
                earlier = deepcopy(f.slots)
                grant = f.command("owner", ["Fund", ticket, f.writer, ["Unit"]], "grant")
                self.assertEqual(grant["kind"], "Funded")
                commands = {}
                for worker in ("original", "successor"):
                    read = "read-" + worker
                    observation = f.command("runner", ["Trials"], read)
                    commands[worker] = trial_collection.resume(observation, read, RUN, funded=True)
                    self.assertEqual(commands[worker], ["Trial", ticket, "Replace", "grant"])
                self.assertEqual(f.command("runner", commands[first], first)["kind"], "Complete")
                settled = f.record()
                rejected = f.command("runner", commands[late], late)
                self.assertEqual(rejected["kind"], "Ignored")
                self.assertEqual(rejected["details"][3], ["Duplicate", ticket, first])
                self.assertEqual(f.record(), settled)
                self.assertEqual((f.balance, f.writer, f.slots["Replace"][0]), (0, first, first))
                self.assertEqual({mode: f.slots[mode] for mode in earlier}, earlier)

    def test_two_workers_racing_for_one_unit_and_a_delayed_grant(self):
        for first, rival in (("Augment", "Replace"), ("Replace", "Augment")):
            f = self.branch(68)
            ticket, writer = f.epoch, f.writer
            self.assertEqual(f.command("runner", ["Trial", ticket, first, writer], "spend")["kind"], "Stored")
            lost = f.command("runner", ["Trial", ticket, rival, writer], "late")
            self.assertEqual(lost["details"][3], ["Moved", "spend"])
            self.assertEqual(f.command("runner", ["Trial", ticket, rival, "spend"], "empty")["kind"], "Unfunded")
            self.assertEqual(f.command("owner", ["Fund", ticket, ticket, ["Unit"] * 2], "old")["kind"], "Ignored")
            self.assertEqual((f.balance, f.writer, set(f.slots)), (0, "spend", {"Keep", first}))

    def test_hold_cannot_authorize_a_report_or_survive_a_new_event(self):
        f = self.branch(71)
        ticket = f.epoch
        report = ["Report", f.snapshot, receipt(self.trace, 80)["state"][2][3]]
        self.assertTrue(evidence.matches(f.snapshot, report[2]))
        self.assertEqual(f.command("runner", report, "early")["kind"], "Ignored")
        saved = f.record()
        heard = f.command("agent", ["Event", "count"], "input")
        self.assertEqual(heard["details"], ["Cleared", saved])
        self.assertEqual(f.command("owner", ["Fund", ticket, saved[2][1], ["Unit"]], "late")["kind"], "Ignored")
        self.assertEqual(f.command("runner", ["Trial", ticket, "Replace", saved[2][1]], "old")["details"][3],
                         ["Closed"])
        self.assertEqual(f.record(), [])

    def test_stale_activation_resets_the_epoch_even_on_the_same_proposal(self):
        f = self.branch(78)
        ticket, old = f.epoch, f.writer
        f.state = receipt(self.trace, 82)["state"]
        decision = f.state[2][4][0]
        self.assertEqual(f.command("runner", ["Activate", decision, evidence.BUILD, []], "reset")["kind"], "Stale")
        self.assertEqual(f.record(), [f.snapshot, {}, ["reset", "reset", []]])
        for base in (ticket, old):
            self.assertEqual(f.command("owner", ["Fund", ticket, base, ["Unit"]], "retry")["kind"], "Ignored")
        self.assertEqual(f.command("owner", ["Fund", ticket, "reset", ["Unit"]], "new")["kind"], "Funded")

    def test_worker_requires_the_allowance_and_this_observation(self):
        observed = receipt(self.trace, 75)
        read = row(self.trace, 75)["deploy"]
        self.assertEqual(trial_worker.next_trial(observed, read, RUN, "past", True),
                         ["Changed", self.result["lessons"][1]["ticket"]])
        for balance in (["epoch", read, []], ["epoch", "", []], ["epoch", "id", ["Unit"] * 3]):
            bad = deepcopy(observed)
            bad["details"][1][2] = balance
            with self.assertRaises(ValueError):
                trial_worker.next_trial(bad, read, RUN, funded=True)
        for field in (0, 1):
            bad = deepcopy(observed)
            slots = bad["details"][1][1]
            if field == 0:
                slots["Keep"][0] = slots["Augment"][0]
            else:
                slots["Keep"][1][1] = ["Quiet"]
            with self.assertRaisesRegex(ValueError, "slot"):
                trial_worker.next_trial(bad, read, RUN, funded=True)
        with self.assertRaises(ValueError):
            trial_worker.next_trial(observed, read, RUN)
        with self.assertRaises(ValueError):
            trial_worker.next_trial(observed, "other", RUN, funded=True)

    def test_replay_rejects_consistent_reader_faults(self):
        for batch, path, value in (
            (28, [3], ["Unit"]), (33, [3], ["Empty", "old"]), (34, [1, 2, 2], ["Unit"]),
            (37, [3], ["Duplicate", "id", "other"]), (38, [1, 1, "Keep", 0], "new"),
            (71, [1, 2, 0], "stale"), (75, [1, 1, "Augment", 1, 2, 4], []),
            (78, [1, 1, "Replace", 0], "old"),
        ):
            trace = deepcopy(self.trace)
            for view in row(trace, batch)["views"].values():
                details = view["receipts"][0]["details"]
                for key in path[:-1]:
                    details = details[key]
                details[path[-1]] = value
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                self.fixture.replay(self.result, trace)
        trace = deepcopy(self.trace)
        for view in row(trace, 70)["views"].values():
            view["receipts"][0]["state"] = receipt(trace, 63)["state"]
        with self.assertRaisesRegex(ValueError, "live state"):
            self.fixture.replay(self.result, trace)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="Pruned"), self.trace)

    def test_pending_is_neither_unfunded_nor_a_refill(self):
        for batch in (70, 73, 76):
            f = RefillFixture()

            def submit(requests):
                return f.submit(requests, pending_queue=1 if f.batch + 1 == batch else None)

            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "PENDING"):
                race.exercise(RUN, evidence.KEYS, "Refill", submit)
            with TemporaryDirectory() as tmp:
                f.save(Path(tmp), f.trace, scenario="Refill", refused="pending")
                stopped = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stopped["last_complete_batch"], batch - 1)
            self.assertNotIn("receipt_kind", stopped["queues"][0])

    def test_missing_verdict_is_not_a_proof_of_silence_or_exhaustion(self):
        f = self.branch(68)
        command = ["Trial", f.epoch, "Augment", f.writer]
        attempt = row(self.trace, 69)["deploy"]

        def trace(deploy, submitted=command):
            read = f.command("runner", ["Trials"], "later")
            return trial_worker.spend_trace(read, "later", RUN, submitted, deploy)

        # A dropped deploy and a rolled-back one leave the same book.
        self.assertEqual(trace(attempt), "Unknown")
        self.assertEqual(f.command("runner", command, attempt)["kind"], "Stored")
        self.assertEqual(trace(attempt), "Recorded")
        # Two alternative executions with a settled debit but no slot:
        # the copy stayed silent, or an Unverified answer was lost.
        del f.slots["Augment"]
        self.assertEqual(trace(attempt), "Admitted")
        self.assertEqual(f.command("owner", ["Fund", f.epoch, attempt, ["Unit"]], "grant")["kind"], "Funded")
        self.assertEqual(trace(attempt), "Unknown")
        second = ["Trial", f.epoch, "Augment", "grant"]
        self.assertEqual(f.command("runner", second, "other")["kind"], "Stored")
        self.assertEqual(trace(attempt), "Unknown")
        self.assertEqual(trace("other", second), "Recorded")
        self.assertEqual(f.command("agent", ["Event", "new"], "heard")["kind"], "Hear")
        self.assertEqual(trace("other", second), "Unknown")
