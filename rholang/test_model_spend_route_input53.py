"""First runner read after input 53, including an older Pause and an intervening rollback."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_input53 as intake)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause52 import Pause52Fixture, Reads as Original, evidence as pause_evidence


class Reads(Original):
    model = intake.MODEL


def evidence(prefix, queued, question, restored, view, proof, log49, current, received, log51):
    """Only the comparison gets the original commands, prompt and independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(*prefix, queued, "local52", 21280, prior, proof, log49, current, received,
                                   log51, atom=atom)
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live53", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard53", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    who, event = input_rows(rows, atom, queued, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step53", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open53", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
    else:
        rows.append(("HearOnly53", "21321", event, atom(change)))
    return rows, ("Ask" if question else "Hear", *verdict, who)


def input_rows(rows, atom, queued, journal, question, change):
    """Check the same submitted input before or after the first debit."""
    if queued:
        who, event = "resume53", "input53"
        saved = ["held51", event, "query-send"]
        events = [["Buffered", event, 21280], ["Recorded", "owner51", 21280], ["Ask", "local52", 21300],
                  ["Pause", "pause52", 21300], ["Hear", who, 21321]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume53", atom(["Buffered", saved, []]), event, who, atom([saved, events, []])),
            ("Resumed53", journal[1][4][1], atom(journal)),
        ])
    else:
        who = event = "event53"
        rows.append(("Event53", event, "query-send", atom(change)))
    return who, event


class Input53Fixture(Pause52Fixture):
    model = intake.MODEL
    pages = Reads

    def walk(self, state, *, at=21321, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21346
            return reads(commands)

        return reads, intake.recover(RUN, batch, [], capacity=capacity)

    def restored53(self, rested):
        restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", 21300, "Restored")
        heard = self.apply(restored, "agent", ["Event", ["Number", 53], "roll", "query-send"], "event53", 21321, "Hear")
        return heard, model_flat.pack(restored[1])

    def pauses(self):
        for resumed, buffered, client in product((False, True), (False, True), (A, B)):
            for _, _, _, helper in self.before_pause52(resumed, buffered, client):
                for done in self.delivery51(helper, 21280)[2:4]:
                    yield client, self.finish51(done)[1]

    def examples(self):
        _, (_, _, _, helper) = self.before_pause52(True, True, B)
        return [self.finish51(done)[1] for done in self.delivery51(helper, 21280)[2:4]]

    def histories53(self, script, prior, body, accepted, logs, rested, asked, client, encoding):
        """Yield each Pause with the original submissions and independent logs."""
        handlers, arrival, *logs49 = logs
        _, ref, phases = self.outcomes51(asked, client, encoding)
        helper = phases[-1]
        answer = model_body.reports("s51")[encoding]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]
        current, received, *logs51 = self.logs49(routed.ROUTES[client], ref, answer, target)
        previous = model_flat.pack(rested[0][3][1])[0]
        args = script, prior, body, accepted, bool(rested[2]), previous, handlers, arrival, ref, answer
        for queued, done in zip((False, True), self.delivery51(helper, 21280)[2:4], strict=True):
            _, pause = self.finish51(done)
            cursor = model_flat.pack(pause[0][3][1])[0]
            prefix = args, target, cursor
            yield queued, pause, prefix, logs49, (current, received), logs51


