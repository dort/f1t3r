"""First runner observation at input 61 with no earlier Pause receipt."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_clients, model_flat, model_spend_route as routed, model_spend_route_input61 as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause60 import Pause60Fixture, Reads as Original, evidence as pause_evidence
from .test_model_spend_route_result59 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send59 import requests


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change):
    """Compare the original input with the surviving journal after Hear or Ask."""
    if buffered:
        writer, event = "resume61", "input61"
        saved = ["held59", event, "query-send"]
        events = [["Buffered", event, 21670], ["Recorded", "owner59", 21670], ["Ask", "local60", 21700],
                  ["Pause", "pause60", 21700], ["Hear", writer, 21722]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume61", atom(saved), atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed61", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event61"
        rows.append(("Event61", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs):
    """Only MM2 sees the input submission, earlier writers and six independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local60", 21670, prior, proof, logs,
                                   atom=atom, destination="DestinationAfter61")
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live61", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard61", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step61", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open61", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
        return rows, (*verdict, "Ask", writer, question.step)
    rows.append(("HearOnly61", "21722", event, atom(change)))
    return rows, (*verdict, "Hear", writer, "Empty")


class Input61Fixture(Pause60Fixture):
    model = intake.MODEL
    pages = Reads
    recovery = staticmethod(intake.recover)
    observed, later_at = 21722, 21748

    def restored61(self, pause, writer="roll"):
        restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], writer, 21700, "Restored")
        event = ["Event", ["Number", 61], writer, "query-send"]
        return self.apply(restored, "agent", event, "event61", 21722, "Hear"), model_flat.pack(restored[1])


