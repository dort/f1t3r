"""A correct comparison can become stale while its exact MM2 ticket is still pending."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import compare_worker, evidence, evidence_probe, gslt, gslt_probe, helpers, learn, learn_probe, mm2, recover
from .bound import LOCAL_KEYS
from .deploy import digest
from .test_learn import OPEN, ATTENTION, RULES

RUN = "3" * 32


def inspect(state):
    kind, state, effect, details = evidence.transition(state, "agent", ["Inspect"], "read")
    return dict(run=RUN, kind=kind, state=state, effect=effect, details=details)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.ledger = evidence_probe.Ledger()
        facts = gslt.initial()
        for row in (["A", "Waiting", "Later"], ["B", "Waiting", "Later"], ["A", "Active", "Now"]):
            facts[3][1] = ["Add", ["Did", "ledger", self.ledger.update(*row)], facts[3][1]]
        propose = ["Propose", "genesis", "Open", OPEN]
        self.review = evidence.transition([facts, [], []], "agent", propose, "ticket")[1]
        self.report = self.compare(self.review)
        self.decision = ["Decide", "ticket", "Replace", "report", self.report[2][2]]
        self.compared = self.step(self.review, "runner", self.report, "report", "Compared")
        self.authorized = self.step(self.compared, "owner", self.decision, "decision", "Authorized")
        self.activate = self.read(self.authorized)

    def step(self, before, actor, command, identity, verdict):
        original = deepcopy(before)
        kind, state, effect, _ = evidence.transition(before, actor, command, identity)
        self.assertEqual(before, original)
        self.assertEqual((kind, effect), (verdict, ["Quiet"]))
        if verdict == "Ignored":
            self.assertEqual(state, original)
        return state

    def compare(self, state):
        return compare_worker.compare(run=RUN, deploy="read", receipt=inspect(state), ticket=state[2][0],
                                      pages=self.ledger.pages(1), attest=True)["signal"]

    def read(self, state):
        # Capture a command for replay, role and ordering tests.
        with self.ledger.activation(inspect(state), RUN, "read") as command:
            return command

    def test_only_runner_after_bound_owner_decision_can_activate(self):
        for before in (self.review, self.compared, self.authorized):
            self.assertEqual(inspect(before)["state"], before)
            for choice in ("Replace", "Augment"):
                self.step(before, "owner", ["Decide", "ticket", choice], "old", "Ignored")
            kept = self.step(before, "owner", ["Decide", "ticket", "Keep"], "no", "Kept")
            self.assertEqual(kept, [*self.review[:2], []])
            self.step(kept, "runner", self.activate, "late", "Ignored")
        for actor in ("agent", "helper", "owner"):
            self.step(self.review, actor, self.report, "other", "Ignored")
            self.step(self.authorized, actor, self.activate, "other", "Ignored")
        for actor in ("agent", "helper", "runner"):
            self.step(self.compared, actor, self.decision, "other", "Ignored")
        self.step(self.review, "owner", self.decision, "early", "Ignored")
        self.step(self.compared, "runner", self.activate, "early", "Ignored")
        self.step(self.authorized, "owner", self.decision, "twice", "Ignored")
        for idx in (1, 2, 3, 4):
            wrong = self.decision.copy()
            wrong[idx] = "wrong"
            self.step(self.compared, "owner", wrong, "other", "Ignored")
        for idx in (1, 2):
            wrong = self.activate.copy()
            wrong[idx] = "wrong"
            self.step(self.authorized, "runner", wrong, "other", "Ignored")
        adopted = self.step(self.authorized, "runner", self.activate, "use", "Adopted")
        self.assertEqual(adopted[1:], [[self.review[2] + ["Replace"]], ["Practice", "Open"]])
        self.step(adopted, "runner", self.activate, "twice", "Ignored")

    def test_wrong_snapshot_or_incomplete_comparisons_never_authorize(self):
        rows, totals = self.report[2][3], self.report[2][5]
        for idx, value in [(0, "wrong-build"), (1, "wrong-cases"), (2, ""),
                           (3, rows[::-1]), (3, rows[1:]), (4, ["Ids", ["A"]]),
                           (5, totals[2:]), (5, totals[::-1]), (5, evidence.counts(12, 6))]:
            wrong = deepcopy(self.report)
            wrong[2][idx] = value
            self.step(self.review, "runner", wrong, "wrong", "Ignored")
        for idx in range(3):
            wrong = deepcopy(self.report)
            wrong[1][idx] = ["different"]
            self.step(self.review, "runner", wrong, "wrong", "Ignored")

    def test_runner_and_owner_cannot_substitute_an_equivalent_program(self):
        # Reversing the two Open clauses preserves all answers in this fixture.
        other = OPEN[::-1]
        self.assertNotEqual(OPEN, other)
        self.assertEqual(learn.example(OPEN, "Open"), learn.example(other, "Open"))
        self.assertEqual(self.report[2][2], OPEN)
        for candidate in (other, digest(mm2.source(other)), digest(mm2.source(OPEN))):
            wrong = deepcopy(self.report)
            wrong[2][2] = candidate
            self.step(self.review, "runner", wrong, "report", "Ignored")
            decision = [*self.decision[:4], candidate]
            for before in (self.review, self.compared):
                self.step(before, "owner", decision, "decision", "Ignored")
                self.step(before, "runner", self.activate, "use", "Ignored")

        active = [["parent", "Open", OPEN, "Replace"]]
        child = ["Propose", "parent", "Attention", ATTENTION]
        review = self.step([self.review[0], active, []], "agent", child, "child", "Reviewed")
        report = self.compare(review)
        self.assertEqual(report[2][2], OPEN + ATTENTION)
        for candidate in (ATTENTION, other + ATTENTION, ATTENTION + OPEN):
            report[2][2] = candidate
            self.step(review, "runner", report, "wrong", "Ignored")

    def test_ledger_turn_after_authorization_invalidates_a_prepared_activation(self):
        state = self.authorized

        def issue(actor, signal):
            nonlocal state
            kind, state, effect, details = evidence.transition(state, actor, signal, "refresh")
            self.assertEqual(state[1:], [[], []], kind)
            return dict(kind=kind, state=state, effect=effect, details=details), "refresh"

        after, _ = learn_probe.turn(issue, self.ledger, ["A", "Delivered", "Now"], "delivery")
        self.assertEqual(learn.query(after[0], OPEN, "Open"), ["Ids", ["B"]])
        self.assertEqual(inspect(after)["state"], after)
        self.step(after, "runner", self.activate, "late", "Ignored")
        self.step(after, "runner", self.report, "late", "Ignored")
        self.step(after, "owner", self.decision, "late", "Ignored")

    def test_delayed_report_and_keep_at_every_boundary_of_an_open_turn(self):
        # Record a control turn without a review. Replay its commands in order,
        # inserting one Report and one Keep before, during or after the turn.
        control = [*self.review[:2], []]
        turn = []

        def issue(actor, signal):
            nonlocal control
            identity = str(len(turn))
            result = evidence.transition(control, actor, signal, identity)
            turn.append((actor, signal, result))
            kind, control, effect, details = result
            return dict(kind=kind, state=control, effect=effect, details=details), identity

        final, answer = learn_probe.turn(issue, self.ledger, "Open", "waiting")
        self.assertEqual((answer["invoked"], answer["result"]), (True, ["Ids", ["A", "B"]]))
        positions = range(len(turn) + 2)
        for report, keep in permutations(positions, 2):
            with self.subTest(report=report, keep=keep):
                state = self.review
                step = 0
                for i in positions:
                    if i == report:
                        # Either Keep or the first Hear cancels a pending comparison.
                        state = self.step(state, "runner", self.report, "report",
                                          "Compared" if i == 0 else "Ignored")
                    elif i == keep:
                        state = self.step(state, "owner", ["Decide", "ticket", "Keep"], "close",
                                          "Kept" if step == 0 else "Ignored")
                    else:
                        actor, signal, expected = turn[step]
                        result = evidence.transition(state, actor, signal, str(step))
                        self.assertEqual(result, expected)
                        state = result[1]
                        step += 1
                self.assertEqual(state, final)
                self.step(state, "owner", self.decision, "late", "Ignored")

    def test_late_report_cannot_complete_an_identical_review_after_keep(self):
        keep = ["Decide", "ticket", "Keep"]
        closed = self.step(self.review, "owner", keep, "close", "Kept")
        proposal = ["Propose", "genesis", "Open", OPEN]
        fresh = self.step(closed, "agent", proposal, "new-ticket", "Reviewed")
        report = self.compare(fresh)
        self.assertEqual(report[2], self.report[2])  # Same rows, program, sample and totals.
        self.step(fresh, "runner", self.report, "late", "Ignored")
        self.step(fresh, "owner", keep, "late", "Ignored")
        compared = self.step(fresh, "runner", report, "new-report", "Compared")
        self.step(compared, "owner", self.decision, "late", "Ignored")

    def test_only_first_current_report_can_back_a_decision_after_reproposal(self):
        # A delayed copy of the old report races two identical submissions for
        # the new ticket. Each submission has a distinct deploy ID.
        closed = self.step(self.authorized, "owner", ["Decide", "ticket", "Keep"], "close", "Kept")
        fresh = self.step(closed, "agent", ["Propose", "genesis", "Open", OPEN], "next", "Reviewed")
        current = self.compare(fresh)
        self.assertEqual(self.report[2], current[2])
        reports = {"late": self.report, "worker-a": current, "worker-b": current}
        for order in permutations(reports):
            with self.subTest(order=order):
                winner = next(name for name in order if name != "late")
                state = fresh
                for name in order:
                    state = self.step(state, "runner", reports[name], name,
                                      "Compared" if name == winner else "Ignored")
                for name in (*order, "report"):
                    if name != winner:
                        wrong = ["Decide", "next", "Replace", name, OPEN]
                        self.step(state, "owner", wrong, "wrong-" + name, "Ignored")
                decision = ["Decide", "next", "Replace", winner, OPEN]
                approved = self.step(state, "owner", decision, "new-decision", "Authorized")
                self.step(approved, "runner", self.activate, "old-activation", "Ignored")
                adopted = self.step(approved, "runner", self.read(approved), "use", "Adopted")
                self.assertEqual(adopted[1], [["next", "Open", OPEN, "Replace"]])

    def test_drift_after_authorization_revokes_evidence_even_when_open_answer_is_unchanged(self):
        self.ledger.update("A", "Active", "Later")
        self.assertEqual(self.ledger.answer("Open"), self.report[2][4])
        stale = self.step(self.authorized, "runner", self.read(self.authorized), "late", "Stale")
        self.assertEqual(stale, self.review)
        self.step(stale, "runner", self.activate, "replayed", "Ignored")
        self.step(stale, "owner", self.decision, "replayed", "Ignored")
        with self.assertRaisesRegex(ValueError, "history disagree"):
            self.compare(stale)
        # A settled ordinary turn to refresh Past cancels the original ticket.
        kind, busy, _, _ = evidence.transition(stale, "agent", ["Event", "refresh"], "turn")
        self.assertEqual((kind, busy[2]), ("Hear", []))

    def test_missing_pages_cannot_supply_the_activation_read(self):
        pages = self.ledger.pages(1)
        with patch.object(self.ledger, "pages", return_value=pages[:1]):
            with self.assertRaisesRegex(ValueError, "incomplete ledger"):
                self.read(self.authorized)
        self.assertEqual(self.read(self.authorized), self.activate)
        for rows in (self.activate[3][::-1], self.activate[3][:1], [["A", "Delivered", "Now"]]):
            stale = self.step(self.authorized, "runner", [*self.activate[:3], rows], "late", "Stale")
            self.assertEqual(stale, self.review)

    def test_service_excludes_a_write_until_the_local_receipt(self):
        with self.ledger.activation(inspect(self.authorized), RUN, "read") as command:
            with self.assertRaises(BlockingIOError):
                self.ledger.update("A", "Delivered", "Now")
            adopted = self.step(self.authorized, "runner", command, "use", "Adopted")
            answer = learn.query(adopted[0], learn.program(adopted[1]), "Open")
            self.assertEqual(answer, self.ledger.answer("Open"))
        self.ledger.update("A", "Delivered", "Now")
        self.assertEqual(self.ledger.answer("Open"), ["Ids", ["B"]])

    def test_delayed_command_and_write_then_revert_are_invisible_to_the_controller(self):
        # Negative control. read() released the service lock before submission.
        self.ledger.update("A", "Delivered", "Now")
        fresh = self.read(self.authorized)
        self.assertNotEqual(fresh, self.activate)
        self.step(self.authorized, "runner", fresh, "fresh", "Stale")
        # A separate execution from the same authorized parent still accepts the saved command.
        adopted = self.step(self.authorized, "runner", self.activate, "delayed", "Adopted")
        self.assertEqual(learn.query(adopted[0], learn.program(adopted[1]), "Open"), ["Ids", ["A", "B"]])
        self.assertEqual(self.ledger.answer("Open"), ["Ids", ["B"]])

        # Restoring the most recently updated row restores even the order of the pages.
        self.ledger.update("A", "Active", "Now")
        self.assertEqual(self.read(self.authorized), self.activate)

    def test_open_orders_latest_observations_first_even_when_a_key_returns(self):
        facts = deepcopy(self.review[0])
        for row, expected in ((["C", "Delivered", "Now"], ["A", "B"]),
                              (["B", "Waiting", "Later"], ["B", "A"]),
                              (["A", "Delivered", "Now"], ["B"]),
                              (["A", "Active", "Now"], ["A", "B"])):
            facts[3][1] = ["Add", ["Did", "ledger", self.ledger.update(*row)], facts[3][1]]
            self.assertEqual(learn.query(facts, OPEN, "Open"), ["Ids", expected])
            self.assertEqual(self.ledger.answer("Open"), ["Ids", expected])

    def test_changed_attention_answer_needs_a_new_observation_and_review(self):
        active = [["parent", "Open", OPEN, "Replace"]]
        child = ["Propose", "parent", "Attention", ATTENTION]
        review = self.step([self.review[0], active, []], "agent", child, "child", "Reviewed")
        report = self.compare(review)
        compared = self.step(review, "runner", report, "proof", "Compared")
        row = self.ledger.update("A", "Active", "Later")
        # The previous experiment accepts the unchanged ticket despite the new service answer.
        old = recover.transition(review, "owner", ["Decide", "child", "Replace"], "d")
        self.assertEqual(old[0], "Adopted")
        self.assertEqual(learn.query(old[1][0], learn.program(old[1][1]), "Attention"), ["Ids", ["A"]])
        self.assertEqual(self.ledger.answer("Attention"), ["Ids", []])

        decide = ["Decide", "child", "Replace", "proof", report[2][2]]
        approved = self.step(compared, "owner", decide, "decision", "Authorized")
        state = self.step(approved, "runner", self.read(approved), "late", "Stale")
        self.assertEqual(state, review)
        # The ordinary turn records a read of the changed row. No second write to the service.
        for actor, signal in (("agent", ["Event", "refresh"]), ("agent", ["Step"]),
                              ("helper", ["Answer", ["Zero"], ["Wants", "ledger"]]),
                              ("helper", ["Result", ["Zero"], "ledger", row]), ("agent", ["Step"]),
                              ("helper", ["Answer", ["Next", ["Zero"]], ["Rests"]])):
            state = evidence.transition(state, actor, signal, "refresh")[1]
        fresh = self.step(state, "agent", child, "fresh", "Reviewed")
        self.step(fresh, "runner", report, "obsolete", "Ignored")
        replacement = self.compare(fresh)
        self.assertEqual(replacement[2][4], ["Ids", []])
        compared = self.step(fresh, "runner", replacement, "new", "Compared")
        decide = ["Decide", "fresh", "Replace", "new", replacement[2][2]]
        approved = self.step(compared, "owner", decide, "new-decision", "Authorized")
        adopted = self.step(approved, "runner", self.read(approved), "use", "Adopted")
        self.assertEqual(learn.query(adopted[0], learn.program(adopted[1]), "Attention"), ["Ids", []])

    def test_retirement_cancels_authorization_and_rebinding_the_ticket_cannot_hide_parent_change(self):
        facts = self.review[0]
        active = [["parent", "Open", OPEN, "Replace"]]
        child = ["Propose", "parent", "Attention", ATTENTION]
        review = self.step([facts, active, []], "agent", child, "child", "Reviewed")
        report = self.compare(review)
        compared = self.step(review, "runner", report, "proof", "Compared")
        decide = ["Decide", "child", "Augment", "proof", report[2][2]]
        approved = self.step(compared, "owner", decide, "approval", "Authorized")
        retired = self.step(approved, "owner", ["Retire", "parent"], "retire", "Retired")
        self.assertEqual(retired, [facts, [], []])
        self.step(retired, "runner", self.read(approved), "late", "Ignored")
        fresh = [facts, [["new", "Open", OPEN, "Replace"]], ["new-child", "Attention", ATTENTION]]
        report[1] = [facts, active, fresh[2]]
        self.step(fresh, "runner", report, "relabel", "Ignored")

    def test_only_the_new_candidate_has_four_distinct_roles(self):
        term = evidence.install(RUN, evidence.KEYS)
        self.assertNotRegex(term, r"RUNNER_BUILD|CASE_VERSION|EXTRA_SIGNERS|_PK|_COUNTS|_PARENT")
        self.assertEqual(term.count("contract govern("), 1)
        self.assertEqual(term.count('resume!("owner", ["Decide"'), 1)
        self.assertIn("candidate == program", term)
        self.assertIn("candidate == record.nth(2)", term)
        self.assertIn(json.dumps(evidence.counts(13, 7)), term)
        self.assertIn(evidence.SUITE, term)
        self.assertEqual(term.count(evidence.BUILD), 2)
        for role, key in evidence.KEYS.items():
            self.assertIn(f'"{key}" => role!("{role}")', term)
        for key in LOCAL_KEYS.values():
            with self.assertRaises(ValueError):
                evidence.install(RUN, dict(LOCAL_KEYS, runner=key))
        with self.assertRaises(ValueError):
            recover.install(RUN, evidence.KEYS)
        self.assertNotIn("runner", recover.install(RUN, LOCAL_KEYS))

    def test_two_lessons_replay_the_service_reads_and_reject_a_changed_trace(self):
        with TemporaryDirectory() as tmp:
            for mode in ("Keep", "Augment", "Replace"):
                path = Path(tmp) / mode
                result = gslt_probe.drive(path, mode, protocol="evidence")
                self.assertEqual(result, gslt_probe.verify(path))
                if mode == "Keep":
                    self.assertEqual(result["installed"], "")
                    self.assertEqual(result["lessons"][0]["attempts"], [])
                    continue
                self.assertEqual(result["installed"], RULES)
                self.assertEqual([lesson["outcome"] for lesson in result["lessons"]],
                                 [["Ids", ["B", "A"]], ["Ids", ["A"]]])
                for lesson in result["lessons"]:
                    self.assertEqual(lesson["source_sha256"], digest(lesson["drafts"][-1]["source"]))
                    stale, fresh = lesson["attempts"]
                    self.assertEqual((stale["verdict"], fresh["verdict"]), ("Stale", "Adopted"))
                    self.assertNotEqual(stale["tested"], stale["current"])
                    self.assertEqual(fresh["tested"], fresh["current"])
                    self.assertNotEqual(stale["decision"], fresh["decision"])
                    self.assertNotEqual(stale["report"], fresh["report"])
                trace = path / "trace.jsonl"
                rows = helpers.read(trace)
                row = next(r for r in rows[1:] if r["receipt"]["kind"] == "Stale")
                row["signal"][3][-1][-1] = "Later"
                trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
                with self.assertRaisesRegex(ValueError, "unexpected or missing signal"):
                    gslt_probe.verify(path)
