"""First runner observation at input 59 with no earlier Pause receipt."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_clients, model_flat, model_spend_route as routed, model_spend_route_input59 as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause58 import Pause58Fixture, Reads as Original, evidence as pause_evidence


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change):
    """Compare the original input with the surviving journal after Hear or Ask."""
    if buffered:
        writer, event = "resume59", "input59"
        saved = ["held57", event, "query-send"]
        events = [["Buffered", event, 21570], ["Recorded", "owner57", 21570], ["Ask", "local58", 21600],
                  ["Pause", "pause58", 21600], ["Hear", writer, 21622]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume59", atom(saved), atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed59", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event59"
        rows.append(("Event59", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs):
    """Only MM2 sees the input submission, earlier writers and five independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local58", 21570, prior, proof, logs, atom=atom)
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live59", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard59", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step59", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open59", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
        return rows, (*verdict, "Ask", writer, question.step)
    rows.append(("HearOnly59", "21622", event, atom(change)))
    return rows, (*verdict, "Hear", writer, "Empty")


class Input59Fixture(Pause58Fixture):
    model = intake.MODEL
    pages = Reads
    recovery = staticmethod(intake.recover)
    observed, later_at = 21622, 21648

    def restored59(self, pause, writer="roll"):
        restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], writer, 21600, "Restored")
        event = ["Event", ["Number", 59], writer, "query-send"]
        return self.apply(restored, "agent", event, "event59", 21622, "Hear"), model_flat.pack(restored[1])


