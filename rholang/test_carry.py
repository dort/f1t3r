"""Interruption controls for the fixed scripts. Only synthetic readers and service rows."""
from copy import deepcopy
import json
import re
import unittest

from . import activation_race as race, carry, evidence, gslt, learn, learn_probe, linked
from . import refill, trial_collection, trial_worker
from .deploy import digest
from .test_activation_race import RUN, URI
from .test_refill import RefillFixture
from .test_trial_check import receipt, row


class CarryFixture(RefillFixture):
    def __init__(self):
        super().__init__()
        self.archive = []
        self.executed = []

    def cached(self, mode):
        if self.archive:
            match self.archive[2].get(mode):
                case [_, _, ["Linked", _, _, ["Passed", _, _], ["Passed", _, _]]] as entry:
                    return entry

    def linked_result(self, mode):
        entry = self.cached(mode)
        if entry:
            return deepcopy(entry[2])
        self.executed.append((self.state[2][0], mode))
        return super().linked_result(mode)

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == carry.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        if request["term"] == gslt.Call(["Scripts"]).term(RUN, URI):
            if request["role"] == "agent":
                return dict(run=RUN, kind="Scripts", details=[deploy, deepcopy(self.archive)], effect=["Quiet"])
            return dict(run=RUN, kind="Ignored", details=[], effect=["Quiet"])
        (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        if signal[0] == "Report":
            if not self.snapshot or len(signal) != 4 or signal[3] != self.epoch:
                return dict(run=RUN, kind="Ignored", details=[], state=self.state, effect=["Quiet"])
            request = dict(request, term=gslt.Call(signal[:3]).term(RUN, URI))
        reply = super().reply(request, deploy)
        kind = reply["kind"]
        if kind == "Hear" and reply["details"]:
            snapshot, slots, _ = reply["details"][1]
            _, active, (ticket, goal, delta) = snapshot
            if goal == "Attention" and slots:
                entries = self.archive[2] if self.archive else {}
                for mode, (writer, result) in slots.items():
                    entries.setdefault(mode, [ticket, writer, result[2]])
                self.archive = deepcopy([active, delta, entries])
        elif kind == "Reviewed":
            _, active, (_, goal, delta) = self.state
            if goal != "Attention" or self.archive[:2] != [active, delta]:
                self.archive = []
        elif kind in ("Stale", "Adopted", "Retired", "Kept"):
            self.archive = []
        elif kind in ("Stored", "Complete") and self.archive:
            mode = reply["details"][1]
            entry = self.cached(mode)
            if entry:
                reply["details"].append(["Reused", *entry[:2]])
        return reply


class CarryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = CarryFixture()
        cls.result = cls.fixture.run("Carry")
        cls.trace = cls.fixture.trace

    def test_only_private_successful_pairs_can_bypass_branch_copy(self):
        term = carry.installation(RUN, evidence.KEYS)
        original = trial_collection.install(RUN, evidence.KEYS, search=True, linked=True, pruned=True, refill=True)
        self.assertEqual(term.split("contract entry(")[1], original.split("contract entry(")[1])
        self.assertNotIn("archive", original)
        self.assertEqual(term.count("archive!("), 2)
        self.assertEqual(term.count("for (@saved <- archive)"), 1)
        self.assertNotRegex(term, r"for \([^)]*(?:&[^)]*<- (?:book|archive)|<- (?:book|archive)[^)]*&)")
        self.assertIn('["agent", ["Scripts"]] => for (@saved <<- archive)', term)
        self.assertIn("active == prefix and delta == candidate", term)
        self.assertIn('["Hear", [[_, active, [ticket, "Attention", delta]], slots, _], []]', term)
        copy = term.split("contract tryScripts(")[1].split("contract runTrial(")[0]
        self.assertNotRegex(re.sub(r"//.*", "", copy), r"\b(?:book|cell|govern|admit|publish)\b")
        self.assertIn("simulate!(snapshot, mode, *sample)", copy)
        self.assertIn("else { selected!([]) }", copy)
        self.assertIn('["Linked", _, _, ["Passed", _, _], ["Passed", _, _]]', copy)
        self.assertRegex(copy, r"_ => \{\s+new fresh in \{\s+linkedTrial!\(snapshot, mode, \*fresh\)")
        self.assertIn("recordTrial!(snapshot, epoch, ticket, mode, identity, result, *recorded)", term)
        self.assertIn("if (base == epoch and snapshot == [facts, active, progress]", term)
        self.assertIn('govern!(actor, ["Report", submitted, body], identity', term)
        self.assertEqual(term.split("new book,")[0], original.split("new book,")[0])

        def recording(source):
            return source.split("contract recordTrial(")[1].split("contract collect(")[0]

        self.assertEqual(recording(term), recording(original))

    def test_replay_accepts_the_queued_installation_only_on_unanimous_exact_match(self):
        # Rendered at 93490fb with RUN and evidence.KEYS, before the fallback.
        original = "5f697a1109bcd15758f9ea665a7896a2de916b451e7b8a8690bc683379ff991a"
        term = carry.installation(RUN, evidence.KEYS)
        self.assertNotEqual(digest(term), original)
        self.assertEqual(digest(carry.replay_installation(term, original)), original)
        trace = deepcopy(self.trace)
        views = row(trace, 1)["views"]
        views["observer"]["term_sha256"] = original
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(self.result, trace)
        for view in views.values():
            view["term_sha256"] = original
        self.assertEqual(self.fixture.replay(self.result, trace), self.result)
        for view in views.values():
            view["term_sha256"] = digest(term.replace("base == epoch", "true"))
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(self.result, trace)

    def test_replay_rejects_agreed_but_misattributed_or_stale_evidence(self):
        old = receipt(self.trace, 71)["details"][1][1]["Keep"]
        for batch, path, value in (
            (72, [1, 1, "Augment", 0], "foreign"),
            (79, [1, 2, "Keep", 0], "different"),
            (79, [1, 2, "Augment", 2, 4], []),
            (81, [1, 1], {"Keep": old}),
            (85, [4, 1], old[1][1]),
            (85, [5, 2], "another"),
            (87, [5, 1], row(self.trace, 80)["deploy"]),
            (96, [1, 1, "Keep", 0], old[0]),
            (104, [1], receipt(self.trace, 79)["details"][1]),
        ):
            trace = deepcopy(self.trace)
            for view in row(trace, batch)["views"].values():
                target = view["receipts"][0]["details"]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                self.fixture.replay(self.result, trace)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="Refill"), self.trace)

    def test_count_changes_live_offers_but_preserves_the_four_finished_histories(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["offers"], dict(AskModel=12, RunTool=4))
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        self.assertEqual(self.result["observations"], 112)
        snapshot, old, _ = receipt(self.trace, 71)["details"][1]
        original = snapshot[2][0]
        lesson = self.result["lessons"][1]
        ticket = lesson["ticket"]
        self.assertNotEqual(original, ticket)
        self.assertEqual(self.fixture.executed, [(original, "Keep"), (original, "Augment"), (ticket, "Replace")])
        self.assertEqual(lesson["answer"], ["Ids", ["A"]])
        self.assertEqual(self.fixture.archive, [])
        current, slots, _ = receipt(self.trace, 96)["details"][1]
        self.assertEqual(current[0][2][1], ["Next", ["Next", snapshot[0][2][1]]])
        for mode in ("Keep", "Augment"):
            self.assertEqual(lesson["scripts"][mode], ["Reused", original, old[mode][0]])
            self.assertNotEqual(slots[mode][0], old[mode][0])
            self.assertEqual(slots[mode][1][2], old[mode][1][2])
            self.assertEqual(slots[mode][1][1], ["RunTool", current[0][2][1], "Attention"])
            self.assertNotEqual(slots[mode][1][1], old[mode][1][1])

    def setUp(self):
        # Start with the simulated shard exactly at read 71 and no host records.
        f = self.f = CarryFixture()
        f.batch = 71
        f.snapshot, f.slots, (f.epoch, f.writer, _) = deepcopy(receipt(self.trace, 71)["details"][1])
        self.old = f.state = f.snapshot
        self.ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            self.ledger.update(*entry)
        self.sequence = 0

    def issue(self, role, signal):
        self.sequence += 1
        deploy = f"branch.{self.sequence}"
        return self.f.command(role, signal, deploy), deploy

    def expect(self, role, signal, kind):
        reply, deploy = self.issue(role, signal)
        self.assertEqual(reply["kind"], kind)
        return reply, deploy

    def inspect(self):
        return self.expect("agent", ["Inspect"], "Observed")

    def interrupt(self, request="count"):
        removed = self.f.record()

        def issue(role, signal):
            reply, deploy = self.issue(role, signal)
            if signal[0] == "Event":
                self.assertEqual(reply["details"], ["Cleared", removed])
                reply = dict(reply, details=[])
            return reply, deploy

        before = [*self.f.state[:2], []]
        after, _ = race.checked_turn(issue, self.ledger, request, self.sequence, before)
        self.assertEqual(after, self.f.state)
        self.assertEqual(self.f.record(), [])
        self.expect("runner", ["Scripts"], "Ignored")
        saved, read = self.expect("agent", ["Scripts"], "Scripts")
        return trial_collection.worker_request(dict(receipt=saved, read=read, run=RUN))

    def finish(self, snapshot, sources=None):
        refill.bounded_trials(RUN, self.expect, snapshot, self.ledger.answer(snapshot[2][1]), sources=sources)
        return [*race.comparison(RUN, self.ledger, self.inspect, snapshot), snapshot[2][0]]

    def sources(self):
        return {mode: ["Reused", *entry[:2]] for mode, entry in self.f.archive[2].items()}

    def test_malformed_private_entry_runs_both_scripts_without_claiming_reuse(self):
        review, ticket = self.expect("agent", self.interrupt(), "Reviewed")
        _, grant = self.expect("owner", ["Fund", ticket, ticket, ["Unit"]], "Funded")
        saved = self.f
        origin, writer, pair = saved.archive[2]["Keep"]
        for broken in ([], [origin, writer], [origin, writer, []], [origin, writer, [*pair[:4], []]],
                       [origin, writer, pair, "extra"]):
            with self.subTest(broken=broken):
                # Inject a private fault. No public command supplies a pair.
                self.f = deepcopy(saved)
                self.f.archive[2]["Keep"] = broken
                reply, deploy = self.expect("runner", ["Trial", ticket, "Keep", grant], "Stored")
                result = self.f.slots["Keep"][1]
                self.assertEqual(result[2], linked.expected(review["state"], "Keep"))
                self.assertEqual(reply["details"], [ticket, "Keep", deploy, ["Matched", ticket], result])
                self.assertEqual(self.f.executed, [(ticket, "Keep")])
                self.assertEqual(self.f.record()[2], [ticket, deploy, []])

    def test_more_turns_before_reproposal_keep_the_first_writers_and_use_the_latest_ledger(self):
        proposal = self.interrupt()
        saved = deepcopy(self.f.archive)
        for request in ("count", ["A", "Delivered", "Now"]):
            after, _ = race.checked_turn(self.issue, self.ledger, request, self.sequence, self.f.state)
            self.assertEqual(after[1:], [self.old[1], []])
            trial_collection.require_empty(self.expect, "unexpected review between turns")
            scripts, read = carry.scripts(self.expect, saved)
            self.assertEqual(trial_collection.worker_request(dict(receipt=scripts, read=read, run=RUN)), proposal)
        review, ticket = self.expect("agent", proposal, "Reviewed")
        snapshot = review["state"]
        self.assertEqual(self.f.record(), [snapshot, {}, [ticket, ticket, []]])
        report = self.finish(snapshot, self.sources())
        self.assertEqual(self.f.executed, [(ticket, "Replace")])
        self.assertEqual(report[2][4], ["Ids", []])
        for mode in saved[2]:
            writer, (answer, effect, pair) = self.f.slots[mode]
            self.assertNotEqual(writer, saved[2][mode][1])
            self.assertEqual(pair, saved[2][mode][2])
            self.assertEqual(answer, ["Ids", []])
            self.assertEqual(effect, ["RunTool", snapshot[0][2][1], "Attention"])

    def test_delivery_recomputes_every_answer_before_comparison_and_local_use(self):
        old_record = race.comparison(RUN, self.ledger, self.inspect, self.old)[2]
        proposal = self.interrupt(["A", "Delivered", "Now"])
        review, ticket = self.expect("agent", proposal, "Reviewed")
        snapshot = review["state"]
        report = self.finish(snapshot, self.sources())
        self.assertEqual(self.f.executed, [(ticket, "Replace")])
        for mode, (_, result) in self.f.slots.items():
            self.assertEqual(result[0], ["Ids", []])
            self.assertEqual(result[2], linked.expected(snapshot, mode))
        self.assertEqual(report[2][4], ["Ids", []])
        self.expect("runner", ["Report", snapshot, old_record, ticket], "Ignored")
        self.check_empty_practice(report, ticket)

    def check_empty_practice(self, report, ticket):
        _, proof = self.expect("runner", report, "Compared")
        _, decision = self.expect("owner", ["Decide", ticket, "Replace", proof, report[2][2]], "Authorized")
        rows = self.ledger.pages(3)[0]["rows"]
        adopted, _ = self.expect("runner", ["Activate", decision, evidence.BUILD, rows], "Adopted")
        _, outcome = race.checked_turn(self.issue, self.ledger, "Attention", "later", adopted["state"])
        self.assertEqual((outcome["invoked"], outcome["result"]), (False, ["Ids", []]))

    def test_delivery_before_the_first_reuse_preserves_pairs_but_cancels_unspent_units(self):
        # Branch at the equivalent of read 84. The funded book has no slots.
        proposal = self.interrupt()
        saved = deepcopy(self.f.archive)
        sources = self.sources()
        _, prior = self.expect("agent", proposal, "Reviewed")
        grant = refill.fund(self.expect, prior, prior, ["Unit", "Unit"])
        book, read = self.expect("runner", ["Trials"], "Trials")
        delayed = trial_collection.resume(book, read, RUN, funded=True)
        self.assertEqual(delayed, ["Trial", prior, "Keep", grant])

        again = self.interrupt(["A", "Delivered", "Now"])
        self.assertEqual(again, proposal)
        carry.scripts(self.expect, saved)
        review, ticket = self.expect("agent", again, "Reviewed")
        late = self.expect("runner", delayed, "Ignored")
        trial_collection.ignored(late, prior, "Keep", ["Other", ticket], "old grant survived", checked=True)
        empty = [review["state"], {}, [ticket, ticket, []]]
        self.assertEqual(refill.read_book(RUN, self.expect, empty), ["Wait", ticket, "Keep", ticket])

        report = self.finish(review["state"], sources)
        self.assertEqual(self.f.executed, [(ticket, "Replace")])
        self.assertEqual(report[2][4], ["Ids", []])
        self.check_empty_practice(report, ticket)

    def test_retire_and_readopt_the_identical_program_discards_all_saved_scripts(self):
        proposal = self.interrupt()
        parent, _, program, _ = self.old[1][0]
        self.expect("owner", ["Retire", parent], "Retired")
        carry.scripts(self.expect, [])
        reviewed, new = self.expect("agent", ["Propose", "genesis", "Open", program], "Reviewed")
        snapshot = reviewed["state"]
        report = self.finish(snapshot)
        _, activate = race.authorize(self.expect, self.inspect, snapshot, report)
        adopted, _ = self.expect("runner", activate, "Adopted")
        race.checked_turn(self.issue, self.ledger, "Open", "again", adopted["state"])
        self.expect("agent", proposal, "Ignored")
        reviewed, ticket = self.expect("agent", ["Propose", new, *proposal[2:]], "Reviewed")
        self.finish(reviewed["state"])
        self.assertNotEqual(parent, new)
        self.assertEqual(self.f.executed, [(ticket, mode) for mode in learn.MODES])
        self.assertTrue(all(slot[1][2][1] == new for slot in self.f.slots.values()))

    def test_equivalent_but_reordered_delta_does_not_hit(self):
        proposal = self.interrupt()
        proposal[3][0][1].reverse()
        self.assertNotEqual(proposal[3], self.old[2][2])
        review, ticket = self.expect("agent", proposal, "Reviewed")
        carry.scripts(self.expect, [])
        self.finish(review["state"])
        self.assertEqual(self.f.executed, [(ticket, mode) for mode in learn.MODES])

    def test_second_interruption_keeps_original_writers_but_no_report_or_authority(self):
        proposal = self.interrupt()
        sources = self.sources()
        review, ticket = self.expect("agent", proposal, "Reviewed")
        snapshot = review["state"]
        report = self.finish(snapshot, sources)
        replacement = self.f.slots["Replace"][0]
        decide, activate = race.authorize(self.expect, self.inspect, snapshot, report)
        again = self.interrupt()
        self.assertEqual(again, proposal)
        for mode in sources:
            self.assertEqual(self.sources()[mode], sources[mode])
        self.assertEqual(self.sources()["Replace"], ["Reused", ticket, replacement])
        review, new = self.expect("agent", again, "Reviewed")
        current = review["state"]
        fresh = self.finish(current, self.sources())
        self.assertEqual(self.f.executed, [(ticket, "Replace")])
        self.assertEqual(report[2], fresh[2])
        self.expect("runner", report, "Ignored")
        self.expect("runner", [*report[:3], new], "Ignored")
        self.expect("owner", decide, "Ignored")
        _, grant = race.authorize(self.expect, self.inspect, current, fresh)
        self.expect("runner", activate, "Ignored")
        self.assertNotEqual(activate[1], grant[1])
        adopted, _ = self.expect("runner", grant, "Adopted")
        self.assertEqual(adopted["state"][1][-1][0], new)
        carry.scripts(self.expect, [])

    def test_archive_does_not_fill_a_slot_fund_or_authorize_a_review(self):
        proposal = self.interrupt()
        saved, read = self.expect("agent", ["Scripts"], "Scripts")
        for obs, deploy, run in ((saved, "another", RUN), (saved, read, "other"),
                                 (dict(saved, kind="Trials"), read, RUN)):
            with self.assertRaises(ValueError):
                trial_worker.repropose(obs, deploy, run)
        reviewed, ticket = self.expect("agent", proposal, "Reviewed")
        self.expect("owner", ["Fund", self.old[2][0], self.old[2][0], ["Unit"]], "Ignored")
        self.expect("runner", ["Trial", ticket, "Keep", ticket], "Unfunded")
        report = race.comparison(RUN, self.ledger, self.inspect, reviewed["state"])
        self.expect("runner", [*report, ticket], "Ignored")
        self.expect("owner", ["Decide", ticket, "Keep"], "Kept")
        empty, read = carry.scripts(self.expect, [])
        self.assertEqual(trial_worker.repropose(empty, read, RUN), ["Idle"])

    def test_stale_clears_the_archive_and_debits_as_well_as_slots(self):
        review, ticket = self.expect("agent", self.interrupt(), "Reviewed")
        snapshot = review["state"]
        report = self.finish(snapshot, self.sources())
        _, activation = race.authorize(self.expect, self.inspect, snapshot, report)
        _, reset = self.expect("runner", [*activation[:3], []], "Stale")
        carry.scripts(self.expect, [])
        read, _ = self.expect("runner", ["Trials"], "Trials")
        self.assertEqual(read["details"][1], [snapshot, {}, [reset, reset, []]])
        self.expect("runner", activation, "Ignored")
        epoch = read["details"][1][2][0]
        refill.bounded_trials(RUN, self.expect, snapshot, self.ledger.answer("Attention"), epoch=epoch)
        self.assertEqual(self.f.executed[-3:], [(ticket, mode) for mode in learn.MODES])
        fresh = [*race.comparison(RUN, self.ledger, self.inspect, snapshot), epoch]
        self.assertEqual(fresh[:3], report[:3])
        self.assertNotEqual(fresh, report)
        self.expect("runner", report, "Ignored")
        self.expect("runner", report[:3], "Ignored")
        _, new = race.authorize(self.expect, self.inspect, snapshot, fresh)
        self.expect("runner", activation, "Ignored")
        self.expect("runner", new, "Adopted")