class Input61Tests(Input61Fixture):
    def test_first_input_survives_every_gap_through_outcome_28_and_fallback(self):
        races = replays = 0
        for client, pause in self.pauses60():
            heard, opened = self.after_pause60(pause, client)[:2]
            for initial in (heard, opened):
                # The final gap begins after a read at 21742.
                changes = []
                asked = initial
                if initial is heard:
                    asked = self.apply(heard, "agent", ["Step"], "ask61", 21743, "Ask")
                    changes.append(asked)
                claim = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, claim, "s61", 21748, "ModelStarted")
                target = [*start(asked)[1:], "s61"]
                report = ["ReportModel", *target, ["NoReply"]]
                answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s61")[0]]
                changes.extend([won, self.apply(won, client, report, "report61", 21748, "ModelReported"),
                                self.apply(won, client, answer, "note61", 21748, "Note")])
                count, runs = self.replay_gaps(initial, changes, heads=(27, 28))
                races += count
                replays += runs
            if not pause[2]:
                restored, _ = self.restored61(pause)
                ordinary = self.apply(restored, "agent", ["Step"], "ask61", 21743, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event61", "ask61"])
                self.assertEqual(self.view(ordinary, ["RouteInput61"], 21748), [])
                count, runs = self.replay_gaps(restored, [ordinary], heads=(27,))
                races += count
                replays += runs
        self.assertEqual((races, replays), (80_640, 48_384))

    def test_timeouts_heads_and_capacity(self):
        ref, direct, queued = self.examples60()
        for pause in (direct, queued):
            heard, opened, *_, later = self.after_pause60(pause, B)
            for state in (heard, opened):
                self.check_heads(state, later, head=27)
                self.check_timeouts(state)
                self.check_request_capacity(state, ref, "outcome59")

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
            self.assertEqual(counts, dict(Delivered=40_960, NoArrival=40_960, withheld=33_108))

        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_inputs, lambda v: (*v[:6], *v[-3:]),
            histories=self.prior_examples(), verify=verify)
        arrivals = product(("Delivered", "NoArrival"), repeat=6)
        paths = {("Hear", "event61", "Empty"): 1024, ("Hear", "resume61", "Empty"): 512,
                 ("Ask", "event61", "ask61"): 512, ("Ask", "resume61", "ask61"): 512}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        # Each surviving history permits Event, Event after rollback and
        # a routed Ask. Buffer 61 collapses them to Resume and its Ask.
        self.assertEqual(layouts, 8 * 3 + 2)
        # Omit or alter each field, swap or double the destination logs,
        # then change each handler count and one writer per recovery.
        self.assertEqual(withheld, 28_722 + 21 * layouts + 3 * 2560)

    def compare_inputs(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                for history in self.histories59(rested, commands, cuts, who, encoding):
                    for winner in (A, B):
                        yield from self.input_cases(*history, winner, encoding, seen)

    def input_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands[0][0][0][0][0]
        helper, ref, answer, target = self.helper59(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = [*DESTINATIONS, "DestinationAfter61"]
        for done in self.delivery59(helper)[2:]:
            _, pause = self.finish59(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause60(pause, client)[:2]
            question = self.written(opened, "ask61", 21722, 21722)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored61(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput61"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 27, [20, "ask45", "s45"]])
                self.assertEqual(view[:25], self.view(pause, ["RoutePause60"], 21722))
                self.assertEqual(view[25], self.view(state, ["RouteOpening"], 21722)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(proof["rest60"]["confirmed"], 21670 if buffered else None)
                self.assertEqual(proof["rest60"]["step"], "local60" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21722, number=61, source=expected.full[2][1],
                        step="ask61", asked=21722, assignment=expected.fields[:3], recipe=expected.fields[3],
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
                                                   recover=intake.recover, height=21722)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                yield from self.destination_logs(make, complete, full, blank, names, challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler59", destination) else r for r in rows], None

                # A different, internally consistent input or Step needs
                # independent submission evidence to distinguish it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other61", 21722, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other61", 21722, "Hear")
                elif restored:
                    other = self.restored61(pause, "other61")[0]
                else:
                    event = ["Event", ["Number", 61], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other61", 21722, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(submissions, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None

    def test_rendered_hear_ask_and_private_pause_share_a_snapshot(self):
        counts = self.check_rendered_input(61, 21722, 21700, self.pauses60(), self.after_pause60, self.restored61)
        self.assertEqual(counts, (1280, 6))

    def test_guard_the_joint_peek_and_each_journal_choice(self):
        self.check_intake_guards(61)

    def test_missing_private_records_can_suspend_each_input(self):
        _, direct, queued = self.examples60()
        self.check_missing_records(["RouteInput61"], *self.after_pause60(direct, A)[:2],
                                   *self.after_pause60(queued, B)[:2], self.restored61(direct)[0],
                                   extra=((5, 27), (5, "routes", 27), (5, "sends", 26),
                                          (9, 23), (8, ("note59", "send59"))))

    def test_submitted_resume_identifies_a_writer_change_even_with_the_same_prompt(self):
        cases = []
        for helper, submissions, full in self.submissions59():
            direct, queued = (self.finish59(done)[1] for done in self.delivery59(helper)[2:])
            event = self.after_pause60(direct, A)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 61], direct[1][1], "query-send"],
                                 "event61", 21721, "Hear")
            self.assertEqual(earlier, event)  # Event leaves no timestamp.
            if submissions[1]:
                self.assertEqual(event[7][1][4][1], "resume59")
                event[2][1] = "resume59"
                with self.assertRaises(ValueError):
                    self.walk(event)

            heard, asked = self.after_pause60(queued, A)[:2]
            question = self.written(asked, "ask61", 21722, 21722)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state)
                self.assertIsNone(proof["rest58"]["step"])
                self.assertEqual(proof["outcome59"]["buffer"], ["Unknown"])
                trials = [(reads, proof)]
                # Change only the recovered Resume. The same source,
                # eleven requests and any open prompt survive each edit.
                for field, value in ((1, "local58"), (1, "resume59"), (1, "other61"), (2, 21721)):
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
                            self.assertNotIn("PendingAtRest60", {r[0] for r in rows})
                            for kind in ("DestinationAfter60", "DestinationAt60", "DestinationSend59"):
                                cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter61" else r
                                               for r in rows], None))
        self.assertEqual(len(cases), 256)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=224))

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.examples60()[1:]:
            heard, opened, *later = self.after_pause60(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput61"], 21727), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput61"], "read", 21722),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52",
                                              "rest54", "rest56", "rest58", "rest60", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput61", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause60"], 21722), [])
                if pause[2]:
                    self.assertEqual(proof["rest60"]["job"], pause[2])
                    self.assertEqual(proof["rest60"]["events"], state[7][1][:4])
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
            if not pause[2]:
                restored, store = self.restored61(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask61", 21722, "Ask")
                self.assertEqual(fallback[2], ["Question", "event61", "ask61"])
                self.assertEqual(self.view(fallback, ["RouteInput61"], 21722), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_splicing_another_input_or_shorter_read_stops_before_paging(self):
        _, direct, queued = self.examples60()
        for event, resume in zip(self.after_pause60(direct, A)[:2], self.after_pause60(queued, B)[:2], strict=True):
            a, b = (self.view(state, ["RouteInput61"], 21722) for state in (event, resume))
            self.assertEqual(a[:2], b[:2])  # The same seals can precede different inputs.
            for state, original, other in ((event, a, b), (resume, b, a)):
                for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteOpening"], 21722),
                              [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                    def splice(command, reply):
                        self.assertEqual(command, ["RouteInput61"])
                        reply["details"][1] = wrong

                    with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                        self.walk(state, edit=splice)

    def test_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.examples60()[1:]:
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume61"
            else:
                command, writer = ["Event", ["Number", 61], pause[1][1], "query-send"], "event61"
            heard = self.apply(pause, "agent", command, writer, 21700, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask61", 21700, "Ask")
            self.assertEqual(self.walk(asked, at=21700)[1]["asked"]["asked"], 21700)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21722))
            self.assertEqual(self.view(early, ["RouteInput61"], 21722), [])

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.examples60()
        event, opened = self.after_pause60(direct, A)[:2]
        resume, asked = self.after_pause60(queued, B)[:2]
        restored, _ = self.restored61(direct)
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (22,), (24, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (event, (0, 1, 0), 21721), (event, (0, 1, 2), 28), (event, (24, 0, 1, 2), 22),
            *((event, (i, 1, 2), 27 - i // 4 - 1) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17, 20, 21)),
            *((event, (i, 0, 0, 3), "other") for i in (1, 5, 9, 13, 17, 21)),
            (event, (3,), []), (event, (2, 2, 1, 2), 21723),
            (event, (25, 0, 2, 1, 1), 61.0), (event, (25, 0, 3, 1, 1, 3), "pause58"),
            (opened, (25, 3, 0, 1), 21699 + model_clients.WINDOW), (opened, (25, 3, 0, 2), [A, "s61", 21722]),
            (opened, (25, 3, 2, 1, 1), 59), (opened, (25, 3, 2, 2, 2, 2), "owner59"),
            (resume, (25, 2), []), (resume, (25, 1, 1), "event61"), (resume, (2, 1, 1, 1), "event61"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (25, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (25, 2, 1, 4, 2), 21699), (asked, (25, 2, 1, 4, 2), True),
            (asked, (25, 2, 1, 5, 1), "ask59"), (asked, (25, 2, 1, 5, 2), 21721),
            (asked, (25, 3), []), (asked, (25, 4), [["Restored", asked[1]]]),
            (restored, (25, 4, 0, 1, 1), "pause60"), (restored, (25, 4, 0, 1, 2), []),
            *((event, (25, 1, 1), writer) for writer in ("send47", "input59", "resume59", "local60", "peek-21722")),
            *((asked, (25, 2, 1, 4, 1), writer) for writer in
              ("", "input61", "send47", "note59", "owner59", "ask61", "peek-21743")),
        ):
            def edit(command, reply):
                if command == ["RouteInput61"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_first_read_after_start61_needs_all_eight_seals_and_the_prior_debit(self):
        # Restore the old Route and debit on a private copy only. A
        # public input peek can no longer explain a spent grant.
        checked = caught = 0
        for client, pause in self.pauses60():
            _, opened, won, *_ = self.after_pause60(pause, client)
            expected = self.view(opened, ["RouteInput61"], 21727)
            self.assertEqual(self.view(won, ["RouteInput61"], 21727), [])
            short = self.view(won, ["RouteReservation"], 21727)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[25][2])
            self.assertEqual(short[5][0][0], "s61")
            self.assertEqual(short[5][1][4], [expected[25][1][1], 1, 2, ["ask61", "s61"], []])
            projected = self.before_start(won, at=21727)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput61"], 21727), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput61"], 21727), [])
            checked += 1
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21727), short)
                self.assertEqual(self.view(self.before_start(changed, at=21727), ["RouteInput61"], 21727), [])
                caught += 1
        self.assertEqual((checked, caught), (512, 2))
