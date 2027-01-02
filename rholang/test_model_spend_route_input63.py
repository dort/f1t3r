"""First runner observation of input 63 without a receipt for Pause 62."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_clients, model_flat, model_spend_route as routed, model_spend_route_input63 as intake
from .model_repair_race import CAPACITY
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause62 import Pause62Fixture, Reads as Original, evidence as pause_evidence
from .test_model_spend_route_result61 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send61 import requests


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change):
    """Compare the original input with the surviving journal after Hear or Ask."""
    if buffered:
        writer, event = "resume63", "input63"
        saved = ["held61", event, "query-send"]
        events = [["Buffered", event, 21770], ["Recorded", "owner61", 21770], ["Ask", "local62", 21800],
                  ["Pause", "pause62", 21800], ["Hear", writer, 21822]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume63", atom(saved), atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed63", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event63"
        rows.append(("Event63", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs):
    """Only MM2 sees the input submission, earlier writers and seven independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local62", 21770, prior, proof, logs,
                                   atom=atom, destination="DestinationAfter63")
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live63", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard63", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step63", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open63", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
        return rows, (*verdict, "Ask", writer, question.step)
    rows.append(("HearOnly63", "21822", event, atom(change)))
    return rows, (*verdict, "Hear", writer, "Empty")


class Input63Fixture(Pause62Fixture):
    model = intake.MODEL
    pages = Reads
    recovery = staticmethod(intake.recover)
    observed, later_at = 21822, 21848

    def restored63(self, pause, writer="roll"):
        restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], writer, 21800, "Restored")
        event = ["Event", ["Number", 63], writer, "query-send"]
        return self.apply(restored, "agent", event, "event63", 21822, "Hear"), model_flat.pack(restored[1])


