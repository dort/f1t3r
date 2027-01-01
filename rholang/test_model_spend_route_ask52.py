"""A first read at Step 52 must explain the delivery and three earlier turns."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_ask52 as ask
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
from .test_model_spend_route_send import Reads as Original, SendFixture, evidence as send_evidence


class Reads(Original):
    model = ask.MODEL


def evidence(args, queued, writer, view, proof, log49, current, received, log51):
    """Compare the original Step separately from both logs and all seven requests."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    delivery = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, (last, first, _, *writers) = send_evidence(
        *args, True, queued, delivery, proof, log49, current, received, log51, atom=atom, at_step=True)
    pending = ["held51", "input53", "query-send"] if queued else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step52", atom(pending), atom(expected), writer, "21300"),
        row("Peek52", head[0], number, job, events),
        row("Local52", local["observed"], local["number"], local["job"], local["events"]),
    ])
    return rows, (last, first, *writers, writer)


class Ask52Fixture(SendFixture):
    model = ask.MODEL
    pages = Reads

    def walk(self, state, *, at=21300, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21326
            return reads(commands)

        return reads, ask.recover(RUN, batch, [], capacity=capacity)

    def after_step52(self, state, client):
        rested = self.apply(state, "helper", ["Answer", ["Number", 52], ["Rests"]], "pause52", 21320, "Pause")
        return rested, *self.after_pause52(rested, client)

    def after_pause52(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume53"
        else:
            command, writer = ["Event", ["Number", 53], rested[1][1], "query-send"], "event53"
        heard = self.apply(rested, "agent", command, writer, 21321, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask53", 21321, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s53", 21326, "ModelStarted")
        target = [*start(asked)[1:], "s53"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s53")[0]]
        held = self.apply(won, client, report, "report53", 21326, "ModelReported")
        noted = self.apply(won, client, answer, "note53", 21326, "Note")
        return heard, asked, won, held, noted


class Ask52Tests(Ask52Fixture):
    def test_both_writers_against_original_commands_and_independent_destinations(self):
        cases, controls = [], []
        for args in self.histories51():
            self.compare_steps(*args, cases, controls)
        self.assertEqual((len(cases), len(controls)), (3072, 3072))
        seen = set()
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows), verdict
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
        self.assertEqual((len(seen), len(controls)), (96, 39_392))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(12):
                group = cases[part::12] + controls[part::12]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=1536, NoArrival=1536, withheld=len(controls)))

    def compare_steps(self, script, prior, body, accepted, logs, rested, asked, client, encoding, cases, controls):
        handlers, arrival, empty49, delivered49 = logs
        _, ref, phases = self.outcomes51(asked, client, encoding)
        helper = phases[-1]
        answer = model_body.reports("s51")[encoding]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]
        current, received, empty51, delivered51 = self.logs49(routed.ROUTES[client], ref, answer, target)
        cursor = model_flat.pack(rested[0][3][1])[0]
        args = script, prior, body, accepted, bool(rested[2]), cursor, handlers, arrival, ref, answer, target
        for queued, pending in zip((False, True), self.delivery51(helper, 21280)[2:4], strict=True):
            *prefix, (trail, job, events) = self.view(pending, ["RouteSend"], 21300)
            twins = []
            for writer in ("local52", "alternate52"):
                state, pause = self.finish51(pending, writer)
                self.assertEqual((state[4:6], state[8:]), (pending[4:6], pending[8:]))
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=ask.recover, height=21300)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk52"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 23, [20, "ask45", "s45"]])
                view = reads.views[0]
                buffered = ["Buffered", job, []] if queued else []
                observed = [*events, ["Ask", writer, 21300]]
                self.assertEqual(view, [*prefix, [["Number", 52], buffered, observed], trail])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "outcome", "outcome51", "local"})
                self.assertEqual(proof["local"], dict(observed=21300, number=52, job=buffered, events=observed))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                self.assertEqual(proof["outcome"]["request_body"], prior.request["payload"].hex())
                item = proof["outcome51"]
                self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]), (job, events, trail))
                self.assertEqual((item["status"], item["spent"], item["cap"]), ("OwnerConfirmed", 1, 2))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                for key in ("outcome", "outcome51"):
                    self.assertEqual((proof[key]["provider"], proof[key]["destination"]), (None, "Unknown"))
                if queued:
                    for key in ("result", "outcome", "outcome51"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest"):
                        self.assertIsNone(proof[key]["step"])
                for old, new in product((empty49, delivered49), (empty51, delivered51)):
                    cases.append(evidence(args, queued, writer, view, proof, old, current, received, new))
                for old, new in ((delivered49 * 2, delivered51), (delivered49, delivered51 * 2),
                                 (delivered51, delivered49)):
                    controls.append((evidence(args, queued, writer, view, proof, old, current, received, new)[0], None))
                twins.append((writer, view, proof, pause))
            # Without a Buffer at 51 or 53 even the complete states coincide after Pause.
            self.assertEqual(twins[0][3] == twins[1][3], not queued and not rested[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertEqual(dict(proof, local=other["local"]), other)
                self.assertNotEqual(proof["local"], other["local"])
                rows, _ = evidence(args, queued, writer, view, other, delivered49, current, received, delivered51)
                controls.append((rows, None))

    def test_the_first_step_survives_pause_and_outcome_24_in_every_gap(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for recorded in self.confirmed49(resumed, queued, client):
                asked = self.after_pause50(self.finish49(recorded)[1], client)[1]
                helper = self.outcomes51(asked, client)[2][-1]
                for pending in self.delivery51(helper, 21280)[2:4]:
                    state, _ = self.finish51(pending)
                    reads, expected = self.walk(state)
                    for stage, later in enumerate(self.after_step52(state, client)):
                        self.assertEqual(self.view(later, ["RouteAsk52"], 21326), [])
                        self.assertEqual(later[4][0], 24 if stage >= 4 else 23)
                        for gap in range(1, 22):
                            with self.subTest(resumed=resumed, queued=queued, stage=stage, gap=gap):
                                moved, proof = self.walk(state, later=later, gap=gap)
                                commands = deepcopy(reads.commands)
                                if gap < 3:
                                    commands[3][2] = later[4][0]
                                self.assertEqual(moved.commands, commands)
                                self.assertEqual(moved.views[0], reads.views[0])
                                for key in ("local", "outcome51", "outcome", "result", "rest", "prior_rest"):
                                    self.assertEqual(proof[key], expected[key])
                                for key in KEYS:
                                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_runner_only_and_only_at_a_confirmed_step(self):
        for client in (A, B):
            earlier, rested = self.finish49(self.confirmed49(True, False, client)[0])
            asked = self.after_pause50(rested, client)[1]
            won, _, phases = self.outcomes51(asked, client)
            helper = phases[-1]
            states = self.delivery51(helper, 21280)
            for before in (earlier, rested, asked, won, *phases, *states[:4], states[-1]):
                self.assertEqual(self.view(before, ["RouteAsk52"], 21300), [])
            for pending in states[2:4]:
                for at in (21279, 21280):
                    trial = self.apply(pending, "agent", ["Step"], "local52", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk52"], 21280)), at == 21280)
                state, _ = self.finish51(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk52"], 21299), [])
                self.assertTrue(self.view(state, ["RouteAsk52"], 21300))
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteAsk52"], "read", 21300),
                                     ("Ignored", state, ["Quiet"], []))
                for role in (A, B):
                    self.apply(state, role, tagged(start(asked), routed.ROUTES[role]), "again", 21300, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(helper[2][1])], "repeat", 21300, "Ignored")
                self.assertEqual(state, original)

    def test_the_six_field_result_is_replayed_and_the_seventh_still_pins_pause(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for recorded in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(recorded)
                asked = self.after_pause50(rested, client)[1]
                helper = self.outcomes51(asked, client)[2][-1]
                for pending in self.delivery51(helper, 21280)[2:4]:
                    state, _ = self.finish51(pending)
                    changes = [((0, 2), ["At", ["Zero"]]), ((4, 3, 1), 2),
                               ((4, 2, "Send"), ["helper", "send49", 21207]), ((5, 23, 1, 0), "ask47"),
                               ((8, ("note51", "send51")), state[8]["note49", "send49"])]
                    if pending[2]:
                        changes.extend([((7, 1, 2, 0), "Pause"), ((7, 1, 1, 1), "other"), ((7, 1, 2, 2), 21279),
                                        ((7,), pending[7]), ((7, 0, 1), "other"), ((6,), [["held51", 21280]])])
                    else:
                        changes.extend([((6,), pending[6]), ((6, 1, 0), "other"), ((6, 2, 1), 21279)])
                        if rested[2]:
                            changes.extend([((7, 2), []), ((7, 2, 1), "send49"), ((7, 2, 4), "other"),
                                            ((7, 2, 5), 21298), ((6, 2, 0), "other")])
                        elif queued or resumed:
                            changes.extend([((7, 2, 1), "send45"), ((7, 2, 6, 1), "other"), ((7, 2, 6, 2), 21256)])
                    for path, value in changes:
                        changed = deepcopy(state)
                        replace(changed, path, value)
                        with self.subTest(path=path, buffered=bool(pending[2]), queued=queued, resumed=resumed):
                            self.assertEqual(self.view(changed, ["RouteAsk52"], 21300), [])
                            if path == (7, 2, 1) and resumed and not queued and not rested[2]:
                                self.assertEqual(self.view(changed, ["RouteLocal"], 21300),
                                                 self.view(state, ["RouteLocal"], 21300))

    def samples(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        _, ref, phases = self.outcomes51(asked, B)
        direct, queued = (self.finish51(s)[0] for s in self.delivery51(phases[-1], 21280)[2:4])
        return ref, direct, queued

    def test_missing_records_suspend_the_private_replay(self):
        _, direct, queued = self.samples()
        paths = [(5, p) for p in range(20, 24)] + [(5, "routes", p) for p in range(20, 24)]
        paths += [(5, "sends", p) for p in range(20, 23)] + [(9, p) for p in (17, 18, 19)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51)]
        for state, path in product((direct, queued), paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteAsk52"], "read", 21300))

    def test_worker_binds_chronology_writers_and_surviving_journals_to_one_read(self):
        _, direct, queued = self.samples()
        for state, path, value in (
            (direct, (7, 0), ["Number", 50]), (direct, (7, 2, 1, 1), "other"),
            (direct, (7, 2, 2, 0), "Pause"), (direct, (7, 2, 2, 2), True),
            (direct, (7, 2, 2, 2), 21279), (direct, (7, 2, 2, 2), 21301),
            (direct, (6, 0), 21299), (direct, (6, 1), 24), (direct, (6, 4, 1), "other"),
            (direct, (0, 1, 2), 23), (direct, (1, 1, 2), 21), (direct, (4, 0, 1, 2), 22),
            (direct, (2, 2, 2, 1), "local52"), (direct, (8, 1, 4, 1), "local52"),
            (queued, (7, 1, 1, 1), "other"), (queued, (7, 2, 0, 1), "other"),
            (queued, (7, 2, 2, 1), "input53"), (queued, (7, 2, 2, 1), "input51"),
            *((queued, p, []) for p in ((2, 1), (2, 2), (3,), (4, 2, 1), (4, 2, 2), (4, 3), (8,))),
            *((direct, (7, 2, 2, 1), writer) for writer in (
                "owner51", "send51", "note51", "s51", "ask51", "resume51", "pause50", "send49",
                "pause48", "owner47", "send45", "peek-21300", "peek-21321", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk52"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_every_read_required_and_seventh_request_must_fit(self):
        ref, direct, queued = self.samples()
        for stop in range(22):
            reads = Reads(queued, 21300)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                ask.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in (direct, queued):
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome51"]["request_body"], ref.request["payload"].hex())

    def test_no_regression_or_jump_beyond_outcome_24(self):
        _, state, _ = self.samples()
        later = self.after_step52(state, B)[-1]
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (22 if name == "RouteHistory" else 23, 25):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def test_guard_the_joint_peek_and_private_step(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteAsk52"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                 ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeAsk52(", (
                ('["Ask", _, _, _, _, _]', '["Ask", _, _, _, _, _, _]'), ("prior, [a, b]", "[], [a, b]"),
                ("[ref, [a, b], []]", "[ref, [], []]"), ('rewrite!("agent"', 'rewrite!("helper"'),
                ("trackFollowing!(trail", "trackFollowing!([]"), ("updated == journal.nth(1)", "true"),
                ("when > height", "false"), ('["Number", 52]', '["Number", 50]'), ("index.nth(0) == 23", "true"),
                ("routeSend!(before", "routeTransit!(before"), ("trail, marker", "trail, []"),
                ("when < confirmed", "false"), ("out!([latest, repeated", "out!([repeated, latest"),
                ('["Ask", writer, when]', '["Ask", owner, when]'), ("]], input]", "]], []]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_observation_after_pause52_needs_the_fourth_seal(self):
        def replay(state):
            # Use the sealed Note's store, even after rollback. Remove only
            # this result. A Pause for 48 or 50 can still identify its helper.
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21300, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            if job:
                prefix = []
            elif events:
                prefix = [*state[7][:2], []]
            else:
                prefix = state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21300, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_reservation)
            return model_flat.pack(result)

        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for recorded in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(recorded)
                asked = self.after_pause50(rested, client)[1]
                helper = self.outcomes51(asked, client)[2][-1]
                confirm = ["Confirm", "held51", [["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]]]
                for pending in self.delivery51(helper, 21280)[:2]:
                    buffered = pending[2][0] == "Buffered"
                    twins = []
                    for when in (21280, 21281):
                        done = self.apply(pending, "owner", confirm, "owner51", when, "Recorded")
                        step, pause = self.finish51(done)
                        twins.append(pause)
                        view = self.view(step, ["RouteAsk52"], 21300)
                        self.assertEqual(view[7][2][1], ["Recorded", "owner51", when])
                        short = self.view(pause, ["RouteArchive"], 21300)
                        events = [*view[7][2], ["Pause", "pause52", 21300]]
                        kept = events if buffered else events[2:] if rested[2] else []
                        self.assertEqual(short[2], [*view[7][:2], kept])
                        projected = replay(pause)
                        self.assertEqual((projected[1], projected[4][:2]), (view[5], view[:2]))
                        rollback = ["Rollback", pause[1][1]]
                        if buffered:
                            self.apply(pause, "owner", rollback, "roll", 21300, "Ignored")
                            # The empty replay prefix checks bytes but cannot attest Event.
                            self.assertEqual((projected[3], projected[4][3], projected[4][4][3]), ([], [], []))
                            self.assertEqual((view[8], view[3], view[4][3]), (["Unknown"],) * 3)
                        else:
                            self.assertEqual(projected[3:], [view[8], view[:5]])
                            restored = self.apply(pause, "owner", rollback, "roll", 21300, "Restored")
                            self.assertNotEqual(restored[1], pause[1])
                            self.assertEqual(replay(restored), projected)
                            if resumed and not queued and not rested[2]:
                                for original in (pause, restored):
                                    changed = deepcopy(original)
                                    changed[7][2][1] = "send45"
                                    self.assertEqual(self.view(changed, ["RouteArchive"], 21300), short)
                                    self.assertEqual(replay(changed), [])
                    self.assertEqual(twins[0] == twins[1], not buffered)