class Input53Tests(Input53Fixture):
    def test_original_input_seven_requests_optional_prompt_and_both_destinations(self):
        cases, controls = [], []
        for args in self.histories51():
            self.compare_inputs(*args, cases, controls)
        self.assertEqual((len(cases), len(controls)), (3840, 3840))
        seen = set()
        for rows, verdict in cases:
            # The fact names are identical for Event with and without rollback.
            restored = any(row[0] == "Event53" and row[-1] != "Empty" for row in rows)
            signature = tuple(row[0] for row in rows), verdict, restored
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(24):
                group = cases[part::24] + controls[part::24]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Hear=2304, Ask=1536, withheld=len(controls)))

    def compare_inputs(self, script, prior, body, accepted, logs, rested, asked, client, encoding, cases, controls):
        args = script, prior, body, accepted, logs, rested, asked, client, encoding
        for queued, pause, prefix, logs49, (current, received), logs51 in self.histories53(*args):
            *_, ref, _ = prefix[0]
            empty49, delivered49 = logs49
            empty51, delivered51 = logs51
            heard, opened = self.after_pause52(pause, client)[:2]
            question = self.written(opened, "ask53", 21321, 21321)
            paths = [(heard, None, []), (opened, question, [])]
            if not queued:
                rollback, store = self.restored53(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=intake.recover, height=21321)
                view = reads.views[0]
                self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteInput53"]))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 23, [20, "ask45", "s45"]])
                self.assertEqual(view[:9], self.view(pause, ["RoutePause52"], 21321))
                self.assertEqual(view[9], self.view(state, ["RouteOpening"], 21321)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, original in (("outcome", prior), ("outcome51", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], original.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertNotIn("pending_input", item)
                self.assertEqual(proof["rest52"]["confirmed"], 21280 if queued else None)
                self.assertEqual(proof["rest52"]["step"], "local52" if queued or rested[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if queued else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21321, number=53, source=expected.full[2][1],
                        step="ask53", asked=21321, assignment=expected.fields[:3], recipe=expected.fields[3],
                        context=expected.full, prompt=expected.prompt))
                reference = prefix, queued, expected, restored
                for old, new in product((empty49, delivered49), (empty51, delivered51)):
                    cases.append(evidence(*reference, view, proof, old, current, received, new))
                for old, new in ((delivered49 * 2, delivered51), (delivered49, delivered51 * 2),
                                 (delivered51, delivered49)):
                    controls.append((evidence(*reference, view, proof, old, current, received, new)[0], None))
                # A consistent alternate history passes local validation. Only
                # the original input, rollback or Step can expose the change.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other53", 21321, "Ask")
                elif queued:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other53", 21321, "Hear")
                else:
                    before = pause
                    if restored:
                        before = self.apply(pause, "owner", ["Rollback", pause[1][1]], "other53", 21300, "Restored")
                    command = ["Event", ["Number", 53], before[1][1], "query-send"]
                    other = self.apply(before, "agent", command, "event53" if restored else "other53", 21321, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                rows, _ = evidence(*reference, moved.views[0], rebuilt, delivered49, current, received, delivered51)
                controls.append((rows, None))

    def test_first_input_survives_every_gap_before_start_and_outcome_24(self):
        for client, pause in self.pauses():
            heard, opened = self.after_pause52(pause, client)[:2]
            for initial in (heard, opened):
                reads, expected = self.walk(initial)
                later = []
                asked = initial
                if initial is heard:
                    asked = self.apply(heard, "agent", ["Step"], "ask53", 21341, "Ask")
                    later.append(asked)
                claim = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, claim, "s53", 21346, "ModelStarted")
                target = [*start(asked)[1:], "s53"]
                report = ["ReportModel", *target, ["NoReply"]]
                answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s53")[0]]
                later.extend([won, self.apply(won, client, report, "report53", 21346, "ModelReported"),
                              self.apply(won, client, answer, "note53", 21346, "Note")])
                for state in later:
                    for gap in range(1, 22):
                        with self.subTest(client=client, asked=initial is opened, gap=gap, head=state[4][0]):
                            moved, proof = self.walk(initial, later=state, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = state[4][0]
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            self.assertEqual(proof.keys(), expected.keys())
                            for key in ("heard", "asked", "rest52", "outcome51", "rest", "outcome", "prior_rest", "result"):
                                self.assertEqual(proof.get(key), expected.get(key))
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_runner_only_and_restored_fallback_is_not_a_routed_question(self):
        for client, pause in self.pauses():
            heard, opened, *later = self.after_pause52(pause, client)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput53"], 21326), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput53"], "read", 21321),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RoutePause52"], 21321), [])
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, "outcome", "outcome51", "prior_rest", "rest", "rest52", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput53", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
            if not pause[2]:
                restored, store = self.restored53(pause)
                _, historical = self.walk(restored)
                self.assertEqual(historical["heard"].pop("restored"), store)
                self.assertEqual(historical, self.walk(heard)[1])
                ordinary = self.apply(restored, "agent", ["Step"], "ask53", 21321, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event53", "ask53"])
                self.assertEqual(self.view(ordinary, ["RouteInput53"], 21321), [])

    def test_first_hear_keeps_restored_when_the_fallback_step_wins_during_recovery(self):
        for _, pause in self.pauses():
            if pause[2]:
                continue
            heard, store = self.restored53(pause)
            reads, expected = self.walk(heard)
            ordinary = self.apply(heard, "agent", ["Step"], "ask53", 21346, "Ask")
            for gap in range(1, 22):
                moved, proof = self.walk(heard, later=ordinary, gap=gap)
                self.assertEqual(moved.commands, reads.commands)
                self.assertEqual(moved.views[0], reads.views[0])
                self.assertEqual(proof["heard"]["restored"], store)
                self.assertNotIn("asked", proof)
                self.assertNotIn("grant", proof)
                for key in ("heard", "rest52", "outcome51", "rest", "outcome", "prior_rest", "result"):
                    self.assertEqual(proof[key], expected[key])

    def test_fourth_seal_checks_the_old_helper_at_47_and_all_private_records(self):
        paths = [(5, p) for p in range(20, 24)] + [(5, "routes", p) for p in range(20, 24)]
        paths += [(5, "sends", p) for p in range(20, 23)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51)]
        for client in (A, B):
            _, _, _, helper = next(self.before_pause52(True, False, client))
            _, pause = self.finish51(self.delivery51(helper, 21280)[2])
            restored, _ = self.restored53(pause)
            for state in (*self.after_pause52(pause, client)[:2], restored):
                self.assertTrue(self.view(state, ["RouteInput53"], 21321))
                short = self.view(state, ["RouteOpening"], 21321)
                self.assertTrue(short)
                changed = deepcopy(state)
                self.assertEqual(changed[7][2][1], "send47")
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteOpening"], 21321), short)
                self.assertEqual(self.view(changed, ["RouteInput53"], 21321), [])
                with self.assertRaises(ValueError):
                    self.walk(changed)
                for path in paths:
                    missing = deepcopy(state)
                    data = missing
                    for key in path[:-1]:
                        data = data[key]
                    del data[path[-1]]
                    with self.subTest(path=path):
                        self.assertIsNone(issue(self.model, missing, "runner", ["RouteInput53"], "read", 21321))

    def test_same_height_is_possible_but_an_opening_before_the_pause_is_not(self):
        # Resume 51 or Buffer 53 preserved the time of Pause 52.
        for pause in self.examples():
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume53"
            else:
                command, writer = ["Event", ["Number", 53], pause[1][1], "query-send"], "event53"
            heard = self.apply(pause, "agent", command, writer, 21300, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask53", 21300, "Ask")
            self.assertEqual(self.walk(asked, at=21300)[1]["asked"]["asked"], 21300)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21321))
            self.assertEqual(self.view(early, ["RouteInput53"], 21321), [])

    def test_worker_rejects_mixed_inputs_overlaps_and_writers(self):
        direct, queued = self.examples()
        event, opened = self.after_pause52(direct, A)[:2]
        resume, asked = self.after_pause52(queued, B)[:2]
        restored, _ = self.restored53(direct)
        for state, path, value in (
            (event, (0, 1, 0), 21320), (event, (1, 1, 2), 22), (event, (4, 1, 2), 23),
            (event, (5, 1, 2), 21), (event, (8, 0, 1, 2), 22), (event, (3,), []),
            (event, (2, 2, 1, 2), 21322), (event, (9, 0, 2, 1, 1), 53.0),
            (event, (9, 0, 3, 1, 1, 3), "pause50"), (opened, (9, 3, 0, 1), 21299 + model_clients.WINDOW),
            (opened, (9, 3, 0, 2), [A, "s53", 21321]), (opened, (9, 3, 2, 1, 1), 51),
            (opened, (9, 3, 2, 2, 2, 2), "owner51"), (resume, (9, 2), []), (resume, (9, 1, 1), "event53"),
            (resume, (2, 1, 1, 1), "event53"), (resume, (2, 2, 2, 1), "different"),
            *((resume, path, []) for path in ((3,), (6, 1), (6, 2), (7,), (8, 2, 1), (8, 2, 2), (8, 3))),
            *((resume, (9, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (9, 2, 1, 4, 2), 21299), (asked, (9, 2, 1, 4, 2), True),
            (asked, (9, 2, 1, 5, 1), "ask51"), (asked, (9, 2, 1, 5, 2), 21320),
            (asked, (9, 3), []), (asked, (9, 4), [["Restored", asked[1]]]),
            (restored, (9, 4, 0, 1, 1), "pause52"), (restored, (9, 4, 0, 1, 2), []),
            *((event, (9, 1, 1), writer) for writer in ("send47", "input51", "resume51", "local52", "peek-21321")),
            *((asked, (9, 2, 1, 4, 1), writer) for writer in ("", "input53", "send47", "owner51", "ask53", "peek-21342")),
        ):
            def edit(command, reply):
                if command == ["RouteInput53"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_every_read_required_and_seventh_request_must_fit(self):
        direct, queued = self.examples()
        for pause in (direct, queued):
            opened = self.after_pause52(pause, B)[1]
            depths = []
            _, proof = self.walk(opened, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            size = len(bytes.fromhex(proof["outcome51"]["request_body"]))
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(opened, capacity=limit)
            self.assertEqual(self.walk(opened, capacity=size)[1], proof)
        for stop in range(22):
            reads = Reads(opened, 21321)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                intake.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_head_cannot_regress_or_jump_past_the_next_outcome(self):
        _, queued = self.examples()
        heard, _, _, _, later = self.after_pause52(queued, B)
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (22 if name == "RouteHistory" else 23, 25):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(heard, later=later, edit=edit)

    def test_guard_both_private_projections_from_the_same_peek(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteInput53"]]', (('actor == "runner"', 'actor == "owner"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeInput53(", (
                ("routeInput!(", "routeOpening!("), ("journal, index, height", "journal, index, 0"),
                ("journal.nth(2).nth(5)", "facts.nth(2)"), ("journal.nth(2).nth(2)", "height"),
                ("[], journal.nth(1)", "[], []"), ("slice(0, 4)", "slice(0, 5)"),
                ("routePause52!(", "routeArchive!("), ("before.nth(0)", "[]"), ("before.nth(1)", "[]"),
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

    def test_first_observation_after_start_53_needs_the_same_four_seals(self):
        # A model-only comparison. The live input reader is now empty.
        for client, pause in self.pauses():
            _, opened, won, *_ = self.after_pause52(pause, client)
            expected = self.view(opened, ["RouteInput53"], 21326)
            self.assertEqual(self.view(won, ["RouteInput53"], 21326), [])
            short = self.view(won, ["RouteReservation"], 21326)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[9][2])
            self.assertEqual(short[5][0][0], "s53")
            self.assertEqual(short[5][1][4], [expected[9][1][1], 1, 2, ["ask53", "s53"], []])
            projected = self.before_start(won, at=21326)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput53"], 21326), expected)
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21326), short)
                self.assertEqual(self.view(self.before_start(changed, at=21326), ["RouteInput53"], 21326), [])
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput53"], 21326), [])