class Input59Tests(Input59Fixture):
    def test_first_input_survives_every_gap_through_outcome_27_and_fallback(self):
        races = replays = 0
        for client, pause in self.pauses58():
            heard, opened = self.after_pause58(pause, client)[:2]
            for initial in (heard, opened):
                # The final gap begins after a read at 21642.
                changes = []
                asked = initial
                if initial is heard:
                    asked = self.apply(heard, "agent", ["Step"], "ask59", 21643, "Ask")
                    changes.append(asked)
                claim = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, claim, "s59", 21648, "ModelStarted")
                target = [*start(asked)[1:], "s59"]
                report = ["ReportModel", *target, ["NoReply"]]
                answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s59")[0]]
                changes.extend([won, self.apply(won, client, report, "report59", 21648, "ModelReported"),
                                self.apply(won, client, answer, "note59", 21648, "Note")])
                count, runs = self.replay_gaps(initial, changes)
                races += count
                replays += runs
            if not pause[2]:
                restored, _ = self.restored59(pause)
                ordinary = self.apply(restored, "agent", ["Step"], "ask59", 21643, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event59", "ask59"])
                self.assertEqual(self.view(ordinary, ["RouteInput59"], 21648), [])
                count, runs = self.replay_gaps(restored, [ordinary], heads=(26,))
                races += count
                replays += runs
        self.assertEqual((races, replays), (40_320, 24_192))

    def test_timeouts_and_tenth_request_capacity(self):
        ref, direct, queued = self.samples()
        self.check_timeouts_and_capacity((ref, self.after_pause58(direct, A)[1], self.after_pause58(queued, B)[1]))

    def test_no_regression_or_jump_beyond_outcome_27(self):
        _, direct, queued = self.samples()
        for pause in (direct, queued):
            heard, opened, *_, later = self.after_pause58(pause, B)
            for state in (heard, opened):
                self.check_heads(state, later)

    def test_east55_after_east53(self):
        self.compare_histories(A, A)

    def test_east55_after_west53(self):
        self.compare_histories(B, A)

    def test_west55_after_east53(self):
        self.compare_histories(A, B)

    def test_west55_after_west53(self):
        self.compare_histories(B, B)

    def compare_histories(self, client53, client55):
        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_inputs, lambda v: (*v[:5], *v[-3:]), histories=self.prior_examples())
        arrivals = product(("Delivered", "NoArrival"), repeat=5)
        paths = {("Hear", "event59", "Empty"): 256, ("Hear", "resume59", "Empty"): 128,
                 ("Ask", "event59", "ask59"): 128, ("Ask", "resume59", "ask59"): 128}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        self.assertEqual(layouts, 23)
        # Omit each fact, alter each argument and swap or duplicate logs per layout.
        # Change either handler count and substitute a writer for each recovery.
        self.assertEqual(withheld, 21_379 + 15 * layouts + 3 * 640)

    def compare_inputs(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for winner in (A, B):
                yield from self.input_cases(rested, commands, cuts, winner, encoding, seen)

    def input_cases(self, previous, commands, logs, client, encoding, seen):
        script, first, *_, second, _ = commands[0][0][0]
        helper, ref, answer, target = self.helper57(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = ["Destination51", "DestinationAfter53", "DestinationAfter55",
                 "DestinationResult57", "DestinationAfter59"]
        for done in self.delivery57(helper)[2:]:
            _, pause = self.finish57(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause58(pause, client)[:2]
            question = self.written(opened, "ask59", 21622, 21622)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored59(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput59"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 26, [20, "ask45", "s45"]])
                self.assertEqual(view[:21], self.view(pause, ["RoutePause58"], 21622))
                self.assertEqual(view[21], self.view(state, ["RouteOpening"], 21622)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][3]),
                                     ("outcome55", commands[2]), ("outcome57", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(proof["rest58"]["confirmed"], 21570 if buffered else None)
                self.assertEqual(proof["rest58"]["step"], "local58" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21622, number=59, source=expected.full[2][1],
                        step="ask59", asked=21622, assignment=expected.fields[:3], recipe=expected.fields[3],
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
                                                   recover=intake.recover, height=21622)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                yield from self.destination_logs(make, complete, full, blank, names, challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler57", destination) else r for r in rows], None

                # A different, internally consistent input or Step needs
                # independent submission evidence to distinguish it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other59", 21622, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other59", 21622, "Hear")
                elif restored:
                    other = self.restored59(pause, "other59")[0]
                else:
                    event = ["Event", ["Number", 59], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other59", 21622, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(submissions, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None

    def test_rendered_hear_ask_and_private_pause_share_a_snapshot(self):
        counts = self.check_rendered_input(59, 21622, 21600, self.pauses58(), self.after_pause58, self.restored59)
        self.assertEqual(counts, (640, 6))

    def test_guard_the_joint_peek_and_each_journal_choice(self):
        self.check_intake_guards(59)

    def test_missing_private_records_can_suspend_each_input(self):
        _, direct, queued = self.samples()
        self.check_missing_records(["RouteInput59"], *self.after_pause58(direct, A)[:2],
                                   *self.after_pause58(queued, B)[:2], self.restored59(direct)[0])

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.samples()[1:]:
            heard, opened, *later = self.after_pause58(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput59"], 21627), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput59"], "read", 21622),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56", "rest58",
                                              "outcome", "outcome51", "outcome53", "outcome55", "outcome57", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput59", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause58"], 21622), [])
                if pause[2]:
                    self.assertEqual(proof["rest58"]["job"], pause[2])
                    self.assertEqual(proof["rest58"]["events"], state[7][1][:4])
                    for key in ("result", "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
            if not pause[2]:
                restored, store = self.restored59(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask59", 21622, "Ask")
                self.assertEqual(fallback[2], ["Question", "event59", "ask59"])
                self.assertEqual(self.view(fallback, ["RouteInput59"], 21622), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_splicing_another_input_or_shorter_read_stops_before_paging(self):
        _, direct, queued = self.samples()
        for event, resume in zip(self.after_pause58(direct, A)[:2], self.after_pause58(queued, B)[:2], strict=True):
            a, b = (self.view(state, ["RouteInput59"], 21622) for state in (event, resume))
            self.assertEqual(a[:2], b[:2])  # The same seals can precede different inputs.
            for state, original, other in ((event, a, b), (resume, b, a)):
                for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteOpening"], 21622),
                              [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                    def splice(command, reply):
                        self.assertEqual(command, ["RouteInput59"])
                        reply["details"][1] = wrong

                    with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                        self.walk(state, edit=splice)

    def test_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.samples()[1:]:
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume59"
            else:
                command, writer = ["Event", ["Number", 59], pause[1][1], "query-send"], "event59"
            heard = self.apply(pause, "agent", command, writer, 21600, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask59", 21600, "Ask")
            self.assertEqual(self.walk(asked, at=21600)[1]["asked"]["asked"], 21600)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21622))
            self.assertEqual(self.view(early, ["RouteInput59"], 21622), [])

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.samples()
        event, opened = self.after_pause58(direct, A)[:2]
        resume, asked = self.after_pause58(queued, B)[:2]
        restored, _ = self.restored59(direct)
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (20, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (event, (0, 1, 0), 21621), (event, (0, 1, 2), 27), (event, (20, 0, 1, 2), 22),
            *((event, (i, 1, 2), 26 - i // 4 - 1) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17)),
            *((event, (i, 0, 0, 3), "other") for i in (1, 5, 9, 13, 17)),
            (event, (3,), []), (event, (2, 2, 1, 2), 21623),
            (event, (21, 0, 2, 1, 1), 59.0), (event, (21, 0, 3, 1, 1, 3), "pause56"),
            (opened, (21, 3, 0, 1), 21599 + model_clients.WINDOW), (opened, (21, 3, 0, 2), [A, "s59", 21622]),
            (opened, (21, 3, 2, 1, 1), 57), (opened, (21, 3, 2, 2, 2, 2), "owner57"),
            (resume, (21, 2), []), (resume, (21, 1, 1), "event59"), (resume, (2, 1, 1, 1), "event59"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (21, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (21, 2, 1, 4, 2), 21599), (asked, (21, 2, 1, 4, 2), True),
            (asked, (21, 2, 1, 5, 1), "ask57"), (asked, (21, 2, 1, 5, 2), 21621),
            (asked, (21, 3), []), (asked, (21, 4), [["Restored", asked[1]]]),
            (restored, (21, 4, 0, 1, 1), "pause58"), (restored, (21, 4, 0, 1, 2), []),
            *((event, (21, 1, 1), writer) for writer in ("send47", "input57", "resume57", "local58", "peek-21622")),
            *((asked, (21, 2, 1, 4, 1), writer) for writer in
              ("", "input59", "send47", "note57", "owner57", "ask59", "peek-21643")),
        ):
            def edit(command, reply):
                if command == ["RouteInput59"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_displaced_writers_can_replace_resume_without_changing_the_prompt(self):
        cases = []
        for client53, client55, client57 in product((A, B), repeat=3):
            prefix = next(self.histories55(client53, next(self.histories51())))
            _, (pause, commands, logs) = self.histories57(*prefix, client55, 0)
            self.assertTrue(pause[2])
            helper, ref, answer, target = self.helper57(pause, client57)
            handlers, row, empty, delivered = self.logs49(routed.ROUTES[client57], ref, answer, target)
            submissions = commands, True, ref, handlers, answer, row, target
            direct, queued = (self.finish57(done)[1] for done in self.delivery57(helper)[2:])

            # No Event height survives. The older journal still belongs to 57.
            event = self.after_pause58(direct, client57)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 59], direct[1][1], "query-send"],
                                 "event59", 21621, "Hear")
            self.assertEqual(earlier, event)
            self.assertEqual(event[7][1][4][1], "resume57")
            event[2][1] = "resume57"
            with self.assertRaises(ValueError):
                self.walk(event)

            heard, opened = self.after_pause58(queued, client57)[:2]
            question = self.written(opened, "ask59", 21622, 21622)
            for state, step in ((heard, None), (opened, question)):
                reads, proof = self.walk(state)
                self.assertEqual(proof["outcome57"]["buffer"], ["Unknown"])
                self.assertIsNone(proof["rest56"]["step"])
                trials = [(reads, proof)]
                # These are substitutions in a read, not new deploys with reused IDs.
                for field, value in ((1, "local56"), (1, "resume57"), (1, "other59"), (2, 21621)):
                    changed = deepcopy(state)
                    changed[7][1][4][field] = value
                    moved, rebuilt = self.walk(changed)
                    self.assertNotEqual(rebuilt["heard"], proof["heard"])
                    self.assertEqual(dict(rebuilt, heard=proof["heard"]), proof)
                    trials.append((moved, rebuilt))
                for log in (empty, delivered):
                    cuts = tuple(pair[1] for pair in logs) + (log,)
                    for index, (seen, recovered) in enumerate(trials):
                        rows, verdict = evidence(submissions, True, step, [], seen.views[0], recovered, cuts)
                        cases.append((rows, None if index else verdict))
                        if not index:
                            self.assertNotIn("PendingAtRest58", {r[0] for r in rows})
                            for kind in ("DestinationAfter58", "DestinationAt58", "DestinationSend57"):
                                cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter59" else r
                                               for r in rows], None))
        self.assertEqual(len(cases), 256)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=224))

    def test_first_read_after_start59_needs_all_seven_seals_and_the_prior_debit(self):
        # Restore the old Route and debit on a private copy only. A
        # public input peek can no longer explain a spent grant.
        checked = caught = 0
        for client, pause in self.pauses58():
            _, opened, won, *_ = self.after_pause58(pause, client)
            expected = self.view(opened, ["RouteInput59"], 21627)
            self.assertEqual(self.view(won, ["RouteInput59"], 21627), [])
            short = self.view(won, ["RouteReservation"], 21627)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[21][2])
            self.assertEqual(short[5][0][0], "s59")
            self.assertEqual(short[5][1][4], [expected[21][1][1], 1, 2, ["ask59", "s59"], []])
            projected = self.before_start(won, at=21627)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput59"], 21627), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput59"], 21627), [])
            checked += 1
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21627), short)
                self.assertEqual(self.view(self.before_start(changed, at=21627), ["RouteInput59"], 21627), [])
                caught += 1
        self.assertEqual((checked, caught), (256, 2))
