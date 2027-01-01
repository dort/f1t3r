"""Recover Hear or an open Ask at 55 from the same peek as five sealed turns."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_input55 as intake)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause54 import Pause54Fixture, Reads as Original, evidence as pause_evidence


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, queued, journal, question, change):
    """Compare the original input with the journal at Hear, Ask or Start."""
    if queued:
        writer, event = "resume55", "input55"
        saved = ["held53", event, "query-send"]
        events = [["Buffered", event, 21370], ["Recorded", "owner53", 21370], ["Ask", "local54", 21400],
                  ["Pause", "pause54", 21400], ["Hear", writer, 21422]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume55", atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed55", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event55"
        rows.append(("Event55", event, "query-send", atom(change)))
    return writer, event


def evidence(args, queued, question, restored, view, proof, logs):
    """Compare the two input paths with the original commands. Recovery sees none of the logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(args, queued, "local54", 21370, prior, proof, *logs, atom=atom)
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live55", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard55", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, queued, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step55", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open55", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
    else:
        rows.append(("HearOnly55", "21422", event, atom(change)))
    return rows, ("Ask" if question else "Hear", *verdict, writer)


class Input55Fixture(Pause54Fixture):
    model = intake.MODEL
    pages = Reads

    def walk(self, state, *, at=21422, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21448
            return reads(commands)

        return reads, intake.recover(RUN, batch, [], capacity=capacity)

    def restored55(self, rested, writer="roll"):
        restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], writer, 21400, "Restored")
        event = ["Event", ["Number", 55], writer, "query-send"]
        return self.apply(restored, "agent", event, "event55", 21422, "Hear"), model_flat.pack(restored[1])

    def pauses54(self):
        for client, previous in self.pauses():
            helper = self.helper53(previous, client)[0]
            for done in self.delivery53(helper)[2:]:
                yield client, self.finish53(done)[1]

    def examples54(self):
        _, previous = self.examples()
        helper = self.helper53(previous, B)[0]
        return [self.finish53(done)[1] for done in self.delivery53(helper)[2:]]


