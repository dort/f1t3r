"""First runner observation of input 65 without a receipt for Pause 64."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_clients, model_flat, model_spend_route as routed, model_spend_route_input65 as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause64 import Pause64Fixture, Reads as Original, evidence as pause_evidence
from .test_model_spend_route_result63 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send63 import requests


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change, *, resume_at=21922):
    """Compare the original input with the surviving journal after Hear or Ask."""
    if buffered:
        writer, event = "resume65", "input65"
        saved = ["held63", event, "query-send"]
        events = [["Buffered", event, 21870], ["Recorded", "owner63", 21870], ["Ask", "local64", 21900],
                  ["Pause", "pause64", 21900], ["Hear", writer, resume_at]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume65", atom(saved), atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed65", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event65"
        rows.append(("Event65", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs, *, resume_at=21922, at=21922):
    """Only MM2 sees the input submission, earlier writers and eight independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local64", 21870, prior, proof, logs,
                                   atom=atom, destination="DestinationAfter65")
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    pending = sum("pending_input" in proof[key] for key in (*KEYS, *OUTCOMES))
    rows.extend([
        ("Unclaimed65", str(heard["observed"]), str(pending), "1" if "grant" in proof else "0"),
        ("Live65", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard65", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change, resume_at=resume_at)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step65", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open65", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
        return rows, (*verdict, "Ask", writer, question.step)
    rows.append(("HearOnly65", str(at), event, atom(change)))
    return rows, (*verdict, "Hear", writer, "Empty")


class Input65Fixture(Pause64Fixture):
    model = intake.MODEL
    pages = Reads
    recovery = staticmethod(intake.recover)
    observed, later_at = 21922, 21948

    def restored65(self, pause, writer="roll"):
        restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], writer, 21900, "Restored")
        event = ["Event", ["Number", 65], writer, "query-send"]
        return self.apply(restored, "agent", event, "event65", 21922, "Hear"), model_flat.pack(restored[1])


class Input65Tests(Input65Fixture):
    def test_event_after_east_through_outcome_30(self):
        self.check_gaps(A, buffered=False, opened=False)

    def test_event_after_west_through_outcome_30(self):
        self.check_gaps(B, buffered=False, opened=False)

    def test_resume_after_east_through_outcome_30(self):
        self.check_gaps(A, buffered=True, opened=False)

    def test_resume_after_west_through_outcome_30(self):
        self.check_gaps(B, buffered=True, opened=False)

    def test_step_on_event_after_east_through_outcome_30(self):
        self.check_gaps(A, buffered=False, opened=True)

    def test_step_on_event_after_west_through_outcome_30(self):
        self.check_gaps(B, buffered=False, opened=True)

    def test_step_on_resume_after_east_through_outcome_30(self):
        self.check_gaps(A, buffered=True, opened=True)

    def test_step_on_resume_after_west_through_outcome_30(self):
        self.check_gaps(B, buffered=True, opened=True)

    def check_gaps(self, winner, *, buffered, opened):
        schedules = replays = 0
        for client, pause in self.pauses64():
            if client != winner or bool(pause[2]) != buffered:
                continue
            heard, asked = self.after_pause64(pause, client)[:2]
            changes = []
            initial = asked if opened else heard
            if not opened:
                # The last interruption follows the read at 21942.
                asked = self.apply(heard, "agent", ["Step"], "ask65", 21943, "Ask")
                changes.append(asked)
            won = self.apply(asked, client, tagged(start(asked), routed.ROUTES[client]), "s65", 21948, "ModelStarted")
            target = [*start(asked)[1:], "s65"]
            report = ["ReportModel", *target, ["NoReply"]]
            answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s65")[0]]
            changes.extend([won, self.apply(won, client, report, "report65", 21948, "ModelReported"),
                            self.apply(won, client, answer, "note65", 21948, "Note")])
            count, runs = self.replay_gaps(initial, changes, heads=(29, 30))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (32_256 if opened else 43_008, 21_504))

    def test_restored_hear_survives_each_gap_after_a_plain_step(self):
        schedules = replays = 0
        for _, pause in self.pauses64():
            if pause[2]:
                continue
            heard, store = self.restored65(pause)
            self.assertEqual(self.walk(heard)[1]["heard"]["restored"], store)
            ordinary = self.apply(heard, "agent", ["Step"], "ask65", 21943, "Ask")
            self.assertEqual(ordinary[2], ["Question", "event65", "ask65"])
            self.assertEqual(self.view(ordinary, ["RouteInput65"], 21948), [])
            count, runs = self.replay_gaps(heard, [ordinary], heads=(29,))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (21_504, 21_504))

    def test_rendered_hear_ask_and_private_pause_share_a_snapshot(self):
        counts = self.check_rendered_input(65, 21922, 21900, self.pauses64(), self.after_pause64, self.restored65)
        # Only two direct histories still carry send47. Each has
        # Hear, Ask and Hear after rollback as substitution controls.
        self.assertEqual(counts, (5120, 2 * 3))

    def test_guard_the_joint_peek_and_each_journal_choice(self):
        self.check_intake_guards(65)

    def test_timeouts_heads_and_capacity(self):
        ref, direct, queued = self.examples64()
        for pause in (direct, queued):
            heard, opened, *_, later = self.after_pause64(pause, B)
            for state in (heard, opened):
                self.check_heads(state, later, head=29)
                self.check_timeouts(state)
                self.check_request_capacity(state, ref, "outcome63")

    def test_east55_after_east53(self):
        self.compare_histories(A, A)

    def test_east55_after_west53(self):
        self.compare_histories(B, A)

    def test_west55_after_east53(self):
        self.compare_histories(A, B)

    def test_west55_after_west53(self):
        self.compare_histories(B, B)

    def compare_histories(self, client53, client55):
        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # The two encodings coincide after checking request and answer bytes.
            distinct = 10 * 16 * 5
            self.assertEqual(counts, dict(Delivered=128 * distinct, NoArrival=128 * distinct,
                                          withheld=mutations + 36 * 32 + 3 * distinct))

        # Count the single-field changes and omissions once per journal layout.
        mutations = 0

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.input_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        def key(verdict):
            return (*verdict[:8], *verdict[-3:])

        outcomes, layouts, withheld = self.compare_at63(client53, client55, scenarios, key, verify)
        arrivals = product(("Delivered", "NoArrival"), repeat=8)
        paths = {("Hear", "event65", "Empty"): 640, ("Hear", "resume65", "Empty"): 320,
                 ("Ask", "event65", "ask65"): 320, ("Ask", "resume65", "ask65"): 320}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        # Event, Event after rollback and Ask per surviving journal.
        # Buffer 65 displaces them all with Resume and its Ask.
        self.assertEqual(layouts, 10 * 3 + 2)
        self.assertEqual(withheld, mutations + 36 * layouts + 3 * 1600)

    def input_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper63(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = [*DESTINATIONS, "DestinationAfter65"]
        for done in self.delivery63(helper)[2:]:
            _, pause = self.finish63(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause64(pause, client)[:2]
            question = self.written(opened, "ask65", 21922, 21922)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored65(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput65"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 29, [20, "ask45", "s45"]])
                self.assertEqual(view[:33], self.view(pause, ["RoutePause64"], 21922))
                self.assertEqual(view[33], self.view(state, ["RouteOpening"], 21922)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(proof["rest64"]["confirmed"], 21870 if buffered else None)
                self.assertEqual(proof["rest64"]["step"], "local64" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21922, number=65, source=expected.full[2][1],
                        step="ask65", asked=21922, assignment=expected.fields[:3], recipe=expected.fields[3],
                        context=expected.full, prompt=expected.prompt))

                def make(cuts):
                    return evidence(submissions, buffered, expected, restored, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows), bool(restored)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=intake.recover, height=21922)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                for i, (facts, action) in enumerate(self.destination_logs(
                        make, complete, full, blank, names, challenge=challenge)):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler63", destination) else r for r in rows], None, False

                # A different, internally consistent input or Step needs
                # independent submission evidence to distinguish it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other65", 21922, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other65", 21922, "Hear")
                elif restored:
                    other = self.restored65(pause, "other65")[0]
                else:
                    event = ["Event", ["Number", 65], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other65", 21922, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(submissions, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None, False

    def test_missing_private_records_can_suspend_each_input(self):
        _, direct, queued = self.examples64()
        extra = []
        for n, turn in zip((27, 28, 29), (59, 61, 63), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteInput65"], *self.after_pause64(direct, A)[:2],
                                   *self.after_pause64(queued, B)[:2], self.restored65(direct)[0], extra=extra)

    def test_submitted_resume_identifies_a_writer_change_even_with_the_same_prompt(self):
        cases = []
        for helper, submissions, full in self.submissions63():
            direct, queued = (self.finish63(done)[1] for done in self.delivery63(helper)[2:])
            event = self.after_pause64(direct, A)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 65], direct[1][1], "query-send"],
                                 "event65", 21921, "Hear")
            self.assertEqual(earlier, event)  # Event leaves no timestamp.
            if submissions[1]:
                self.assertEqual(event[7][1][4][1], "resume63")
                event[2][1] = "resume63"
                with self.assertRaises(ValueError):
                    self.walk(event)

            heard, asked = self.after_pause64(queued, A)[:2]
            question = self.written(asked, "ask65", 21922, 21922)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state)
                self.assertIsNone(proof["rest62"]["step"])
                self.assertEqual(proof["outcome63"]["buffer"], ["Unknown"])
                trials = [(reads, proof)]
                # Change only the recovered Resume. The same source,
                # thirteen requests and any open prompt survive each edit.
                for field, value in ((1, "local62"), (1, "resume63"), (1, "other65"), (2, 21921)):
                    changed = deepcopy(state)
                    changed[7][1][4][field] = value
                    moved, rebuilt = self.walk(changed)
                    self.assertNotEqual(rebuilt["heard"], proof["heard"])
                    self.assertEqual(dict(rebuilt, heard=proof["heard"]), proof)
                    trials.append((moved, rebuilt))
                for arrival in ([], full[-1]):
                    logs = (*full[:-1], arrival)
                    for index, (observed, recovered) in enumerate(trials):
                        rows, verdict = evidence(submissions, True, step, [], observed.views[0], recovered, logs)
                        cases.append((rows, None if index else verdict))
                        if not index:
                            self.assertNotIn("PendingAtRest64", {r[0] for r in rows})
                            for kind in ("DestinationAfter64", "DestinationAt64", "DestinationSend63"):
                                cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter65" else r
                                               for r in rows], None))
        self.assertEqual(len(cases), 256)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=224))

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.examples64()[1:]:
            heard, opened, *later = self.after_pause64(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput65"], 21927), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput65"], "read", 21922),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52",
                                              "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput65", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause64"], 21922), [])
                if pause[2]:
                    self.assertEqual(proof["rest64"]["job"], pause[2])
                    self.assertEqual(proof["rest64"]["events"], state[7][1][:4])
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
            if not pause[2]:
                restored, store = self.restored65(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask65", 21922, "Ask")
                self.assertEqual(fallback[2], ["Question", "event65", "ask65"])
                self.assertEqual(self.view(fallback, ["RouteInput65"], 21922), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_splicing_another_input_or_shorter_read_stops_before_paging(self):
        _, direct, queued = self.examples64()
        for event, resume in zip(self.after_pause64(direct, A)[:2], self.after_pause64(queued, B)[:2], strict=True):
            a, b = (self.view(state, ["RouteInput65"], 21922) for state in (event, resume))
            self.assertEqual(a[:2], b[:2])  # The same seals can precede different inputs.
            for state, original, other in ((event, a, b), (resume, b, a)):
                for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteOpening"], 21922),
                              [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                    def splice(command, reply):
                        self.assertEqual(command, ["RouteInput65"])
                        reply["details"][1] = wrong

                    with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                        self.walk(state, edit=splice)

    def test_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.examples64()[1:]:
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume65"
            else:
                command, writer = ["Event", ["Number", 65], pause[1][1], "query-send"], "event65"
            heard = self.apply(pause, "agent", command, writer, 21900, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask65", 21900, "Ask")
            self.assertEqual(self.walk(asked, at=21900)[1]["asked"]["asked"], 21900)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21922))
            self.assertEqual(self.view(early, ["RouteInput65"], 21922), [])

    def test_first_read_after_start65_needs_all_ten_seals_and_the_prior_debit(self):
        # Restore the old Route and debit on a private copy only. A
        # public input peek can no longer explain a spent grant.
        checked = caught = 0
        for client, pause in self.pauses64():
            _, opened, won, *_ = self.after_pause64(pause, client)
            expected = self.view(opened, ["RouteInput65"], 21927)
            self.assertEqual(self.view(won, ["RouteInput65"], 21927), [])
            short = self.view(won, ["RouteReservation"], 21927)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[33][2])
            self.assertEqual(short[5][0][0], "s65")
            self.assertEqual(short[5][1][4], [expected[33][1][1], 1, 2, ["ask65", "s65"], []])
            projected = self.before_start(won, at=21927)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput65"], 21927), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput65"], 21927), [])
            checked += 1
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21927), short)
                self.assertEqual(self.view(self.before_start(changed, at=21927), ["RouteInput65"], 21927), [])
                caught += 1
        self.assertEqual((checked, caught), (2048, 2))

    def test_rollback_is_visible_only_in_the_live_input_and_its_submission(self):
        cases = []
        for helper, submissions, full in self.submissions63():
            direct = self.finish63(self.delivery63(helper)[2])[1]
            event, opened = self.after_pause64(direct, A)[:2]
            restored, store = self.restored65(direct)
            question = self.written(opened, "ask65", 21922, 21922)
            original, rolled, asked = (self.walk(state) for state in (event, restored, opened))
            # Event uses the same writer in two alternative histories.
            # The ten seals, request source and all prior requests agree.
            before, after = original[0].views[0], rolled[0].views[0]
            self.assertEqual(before[:-1], after[:-1])
            self.assertEqual(before[-1][:-1], after[-1][:-1])
            self.assertEqual((before[-1][-1], after[-1][-1]), ([], [["Restored", store]]))
            self.assertEqual(dict(original[1]["heard"], restored=store), rolled[1]["heard"])

            for arrival in ([], full[-1]):
                logs = (*full[:-1], arrival)
                for (reads, proof), step, change, valid in (
                    (rolled, None, store, True), (original, None, [], True), (asked, question, [], True),
                    (rolled, None, [], False), (original, None, store, False), (asked, question, store, False),
                ):
                    rows, action = evidence(submissions, False, step, change, reads.views[0], proof, logs)
                    cases.append((rows, action if valid else None))
        self.assertEqual(len(cases), 96)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=24, NoArrival=24, withheld=48))

    def test_consumed_job_and_sealed_grants_cannot_be_reused(self):
        for previous in self.examples62()[1:]:
            old = self.after_pause62(previous, A)[1]
            helper, _, _, target = self.helper63(previous, A)
            for done in self.delivery63(helper)[2:]:
                pause = self.finish63(done)[1]
                states = list(self.after_pause64(pause, B)[:2])
                if not pause[2]:
                    states.append(self.restored65(pause)[0])
                for state in states:
                    _, proof = self.walk(state)
                    self.assertNotIn("pending_input", proof["outcome63"])
                    self.assertNotIn("grant", proof)
                    for peer in (A, B):
                        stale = tagged(start(old), routed.ROUTES[peer])
                        self.apply(state, peer, stale, "again", 21948, "Ignored")
                    self.apply(state, "helper", ["Start", target[2]], "duplicate", 21948, "Ignored")
                    if pause[2]:
                        job = proof["rest64"]["job"]
                        self.assertEqual(job, pause[2])
                        self.apply(state, "agent", ["Resume", job[1]], "repeat", 21948, "Ignored")

    def test_private_job_cannot_supply_pending_input_or_a_grant_at_a_later_peek(self):
        cases = []
        for helper, submissions, logs in self.submissions63():
            queued = self.finish63(self.delivery63(helper)[3])[1]
            heard = self.apply(queued, "agent", ["Resume", queued[2][1]], "resume65", 21921, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask65", 21923, "Ask")
            question = self.written(asked, "ask65", 21923, 21926)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state, at=21926)
                self.assertEqual(proof["heard"]["observed"], 21926)
                self.assertEqual(proof["heard"]["buffer"][1][4], ["Hear", "resume65", 21921])
                if step:
                    self.assertEqual((proof["asked"]["asked"], proof["asked"]["observed"]), (21923, 21926))

                def compare(worker, resume_at=21921):
                    return evidence(submissions, True, step, [], reads.views[0], worker, logs,
                                    resume_at=resume_at, at=21926)

                cases.append(compare(proof))
                # The input was already consumed. Even an explicit empty
                # pending field would claim a live observation at Rest.
                for key, job in (("outcome63", queued[2][1]), ("outcome63", []), ("outcome61", queued[2][1])):
                    changed = {**proof, key: dict(proof[key], pending_input=job)}
                    cases.append((compare(changed)[0], None))
                cases.append((compare(dict(proof, grant=proof["outcome63"]))[0], None))
                cases.append((compare(proof, resume_at=21926)[0], None))
                if step:
                    cases.append((compare(dict(proof, asked=dict(proof["asked"], asked=21926)))[0], None))
        self.assertEqual(len(cases), 104)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=88))

    def test_missing_or_repeated_live_writers_stop_before_paging(self):
        _, direct, queued = self.examples64()
        heard, asked = self.after_pause64(direct, A)[:2]
        resume, opened = self.after_pause64(queued, B)[:2]
        restored, _ = self.restored65(direct)
        for state, path in (
            (heard, (1, 1)), (asked, (3, 2, 2, 2, 2)), (resume, (2, 1, 4, 1)),
            (opened, (2, 1, 4, 1)), (restored, (4, 0, 1, 1)),
        ):
            for writer in ("", "pause64", "note63", "send47", "s63", "peek-21922"):
                def edit(command, reply):
                    self.assertEqual(command, ["RouteInput65"])
                    replace(reply["details"][1][-1], path, writer)

                reads = Reads(state, self.observed, edit)
                with self.subTest(path=path, writer=writer), self.assertRaisesRegex(ValueError, "writer"):
                    intake.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RouteInput65"]])

    def test_worker_checks_all_eight_overlaps_and_the_surviving_input(self):
        _, direct, queued = self.examples64()
        event, opened = self.after_pause64(direct, A)[:2]
        resume, asked = self.after_pause64(queued, B)[:2]
        restored, _ = self.restored65(direct)
        lost = [(3,), (32, 2, 1), (32, 2, 2), (32, 3)]
        for offset in range(4, 32, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (event, (0, 1, 0), 21921), (event, (0, 1, 2), 30), (event, (32, 0, 1, 2), 22),
            *((event, (i, 1, 2), 29 - i // 4 - 1) for i in range(1, 32) if i % 4 < 2),
            *((event, (i, 0, 0, 3), "other") for i in range(1, 30, 4)),
            (event, (3,), []), (event, (2, 2, 1, 2), 21923),
            (event, (33, 0, 2, 1, 1), 65.0), (event, (33, 0, 3, 1, 1, 3), "pause62"),
            (opened, (33, 3, 0, 1), 21899 + model_clients.WINDOW), (opened, (33, 3, 0, 2), [A, "s65", 21922]),
            (opened, (33, 3, 2, 1, 1), 63), (opened, (33, 3, 2, 2, 2, 2), "owner63"),
            (resume, (33, 2), []), (resume, (33, 1, 1), "event65"), (resume, (2, 1, 1, 1), "event65"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (33, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (33, 2, 1, 4, 2), 21899), (asked, (33, 2, 1, 4, 2), True),
            (asked, (33, 2, 1, 5, 1), "ask63"), (asked, (33, 2, 1, 5, 2), 21921),
            (asked, (33, 3), []), (asked, (33, 4), [["Restored", asked[1]]]),
            (restored, (33, 4, 0, 1, 1), "pause64"), (restored, (33, 4, 0, 1, 2), []),
            *((asked, (33, 2, 1, 4, 1), writer) for writer in
              (None, [], {}, False, "input65", "ask65", "peek-21943")),
        ):
            def edit(command, reply):
                if command == ["RouteInput65"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def wide_inputs65(self):
        for width, resumed, done, ref in self.wide_deliveries63():
            if done[2] and (done[2][0] == "Held" or done[2][2]):
                continue
            local, pause, writer, step = (str(n).zfill(width) for n in range(12, 16))
            before = self.apply(done, "agent", ["Step"], local, 21900, "Ask")
            rested = self.apply(before, "helper", ["Answer", ["Number", 64], ["Rests"]], pause, 21900, "Pause")
            command = (["Resume", rested[2][1]] if rested[2] else
                       ["Event", ["Number", 65], rested[1][1], "query-send"])
            heard = self.apply(rested, "agent", command, writer, 21921, "Hear")
            asked = self.apply(heard, "agent", ["Step"], step, 21922, "Ask")
            yield width, resumed, bool(rested[2]), ref, heard, asked

    def test_wide_input_and_step_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, buffered, ref, heard, asked in self.wide_inputs65():
            counts[width, resumed, buffered] += 1
            for state in (heard, asked):
                self.check_request_capacity(state, ref, "outcome63")
                _, proof = self.walk(state)
                self.assertEqual(proof["heard"]["source"], ("10" if buffered else "14").zfill(width))
                self.assertEqual(proof["rest64"]["pause"], "13".zfill(width))
                self.assertNotIn("pending_input", proof["outcome63"])
                if state is asked:
                    question = self.written(asked, "15".zfill(width), 21922, 21922)
                    self.assertEqual(proof["asked"]["prompt"], question.prompt)
                    self.assertEqual(proof["asked"]["step"], question.step)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), (False, True), (False, True)), 2))
