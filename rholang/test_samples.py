"""Interruptions and competing writers around a single deploy for all three live Attention samples."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, compare_worker, evidence, learn, learn_probe
from . import revalidate, samples, trial_collection, trial_worker
from .test_activation_race import RUN, URI
from .test_delivery import DeliveryFixture
from .test_revalidate import RevalidateFixture
from .test_trial_check import receipt, row


class SamplesFixture(RevalidateFixture):
    """Serial reference with separable admission and completion for interruption controls."""
    reserved = False

    def record(self):
        record = super().record()
        if record and self.reserved:
            record[2][2] = list(learn.MODES)
        return record

    def admit_samples(self, role, signal, deploy):
        if not self.snapshot or not self.archive or self.slots or self.debits:
            return False
        _, active, (ticket, goal, delta) = self.snapshot
        if (goal != "Attention" or self.archive[:2] != [active, delta] or
                signal[1:] != [ticket, self.writer] or not all(self.cached(m) for m in learn.MODES)):
            return False
        if role == "owner" and signal[0] == "FundSamples" and self.balance == 2:
            self.reserved, self.balance = True, 0
        elif role == "runner" and signal[0] == "Samples" and self.reserved:
            self.reserved = False
            self.debits = {"Samples": [self.writer, deploy]}
        else:
            return False
        self.writer = deploy
        return True

    def complete(self, spent, *, failed=False):
        if failed or spent != self.record():
            return None
        facts, active, proposal = self.snapshot
        ticket, goal, delta = proposal
        answer = learn.query(facts, learn.program(active) + delta, goal)
        sources = {}
        for mode in learn.MODES:
            rules = active if mode == "Keep" else active + [[*proposal, mode]]
            state = [facts, rules, []]
            for actor, signal in (("agent", ["Event", "trial"]), ("agent", ["Step"]),
                                  ("helper", ["Answer", facts[2][1], ["Wants", goal]])):
                kind, state, offer, extra = learn.transition(state, actor, signal, "copy")
            if kind == "Act":
                assert extra == (answer if mode == "Augment" else [])
                kind, state, _, _ = learn.transition(state, "helper", ["Result", *offer[1:], answer], "copy")
            assert kind == "Note" and state[0][3][1][1] == ["Did", goal, answer]
            origin, first, pair = self.cached(mode)
            sources[mode] = ["Reused", origin, first]
            self.slots[mode] = [self.writer, [answer, offer, pair]]
        return deepcopy([ticket, "Samples", self.writer, self.slots, sources])

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == samples.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        quiet = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        if signal[0] in ("FundSamples", "Samples"):
            if not self.admit_samples(request["role"], signal, deploy):
                return quiet
            if self.reserved:
                return dict(quiet, kind="Funded", details=[*signal[1:], deploy, list(learn.MODES)])
            return dict(quiet, kind="Complete", details=self.complete(self.record()))
        if signal[0] == "Fund" and (self.reserved or "Samples" in self.debits):
            return quiet
        if (signal[0] == "Trial" and self.reserved and len(signal) == 4 and signal[2] in learn.MODES
                and signal[1] == self.snapshot[2][0] and signal[3] == self.writer):
            return quiet
        result = super().reply(request, deploy)
        if result["kind"] == "NextTrial" and (self.reserved or "Samples" in self.debits):
            result["details"][2] = "Samples" if self.reserved else []
        if result["kind"] in ("Reviewed", "Stale", "Kept", "Adopted", "Retired", "Hear"):
            self.reserved = False
        return result


class SamplesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = SamplesFixture()
        cls.result = cls.fixture.run("Samples")
        cls.trace = cls.fixture.trace

    def branch(self, n=112):
        f = SamplesFixture()
        f.batch = n
        f.snapshot, f.slots, allowance = deepcopy(receipt(self.trace, n)["details"][1])
        f.state = f.snapshot
        f.epoch, f.writer, units, f.debits = allowance
        f.reserved = units == list(learn.MODES)
        f.balance = 0 if f.reserved else len(units)
        f.archive = deepcopy(receipt(self.trace, 106)["details"][1])
        return f

    def action(self, read):
        return trial_worker.next_trial(read, read["details"][0], RUN, funded=True, tracked=True, grouped=True,
                                       suggested=read["kind"] == "NextTrial")

    def test_same_six_histories_live_samples_and_effects_with_one_runner_write(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        serial = DeliveryFixture()
        baseline = serial.run("Delivery")
        self.assertEqual((self.result["observations"], baseline["observations"]), (132, 138))
        self.assertEqual(self.result["grants"], baseline["grants"])
        self.assertEqual(self.result["offers"], baseline["offers"])
        self.assertEqual(self.trace[1:108], serial.trace[1:108])
        self.assertEqual(self.fixture.executed, serial.executed)
        self.assertEqual(len(self.fixture.executed), 3)
        self.assertEqual(receipt(self.trace, 128)["details"], ["Ids", ["A"]])
        snapshot, slots, allowance = receipt(self.trace, 116)["details"][1]
        old, three, _ = receipt(serial.trace, 122)["details"][1]
        self.assertEqual(snapshot, old)
        ticket, grant, writer = (row(self.trace, n)["deploy"] for n in (107, 111, 114))
        self.assertEqual(self.result["lessons"][1]["samples"], [grant, writer])
        self.assertEqual(allowance, [ticket, writer, [], {"Samples": [grant, writer]}])
        sources = receipt(self.trace, 114)["details"][4]
        for mode, start in zip(learn.MODES, (69, 83, 97), strict=True):
            first = receipt(self.trace, start)["details"]
            self.assertEqual(sources[mode], ["Reused", first[0], first[2]])
            self.assertEqual(slots[mode], [writer, three[mode][1]])
            self.assertEqual(slots[mode][1][2], first[4][2])
            if mode != "Replace":
                self.assertNotEqual(slots[mode][1][1], first[4][1])

    def test_next_input_after_ten_commands_with_a_fresh_worker_for_each_trial(self):
        # Same starting review, same three units. Omit the audit-only refusals
        # in both schedules. The ten-command cutoff is not a time limit.
        for grouped in (False, True):
            f = self.branch(108)
            ledger = learn_probe.Ledger()
            for entry in race.ROWS:
                ledger.update(*entry)
            log = []

            def issue(role, signal):
                log.append(signal[0])
                deploy = f"command.{len(log)}"
                return f.command(role, signal, deploy), deploy

            def expect(role, signal, kind):
                reply, deploy = issue(role, signal)
                self.assertEqual(reply["kind"], kind)
                return reply, deploy

            def inspect():
                return expect("agent", ["Inspect"], "Observed")

            ticket = f.epoch
            _, base = expect("owner", ["Fund", ticket, ticket, ["Unit", "Unit"]], "Funded")
            if grouped:
                expect("owner", ["FundSamples", ticket, base], "Funded")
            for i in range(1 if grouped else 3):
                if i == 2:
                    expect("owner", ["Fund", ticket, base, ["Unit"]], "Funded")
                trials, read = expect("runner", ["Trials"], "Trials")
                job = trial_collection.resume(trials, read, RUN, funded=True, tracked=True, grouped=grouped)
                _, base = expect("runner", job, "Complete" if grouped or i == 2 else "Stored")
            trials, read = expect("runner", ["Trials"], "Trials")
            report = revalidate.recover_report(RUN, trials, read, inspect, ledger, grouped=grouped)
            if grouped:
                _, activate = race.authorize(expect, inspect, f.snapshot, report)
                fresh = compare_worker.complete_rows(ledger.pages(1))
                expect("runner", [*activate[:3], fresh], "Adopted")
            self.assertEqual(len(log), 10)
            before = f.record()
            after, answer = learn_probe.turn(issue, ledger, "Attention", "next")
            self.assertEqual((answer["result"], answer["invoked"]), (["Ids", ["A"]], not grouped))
            self.assertEqual(len(after[1]), 2 if grouped else 1)
            if not grouped:
                self.assertEqual(set(before[1]), set(learn.MODES))
                self.assertEqual(f.record(), [])
                expect("runner", report, "Ignored")

    def test_sample_route_rejects_wrong_arity_before_taking_the_book(self):
        # sampleRequest indexes both arguments. Only these exact patterns may call it.
        term = samples.installation(RUN, evidence.KEYS)
        route = term.split("contract route(")[1].split("} else {")[0]
        inspect = term.split("contract inspectBook(")[1].split("contract publish(")[0]
        self.assertIn("inspectBook!(actor, signal, identity, *response)", route)
        self.assertEqual(term.count("sampleRequest!("), 2)
        self.assertIn('match [actor, signal]', inspect)
        self.assertIn('_ => out!("Ignored", [])', inspect)

        f = self.branch(108)
        ticket = f.epoch
        f.command("owner", ["Fund", ticket, ticket, ["Unit", "Unit"]], "two")
        for role, tag, kind in (("owner", "FundSamples", "Funded"), ("runner", "Samples", "Complete")):
            self.assertIn(f'signal.nth(0) == "{tag}"', route)
            self.assertIn(f'["{role}", ["{tag}", _, _]] => sampleRequest!(signal, identity, *out)', inspect)
            command = [tag, ticket, f.writer]
            before = deepcopy((f.state, f.record(), f.archive))
            for signal in (command[:1], command[:2], [*command, "extra"]):
                with self.subTest(signal=signal):
                    reply = f.command(role, signal, f"refused.{tag}.{len(signal)}")
                    self.assertEqual(reply, dict(run=RUN, kind="Ignored", details=[], effect=["Quiet"]))
                    self.assertEqual((f.state, f.record(), f.archive), before)
            self.assertEqual(f.command(role, command, f"valid.{tag}")["kind"], kind)
        self.assertEqual(set(f.slots), set(learn.MODES))

    def test_only_owner_with_two_unspent_units_and_all_original_pairs_can_reserve(self):
        for fault in ("one", "three", "role", "base", "ticket", "parent", "delta", "partial", "shape", "spent"):
            f = self.branch(108)
            ticket = f.epoch
            f.balance = {"one": 1, "three": 3}.get(fault, 2)
            f.writer = "first"
            if fault == "parent":
                f.archive[0][0][0] = "retired"
            if fault == "delta":
                f.archive[1][0][1].reverse()
            if fault == "partial":
                del f.archive[2]["Keep"]
            if fault == "shape":
                f.archive[2]["Replace"][2].pop()
            if fault == "spent":
                f.debits["Keep"] = "missing"
            before = f.record()
            request = ["FundSamples", "old" if fault == "ticket" else ticket,
                       "old" if fault == "base" else "first"]
            reply = f.command("agent" if fault == "role" else "owner", request, "more")
            with self.subTest(fault=fault):
                self.assertEqual(reply["kind"], "Ignored")
                self.assertEqual(f.record(), before)

    def test_an_ordinary_admission_and_the_supplement_compete_for_the_same_writer(self):
        for first in ("Trial", "FundSamples"):
            f = self.branch(108)
            ticket = f.epoch
            f.command("owner", ["Fund", ticket, ticket, ["Unit", "Unit"]], "two")
            jobs = [("runner", ["Trial", ticket, "Keep", "two"]), ("owner", ["FundSamples", ticket, "two"])]
            if first == "FundSamples":
                jobs.reverse()
            winner = f.command(*jobs[0], "won")
            after = f.record()
            self.assertEqual(f.command(*jobs[1], "lost")["kind"], "Ignored")
            self.assertEqual(f.record(), after)
            self.assertEqual(winner["kind"], "Stored" if first == "Trial" else "Funded")
            self.assertEqual(after[2][2], ["Unit"] if first == "Trial" else list(learn.MODES))

    def test_missing_reply_cannot_refill_spend_again_or_generate_a_report(self):
        f = self.branch()
        command = self.action(receipt(self.trace, 112))
        for role in ("owner", "agent", "helper"):
            self.assertEqual(f.command(role, command, role)["kind"], "Ignored")
        self.assertTrue(f.admit_samples("runner", command, "spent"))
        spent = f.record()
        self.assertIsNone(f.complete(spent, failed=True))
        # The reservation is gone. Trial sees an empty list, while Fund checks the debit.
        individual = f.command("runner", ["Trial", f.epoch, "Keep", "spent"], "single")
        self.assertEqual(individual["kind"], "Unfunded")
        self.assertEqual(individual["details"][3], ["Empty", "spent"])
        self.assertEqual(f.record(), spent)
        self.assertEqual(self.action(f.command("runner", ["NextTrial"], "read")),
                         ["Check", f.epoch, f.epoch, [["Samples", "spent", []]]])
        report = ["Report", f.snapshot, receipt(self.trace, 119)["state"][2][3], f.epoch]
        for i, (role, job) in enumerate((("runner", command), ("owner", ["Fund", f.epoch, "spent", ["Unit"]]),
                                         ("runner", report), ("owner", ["FundSamples", f.epoch, "spent"]))):
            self.assertEqual(f.command(role, job, str(i))["kind"], "Ignored")
            self.assertEqual(f.record(), spent)

    def test_lost_samples_verdict_needs_the_grant_and_the_actual_writer(self):
        f = self.branch()
        command = self.action(receipt(self.trace, 112))
        attempt = row(self.trace, 114)["deploy"]

        def trace(read, deploy=attempt, submitted=command):
            return trial_worker.spend_trace(read, read["details"][0], RUN, submitted, deploy, tracked=True)

        # Unchanged after rollback and still waiting for admission look alike.
        before = f.command("runner", ["Trials"], "before")
        self.assertEqual(self.action(before), command)
        self.assertEqual(trace(before), "Unknown")
        self.assertTrue(f.admit_samples("runner", command, attempt))
        spent = f.command("runner", ["Trials"], "spent")
        self.assertEqual(trace(spent), "Admitted")
        self.assertEqual(trace(spent, "competitor"), "Unknown")
        self.assertIsNotNone(f.complete(f.record()))
        after = f.command("runner", ["Trials"], "after")
        self.assertEqual(trace(after), "Recorded")
        self.assertEqual(trace(after, "competitor"), "Unknown")
        self.assertEqual(trace(after, submitted=["Samples", "older", command[2]]), "Unknown")
        with self.assertRaises(ValueError):
            trial_worker.spend_trace(after, "after", RUN, command, attempt)
        with self.assertRaisesRegex(ValueError, "grant"):
            trace(after, submitted=["Samples", f.epoch, "other"])
        with self.assertRaises(ValueError):
            trace(after, submitted=command[:2])
        with self.assertRaises(ValueError):
            trace(after, submitted=["Trial", f.epoch, "Keep", command[2]])
        partial = deepcopy(after)
        del partial["details"][1][1]["Keep"]
        with self.assertRaisesRegex(ValueError, "partial"):
            trace(partial)
        f.command("agent", ["Event", "turn"], "heard")
        self.assertEqual(trace(f.command("runner", ["Trials"], "closed")), "Unknown")

    def test_hear_before_during_and_after_the_three_copies_closes_the_review(self):
        for cut in ("reserved", "spent", "complete", "approved"):
            f = self.branch()
            command = self.action(receipt(self.trace, 112))
            saved = deepcopy(f.archive)
            if cut != "reserved":
                self.assertTrue(f.admit_samples("runner", command, "writer"))
                spent = f.record()
                if cut != "spent":
                    self.assertIsNotNone(f.complete(spent))
            if cut == "approved":
                f.state = receipt(self.trace, 120)["state"]
            before = f.record()
            event = f.command("agent", ["Event", "turn"], "hear")
            self.assertEqual(event["details"], ["Cleared", before])
            if cut == "spent":
                self.assertIsNone(f.complete(spent))
            self.assertEqual(f.command("runner", command, "late")["kind"], "Ignored")
            old = ["Activate", row(self.trace, 120)["deploy"], evidence.BUILD, race.ROWS]
            self.assertEqual(f.command("runner", old, "later")["kind"], "Ignored")
            self.assertEqual((f.archive, f.record()), (saved, []))

    def test_stale_on_the_same_snapshot_needs_three_new_units_and_a_new_report(self):
        f = self.branch(116)
        f.state = receipt(self.trace, 120)["state"]
        saved = deepcopy(f.archive)
        old = ["Samples", f.epoch, row(self.trace, 111)["deploy"]]
        changed = ["Activate", row(self.trace, 120)["deploy"], evidence.BUILD, race.ROWS[::-1]]
        self.assertEqual(f.command("runner", changed, "reset")["kind"], "Stale")
        self.assertEqual(f.record(), [f.snapshot, {}, ["reset", "reset", [], {}]])
        self.assertEqual(f.archive, saved)
        ticket = f.snapshot[2][0]
        f.command("owner", ["Fund", ticket, "reset", ["Unit", "Unit"]], "two")
        f.command("owner", ["FundSamples", ticket, "two"], "three")
        self.assertEqual(f.command("runner", old, "late")["kind"], "Ignored")
        command = self.action(f.command("runner", ["Trials"], "new"))
        self.assertEqual(f.command("runner", command, "fresh")["kind"], "Complete")
        later = f.command("runner", ["Trials"], "later")
        first = row(self.trace, 114)["deploy"]
        self.assertEqual(trial_worker.spend_trace(later, "later", RUN, old, first, tracked=True), "Unknown")
        self.assertEqual(trial_worker.spend_trace(later, "later", RUN, command, "fresh", tracked=True), "Recorded")
        before = ["Report", f.snapshot, receipt(self.trace, 119)["state"][2][3], ticket]
        self.assertEqual(f.command("runner", before, "stale")["kind"], "Ignored")
        self.assertEqual(f.command("runner", [*before[:3], "reset"], "report")["kind"], "Compared")

    def test_grouped_read_cannot_relax_the_ordinary_distinct_writer_check(self):
        observed = receipt(self.trace, 116)
        self.assertEqual(self.action(observed)[0], "Ready")
        with self.assertRaises(ValueError):
            trial_worker.next_trial(observed, observed["details"][0], RUN, funded=True, tracked=True)
        for fault in ("writer", "partial", "debit", "grant", "effect"):
            bad = deepcopy(observed)
            _, slots, allowance = bad["details"][1]
            if fault == "writer":
                slots["Keep"][0] = "other"
            if fault == "partial":
                del slots["Augment"]
            if fault == "debit":
                allowance[3]["Samples"][1] = "other"
            if fault == "grant":
                allowance[3]["Samples"][0] = allowance[1]
            if fault == "effect":
                slots["Replace"][1][1] = slots["Keep"][1][1]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                self.action(bad)

    def test_replay_rejects_unanimous_changes_and_unsettled_sample_writes(self):
        for batch, path, value in (
                (111, [3], ["Unit"] * 3),
                (112, [1, 2, 2], ["Unit", "Unit"]),
                (112, [2], "Keep"),
                (114, [3, "Replace", 1, 0], ["Ids", []]),
                (114, [4, "Augment", 2], row(self.trace, 69)["deploy"]),
                (116, [1, 1, "Keep", 0], row(self.trace, 69)["deploy"]),
                (116, [1, 2, 3, "Samples", 0], row(self.trace, 109)["deploy"])):
            trace = deepcopy(self.trace)
            for view in row(trace, batch)["views"].values():
                target = view["receipts"][0]["details"]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                self.fixture.replay(self.result, trace)
        f = SamplesFixture()

        def submit(requests):
            return f.submit(requests, pending_queue=1 if f.batch == 113 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "Samples", submit)
        for status in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            for view in row(f.trace, 114)["views"].values():
                view["state"] = status
            with TemporaryDirectory() as tmp:
                f.save(Path(tmp), f.trace, scenario="Samples", refused=status)
                stop = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stop["checked_deploys"], 113)
            self.assertEqual(stop["prefix_receipts"]["Complete"], 1)

    def test_only_private_copies_can_fill_all_three_slots_and_the_original_report_gate_still_applies(self):
        term = samples.installation(RUN, evidence.KEYS)
        prior = revalidate.installation(RUN, evidence.KEYS)
        self.assertEqual(term.split("contract entry(")[1], prior.split("contract entry(")[1])
        self.assertEqual(term.split("contract publish(")[1].split("contract route(")[0],
                         prior.split("contract publish(")[1].split("contract route(")[0])
        private = term.split("contract runSamples(")[1].split("contract inspectBook(")[0]
        self.assertEqual(private.count("simulate!("), 3)
        self.assertIn("current == [snapshot, {}, spent]", private)
        self.assertNotRegex(private, r"\b(?:cell|archive|govern|linkedTrial|branchCopy|collect)!")
        self.assertNotRegex(private, r"for \([^)]*;")