class Input55Tests(Input55Fixture):
    def test_east_inputs_and_three_independent_logs(self):
        self.compare_histories(A)

    def test_west_inputs_and_three_independent_logs(self):
        self.compare_histories(B)

    def compare_histories(self, client):
        cases, controls, seen = [], [], set()
        for history in self.histories51():
            for args in self.histories53(*history):
                self.compare_inputs(*args, client, 1 - history[-1], cases, controls, seen)
        # Five surviving histories at 53 with three unbuffered paths
        # each, plus two paths where Buffer 55 displaced the history.
        self.assertEqual((len(seen), len(controls)), (17, 23_346))
        for phase, count in (("Hear", 1152), ("Ask", 768)):
            arrivals = product(("Delivered", "NoArrival"), repeat=3)
            self.assertEqual(Counter(v[1:4] for _, v in cases if v[0] == phase), dict.fromkeys(arrivals, count))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(32):
                group = cases[part::32] + controls[part::32]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Hear=9216, Ask=6144, withheld=len(controls)))

    def compare_inputs(self, resumed, previous, prefix, logs49, exchange51, logs51, client, encoding,
                       cases, controls, seen):
        script, prior, *_, earlier, _ = prefix[0]
        helper, ref, answer, target = self.helper53(previous, client, encoding)
        handlers, row, *logs53 = self.logs49(routed.ROUTES[client], ref, answer, target)
        args = prefix, resumed, exchange51, ref, handlers, answer, row, target
        for done in self.delivery53(helper)[2:]:
            _, pause = self.finish53(done)
            queued = bool(pause[2])
            heard, opened = self.after_pause54(pause, client)[:2]
            question = self.written(opened, "ask55", 21422, 21422)
            paths = [(heard, None, []), (opened, question, [])]
            if not queued:
                rollback, store = self.restored55(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput55"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 24, [20, "ask45", "s45"]])
                self.assertEqual(view[:13], self.view(pause, ["RoutePause54"], 21422))
                self.assertEqual(view[13], self.view(state, ["RouteOpening"], 21422)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", prior), ("outcome51", earlier), ("outcome53", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertNotIn("pending_input", item)
                self.assertEqual(proof["rest54"]["confirmed"], 21370 if queued else None)
                self.assertEqual(proof["rest54"]["step"], "local54" if queued or resumed else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if queued else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21422, number=55, source=expected.full[2][1],
                        step="ask55", asked=21422, assignment=expected.fields[:3], recipe=expected.fields[3],
                        context=expected.full, prompt=expected.prompt))
                reference = args, queued, expected, restored
                for logs in product(logs49, logs51, logs53):
                    cases.append(evidence(*reference, view, proof, logs))
                a, b, c = logs49[1], logs51[1], logs53[1]
                for logs in ((a * 2, b, c), (a, b * 2, c), (a, b, c * 2), (b, a, c), (a, c, b), (c, b, a)):
                    controls.append((evidence(*reference, view, proof, logs)[0], None))

                # Replay one example of every fact layout and tool state
                # in an empty process, then break every premise separately.
                rows, _ = cases[-1]
                layout = tuple(row[0] for row in rows), bool(restored)
                if layout not in seen:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=intake.recover, height=21422)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                    controls.extend(broken_relay_evidence(rows))

                # Internally valid changes need the original commands.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other55", 21422, "Ask")
                elif queued:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other55", 21422, "Hear")
                elif restored:
                    other = self.restored55(pause, "other55")[0]
                else:
                    event = ["Event", ["Number", 55], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other55", 21422, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                controls.append((evidence(*reference, moved.views[0], rebuilt, (a, b, c))[0], None))

    def test_first_input_survives_every_gap_through_outcome_25_and_fallback(self):
        races = 0
        for client, pause in self.pauses54():
            heard, opened = self.after_pause54(pause, client)[:2]
            for initial in (heard, opened):
                later = []
                asked = initial
                if initial is heard:
                    asked = self.apply(heard, "agent", ["Step"], "ask55", 21443, "Ask")
                    later.append(asked)
                claim = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, claim, "s55", 21448, "ModelStarted")
                target = [*start(asked)[1:], "s55"]
                report = ["ReportModel", *target, ["NoReply"]]
                answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s55")[0]]
                later.extend([won, self.apply(won, client, report, "report55", 21448, "ModelReported"),
                              self.apply(won, client, answer, "note55", 21448, "Note")])
                races += self.check_gaps(initial, later)
            if not pause[2]:
                restored, _ = self.restored55(pause)
                ordinary = self.apply(restored, "agent", ["Step"], "ask55", 21443, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event55", "ask55"])
                self.assertEqual(self.view(ordinary, ["RouteInput55"], 21448), [])
                races += self.check_gaps(restored, [ordinary])
        self.assertEqual(races, 10_080)

    def check_gaps(self, initial, later):
        reads, expected = self.walk(initial)
        for state in later:
            for gap in range(1, 22):
                with self.subTest(gap=gap, head=state[4][0], asked="asked" in expected):
                    moved, proof = self.walk(initial, later=state, gap=gap)
                    commands = deepcopy(reads.commands)
                    if gap < 3:
                        commands[3][2] = state[4][0]
                    self.assertEqual(moved.commands, commands)
                    self.assertEqual(moved.views[0], reads.views[0])
                    self.assertEqual(proof.keys(), expected.keys())
                    for key in ("heard", "asked", "rest54", "outcome53", "rest52", "outcome51",
                                "rest", "outcome", "prior_rest", "result"):
                        self.assertEqual(proof.get(key), expected.get(key))
                    for key in KEYS:
                        self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
        return 21 * len(later)

    def test_runner_only_and_rollback_keeps_the_original_store_change_at_hear(self):
        for client, pause in self.pauses54():
            heard, opened, *later = self.after_pause54(pause, client)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput55"], 21427), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput55"], "read", 21422),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RoutePause54"], 21422), [])
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, "outcome", "outcome51", "outcome53", "prior_rest",
                                              "rest", "rest52", "rest54", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput55", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
            if not pause[2]:
                restored, store = self.restored55(pause)
                _, historical = self.walk(restored)
                self.assertEqual(historical["heard"].pop("restored"), store)
                self.assertEqual(historical, self.walk(heard)[1])
                ordinary = self.apply(restored, "agent", ["Step"], "ask55", 21422, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event55", "ask55"])
                self.assertEqual(self.view(ordinary, ["RouteInput55"], 21422), [])

    def test_oldest_seal_checks_helper_at_47_even_after_rollback(self):
        caught = 0
        for client, pause in self.pauses54():
            if pause[2] or not pause[7] or pause[7][2][1] != "send47":
                continue
            for state in (*self.after_pause54(pause, client)[:2], self.restored55(pause)[0]):
                self.assertTrue(self.view(state, ["RouteInput55"], 21422))
                short = self.view(state, ["RouteOpening"], 21422)
                self.assertTrue(short)
                changed = deepcopy(state)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteOpening"], 21422), short)
                self.assertEqual(self.view(changed, ["RouteInput55"], 21422), [])
                with self.assertRaises(ValueError):
                    self.walk(changed)
                caught += 1
        self.assertEqual(caught, 6)

    def test_missing_private_records_can_suspend_both_input_paths(self):
        paths = [(5, p) for p in range(20, 25)] + [(5, "routes", p) for p in range(20, 25)]
        paths += [(5, "sends", p) for p in range(20, 24)] + [(9, p) for p in range(17, 22)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53)]
        direct, queued = self.examples54()
        states = [*self.after_pause54(direct, A)[:2], *self.after_pause54(queued, B)[:2], self.restored55(direct)[0]]
        for state, path in product(states, paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteInput55"], "read", 21422))

    def test_same_height_is_possible_but_an_opening_before_the_pause_is_not(self):
        # Either Resume 53 or Buffer 55 kept the height of Pause 54.
        for pause in self.examples54():
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume55"
            else:
                command, writer = ["Event", ["Number", 55], pause[1][1], "query-send"], "event55"
            heard = self.apply(pause, "agent", command, writer, 21400, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask55", 21400, "Ask")
            self.assertEqual(self.walk(asked, at=21400)[1]["asked"]["asked"], 21400)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21422))
            self.assertEqual(self.view(early, ["RouteInput55"], 21422), [])

    def test_worker_rejects_mixed_inputs_overlaps_and_writers(self):
        direct, queued = self.examples54()
        event, opened = self.after_pause54(direct, A)[:2]
        resume, asked = self.after_pause54(queued, B)[:2]
        restored, _ = self.restored55(direct)
        for state, path, value in (
            (event, (0, 1, 0), 21421), (event, (1, 1, 2), 23), (event, (4, 1, 2), 24),
            (event, (5, 1, 2), 22), (event, (8, 1, 2), 23), (event, (9, 1, 2), 21),
            (event, (12, 0, 1, 2), 22), (event, (3,), []), (event, (2, 2, 1, 2), 21423),
            (event, (13, 0, 2, 1, 1), 55.0), (event, (13, 0, 3, 1, 1, 3), "pause52"),
            (opened, (13, 3, 0, 1), 21399 + model_clients.WINDOW), (opened, (13, 3, 0, 2), [A, "s55", 21422]),
            (opened, (13, 3, 2, 1, 1), 53), (opened, (13, 3, 2, 2, 2, 2), "owner53"),
            (resume, (13, 2), []), (resume, (13, 1, 1), "event55"), (resume, (2, 1, 1, 1), "event55"),
            (resume, (2, 2, 2, 1), "different"),
            *((resume, path, []) for path in ((3,), (6, 1), (6, 2), (7,), (10, 1), (10, 2), (11,),
                                              (12, 2, 1), (12, 2, 2), (12, 3))),
            *((resume, (13, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (13, 2, 1, 4, 2), 21399), (asked, (13, 2, 1, 4, 2), True),
            (asked, (13, 2, 1, 5, 1), "ask53"), (asked, (13, 2, 1, 5, 2), 21421),
            (asked, (13, 3), []), (asked, (13, 4), [["Restored", asked[1]]]),
            (restored, (13, 4, 0, 1, 1), "pause54"), (restored, (13, 4, 0, 1, 2), []),
            *((event, (13, 1, 1), writer) for writer in ("send47", "input53", "resume53", "local54", "peek-21422")),
            *((asked, (13, 2, 1, 4, 1), writer) for writer in ("", "input55", "send47", "owner53", "ask55", "peek-21443")),
        ):
            def edit(command, reply):
                if command == ["RouteInput55"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_every_read_required_and_eighth_request_must_fit(self):
        direct, queued = self.examples54()
        for pause in (direct, queued):
            opened = self.after_pause54(pause, B)[1]
            depths = []
            _, proof = self.walk(opened, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            size = len(bytes.fromhex(proof["outcome53"]["request_body"]))
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(opened, capacity=limit)
            self.assertEqual(self.walk(opened, capacity=size)[1], proof)
        for stop in range(22):
            reads = Reads(opened, 21422)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                intake.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_head_cannot_regress_or_jump_past_the_next_outcome(self):
        _, queued = self.examples54()
        heard, _, _, _, later = self.after_pause54(queued, B)
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (23 if name == "RouteHistory" else 24, 26):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(heard, later=later, edit=edit)

    def test_guard_both_private_projections_from_the_same_peek(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteInput55"]]', (('actor == "runner"', 'actor == "owner"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeInput55(", (
                ("routeInput!(", "routeOpening!("), ("journal, index, height", "journal, index, 0"),
                ("journal.nth(2).nth(5)", "facts.nth(2)"), ("journal.nth(2).nth(2)", "height"),
                ("[], journal.nth(1)", "[], []"), ("slice(0, 4)", "slice(0, 5)"),
                ("routePause54!(", "routePause52!("), ("before.nth(0)", "[]"), ("before.nth(1)", "[]"),
                ("seal != view.nth(4)", "false"), ("time.nth(1)", "height"), ("prior ++", "[] ++"),
                ("request, evidence, attempt, extra", "request, [], attempt, extra"),
                ("request, evidence, attempt, extra", "request, evidence, attempt, []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_rendered_join_against_the_separate_rest_and_input(self):
        tracker = Trackers(self.source)
        begin = tracker.tokens.index("routeInput55", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)
        tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + 3] == ["match", "prior", "{"])
        branch = tracker.action()
        checked = 0
        for client, pause in self.pauses54():
            prior = self.view(pause, ["RoutePause54"], 21422)
            paths = list(self.after_pause54(pause, client)[:2])
            if not pause[2]:
                paths.append(self.restored55(pause)[0])
            for state in paths:
                view = self.view(state, ["RouteInput"], 21422)
                facts, request, evidence, attempt, _, *extra = view
                env = dict(view=view, facts=facts, request=request, evidence=evidence,
                           attempt=attempt, extra=extra, prior=prior, time=[None, 21422])
                expected = self.view(state, ["RouteInput55"], 21422)
                self.assertTrue(expected)
                self.assertEqual(tracker.evaluate(branch, env), expected)
                self.assertEqual(tracker.evaluate(branch, dict(env, prior=prior[:-1])), [])
                different = deepcopy(prior)
                different[0][0][0][3] = "different"
                self.assertEqual(tracker.evaluate(branch, dict(env, prior=different)), [])
                if prior[2][2]:
                    self.assertEqual(tracker.evaluate(branch, dict(env, time=[None, 21399])), [])
                checked += 1
        self.assertEqual(checked, 160)

    def test_first_read_after_start_55_needs_the_same_five_seals(self):
        # Comparison only. Undo the grant privately using the preceding
        # Route and debit. The public input read must stay empty at Start.
        caught = 0
        for client, pause in self.pauses54():
            _, opened, won, *_ = self.after_pause54(pause, client)
            expected = self.view(opened, ["RouteInput55"], 21427)
            self.assertEqual(self.view(won, ["RouteInput55"], 21427), [])
            short = self.view(won, ["RouteReservation"], 21427)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[13][2])
            self.assertEqual(short[5][0][0], "s55")
            self.assertEqual(short[5][1][4], [expected[13][1][1], 1, 2, ["ask55", "s55"], []])
            projected = self.before_start(won, at=21427)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput55"], 21427), expected)
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21427), short)
                self.assertEqual(self.view(self.before_start(changed, at=21427), ["RouteInput55"], 21427), [])
                caught += 1
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput55"], 21427), [])
        self.assertEqual(caught, 2)

    def test_targeted_reuse_of_a_displaced_resume_writer_leaves_the_prompt_unchanged(self):
        # Alter only the read evidence. A real deploy ID cannot be reused.
        # With no new Buffer, the earlier Resume still exposes the collision.
        history = next(self.histories51())
        _, replay = self.histories53(*history)
        resumed, previous, prefix, logs49, exchange51, logs51 = replay
        self.assertTrue(resumed)
        cases = []
        for client in (A, B):
            helper, ref, answer, target = self.helper53(previous, client)
            handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            args = prefix, resumed, exchange51, ref, handlers, answer, row, target
            direct, queued = (self.finish53(done)[1] for done in self.delivery53(helper)[2:])
            self.assertEqual(direct[7][1][4][1], "resume53")
            event = self.after_pause54(direct, client)[0]
            event[2][1] = "resume53"
            with self.assertRaises(ValueError):
                self.walk(event)
            heard, opened = self.after_pause54(queued, client)[:2]
            question = self.written(opened, "ask55", 21422, 21422)
            for state, expected in ((heard, None), (opened, question)):
                reads, proof = self.walk(state)
                self.assertEqual(proof["outcome53"]["buffer"], ["Unknown"])
                changed = deepcopy(state)
                self.assertEqual(changed[7][1][4][1], "resume55")
                changed[7][1][4][1] = "resume53"
                moved, rebuilt = self.walk(changed)
                self.assertNotEqual(rebuilt["heard"], proof["heard"])
                self.assertEqual(dict(rebuilt, heard=proof["heard"]), proof)
                for log in (empty, delivered):
                    logs = logs49[1], logs51[1], log
                    cases.append(evidence(args, True, expected, [], reads.views[0], proof, logs))
                    rows, _ = evidence(args, True, expected, [], moved.views[0], rebuilt, logs)
                    cases.append((rows, None))
        self.assertEqual(len(cases), 16)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Hear=4, Ask=4, withheld=8))