class Input63Tests(Input63Fixture):
    def test_event_through_outcome_29(self):
        self.check_gaps(buffered=False, opened=False)

    def test_resume_through_outcome_29(self):
        self.check_gaps(buffered=True, opened=False)

    def test_step_after_event_through_outcome_29(self):
        self.check_gaps(buffered=False, opened=True)

    def test_step_after_resume_through_outcome_29(self):
        self.check_gaps(buffered=True, opened=True)

    def check_gaps(self, *, buffered, opened):
        schedules = replays = 0
        for client, pause in self.pauses62():
            if bool(pause[2]) != buffered:
                continue
            heard, asked = self.after_pause62(pause, client)[:2]
            changes = []
            initial = asked if opened else heard
            if not opened:
                # The last interruption follows the read at 21842.
                asked = self.apply(heard, "agent", ["Step"], "ask63", 21843, "Ask")
                changes.append(asked)
            won = self.apply(asked, client, tagged(start(asked), routed.ROUTES[client]), "s63", 21848, "ModelStarted")
            target = [*start(asked)[1:], "s63"]
            report = ["ReportModel", *target, ["NoReply"]]
            answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s63")[0]]
            changes.extend([won, self.apply(won, client, report, "report63", 21848, "ModelReported"),
                            self.apply(won, client, answer, "note63", 21848, "Note")])
            count, runs = self.replay_gaps(initial, changes, heads=(28, 29))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (32_256 if opened else 43_008, 21_504))

    def test_restored_hear_survives_each_gap_after_a_plain_step(self):
        schedules = replays = 0
        for _, pause in self.pauses62():
            if pause[2]:
                continue
            heard, store = self.restored63(pause)
            self.assertEqual(self.walk(heard)[1]["heard"]["restored"], store)
            ordinary = self.apply(heard, "agent", ["Step"], "ask63", 21843, "Ask")
            self.assertEqual(ordinary[2], ["Question", "event63", "ask63"])
            self.assertEqual(self.view(ordinary, ["RouteInput63"], 21848), [])
            count, runs = self.replay_gaps(heard, [ordinary], heads=(28,))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (10_752, 10_752))

    def test_rendered_hear_ask_and_private_pause_share_a_snapshot(self):
        counts = self.check_rendered_input(63, 21822, 21800, self.pauses62(), self.after_pause62, self.restored63)
        # Only two direct histories still carry send47. Each has
        # Hear, Ask and Hear after rollback as substitution controls.
        self.assertEqual(counts, (2560, 2 * 3))

    def test_guard_the_joint_peek_and_each_journal_choice(self):
        self.check_intake_guards(63)

    def test_timeouts_heads_and_capacity(self):
        ref, direct, queued = self.examples62()
        for pause in (direct, queued):
            heard, opened, *_, later = self.after_pause62(pause, B)
            for state in (heard, opened):
                self.check_heads(state, later, head=28)
                self.check_timeouts(state)
                self.check_request_capacity(state, ref, "outcome61")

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
            distinct = 9 * 8 * 5
            self.assertEqual(counts, dict(Delivered=64 * distinct, NoArrival=64 * distinct,
                                          withheld=mutations + 28 * 29 + 3 * distinct))

        # Count the single-field changes and omissions once per journal layout.
        mutations = 0

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.input_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        def key(verdict):
            return (*verdict[:7], *verdict[-3:])

        outcomes, layouts, withheld = self.compare_at61(client53, client55, scenarios, key, verify)
        arrivals = product(("Delivered", "NoArrival"), repeat=7)
        paths = {("Hear", "event63", "Empty"): 288, ("Hear", "resume63", "Empty"): 144,
                 ("Ask", "event63", "ask63"): 144, ("Ask", "resume63", "ask63"): 144}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        # Event, Event after rollback and Ask per surviving journal.
        # Buffer 63 displaces them all with Resume and its Ask.
        self.assertEqual(layouts, 9 * 3 + 2)
        self.assertEqual(withheld, mutations + 28 * layouts + 3 * 720)

    def input_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper61(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = [*DESTINATIONS, "DestinationAfter63"]
        for done in self.delivery61(helper)[2:]:
            _, pause = self.finish61(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause62(pause, client)[:2]
            question = self.written(opened, "ask63", 21822, 21822)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored63(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput63"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 28, [20, "ask45", "s45"]])
                self.assertEqual(view[:29], self.view(pause, ["RoutePause62"], 21822))
                self.assertEqual(view[29], self.view(state, ["RouteOpening"], 21822)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(proof["rest62"]["confirmed"], 21770 if buffered else None)
                self.assertEqual(proof["rest62"]["step"], "local62" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21822, number=63, source=expected.full[2][1],
                        step="ask63", asked=21822, assignment=expected.fields[:3], recipe=expected.fields[3],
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
                                                   recover=intake.recover, height=21822)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                for i, (facts, action) in enumerate(self.destination_logs(
                        make, complete, full, blank, names, challenge=challenge)):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler61", destination) else r for r in rows], None, False

                # A different, internally consistent input or Step needs
                # independent submission evidence to distinguish it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other63", 21822, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other63", 21822, "Hear")
                elif restored:
                    other = self.restored63(pause, "other63")[0]
                else:
                    event = ["Event", ["Number", 63], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other63", 21822, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(submissions, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None, False

    def test_missing_private_records_can_suspend_each_input(self):
        _, direct, queued = self.examples62()
        self.check_missing_records(["RouteInput63"], *self.after_pause62(direct, A)[:2],
                                   *self.after_pause62(queued, B)[:2], self.restored63(direct)[0],
                                   extra=((5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23),
                                          (5, 28), (5, "routes", 28), (5, "sends", 27), (9, 24),
                                          (8, ("note59", "send59")), (8, ("note61", "send61"))))

    def test_submitted_resume_identifies_a_writer_change_even_with_the_same_prompt(self):
        cases = []
        for helper, submissions, full in self.submissions61():
            direct, queued = (self.finish61(done)[1] for done in self.delivery61(helper)[2:])
            event = self.after_pause62(direct, A)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 63], direct[1][1], "query-send"],
                                 "event63", 21821, "Hear")
            self.assertEqual(earlier, event)  # Event leaves no timestamp.
            if submissions[1]:
                self.assertEqual(event[7][1][4][1], "resume61")
                event[2][1] = "resume61"
                with self.assertRaises(ValueError):
                    self.walk(event)

            heard, asked = self.after_pause62(queued, A)[:2]
            question = self.written(asked, "ask63", 21822, 21822)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state)
                self.assertIsNone(proof["rest60"]["step"])
                self.assertEqual(proof["outcome61"]["buffer"], ["Unknown"])
                trials = [(reads, proof)]
                # Change only the recovered Resume. The same source,
                # twelve requests and any open prompt survive each edit.
                for field, value in ((1, "local60"), (1, "resume61"), (1, "other63"), (2, 21821)):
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
                            self.assertNotIn("PendingAtRest62", {r[0] for r in rows})
                            for kind in ("DestinationAfter62", "DestinationAt62", "DestinationSend61"):
                                cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter63" else r
                                               for r in rows], None))
        self.assertEqual(len(cases), 256)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=224))

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.examples62()[1:]:
            heard, opened, *later = self.after_pause62(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput63"], 21827), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput63"], "read", 21822),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52",
                                              "rest54", "rest56", "rest58", "rest60", "rest62", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput63", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause62"], 21822), [])
                if pause[2]:
                    self.assertEqual(proof["rest62"]["job"], pause[2])
                    self.assertEqual(proof["rest62"]["events"], state[7][1][:4])
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
            if not pause[2]:
                restored, store = self.restored63(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask63", 21822, "Ask")
                self.assertEqual(fallback[2], ["Question", "event63", "ask63"])
                self.assertEqual(self.view(fallback, ["RouteInput63"], 21822), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_splicing_another_input_or_shorter_read_stops_before_paging(self):
        _, direct, queued = self.examples62()
        for event, resume in zip(self.after_pause62(direct, A)[:2], self.after_pause62(queued, B)[:2], strict=True):
            a, b = (self.view(state, ["RouteInput63"], 21822) for state in (event, resume))
            self.assertEqual(a[:2], b[:2])  # The same seals can precede different inputs.
            for state, original, other in ((event, a, b), (resume, b, a)):
                for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteOpening"], 21822),
                              [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                    def splice(command, reply):
                        self.assertEqual(command, ["RouteInput63"])
                        reply["details"][1] = wrong

                    with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                        self.walk(state, edit=splice)

    def test_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.examples62()[1:]:
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume63"
            else:
                command, writer = ["Event", ["Number", 63], pause[1][1], "query-send"], "event63"
            heard = self.apply(pause, "agent", command, writer, 21800, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask63", 21800, "Ask")
            self.assertEqual(self.walk(asked, at=21800)[1]["asked"]["asked"], 21800)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21822))
            self.assertEqual(self.view(early, ["RouteInput63"], 21822), [])

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.examples62()
        event, opened = self.after_pause62(direct, A)[:2]
        resume, asked = self.after_pause62(queued, B)[:2]
        restored, _ = self.restored63(direct)
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (22,), (26,), (28, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (event, (0, 1, 0), 21821), (event, (0, 1, 2), 29), (event, (28, 0, 1, 2), 22),
            *((event, (i, 1, 2), 28 - i // 4 - 1) for i in range(1, 28) if i % 4 < 2),
            *((event, (i, 0, 0, 3), "other") for i in range(1, 26, 4)),
            (event, (3,), []), (event, (2, 2, 1, 2), 21823),
            (event, (29, 0, 2, 1, 1), 63.0), (event, (29, 0, 3, 1, 1, 3), "pause60"),
            (opened, (29, 3, 0, 1), 21799 + model_clients.WINDOW), (opened, (29, 3, 0, 2), [A, "s63", 21822]),
            (opened, (29, 3, 2, 1, 1), 61), (opened, (29, 3, 2, 2, 2, 2), "owner61"),
            (resume, (29, 2), []), (resume, (29, 1, 1), "event63"), (resume, (2, 1, 1, 1), "event63"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (29, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (29, 2, 1, 4, 2), 21799), (asked, (29, 2, 1, 4, 2), True),
            (asked, (29, 2, 1, 5, 1), "ask61"), (asked, (29, 2, 1, 5, 2), 21821),
            (asked, (29, 3), []), (asked, (29, 4), [["Restored", asked[1]]]),
            (restored, (29, 4, 0, 1, 1), "pause62"), (restored, (29, 4, 0, 1, 2), []),
            *((event, (29, 1, 1), writer) for writer in ("send47", "input61", "resume61", "local62", "peek-21822")),
            *((asked, (29, 2, 1, 4, 1), writer) for writer in
              ("", "input63", "send47", "note61", "owner61", "ask63", "peek-21843")),
        ):
            def edit(command, reply):
                if command == ["RouteInput63"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_first_read_after_start63_needs_all_nine_seals_and_the_prior_debit(self):
        # Restore the old Route and debit on a private copy only. A
        # public input peek can no longer explain a spent grant.
        checked = caught = 0
        for client, pause in self.pauses62():
            _, opened, won, *_ = self.after_pause62(pause, client)
            expected = self.view(opened, ["RouteInput63"], 21827)
            self.assertEqual(self.view(won, ["RouteInput63"], 21827), [])
            short = self.view(won, ["RouteReservation"], 21827)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[29][2])
            self.assertEqual(short[5][0][0], "s63")
            self.assertEqual(short[5][1][4], [expected[29][1][1], 1, 2, ["ask63", "s63"], []])
            projected = self.before_start(won, at=21827)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput63"], 21827), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput63"], 21827), [])
            checked += 1
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21827), short)
                self.assertEqual(self.view(self.before_start(changed, at=21827), ["RouteInput63"], 21827), [])
                caught += 1
        self.assertEqual((checked, caught), (1024, 2))

    def test_rollback_is_visible_only_in_the_live_input_and_its_submission(self):
        cases = []
        for helper, submissions, full in self.submissions61():
            direct = self.finish61(self.delivery61(helper)[2])[1]
            event, opened = self.after_pause62(direct, A)[:2]
            restored, store = self.restored63(direct)
            question = self.written(opened, "ask63", 21822, 21822)
            original, rolled, asked = (self.walk(state) for state in (event, restored, opened))
            # Event uses the same writer in two alternative histories.
            # The nine seals, request source and all prior requests agree.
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
        for previous in self.examples60()[1:]:
            old = self.after_pause60(previous, A)[1]
            helper, _, _, target = self.helper61(previous, A)
            for done in self.delivery61(helper)[2:]:
                pause = self.finish61(done)[1]
                states = list(self.after_pause62(pause, B)[:2])
                if not pause[2]:
                    states.append(self.restored63(pause)[0])
                for state in states:
                    _, proof = self.walk(state)
                    self.assertNotIn("pending_input", proof["outcome61"])
                    self.assertNotIn("grant", proof)
                    for peer in (A, B):
                        stale = tagged(start(old), routed.ROUTES[peer])
                        self.apply(state, peer, stale, "again", 21848, "Ignored")
                    self.apply(state, "helper", ["Start", target[2]], "duplicate", 21848, "Ignored")
                    if pause[2]:
                        job = proof["rest62"]["job"]
                        self.assertEqual(job, pause[2])
                        self.apply(state, "agent", ["Resume", job[1]], "repeat", 21848, "Ignored")
