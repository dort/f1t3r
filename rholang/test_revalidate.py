"""Recovery of fixed scripts across a refused activation using synthetic service rows."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, compare_worker, delivery, evidence, learn, learn_probe
from . import linked, refill, revalidate, trial_collection
from .test_activation_race import RUN, URI
from .test_delivery import DeliveryFixture
from .test_trial_check import receipt, row


class RevalidateFixture(DeliveryFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == revalidate.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        before, slots, saved = self.snapshot, self.slots, self.archive
        reply = super().reply(request, deploy)
        if reply["kind"] == "Stale" and before == self.snapshot and set(slots) == set(learn.MODES):
            _, active, (ticket, goal, delta) = before
            if goal == "Attention":
                pairs = {mode: [ticket, writer, result[2]] for mode, (writer, result) in slots.items()}
                if saved and saved[:2] == [active, delta]:
                    pairs.update(saved[2])
                self.archive = deepcopy([active, delta, pairs])
        return reply


class RevalidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = RevalidateFixture()
        cls.result = cls.fixture.run("Revalidate")
        cls.trace = cls.fixture.trace

    def test_stale_retains_six_histories_but_no_live_slot_grant_or_approval(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["observations"], 122)
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=3, Adopted=2, Kept=0))
        snapshot, slots, _ = receipt(self.trace, 78)["details"][1]
        ticket = snapshot[2][0]
        reset = row(self.trace, 83)["deploy"]
        self.assertEqual(receipt(self.trace, 83)["state"], snapshot)
        self.assertEqual(receipt(self.trace, 85)["details"][1], [snapshot, {}, [reset, reset, [], {}]])
        self.assertEqual(receipt(self.trace, 86)["details"][3], ["Moved", reset])
        for n in (87, 88, 89, 107, 111):
            self.assertEqual(receipt(self.trace, n)["kind"], "Ignored")
        pairs = receipt(self.trace, 84)["details"][1][2]
        after, fresh, allowance = receipt(self.trace, 104)["details"][1]
        self.assertEqual(after, snapshot)
        self.assertEqual(self.fixture.executed, [(ticket, m) for m in learn.MODES])
        for mode, first, last in zip(learn.MODES, (67, 69, 76), (93, 95, 102), strict=True):
            original = row(self.trace, first)["deploy"]
            self.assertEqual(pairs[mode], [ticket, original, delivery.expected(snapshot, mode)])
            self.assertEqual(receipt(self.trace, last)["details"][5], ["Reused", ticket, original])
            self.assertEqual(fresh[mode], [row(self.trace, last)["deploy"], slots[mode][1]])
            self.assertEqual(allowance[3][mode], fresh[mode][0])
        self.assertEqual(allowance[:3], [reset, fresh["Replace"][0], []])
        earlier = receipt(self.trace, 82)["state"][2]
        current = receipt(self.trace, 110)["state"][2]
        self.assertEqual(earlier[3], current[3])
        self.assertNotEqual(earlier[2], current[2])
        self.assertNotEqual(earlier[4], current[4])
        self.assertEqual(receipt(self.trace, 118)["details"], ["Ids", ["A"]])
        self.assertEqual(self.fixture.archive, [])

    def test_recover_report_needs_the_current_book_inspect_and_service(self):
        ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            ledger.update(*entry)
        trials = receipt(self.trace, 105)
        read = row(self.trace, 105)["deploy"]

        def recover(book, batch=106):
            def inspect():
                return receipt(self.trace, batch), row(self.trace, batch)["deploy"]
            return revalidate.recover_report(RUN, book, read, inspect, ledger)

        fresh = recover(trials)
        self.assertEqual(fresh, ["Report", receipt(self.trace, 83)["state"],
                                 receipt(self.trace, 80)["state"][2][3], row(self.trace, 83)["deploy"]])
        with self.assertRaisesRegex(ValueError, "review changed"):
            recover(trials, 110)
        for field in ("debit", "answer", "script"):
            altered = deepcopy(trials)
            snapshot, slots, allowance = altered["details"][1]
            if field == "debit":
                allowance[3]["Keep"] = row(self.trace, 67)["deploy"]
            elif field == "answer":
                slots["Augment"][1][0] = ["Ids", []]
            else:
                slots["Replace"][1][2] = linked.expected(snapshot, "Replace")
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "disputed|slot differs"):
                recover(altered)

    def test_a_verified_old_book_and_current_inspect_can_still_match(self):
        ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            ledger.update(*entry)

        def inspect():
            return receipt(self.trace, 106), row(self.trace, 106)["deploy"]

        # Both books would pass every check on content. Only the controller
        # can reject the report naming the earlier one at submission.
        before = self.at_book(self.trace, 78, 79)
        earlier = before.command("runner", ["Trials"], "prior")
        f = self.at_book(self.trace, 104, 106, 84)
        old = revalidate.recover_report(RUN, earlier, "prior", inspect, ledger)
        fresh = revalidate.recover_report(RUN, receipt(self.trace, 105), row(self.trace, 105)["deploy"],
                                           inspect, ledger)
        self.assertEqual(old[:3], fresh[:3])
        self.assertNotEqual(old[3], fresh[3])
        self.assertEqual(f.command("runner", old, "delayed")["kind"], "Ignored")
        self.assertEqual(f.command("runner", fresh, "proof")["kind"], "Compared")
        decision = ["Decide", old[1][2][0], "Replace", row(self.trace, 80)["deploy"], old[2][2]]
        self.assertEqual(f.command("owner", decision, "late")["kind"], "Ignored")
        decision[3] = "proof"
        self.assertEqual(f.command("owner", decision, "approve")["kind"], "Authorized")

    def at_book(self, trace, read, state, scripts=None, fixture=RevalidateFixture):
        f = fixture()
        f.batch = state
        f.snapshot, f.slots, allowance = deepcopy(receipt(trace, read)["details"][1])
        f.epoch, f.writer, units, f.debits = allowance
        f.balance = len(units)
        f.state = receipt(trace, state)["state"]
        if scripts:
            f.archive = deepcopy(receipt(trace, scripts)["details"][1])
        return f

    def reset(self, f, rows):
        approval = f.state[2][4][0]
        signal = ["Activate", approval, evidence.BUILD, rows]
        self.assertEqual(f.command("runner", signal, "reset")["kind"], "Stale")
        self.assertEqual(f.record(), [f.state, {}, ["reset", "reset", [], {}]])

    def test_original_delivery_discards_the_pairs_and_open_has_none_to_save(self):
        control = self.at_book(self.trace, 78, 81, fixture=DeliveryFixture)
        opened = self.at_book(self.trace, 41, 44)
        for f in (control, opened):
            self.reset(f, race.ROWS[::-1])
            self.assertEqual(f.archive, [])

    def test_delayed_owner_keep_still_names_the_reopened_proposal(self):
        # Keep closes the whole proposal. Only an approval to change the
        # rules requires the current comparison. Neither can restore a grant.
        ticket = row(self.trace, 63)["deploy"]
        keep = ["Decide", ticket, "Keep"]
        for read, state, scripts in ((78, 81, None), (85, 83, 84), (104, 106, 84), (104, 109, 84)):
            with self.subTest(state=state):
                f = self.at_book(self.trace, read, state, scripts)
                initial = deepcopy((f.state, f.record(), f.archive))
                self.assertEqual(f.command("runner", keep, "other")["kind"], "Ignored")
                self.assertEqual((f.state, f.record(), f.archive), initial)
                result = f.command("owner", keep, "close")
                self.assertEqual(result["kind"], "Kept")
                self.assertEqual(result["state"], [*initial[0][:2], []])
                self.assertEqual((f.record(), f.archive), ([], []))
                self.assertEqual(f.command("owner", keep, "again")["kind"], "Ignored")
                for approval in (81, 109):
                    activate = ["Activate", row(self.trace, approval)["deploy"], evidence.BUILD, race.ROWS]
                    self.assertEqual(f.command("runner", activate, f"late-{approval}")["kind"], "Ignored")

    def test_stale_never_relabels_pairs_from_three_earlier_proposals(self):
        control = DeliveryFixture()
        control.run("Delivery")
        f = self.at_book(control.trace, 122, 126, 106)
        saved = deepcopy(f.archive)
        self.reset(f, race.ROWS[::-1])
        self.assertEqual(f.archive, saved)
        proposal = trial_collection.worker_request(dict(receipt=f.command("agent", ["Scripts"], "read"),
                                                        read="read", run=RUN))
        self.assertEqual(f.command("agent", proposal, "old")["kind"], "Ignored")
        self.assertEqual(f.command("owner", ["Decide", f.state[2][0], "Keep"], "close")["kind"], "Kept")
        self.assertEqual(f.archive, [])

    def test_a_persistent_delivery_needs_a_new_turn_and_changes_all_live_answers(self):
        f = self.at_book(self.trace, 78, 81)
        old = f.snapshot
        ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            ledger.update(*entry)
        delivered = ledger.update("A", "Delivered", "Now")
        self.reset(f, compare_worker.complete_rows(ledger.pages(1)))
        view = f.command("agent", ["Inspect"], "read")
        with self.assertRaisesRegex(ValueError, "history disagree"):
            compare_worker.compare(run=RUN, ticket=old[2][0], receipt=view, deploy="read", pages=ledger.pages(1))
        saved = deepcopy(f.archive)
        removed = f.record()
        sequence = iter(range(100))

        def issue(role, signal):
            deploy = f"new.{next(sequence)}"
            reply = f.command(role, signal, deploy)
            if signal == ["Event", "turn.observe.ledger"]:
                self.assertEqual(reply["details"], ["Cleared", removed])
                reply = dict(reply, details=[])
            return reply, deploy

        def expect(role, signal, kind):
            reply, deploy = issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        # Read the delivered row without writing to the service again.
        class Read:
            def answer(self, request):
                assert request == "ledger"
                return ["Row", "A", *ledger.rows["A"]]

        _, outcome = race.checked_turn(issue, Read(), "ledger", "observe", [*old[:2], []])
        self.assertEqual(outcome["result"], delivered)
        self.assertEqual(f.archive, saved)
        scripts, read = expect("agent", ["Scripts"], "Scripts")
        proposal = trial_collection.worker_request(dict(receipt=scripts, read=read, run=RUN))
        review, ticket = expect("agent", proposal, "Reviewed")
        self.assertNotEqual(ticket, old[2][0])
        snapshot = review["state"]
        sources = {m: ["Reused", *entry[:2]] for m, entry in saved[2].items()}
        refill.bounded_trials(RUN, expect, snapshot, ledger.answer("Attention"), sources=sources,
                              suggested=True, tracked=True, expected_pair=delivery.expected)
        self.assertEqual(f.executed, [])
        for _, (answer, _, _) in f.slots.values():
            self.assertEqual(answer, ["Ids", []])

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        report = race.comparison(RUN, ledger, inspect, snapshot)
        _, proof = expect("runner", [*report, ticket], "Compared")
        _, approval = expect("owner", ["Decide", ticket, "Replace", proof, report[2][2]], "Authorized")
        rows = compare_worker.complete_rows(ledger.pages(1))
        adopted, _ = expect("runner", ["Activate", approval, evidence.BUILD, rows], "Adopted")
        _, use = race.checked_turn(issue, ledger, "Attention", "use", adopted["state"])
        self.assertEqual((use["invoked"], use["result"]), (False, ["Ids", []]))

    def test_replay_requires_the_original_writers_and_the_new_epoch_even_with_four_agreeing_views(self):
        original = row(self.trace, 67)["deploy"]
        for batch, path, value in (
                (83, ["state", 2], receipt(self.trace, 82)["state"][2]),
                (84, ["details", 1, 2, "Keep", 1], row(self.trace, 93)["deploy"]),
                (85, ["details", 1, 2, 0], row(self.trace, 63)["deploy"]),
                (85, ["details", 1, 2, 3], {"Keep": original}),
                (93, ["details", 5, 1], row(self.trace, 83)["deploy"]),
                (104, ["details", 1, 1, "Keep", 0], original),
                (111, ["state", 2, 2], row(self.trace, 80)["deploy"])):
            trace = deepcopy(self.trace)
            for view in row(trace, batch)["views"].values():
                target = view["receipts"][0]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                self.fixture.replay(self.result, trace)
        with self.assertRaisesRegex(ValueError, "signed term"):
            self.fixture.replay(dict(self.result, scenario="Delivery"), self.trace)

    def test_an_unsettled_reset_cannot_prove_the_archive_survived(self):
        f = RevalidateFixture()

        def submit(requests):
            return f.submit(requests, pending_queue=1 if f.batch == 82 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "Revalidate", submit)
        for status in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            for view in row(f.trace, 83)["views"].values():
                view["state"] = status
            with TemporaryDirectory() as tmp:
                f.save(Path(tmp), f.trace, scenario="Revalidate", refused=status)
                stop = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stop["checked_deploys"], 82)
            self.assertEqual(stop["queues"], [dict(queue=1, state=status)])
            self.assertNotIn("Stale", stop["prefix_receipts"])
            self.assertNotIn("Scripts", stop["prefix_receipts"])

    def test_only_the_private_archive_writer_changes(self):
        def parts(term):
            term = term.replace("Hear and Stale can save", "Only Hear can save")
            start, writer = term.split("    contract remember(")
            body, end = writer.split("    contract changeBook(")
            return start, body, end

        before, writer, after = parts(revalidate.installation(RUN, evidence.KEYS))
        base, _, rest = parts(delivery.installation(RUN, evidence.KEYS))
        self.assertEqual((before, after), (base, rest))
        self.assertIn('["Stale", [[_, active, [ticket, "Attention", delta]], slots, _]', writer)
        self.assertIn("current == removed.nth(0)", writer)
        self.assertIn("lookupScripts!(current, saved, *previous)", writer)
        self.assertNotRegex(writer, r"\b(?:book|archive|cell|collect|govern|recordTrial)!")
