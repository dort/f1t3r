"""Interrupt the search before a draft exists. Synthetic state and receipts only."""
from copy import deepcopy
from itertools import count, permutations, product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race as race, activation_replay, cursor, cursor_worker, evidence, gslt
from . import learn, learn_probe, mm2, recover, search, trial_collection
from .deploy import digest
from .test_activation_race import RUN, URI
from .test_linked import LinkedFixture
from .test_search import candidates, draft_work
from .test_trial_check import receipt, replace_details, row


class CursorFixture(LinkedFixture):
    """Model the remaining fields by a numeric offset, private to the controller."""

    def __init__(self):
        super().__init__()
        self.writer = "genesis"
        self.offset = 0
        self.proposal = []
        self.checks = []

    def command(self, signal, deploy, role="agent"):
        return self.reply(dict(role=role, term=gslt.Call(signal).term(RUN, URI)), deploy)

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == cursor.installation(RUN, evidence.KEYS)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (_, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        if signal[0] not in ("Advance", "Draft"):
            reply = super().reply(request, deploy)
            if reply["kind"] in ("Revise", "Reviewed", "Retired", "Adopted"):
                if reply["kind"] != "Revise" or signal != self.proposal:
                    self.offset = 0
                self.writer, self.proposal = deploy, []
            return reply
        assert request["term"] == gslt.Call(signal).term(RUN, URI)
        facts, active, progress = self.state
        quiet = dict(run=RUN, kind="Ignored", state=self.state, effect=["Quiet"], details=[])
        if (request["role"] != "agent" or facts[1] != ["Turn", ["Rest"]] or facts[4] != ["Ready"]
                or len(active) >= 2 or (progress and progress[0] != "Learning")):
            return quiet
        if signal == ["Draft"]:
            if self.proposal == ["End"]:
                return dict(quiet, kind="Inconclusive", details=[deploy, self.writer])
            if self.proposal:
                return dict(quiet, kind="Drafted", details=[deploy, self.writer, self.proposal])
            return dict(quiet, kind="Searching", details=[deploy, self.writer])
        if self.proposal or signal != ["Advance", self.writer]:
            return quiet
        goal = learn.TARGETS[len(active)]
        self.writer = deploy
        options = list(candidates(goal, pruned=True))
        match active:
            case []:
                supported = True
            case [[_, "Open", base, "Augment" | "Replace"]]:
                supported = learn.legal(base, "Open")
            case _:
                supported = False
        rows = progress[1] if progress else {}
        complete = all(isinstance(row, list) and len(row) == 3 and row[2] in ("Yes", "No")
                       for row in rows.values())
        if not supported or not complete or not 0 <= self.offset < len(options):
            self.proposal = ["End"]
            return dict(quiet, kind="Inconclusive", details=[deploy])
        delta = options[self.offset]
        self.offset += 1
        tests = [recover.SEED[1:]] + [rows[k] for k in sorted(rows)]
        for index, (status, due, want) in enumerate(tests, 1):
            facts = mm2.derive(learn.program(active) + delta, status, due)
            if ((goal, "Yes") in facts) != (want == "Yes"):
                break
        else:
            self.proposal = ["Propose", active[0][0] if active else "genesis", goal, delta]
        self.checks.append((goal, self.offset, index))
        return dict(quiet, kind="Tried", details=[deploy, delta, "Fits" if self.proposal else "Miss"])


class CursorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = CursorFixture()
        cls.result = cls.fixture.run("Cursor")
        cls.trace = cls.fixture.trace

    def branch(self, after):
        """Replay a prefix through the fixture and discard the coordinator's two logs."""
        f = CursorFixture()

        def send(batch):
            if f.batch == after:
                raise StopIteration
            return f.submit(batch)

        with self.assertRaises(StopIteration):
            race.exercise(RUN, evidence.KEYS, "Cursor", send)
        f.trace.clear()
        f.journal.clear()
        return f

    def test_one_candidate_at_a_time_through_both_lessons(self):
        self.assertEqual(self.fixture.replay(self.result, self.trace), self.result)
        self.assertEqual(self.result["observations"], 101)
        self.assertEqual(self.result["grants"], dict(Started=0, Authorized=2, Adopted=2, Kept=0))
        self.assertEqual(self.result["offers"], dict(AskModel=10, RunTool=3))
        open_rule, attention = self.result["lessons"]
        self.assertEqual((open_rule["witnesses"], attention["witnesses"]), (["c", "b"], ["b", "e", "c"]))
        self.assertEqual((open_rule["answer"], attention["answer"]), (race.OPEN_ANSWER, ["Ids", ["A"]]))
        costs = ((1, 2, 2, 3, 3, 3), (1, 2, 2, 3, 2, 4))
        self.assertEqual(self.fixture.checks, [(goal, n, count) for goal, counts in zip(learn.TARGETS, costs)
                                               for n, count in enumerate(counts, 1)])
        self.assertEqual(receipt(self.trace, 66)["details"][1:], receipt(self.trace, 67)["details"][1:])
        for miss in (30, 33, 36, 70, 77):
            self.assertEqual(receipt(self.trace, miss)["details"][2], "Miss")
            self.assertEqual(receipt(self.trace, miss+1)["kind"], "Ignored")
            self.assertEqual(receipt(self.trace, miss+2)["details"][1], row(self.trace, miss)["deploy"])

    def test_count_turn_interrupts_after_five_candidates_even_if_the_worker_loses_the_verdict(self):
        f = self.branch(77)
        snapshot = deepcopy(f.state)
        ledger = learn_probe.Ledger()
        for entry in race.ROWS:
            ledger.update(*entry)
        delayed = ["Advance", row(self.trace, 75)["deploy"]]
        writer = row(self.trace, 77)["deploy"]
        ids = count()

        def issue(role, signal):
            deploy = f"resumed-{next(ids)}"
            reply = f.command(signal, deploy, role)
            if reply["kind"] == "Hear":
                for attempt in (["Draft"], ["Advance", writer]):
                    self.assertEqual(f.command(attempt, f"during-{next(ids)}")["kind"], "Ignored")
            return reply, deploy

        after, outcome = race.checked_turn(issue, ledger, "count", "during-search", snapshot)
        self.assertEqual(outcome["result"], ["Count", "3"])
        self.assertNotEqual(after[0][2:], snapshot[0][2:])
        self.assertEqual(after[1:], snapshot[1:])
        self.assertEqual(f.command(delayed, "late")["kind"], "Ignored")
        view = f.command(["Draft"], "now")
        action = trial_collection.isolated_worker("cursor_worker.py", dict(receipt=view, read="now", run=RUN))
        self.assertEqual(action, ["Advance", writer])
        self.assertEqual(f.command(action, "six")["details"], ["six", *receipt(self.trace, 80)["details"][1:]])
        self.assertEqual(f.checks[-1], ("Attention", 6, 4))
        suggestion = cursor_worker.resume(f.command(["Draft"], "fresh"), "fresh", RUN)
        self.assertEqual(suggestion, receipt(self.trace, 81)["details"][2])
        self.assertEqual(f.command(suggestion, "proposal")["kind"], "Reviewed")
        self.assertEqual(f.review_snapshot()[0], after[0])
        self.assertEqual(f.command(["Decide", "proposal", "Replace"], "early", "owner")["kind"], "Ignored")
        self.assertEqual((f.slots, f.trace, f.journal), ({}, [], []))

        def expect(role, signal, kind):
            reply, deploy = issue(role, signal)
            self.assertEqual(reply["kind"], kind)
            return reply, deploy

        def inspect():
            return expect("agent", ["Inspect"], "Observed")

        # Count left the ledger unchanged. Even a comparison whose entire
        # body fits both histories must use the post-interruption snapshot.
        current = f.review_snapshot()
        search.trials(expect, current, ledger.answer("Attention"), linked=True)
        report = race.comparison(RUN, ledger, inspect, current)
        earlier = [snapshot[0], *current[1:]]
        self.assertTrue(evidence.matches(earlier, report[2]))
        refused, _ = expect("runner", ["Report", earlier, report[2]], "Ignored")
        self.assertEqual(refused["state"], current)
        _, activate = race.authorize(expect, inspect, current, report)
        adopted, _ = expect("runner", activate, "Adopted")
        expect("runner", activate, "Ignored")
        _, practice = race.checked_turn(issue, ledger, "Attention", "after-search", adopted["state"])
        self.assertEqual((practice["result"], practice["invoked"]), (["Ids", ["A"]], False))

    def test_no_supplied_position_or_second_step_from_one_read(self):
        f = self.branch(29)
        signal = cursor_worker.resume(receipt(self.trace, 29), row(self.trace, 29)["deploy"], RUN)
        original = deepcopy(f.__dict__)
        for role in ("agent", "owner", "helper", "runner"):
            for attempt in (["Advance"], [*signal, "Either"], ["Advance", []], ["Draft", "extra"],
                            *([] if role == "agent" else [signal, ["Draft"]])):
                self.assertEqual(f.command(attempt, "bad", role)["kind"], "Ignored")
        self.assertEqual(f.__dict__, original)
        for order in permutations(("one", "two")):
            branch = deepcopy(f)
            won, lost = (branch.command(signal, deploy) for deploy in order)
            self.assertEqual(won["details"], [order[0], *receipt(self.trace, 30)["details"][1:]])
            self.assertEqual(lost["kind"], "Ignored")
            self.assertEqual(branch.command(["Draft"], "again")["details"], ["again", order[0]])
            self.assertEqual(branch.offset, 3)

    def test_different_submission_cannot_skip_the_saved_suggestion(self):
        f = self.branch(23)
        held = receipt(self.trace, 23)["details"][2]
        self.assertEqual(f.command(["Advance", f.writer], "pending")["kind"], "Ignored")
        other = ["Propose", "genesis", "Open", [["Open", [["Status", "Delivered"]]]]]
        self.assertEqual(f.command(other, "other")["kind"], "Revise")
        self.assertEqual(f.command(["Draft"], "reset")["details"], ["reset", "other"])
        self.assertEqual(f.command(["Advance", "other"], "first")["details"], ["first", held[3], "Fits"])
        self.assertEqual(f.command(held, "reject")["kind"], "Revise")
        self.assertEqual(f.command(["Advance", "reject"], "second")["details"][1],
                         receipt(self.trace, 26)["details"][1])

    def test_retirement_clears_the_position_and_invalidates_a_delayed_advance(self):
        f = self.branch(77)
        old = ["Advance", f.writer]
        parent = f.state[1][0][0]
        self.assertEqual(f.command(["Retire", parent], "retired", "owner")["kind"], "Retired")
        self.assertEqual(f.command(old, "late")["kind"], "Ignored")
        self.assertEqual(f.command(["Draft"], "current")["details"], ["current", "retired"])
        self.assertEqual(f.command(["Advance", "retired"], "first")["details"][1],
                         receipt(self.trace, 22)["details"][1])

    def test_every_subset_and_every_new_witness_preserves_the_first_pruned_solution(self):
        for n, goal in enumerate(learn.TARGETS):
            base = race.OPEN if n else []
            options = list(cursor.programs(goal))
            self.assertEqual(options, list(candidates(goal, pruned=True)))
            for mask in product((False, True), repeat=7):
                examples = {row[0]: [row[1], row[2], row[3+n]]
                            for row, present in zip(learn.CASES[1:], mask) if present}
                delta, index, _ = draft_work(base, goal, examples, pruned=True)
                self.assertEqual(delta, options[index-1])
                for key, status, due, first, second in learn.CASES[1:]:
                    if key in examples:
                        continue
                    wanted = second if n else first
                    extended = {**examples, key: [status, due, wanted]}
                    new, count, _ = draft_work(base, goal, extended, pruned=True)
                    rejected = (((goal, "Yes") in mm2.derive(base + delta, status, due)) != (wanted == "Yes"))
                    self.assertGreaterEqual(count, index + int(rejected))
                    if not rejected:
                        self.assertEqual(new, delta)

    def test_exhaustion_stays_terminal_after_losing_the_last_receipt(self):
        # Artificial contradictory lesson, outside the installed labels.
        f = CursorFixture()
        f.state[2] = ["Learning", {"b": ["Active", "Later", "No"], "c": ["Waiting", "Now", "No"],
                                   "d": ["Waiting", "Later", "Yes"]}]
        for n in range(18):
            self.assertEqual(f.command(["Advance", f.writer], str(n))["details"][-1], "Miss")
        self.assertEqual(f.command(["Advance", f.writer], "done")["kind"], "Inconclusive")
        self.assertEqual(f.command(["Advance", "done"], "repeat")["kind"], "Ignored")
        view = f.command(["Draft"], "last")
        self.assertEqual(view["details"], ["last", "done"])
        with self.assertRaisesRegex(ValueError, "invalid witness"):
            cursor_worker.resume(view, "last", RUN)
        view["state"][2] = []
        self.assertEqual(cursor_worker.resume(view, "last", RUN), ["Stop"])

    def test_unrecognized_private_state_ends_search_but_returns_the_live_cell(self):
        # Inject an impossible parent or position. No public command supplies either.
        for active, offset in (([["p", "Attention", race.OPEN, "Replace"]], 0),
                               ([["p", "Open", race.OPEN, "Keep"]], 0),
                               ([["p", "Open", [["Open", []]], "Replace"]], 0),
                               ([], -1), ([], 19)):
            with self.subTest(active=active, offset=offset):
                f = CursorFixture()
                f.state[1], f.offset = active, offset
                before = deepcopy(f.state)
                result = f.command(["Advance", "genesis"], "stop")
                self.assertEqual(result, dict(run=RUN, state=before, kind="Inconclusive",
                                              effect=["Quiet"], details=["stop"]))
                for writer in ("genesis", "stop"):
                    self.assertEqual(f.command(["Advance", writer], "late")["kind"], "Ignored")
                view = f.command(["Draft"], "read")
                self.assertEqual((view["kind"], view["details"]), ("Inconclusive", ["read", "stop"]))
                if active:
                    with self.assertRaises(ValueError):
                        cursor_worker.resume(view, "read", RUN)
                else:
                    self.assertEqual(cursor_worker.resume(view, "read", RUN), ["Stop"])
                self.assertEqual((f.state, f.checks, f.slots), (before, [], {}))
                self.assertEqual(f.command(["Event", "new"], "turn")["kind"], "Hear")

    def test_broken_witness_cannot_pass_a_candidate_that_fits_the_prefix(self):
        # Active fits the seed and b. A full c would rule it out.
        for bad in ([], ["Waiting", "Now"], ["Waiting", "Now", "Unknown"]):
            with self.subTest(row=bad):
                f = CursorFixture()
                f.writer = "lesson"
                f.state[2] = ["Learning", {"b": ["Active", "Later", "Yes"], "c": bad}]
                before = deepcopy(f.state)
                self.assertEqual(f.command(["Advance", "lesson"], "stop")["kind"], "Inconclusive")
                self.assertEqual((f.state, f.checks, f.proposal), (before, [], ["End"]))
                view = f.command(["Draft"], "again")
                self.assertEqual(view["details"], ["again", "stop"])
                with self.assertRaisesRegex(ValueError, "invalid witness"):
                    cursor_worker.resume(view, "again", RUN)
                self.assertEqual(f.command(["Event", "new"], "turn")["kind"], "Hear")

    def test_original_cursor_replays_only_with_its_exact_term(self):
        original = "ac513c90727fa076c45924dd58580bb37af7952e51b868235ffdd36cf9a83c2b"
        old = cursor.installation(RUN, evidence.KEYS, recorded_hash=original)
        self.assertEqual(digest(old), original)
        self.assertNotEqual(digest(cursor.installation(RUN, evidence.KEYS)), original)
        trace = deepcopy(self.trace)
        for view in row(trace, 1)["views"].values():
            view["term_sha256"] = original
        self.assertEqual(self.fixture.replay(self.result, trace), self.result)
        for view in row(trace, 1)["views"].values():
            view["term_sha256"] = digest(old.replace('["Either", []] =>', '_ =>'))
        with self.assertRaisesRegex(ValueError, "unknown signed term"):
            self.fixture.replay(self.result, trace)

    def test_wrong_search_or_changed_candidate_stops_replay(self):
        for n, index, value in ((21, 1, "other"), (22, 2, "Miss"), (23, 1, "old"),
                                (26, 1, race.OPEN), (32, 1, "earlier"), (40, 2, ["Decide", "no"])):
            details = deepcopy(receipt(self.trace, n)["details"])
            details[index] = value
            changed = replace_details(self.trace, n, 1, details)
            with self.subTest(batch=n), self.assertRaisesRegex(ValueError, "wrong saved search|wrong candidate"):
                self.fixture.replay(self.result, changed)
        reversed_rule = ["Propose", "genesis", "Open", race.OPEN[::-1]]
        for n, index, bad in ((40, 0, "old"), (40, 1, ""), (40, 2, ["Decide", "no"]),
                              (40, 1, "genesis"), (40, 2, reversed_rule),
                              (81, 2, receipt(self.trace, 23)["details"][2]),
                              (81, 2, receipt(self.trace, 66)["details"][2])):
            view = deepcopy(receipt(self.trace, n))
            view["details"][index] = bad
            with self.subTest(batch=n), self.assertRaises(ValueError):
                cursor_worker.resume(view, row(self.trace, n)["deploy"], RUN)

    def test_no_inference_from_a_missing_advance_receipt(self):
        f = CursorFixture()

        def submit(batch):
            return f.submit(batch, pending_queue=1 if f.batch == 29 else None)

        with self.assertRaisesRegex(ValueError, "PENDING"):
            race.exercise(RUN, evidence.KEYS, "Cursor", submit)
        for status in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            for view in row(f.trace, 30)["views"].values():
                view["state"] = status
            with TemporaryDirectory() as tmp:
                f.save(Path(tmp), f.trace, scenario="Cursor", refused=status)
                stop = activation_replay.diagnose(Path(tmp))
            self.assertEqual(stop["checked_deploys"], 29)
            self.assertEqual(stop["prefix_receipts"]["Tried"], 2)

    def test_only_advance_tests_one_candidate_and_restores_the_cell(self):
        term = cursor.installation(RUN, evidence.KEYS)
        earlier = trial_collection.install(RUN, evidence.KEYS, search=True, linked=True, pruned=True)
        self.assertEqual(term.split("contract entry(")[1], earlier.split("contract entry(")[1])
        self.assertEqual(term.split("contract publish(")[1].split("    // A cursor")[0],
                         earlier.split("contract publish(")[1].split("    contract route(")[0])
        self.assertNotRegex(term, r"RUN_ID|OPTIONS|WITNESS_KEYS|FIELDS|SAMPLES|ROUTE|AUTHENTICATED_ENTRY")
        self.assertNotIn("contract choose(", term)
        self.assertEqual(term.count("testOne!("), 1)
        option = term.split("contract option(")[1].split("contract lesson(")[0]
        self.assertIn('_ => out!([], [])', option)
        self.assertNotIn('[shape,', option)
        step = term.split("contract testOne(")[1].split("contract saveCursor(")[0]
        parent, candidate = step.split("contract tryFields(")
        stop = 'out!([identity, [], ["End"]], "Inconclusive", [identity])'
        self.assertIn('_ => ' + stop, parent)
        self.assertIn('valid!("Open", [first] ++ rest, *checked)', parent)
        self.assertIn('if (delta == []) { allowed!(false) } else { valid!(goal, delta, *allowed) }', candidate)
        samples = term.split("contract samples(")[1].split("contract option(")[0]
        self.assertIn('_ => out!([])', samples)
        self.assertIn('else { training!([]) }', candidate)
        self.assertIn('if (rows == []) { ' + stop + ' } else {', ' '.join(candidate.split()))
        self.assertEqual(step.count("checkRows!("), 1)
        self.assertNotRegex(step, r"\b(cell|book|publish|govern|admit|route)!")
        read, advance = term.split("contract request(")[1].split('["Advance", ref] =>')
        self.assertIn("@cursor <<- cell", read)
        self.assertNotRegex(read, r"cell!|testOne!")
        self.assertIn("if (ref == writer)", advance)
        self.assertEqual(advance.count("cell!(facts, active, progress, saved)"), 1)
