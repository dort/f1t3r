"""Simulate coordinator loss at the two handoffs between Report and Activate."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import activation_race as race, activation_replay, adoptions, evidence, gslt, learn, learn_probe
from . import review, review_worker, trial_collection, trial_worker
from .deploy import digest
from .test_activation_race import RUN, URI
from .test_adoptions import AdoptionsFixture
from .test_trial_check import receipt, replace_details, row


class ReviewFixture(AdoptionsFixture):
    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == review.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        if signal[0] != "Review":
            return super().reply(request, deploy)
        assert request["term"] == gslt.Call(signal).term(RUN, URI)
        quiet = dict(run=RUN, kind="Ignored", effect=["Quiet"], details=[])
        if request["role"] != "runner" or signal != ["Review"]:
            return quiet
        proof = self.state[2][2:] if self.state[2][:1] == ["Compared"] else []
        if self.review_snapshot() != (self.snapshot or []) or (proof and set(self.slots) != set(learn.MODES)):
            return dict(quiet, kind="Inconsistent", details=[deploy])
        return dict(quiet, kind="Review", details=[deploy, self.record(), deepcopy(proof)])


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = ReviewFixture()
        cls.result = cls.fixture.run("Review")
        cls.trace = cls.fixture.trace

    def read(self, n):
        return review_worker.recover(receipt(self.trace, n), row(self.trace, n)["deploy"], RUN)

    def test_same_book_at_three_stages_only_one_approval(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["observations"], 146)
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        self.assertEqual(len(self.fixture.executed), 3)
        for start in (43, 122):
            books = []
            for n in (start, start + 2, start + 4):
                read, book, _ = receipt(self.trace, n)["details"]
                books.append(book)
                ticket = book[0][2][0]
                self.assertEqual(trial_worker.book_action(book, read, funded=True, tracked=True, grouped=True),
                                 ["Ready", ticket])
            self.assertEqual(books[0], books[1])
            self.assertEqual(books[0], books[2])
            report, decision, winner = [row(self.trace, start + i)["deploy"] for i in (1, 3, 5)]
            body = receipt(self.trace, start + 1)["state"][2][3]
            self.assertEqual(self.read(start), ["Unreported", ticket, ticket, "Ready"])
            self.assertEqual(self.read(start + 2), ["AwaitOwner", ticket, ticket, report, body[2]])
            self.assertEqual(self.read(start + 4), ["CheckLedger", ticket, ticket, report, decision, "Replace"])
            self.assertEqual(receipt(self.trace, start + 5)["details"][1][-3:], [report, decision, winner])
            self.assertEqual(self.read(start + 6), ["Idle"])
        self.assertEqual(receipt(self.trace, 134)["details"], ["Ids", ["A"]])

    def branch(self, n=126):
        """Only the simulated controller keeps the private state. Start with an empty host journal."""
        f = ReviewFixture()
        _, book, proof = deepcopy(receipt(self.trace, n)["details"])
        f.snapshot, f.slots, (f.epoch, f.writer, units, f.debits) = book
        f.balance = len(units)
        facts, active, pending = f.snapshot
        f.state = [facts, active, ["Compared", pending, *proof] if proof else pending]
        if active:
            f.records[active[0][0]] = receipt(self.trace, 48)["details"][1]
            f.archive = deepcopy(receipt(self.trace, 109)["details"][1])
        return f

    def test_original_take_and_restore_replays_only_with_its_own_installation(self):
        original = "e82433389ec6e676c35e63325ba4d8f837adde288451f2b45797150909ea92d6"
        prior = review.installation(RUN, evidence.KEYS, recorded_hash=original)
        self.assertEqual(digest(prior), original)
        self.assertIn("@records <- cell", prior)
        self.assertNotEqual(row(self.trace, 1)["views"]["observer"]["term_sha256"], original)
        trace = deepcopy(self.trace)
        for view in row(trace, 1)["views"].values():
            view["term_sha256"] = original
        self.assertEqual(self.fixture.replay(self.result, trace), self.result)
        for view in row(trace, 1)["views"].values():
            view["term_sha256"] = digest(prior.replace("@records <- cell", "@records <<- cell"))
        with self.assertRaisesRegex(ValueError, "unknown signed term"):
            self.fixture.replay(self.result, trace)

    def test_only_the_runner_can_peek_at_both_cells_in_one_receive(self):
        term = review.installation(RUN, evidence.KEYS)
        old = adoptions.installation(RUN, evidence.KEYS)
        self.assertNotIn("readReview", old)
        self.assertEqual(term.split("contract entry(")[1], old.split("contract entry(")[1])
        self.assertEqual(term.split("contract publish(")[1].split("contract route(")[0],
                         old.split("contract publish(")[1].split("contract route(")[0])
        self.assertEqual(term.count("readReview!("), 1)
        self.assertIn('["runner", ["Review"]] => readReview!(identity, *out)', term)
        reader = term.split("contract readReview(")[1].split("contract inspectBook(")[0]
        self.assertEqual(reader.count("for ("), 1)
        self.assertIn("for (@facts, @active, @progress, _ <<- cell & @current <<- book)", reader)
        self.assertNotRegex(reader, r"\b(cell|book|archive|collect|govern|restore)!| <- ")

        for fault in ("none", "snapshot", "slots", "book"):
            f = self.branch()
            if fault == "snapshot":
                f.snapshot = deepcopy(f.snapshot)
                f.snapshot[2][0] = "other"
            if fault == "slots":
                del f.slots["Keep"]
            if fault == "book":
                f.snapshot = None
            before = deepcopy((f.state, f.record(), f.archive, f.records))
            for role in ("agent", "owner", "helper", "runner"):
                bad = ["Review", "extra"] if role == "runner" else ["Review"]
                self.assertEqual(f.command(role, bad, role),
                                 dict(run=RUN, kind="Ignored", details=[], effect=["Quiet"]))
            current = f.command("runner", ["Review"], "check")
            self.assertEqual(current["kind"], "Review" if fault == "none" else "Inconsistent")
            if fault != "none":
                with self.assertRaises(ValueError):
                    review_worker.recover(current, "check", RUN)
            self.assertEqual(before, (f.state, f.record(), f.archive, f.records))

    def test_after_worker_loss_keep_and_both_adoption_modes_still_belong_to_owner(self):
        for start in (45, 124):
            for mode in learn.MODES:
                f = self.branch(start)
                saved = f.record()
                receipt1 = f.command("runner", ["Review"], "first")
                job = dict(receipt=receipt1, read="first", run=RUN)
                pending = trial_collection.worker_request(job, review=True)
                self.assertEqual(pending, self.read(start))
                _, ticket, _, report, clauses = pending
                with self.assertRaisesRegex(ValueError, "no recovered approval"):
                    review.activation(pending, None)
                late = ["Report", f.snapshot, f.state[2][3], f.epoch]
                self.assertEqual(f.command("runner", late, "late")["kind"], "Ignored")
                choose = ["Decide", ticket, mode]
                if mode != "Keep":
                    choose.extend([report, clauses])
                self.assertEqual(f.command("runner", choose, "self")["kind"], "Ignored")
                decided = f.command("owner", choose, "choice")
                current = f.command("runner", ["Review"], "second")
                after = trial_collection.worker_request(dict(receipt=current, read="second", run=RUN), review=True)
                if mode == "Keep":
                    self.assertEqual((decided["kind"], after, f.record()), ("Kept", ["Idle"], []))
                    continue
                self.assertEqual((decided["kind"], f.record()), ("Authorized", saved))
                self.assertEqual(after, ["CheckLedger", ticket, ticket, report, "choice", mode])
                command = review.activation(after, self.ledger())
                adopted = f.command("runner", command, "won")
                self.assertEqual((adopted["kind"], f.state[1][-1][-1]), ("Adopted", mode))
                self.assertEqual(adopted["details"][1][-3:], [report, "choice", "won"])
                self.assertEqual(f.command("runner", command, "again")["kind"], "Ignored")
                self.assertEqual((f.executed, f.trace, f.journal), ([], [], []))

    @staticmethod
    def ledger():
        ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            ledger.update(*entry)
        return ledger

    def test_same_ticket_and_body_after_stale_require_a_new_book_report_and_decision(self):
        f = self.branch()
        ledger = self.ledger()
        approved = self.read(126)
        _, ticket, _, old_report, _, _ = approved
        body = f.state[2][3]
        inspect = f.command("agent", ["Inspect"], "prior")
        earlier = review.activation(approved, ledger)
        pages = ledger.pages(1)
        with patch.object(ledger, "pages", return_value=pages[:-1]), self.assertRaisesRegex(
                ValueError, "incomplete ledger snapshot"):
            review.activation(approved, ledger)
        ledger.update("C", "Delivered", "Later")
        self.assertEqual(ledger.answer("Attention"), body[4])
        changed = review.activation(approved, ledger)
        self.assertNotEqual(changed, earlier)
        self.assertEqual(f.command("runner", changed, "reset")["kind"], "Stale")

        def read(name):
            view = f.command("runner", ["Review"], name)
            return review_worker.recover(view, name, RUN)

        self.assertEqual(read("empty"), ["Unreported", ticket, "reset", "Wait"])
        ledger.update("C", "Delivered", "Now")
        self.assertEqual(f.command("runner", earlier, "delay")["kind"], "Ignored")
        for role, signal, deploy, kind in (
            ("owner", ["Fund", ticket, "reset", ["Unit", "Unit"]], "two", "Funded"),
            ("owner", ["FundSamples", ticket, "two"], "grant", "Funded"),
            ("runner", ["Samples", ticket, "grant"], "new", "Complete"),
            ("runner", ["Report", f.snapshot, body, ticket], "wrong", "Ignored"),
        ):
            self.assertEqual(f.command(role, signal, deploy)["kind"], kind)
        self.assertEqual(read("ready"), ["Unreported", ticket, "reset", "Ready"])
        # Two authentic reads from different epochs have the same proposal,
        # history, active parent and compatible body. Neither binds them together.
        trials = f.command("runner", ["Trials"], "later")
        facts, active, (_, pending, _, original, _) = inspect["state"]
        self.assertEqual(trials["details"][1][0], [facts, active, pending])
        self.assertTrue(evidence.matches(trials["details"][1][0], original))
        # Negative control for two separate peeks. Even all three new slots
        # can fit the old comparison. No receipt shape check detects this splice.
        mixed = f.command("runner", ["Review"], "mixed")
        self.assertEqual(mixed["details"][2], [])
        mixed["details"][2] = receipt(self.trace, 126)["details"][2]
        mistaken = review_worker.recover(mixed, "mixed", RUN)
        self.assertEqual(mistaken, ["CheckLedger", ticket, "reset", old_report, approved[4], "Replace"])
        self.assertEqual(f.command("runner", review.activation(mistaken, ledger), "late")["kind"], "Ignored")
        self.assertEqual(f.command("runner", ["Report", f.snapshot, body, "reset"], "newer")["kind"], "Compared")
        self.assertEqual(read("pending"), ["AwaitOwner", ticket, "reset", "newer", body[2]])
        decide = ["Decide", ticket, "Augment", old_report, body[2]]
        self.assertEqual(f.command("owner", decide, "old")["kind"], "Ignored")
        decide[3] = "newer"
        self.assertEqual(f.command("owner", decide, "fresh")["kind"], "Authorized")
        self.assertEqual(f.command("runner", earlier, "delayed")["kind"], "Ignored")
        fresh = read("approved")
        self.assertEqual(fresh, ["CheckLedger", ticket, "reset", "newer", "fresh", "Augment"])
        result = f.command("runner", review.activation(fresh, ledger), "winner")
        record = [ticket, "reset", ["Samples", "grant", "new"], "newer", "fresh", "winner"]
        self.assertEqual(result["details"], ["Recorded", record])
        self.assertEqual((f.executed, read("done")), ([], ["Idle"]))

    def test_current_read_cannot_resurrect_a_cancelled_approval(self):
        approved = self.read(126)
        activate = review.activation(approved, self.ledger())
        for role, cancel, kind in (("agent", ["Event", "new"], "Hear"),
                                   ("owner", ["Decide", approved[1], "Keep"], "Kept"),
                                   ("owner", ["Retire", self.branch().state[1][0][0]], "Retired")):
            for order in permutations(("read", "activate", "cancel")):
                f = self.branch()
                jobs = {"read": ("runner", ["Review"]), "cancel": (role, cancel), "activate": ("runner", activate)}
                replies = {name: f.command(*jobs[name], name) for name in order}
                won = order.index("activate") < order.index("cancel")
                self.assertEqual(replies["activate"]["kind"], "Adopted" if won else "Ignored")
                self.assertEqual(replies["cancel"]["kind"], kind if not won or kind == "Hear" else "Ignored")
                result = review_worker.recover(replies["read"], "read", RUN)
                self.assertEqual(result, approved if order[0] == "read" else ["Idle"])
                self.assertEqual(f.command("runner", activate, "late")["kind"], "Ignored")

    def test_reject_inconsistent_proof_even_if_the_book_alone_is_ready(self):
        original = receipt(self.trace, 126)
        read, book, proof = original["details"]
        ticket, writer, _, debits = book[2]
        for path, value in (
            ([0], "other"), ([1], []), ([1, 0, 0, 0], "other"), ([1, 0, 1, 0, 3], "Keep"),
            ([1, 1, "Keep", 1, 0], ["Ids", []]), ([1, 1, "Replace", 1, 2, 4, 1], []),
            ([2, 0], writer), ([2, 0], debits["Samples"][0]), ([2, 1, 0], "other"),
            ([2, 1, 3], race.ROWS[::-1]), ([2, 1, 5], []), ([2, 2], ["other", "Keep"]),
            ([2, 2, 0], read), ([2, 2, 0], proof[0]), ([2, 2, 0], ticket),
        ):
            broken = deepcopy(original)
            target = broken["details"]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                review_worker.recover(broken, read, RUN)

    def test_disputed_debit_is_never_a_recovered_approval(self):
        # An earlier slot can win despite a later individual debit. The controller
        # can still adopt. The worker cannot reconcile the second admission.
        f = self.branch(47)
        f.debits["Keep"] = "later"
        view = f.command("runner", ["Review"], "check")
        self.assertEqual(view["kind"], "Review")
        with self.assertRaisesRegex(ValueError, "disputed"):
            review_worker.recover(view, "check", RUN)
        f.state = f.snapshot
        current = f.command("runner", ["Review"], "next")
        self.assertEqual(review_worker.recover(current, "next", RUN),
                         ["Unreported", f.epoch, f.epoch, "Check"])

    def test_replay_checks_plausible_substitutions_the_isolated_reader_cannot_detect(self):
        for n, path, value in ((45, [2, 0], "another"), (47, [2, 2, 0], "another"),
                               (122, [1, 2, 0], "different"), (124, [2], []),
                               (126, [2, 2, 1], "Augment")):
            details = deepcopy(receipt(self.trace, n)["details"])
            target = details
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            trace = replace_details(self.trace, n, 1, details)
            review_worker.recover(receipt(trace, n), details[0], RUN)
            with self.subTest(batch=n), self.assertRaisesRegex(ValueError, "wrong review book or proof"):
                self.fixture.replay(self.result, trace)

    def test_no_recovery_from_a_pending_or_expired_read(self):
        f = ReviewFixture()

        def submit(batch):
            return f.submit(batch, pending_queue=1 if f.batch == 125 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "Review", submit)
        for status in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            for view in row(f.trace, 126)["views"].values():
                view["state"] = status
            with TemporaryDirectory() as tmp:
                f.save(Path(tmp), f.trace, scenario="Review", refused=status)
                stop = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stop["checked_deploys"], 125)
            self.assertEqual(stop["prefix_receipts"]["Authorized"], 2)
            self.assertEqual(stop["prefix_receipts"]["Adopted"], 1)
