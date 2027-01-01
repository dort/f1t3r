"""First observation at Hear or an open Ask after three sealed turns."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_opening as opening)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_archive import ArchiveFixture, Reads as Original, evidence as archive_evidence
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = opening.MODEL


def evidence(script, ref, body, accepted, buffered, cursor, question, restored, view, proof, handlers, arrival, log):
    """Keep the original input, Step, expanded prompt and both logs outside recovery."""
    atom = atoms()
    *archive, (facts, (_, source), journal, attempt, extra) = view
    rows, previous = archive_evidence(script, ref, body, accepted, buffered, "local50", cursor,
                                      archive, proof, handlers, arrival, log, atom=atom)
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live51", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard51", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    who, event = input_rows(rows, atom, buffered, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step51", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open51", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
    else:
        rows.append(("HearOnly51", "21253", event, atom(change)))
    return rows, ("Ask" if question else "Hear", *previous, who)


def input_rows(rows, atom, buffered, journal, question, change):
    """Compare the original Event or Resume with the journal before or after Start."""
    if buffered:
        who, event = "resume51", "input51"
        saved = ["held49", event, "query-send"]
        events = [["Buffered", event, 21209], ["Recorded", "owner49", 21210], ["Ask", "local50", 21232],
                  ["Pause", "pause50", 21233], ["Hear", who, 21253]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.append(("Resume51", atom(["Buffered", saved, []]), event, who, atom([saved, events, []])))
        if journal:
            rows.append(("Resumed51", journal[1][4][1], atom(journal)))
    else:
        who = event = "event51"
        rows.append(("Event51", event, "query-send", atom(change)))
    return who, event


class OpeningFixture(ArchiveFixture):
    model = opening.MODEL
    pages = Reads

    def walk(self, state, *, at=21253, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21278
            return reads(commands)

        return reads, opening.recover(RUN, batch, [], capacity=capacity)

    def restored51(self, rested):
        restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], "rollback", 21253, "Restored")
        heard = self.apply(restored, "agent", ["Event", ["Number", 51], "rollback", "query-send"],
                           "event51", 21253, "Hear")
        return heard, model_flat.pack(restored[1])

    def before_start(self, won, *, at=21258):
        facts, store, job, decisions, index, slots, marker = won[:7]
        saved, claim, _, seal = issue(self.model, won, "runner", ["RouteGrant"], "read", at)[3][1]
        self.assertEqual((saved, claim[0], marker), (index[2]["Route"], "Unreported", []))
        _, (_, event, step), _, through, _, recipe = job
        _, (_, _, _, old, (_, (_, _, _, (_, debit)))) = seal
        prior = [*index[:2], dict(index[2], Route=old), debit]
        witness = ["ModelAsk", step, through - model_clients.WINDOW, ["Request", event],
                   store[1], ["At", facts[4][1]]]
        return [facts, store, [*job[:4], [], recipe], decisions, prior, slots, witness, *won[7:]]


class OpeningTests(OpeningFixture):
    def test_original_inputs_six_requests_and_any_open_prompt(self):
        cases, controls = [], []
        prefix = self.first_three()
        for peer, encoding, writer in product((A, B), (0, 1), ("event47", "resume47", "alternate47")):
            for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                for client in (A, B):
                    self.compare_openings(script, opened, client, 1 - encoding, cases, controls)
        self.assertEqual((len(cases), len(controls)), (480, 672))
        swap = {"East1": "West1", "West1": "East1"}
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
            controls.append(([tuple(swap.get(x, x) for x in row) for row in rows], None))
        self.assertEqual(len(controls), 118_704)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(12):
                group = cases[part::12] + controls[part::12]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Hear=288, Ask=192, withheld=len(controls)))

    def compare_openings(self, script, opened, client, encoding, cases, controls):
        _, ref, body, (_, _, _, helper) = self.results49(opened, client, encoding)
        accepted, choices = self.deliveries49(helper)
        handlers, arrival, empty, delivered = self.logs49(routed.ROUTES[client], ref, body, accepted)
        for buffered, done in zip((False, True), choices[1::2], strict=True):
            asked = self.apply(done, "agent", ["Step"], "local50", 21232, "Ask")
            command = ["Answer", ["Number", 50], ["Rests"]]
            kind, rested, effect, page = issue(self.model, asked, "helper", command, "pause50", 21233)
            self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
            cursor = model_flat.pack(page)[0]
            heard, open51 = self.after_pause50(rested, client)[:2]
            question = self.written(open51, "ask51", 21253, 21253)
            paths = [(heard, None, []), (open51, question, [])]
            if not buffered:
                rollback, store = self.restored51(rested)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=opening.recover, height=21253)
                view = reads.views[0]
                self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteOpening"]))
                self.assertEqual(view[:5], self.view(rested, ["RouteArchive"], 21253))
                self.assertEqual(view[5], self.view(state, ["RouteIntake"], 21253)[1])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                item = proof["outcome"]
                self.assertEqual(item["request_body"], ref.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertNotIn("pending_input", item)
                self.assertEqual(proof["prior_rest"]["events"], ["Unknown"] if buffered else script.events)
                self.assertEqual(item["buffer"], ["Unknown"] if buffered else view[3])
                self.assertEqual(proof["rest"]["confirmed"], 21210 if buffered else None)
                self.assertEqual(proof["rest"]["step"], "local50" if buffered or script.job else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21253, number=51, source=expected.full[2][1],
                        step="ask51", asked=21253, assignment=expected.fields[:3], recipe=expected.fields[3],
                        context=expected.full, prompt=expected.prompt))
                args = script, ref, body, accepted, buffered, cursor, expected, restored
                for log in (empty, delivered):
                    cases.append(evidence(*args, view, proof, handlers, arrival, log))
                for wrong in (delivered * 2, [[*accepted[:-1], "send47"]]):
                    controls.append((evidence(*args, view, proof, handlers, arrival, wrong)[0], None))
                if expected:
                    changed = dict(proof, asked=dict(proof["asked"], prompt=expected.prompt + " "))
                    controls.append((evidence(*args, view, changed, handlers, arrival, delivered)[0], None))
                if buffered:
                    alternate = self.apply(rested, "agent", ["Resume", rested[2][1]], "other51", 21253, "Hear")
                    if expected:
                        alternate = self.apply(alternate, "agent", ["Step"], "ask51", 21253, "Ask")
                    other, rebuilt = self.walk(alternate)
                    self.assertEqual(rebuilt.get("asked"), proof.get("asked"))
                    self.assertEqual(rebuilt["outcome"], item)
                    controls.append((evidence(*args, other.views[0], rebuilt, handlers, arrival, delivered)[0], None))

    def test_first_observation_survives_all_later_writes_in_every_gap(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(done)
                heard, opened = self.after_pause50(rested, client)[:2]
                for initial in (heard, opened):
                    reads, expected = self.walk(initial)
                    # Leave room for all 21 gaps, including when B must
                    # wait for the preference window on the later Ask.
                    later = []
                    asked = initial
                    if initial is heard:
                        asked = self.apply(heard, "agent", ["Step"], "ask51", 21273, "Ask")
                        later.append(asked)
                    grant = tagged(start(asked), routed.ROUTES[client])
                    won = self.apply(asked, client, grant, "s51", 21278, "ModelStarted")
                    claim = [*start(asked)[1:], "s51"]
                    report = ["ReportModel", *claim, ["NoReply"]]
                    answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s51")[0]]
                    later.extend([won, self.apply(won, client, report, "report51", 21278, "ModelReported"),
                                  self.apply(won, client, answer, "note51", 21278, "Note")])
                    for state in later:
                        for gap in range(1, 22):
                            with self.subTest(resumed=resumed, queued=queued, buffered=bool(rested[2]),
                                              client=client, asked=initial is opened, gap=gap, head=state[4][0]):
                                moved, proof = self.walk(initial, later=state, gap=gap)
                                commands = deepcopy(reads.commands)
                                if gap < 3:
                                    commands[3][2] = state[4][0]
                                self.assertEqual(moved.commands, commands)
                                self.assertEqual(moved.views[0], reads.views[0])
                                for key in ("rest", "prior_rest", "result", "outcome", "heard", "asked"):
                                    self.assertEqual(proof.get(key), expected.get(key))
                                for key in KEYS:
                                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_before_start_and_ordinary_question_after_rollback(self):
        for done in self.confirmed49():
            _, rested = self.finish49(done)
            heard, asked, *later = self.after_pause50(rested, B)
            for state in (rested, *later):
                self.assertEqual(self.view(state, ["RouteOpening"], 21258), [])
            for state in (heard, asked):
                original = deepcopy(state)
                for role in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteOpening"], "read", 21253),
                                     ("Ignored", state, ["Quiet"], []))
                depths = []
                reads, proof = self.walk(state, edit=lambda _, reply: depths.append(levels(reply)))
                self.assertEqual(depths[0], 17)
                self.assertEqual(state, original)
                self.assertEqual(set(proof), {*KEYS, "outcome", "prior_rest", "rest", "heard"} |
                                 ({"asked"} if state is asked else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteOpening", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
            if not rested[2]:
                restored, store = self.restored51(rested)
                _, historical = self.walk(restored)
                self.assertEqual(historical["heard"].pop("restored"), store)
                self.assertEqual(historical, self.walk(heard)[1])
                ordinary = self.apply(restored, "agent", ["Step"], "ask51", 21253, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event51", "ask51"])
                self.assertEqual(self.view(ordinary, ["RouteOpening"], 21253), [])

    def test_old_helper_and_missing_records(self):
        for client in (A, B):
            _, rested = self.finish49(self.confirmed49(True, False, client)[0])
            for state in self.after_pause50(rested, client)[:2]:
                short = self.view(state, ["RouteIntake"], 21253)
                self.assertTrue(self.view(state, ["RouteOpening"], 21253))
                changed = deepcopy(state)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteIntake"], 21253), short)
                self.assertEqual(self.view(changed, ["RouteOpening"], 21253), [])
                for path in ((5, 20), (5, 21), (5, 22), (5, "routes", 20), (5, "routes", 21), (5, "routes", 22),
                             (5, "sends", 20), (5, "sends", 21), (8, ("note45", "send45")), (8, ("note47", "send47")),
                             (8, ("note49", "send49")), (9, 17), (9, 18), (9, 19)):
                    broken = deepcopy(state)
                    data = broken
                    for key in path[:-1]:
                        data = data[key]
                    del data[path[-1]]
                    with self.subTest(path=path):
                        self.assertIsNone(issue(self.model, broken, "runner", ["RouteOpening"], "peek", 21253))

    def test_same_height_and_the_last_surviving_pause(self):
        for done in self.confirmed49():
            _, rested = self.finish49(done)
            if rested[2]:
                command, writer = ["Resume", rested[2][1]], "resume51"
            else:
                command, writer = ["Event", ["Number", 51], rested[1][1], "query-send"], "event51"
            heard = self.apply(rested, "agent", command, writer, 21233, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask51", 21233, "Ask")
            self.assertEqual(self.walk(asked, at=21233)[1]["asked"]["asked"], 21233)
            # Change both the Ask and assignment. For Resume also
            # change the last journal row to agree with the earlier Ask.
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if rested[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21253))
            self.assertEqual(self.view(early, ["RouteOpening"], 21253), [])

    def test_worker_rejects_mixed_seals_journals_and_openings(self):
        direct, queued = (self.finish49(done)[1] for done in self.confirmed49())
        event, opened = self.after_pause50(direct, A)[:2]
        resume, asked = self.after_pause50(queued, B)[:2]
        restored, _ = self.restored51(direct)
        for state, path, value in (
            (event, (0, 1, 0), 21252), (event, (1, 1, 2), 21), (event, (4, 0, 1, 2), 22),
            (event, (3,), []), (event, (2, 2, 1, 2), 21254), (event, (5, 0, 2, 1, 1), 51.0),
            (event, (5, 0, 3, 1, 1, 3), "pause48"), (opened, (5, 3, 0, 1), 21232 + model_clients.WINDOW),
            (opened, (5, 3, 0, 2), [A, "s51", 21253]), (opened, (5, 3, 2, 1, 1), 49),
            (opened, (5, 3, 2, 2, 2, 2), "owner49"), (resume, (5, 2), []), (resume, (5, 1, 1), "event51"),
            (resume, (2, 2, 0, 2), 21208), (resume, (2, 2, 2, 1), "different"),
            (resume, (4, 3), []), (resume, (5, 2, 1, 1, 2), 21211), (resume, (5, 2, 1, 2, 1), "different"),
            (resume, (5, 2, 1, 3, 2), 21234), (resume, (5, 2, 1, 4, 2), 21232),
            (asked, (5, 2, 1, 4, 1), "ask51"), (asked, (5, 2, 1, 4, 2), True),
            (asked, (5, 2, 1, 5, 1), "ask49"), (asked, (5, 2, 1, 5, 2), 21252),
            (asked, (5, 3), []), (asked, (5, 4), [["Restored", asked[1]]]),
            (restored, (5, 4, 0, 1, 1), "pause50"), (restored, (5, 4, 0, 1, 2), []),
            *((event, (5, 1, 1), writer) for writer in ("s45", "input49", "resume49", "local50", "peek-21253")),
            *((asked, (5, 2, 1, 4, 1), writer) for writer in ("", "input51", "send47", "owner49", "peek-21274")),
        ):
            def edit(command, reply):
                if command == ["RouteOpening"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_stop_at_each_timeout_and_at_the_sixth_request_limit(self):
        _, ref, _, (_, _, _, helper) = self.results49(self.opening(), B)
        _, rested = self.finish49(self.deliveries49(helper)[1][-1])
        state = self.after_pause50(rested, B)[1]
        for stop in range(22):
            reads = Reads(state, 21253)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                opening.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(state, capacity=limit)
        self.assertEqual(self.walk(state, capacity=size)[1]["outcome"]["request_body"], ref.request["payload"].hex())

    def test_guard_the_joint_peek_and_both_projections(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteOpening"]]', (('actor == "runner"', 'actor == "owner"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeOpening(", (
                ("routeInput!(", "routeIntake!("), ("journal, index, height", "journal, index, 0"),
                ("journal.nth(2).nth(5)", "facts.nth(2)"), ("journal.nth(2).nth(2)", "height"),
                ("[], journal.nth(1)", "[], []"), ("slice(0, 4)", "slice(0, 5)"),
                ("routeArchive!(", "routeClosed!("), ("before.nth(0)", "[]"), ("before.nth(1)", "[]"),
                ("seal != view.nth(4)", "false"), ("time.nth(1)", "height"), ("prior ++", "[] ++"),
                ("request, evidence, attempt, extra", "request, [], attempt, extra"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_the_first_start_at_51_leaves_for_a_later_reader(self):
        # Compare private copies only. Once Start wins, a second public
        # peek cannot go back to the open question.
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(done)
                _, asked, won, *_ = self.after_pause50(rested, client)
                expected = self.view(asked, ["RouteOpening"], 21258)
                saved, claim, trail, prior = self.view(won, ["RouteWinner"], 21258)
                self.assertEqual((prior, trail), (expected[:4], expected[5][2]))
                self.assertEqual(self.view(won, ["RouteOpening"], 21258), [])
                if resumed and not queued and not rested[2]:
                    changed = deepcopy(won)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteWinner"], 21258), [saved, claim, trail, prior])
                    self.assertEqual(self.view(self.before_start(changed), ["RouteOpening"], 21258), [])
                projected = self.before_start(won)
                self.assertEqual(projected, asked)
                self.assertEqual(self.view(projected, ["RouteOpening"], 21258), expected)
                for field in (2, 3):
                    incomplete = deepcopy(projected)
                    incomplete[4][field] = won[4][field]
                    self.assertEqual(self.view(incomplete, ["RouteOpening"], 21258), [])
