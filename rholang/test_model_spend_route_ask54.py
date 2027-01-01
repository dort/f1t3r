"""First runner observation at the local Ask after confirmed delivery of 53."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_ask54 as ask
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
from .test_model_spend_route_send53 import Reads as Original, Send53Fixture, evidence as send_evidence


class Reads(Original):
    model = ask.MODEL


def evidence(args, queued, writer, view, proof, log49, log51, log53):
    """Check the Step against the original command independently of the three logs."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    delivery = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, (last, second, first, _, *writers) = send_evidence(
        *args, True, queued, delivery, proof, log49, log51, log53, atom=atom, at_step=True)
    pending = ["held53", "input55", "query-send"] if queued else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step54", atom(pending), atom(expected), writer, "21400"),
        row("Peek54", head[0], number, job, events),
        row("Local54", local["observed"], local["number"], local["job"], local["events"]),
    ])
    return rows, (last, second, first, *writers, writer)


class Ask54Fixture(Send53Fixture):
    model = ask.MODEL
    pages = Reads

    def walk(self, state, *, at=21400, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21427
            return reads(commands)

        return reads, ask.recover(RUN, batch, [], capacity=capacity)

    def after_pause54(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume55"
        else:
            command, writer = ["Event", ["Number", 55], rested[1][1], "query-send"], "event55"
        heard = self.apply(rested, "agent", command, writer, 21422, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask55", 21422, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s55", 21427, "ModelStarted")
        target = [*start(asked)[1:], "s55"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s55")[0]]
        held = self.apply(won, client, report, "report55", 21427, "ModelReported")
        noted = self.apply(won, client, answer, "note55", 21427, "Note")
        return heard, asked, won, held, noted


class Ask54Tests(Ask54Fixture):
    def test_east_steps_and_three_independent_logs(self):
        self.compare_histories(A)

    def test_west_steps_and_three_independent_logs(self):
        self.compare_histories(B)

    def compare_histories(self, client):
        cases, controls = [], []
        for history in self.histories51():
            for args in self.histories53(*history):
                self.compare_steps(*args, client, 1 - history[-1], cases, controls)
        self.assertEqual(len(cases), 12_288)
        seen = set()
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows)
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            controls.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler53", verdict[-3]) else r for r in rows], None))
        self.assertEqual((len(seen), len(controls)), (6, 26_353))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(24):
                group = cases[part::24] + controls[part::24]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=6144, NoArrival=6144, withheld=len(controls)))

    def compare_steps(self, resumed, pause, prefix, logs49, exchange51, logs51, client, encoding, cases, controls):
        script, prior, *_, previous, _ = prefix[0]
        helper, ref, answer, target = self.helper53(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        args = prefix, resumed, exchange51, ref, handlers, answer, row, target
        for queued, done in zip((False, True), self.delivery53(helper)[2:], strict=True):
            *checked, (trail, job, events) = self.view(done, ["RouteSend53"], 21400)
            twins = []
            for writer in ("local54", "alternate54"):
                state, paused = self.finish53(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=ask.recover, height=21400)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk54"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 24, [20, "ask45", "s45"]])
                view = reads.views[0]
                buffered = ["Buffered", job, []] if queued else []
                path = [*events, ["Ask", writer, 21400]]
                self.assertEqual(view, [*checked, [["Number", 54], buffered, path], trail])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "outcome", "outcome51",
                                              "outcome53", "local"})
                self.assertEqual(proof["local"], dict(observed=21400, number=54, job=buffered, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", prior), ("outcome51", previous), ("outcome53", ref)):
                    self.assertEqual(proof[key]["request_body"], request.request["payload"].hex())
                    self.assertEqual((proof[key]["provider"], proof[key]["destination"]), (None, "Unknown"))
                item = proof["outcome53"]
                self.assertEqual(item["context"], ref.full)
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["model_route"], item["position"], item["spent"], item["cap"]), (route, 24, 1, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]), (job, events, trail))
                self.assertEqual(item["status"], "OwnerConfirmed")
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if queued:
                    for key in ("result", "outcome", "outcome51", "outcome53"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest", "rest52"):
                        self.assertIsNone(proof[key]["step"])
                for logs in product(logs49, logs51, (empty, delivered)):
                    cases.append(evidence(args, queued, writer, view, proof, *logs))
                old, middle = logs49[1], logs51[1]
                for logs in ((old * 2, middle, delivered), (old, middle * 2, delivered), (old, middle, delivered * 2),
                             (middle, old, delivered), (old, delivered, middle), (delivered, middle, old)):
                    controls.append((evidence(args, queued, writer, view, proof, *logs)[0], None))
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not queued and not resumed)
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertEqual(dict(proof, local=other["local"]), other)
                self.assertNotEqual(proof["local"], other["local"])
                rows, _ = evidence(args, queued, writer, view, other, old, middle, delivered)
                controls.append((rows, None))

    def test_step_survives_pause_through_outcome_25_in_every_gap(self):
        # In the last gap the preceding read is at 21420. Pause is strictly later.
        races = 0
        for client, pause in self.pauses():
            helper = self.helper53(pause, client)[0]
            for done in self.delivery53(helper)[2:]:
                local = self.apply(done, "agent", ["Step"], "local54", 21400, "Ask")
                command = ["Answer", ["Number", 54], ["Rests"]]
                rested = self.apply(local, "helper", command, "pause54", 21421, "Pause")
                reads, expected = self.walk(local)
                for stage, later in enumerate((rested, *self.after_pause54(rested, client))):
                    self.assertEqual(self.view(later, ["RouteAsk54"], 21427), [])
                    self.assertEqual(later[4][0], 25 if stage >= 4 else 24)
                    for gap in range(1, 22):
                        with self.subTest(client=client, buffered=bool(done[2]), stage=stage, gap=gap):
                            moved, proof = self.walk(local, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = later[4][0]
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("local", "outcome53", "outcome51", "outcome", "result",
                                        "rest52", "rest", "prior_rest"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                            races += 1
        self.assertEqual(races, 8064)

    def samples(self):
        _, pause = self.examples()
        helper, ref, *_ = self.helper53(pause, B)
        direct, queued = (self.finish53(done)[0] for done in self.delivery53(helper)[2:])
        return ref, direct, queued

    def test_runner_only_after_confirmation_and_no_start_for_the_local_ask(self):
        for client in (A, B):
            _, pause = self.examples()
            earlier = self.after_pause52(pause, client)
            asked = earlier[1]
            helper, _, _, target = self.helper53(pause, client)
            held, queued, done, recorded = self.delivery53(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk54"], 21400), [])
            for pending in (done, recorded):
                for at in (21369, 21370):
                    trial = self.apply(pending, "agent", ["Step"], "local54", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk54"], 21370)), at == 21370)
                state, paused = self.finish53(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk54"], 21399), [])
                self.assertTrue(self.view(state, ["RouteAsk54"], 21400))
                self.assertEqual(self.view(paused, ["RouteAsk54"], 21400), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk54"], "read", 21400),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(asked), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 54], old[2], "local54", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 21400, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21400, "Ignored")
                self.assertEqual(state, original)

    def test_replay_the_six_field_result_preserve_the_seventh_and_check_helper_47(self):
        caught = 0
        for client, pause in self.pauses():
            helper = self.helper53(pause, client)[0]
            for pending in self.delivery53(helper)[2:]:
                state, _ = self.finish53(pending)
                changes = [((0, 2), ["At", ["Zero"]]), ((4, 3, 1), 2), ((4, 0), 23), ((4, 0), 25),
                           ((4, 2, "Send"), ["helper", "send51", 21279]), ((5, 24, 1, 0), "ask49"),
                           ((8, ("note53", "send53")), state[8]["note51", "send51"])]
                if pending[2]:
                    changes.extend([((7, 1, 2, 0), "Pause"), ((7, 1, 1, 1), "other"), ((7, 1, 2, 2), 21369),
                                    ((7,), pending[7]), ((7, 0, 1), "other"), ((6,), [["held53", 21370]])])
                else:
                    changes.extend([((6,), pending[6]), ((6, 1, 0), "other"), ((6, 2, 1), 21369)])
                    if pause[2]:
                        self.assertEqual(len(state[7][2]), 6)
                        changes.extend([((7, 2), []), ((7, 2, 1), "send51"), ((7, 2, 4), "other"),
                                        ((7, 2, 5), 21399), ((6, 2, 0), "other")])
                    elif state[7] and state[7][2][1] in ("send47", "send49", "send51"):
                        self.assertEqual(len(state[7][2]), 7)
                        changes.extend([((7, 2, 1), "send45"), ((7, 2, 6, 1), "other"), ((7, 2, 6, 2), 21401)])
                for path, value in changes:
                    changed = deepcopy(state)
                    replace(changed, path, value)
                    with self.subTest(path=path, buffered=bool(pending[2]), resumed=bool(pause[2])):
                        self.assertEqual(self.view(changed, ["RouteAsk54"], 21400), [])
                        if path == (7, 2, 1) and state[7][2][1] == "send47":
                            short = self.view(state, ["RouteLocal"], 21400)
                            self.assertTrue(short)
                            self.assertEqual(self.view(changed, ["RouteLocal"], 21400), short)
                            caught += 1
        self.assertEqual(caught, 2)

    def test_missing_private_records_can_suspend_both_step_reads(self):
        _, direct, queued = self.samples()
        paths = [(5, p) for p in range(20, 25)] + [(5, "routes", p) for p in range(20, 25)]
        paths += [(5, "sends", p) for p in range(20, 24)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53)]
        for state, path in product((direct, queued), paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteAsk54"], "read", 21400))

    def test_worker_checks_chronology_the_live_head_and_every_surviving_writer(self):
        _, direct, queued = self.samples()
        for state, path, value in (
            (direct, (11, 0), ["Number", 52]), (direct, (11, 2, 1, 1), "other"),
            (direct, (11, 2, 2, 0), "Pause"), (direct, (11, 2, 2, 2), True),
            (direct, (11, 2, 2, 2), 21369), (direct, (11, 2, 2, 2), 21401),
            (direct, (10, 0), 21399), (direct, (10, 1), 25), (direct, (10, 4, 1), "other"),
            (direct, (10, 4), ["Held", "send53", "held53"]), (direct, (9, 4, 2), "East1"),
            (direct, (0, 1, 2), 24), (direct, (1, 1, 2), 22), (direct, (4, 1, 2), 23),
            (direct, (8, 0, 1, 2), 22), (direct, (2, 2, 2, 1), "local54"), (direct, (12, 1, 4, 1), "local54"),
            (queued, (11, 1, 1, 1), "other"), (queued, (11, 2, 0, 1), "other"),
            (queued, (11, 2, 2, 1), "input55"), (queued, (11, 2, 2, 1), "input53"),
            *((queued, p, []) for p in ((2, 1), (2, 2), (3,), (6, 1), (6, 2), (7,),
                                        (8, 2, 1), (8, 2, 2), (8, 3), (12,))),
            *((direct, (11, 2, 2, 1), w) for w in (
                "owner53", "send53", "note53", "s53", "ask53", "resume53", "pause52", "send51",
                "pause50", "owner49", "pause48", "send47", "send45", "peek-21400", "peek-21421", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk54"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_every_read_required_and_eighth_request_must_fit(self):
        ref, direct, queued = self.samples()
        for stop in range(22):
            reads = Reads(queued, 21400)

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
            self.assertEqual(proof["outcome53"]["request_body"], ref.request["payload"].hex())

    def test_no_regression_or_jump_beyond_outcome_25(self):
        _, state, _ = self.samples()
        pause = self.apply(state, "helper", ["Answer", ["Number", 54], ["Rests"]], "pause54", 21421, "Pause")
        later = self.after_pause54(pause, B)[-1]
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (23 if name == "RouteHistory" else 24, 26):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def test_guard_the_joint_peek_and_private_step(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteAsk54"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                 ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeAsk54(", (
                ('["Ask", _, _, _, _, _]', '["Ask", _, _, _, _, _, _]'), ("prior, [a, b]", "[], [a, b]"),
                ("[ref, [a, b], []]", "[ref, [], []]"), ('rewrite!("agent"', 'rewrite!("helper"'),
                ("trackFollowing!(trail", "trackFollowing!([]"), ("updated == journal.nth(1)", "true"),
                ("when > height", "false"), ('["Number", 54]', '["Number", 50]'), ("index.nth(0) == 24", "true"),
                ("routeSend53!(before", "routeSend!(before"), ("trail, marker", "trail, []"),
                ("when < confirmed", "false"), ("out!([latest, repeated", "out!([repeated, latest"),
                ('["Ask", writer, when]', '["Ask", owner, when]'), ("]], input]", "]], []]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_same_requests_with_a_different_step_height_or_displaced_writer(self):
        # A replay can establish consistency. Only the comparison has
        # the original submitted Step and its independent inclusion height.
        cases = []
        _, (resumed, pause, prefix, logs49, exchange51, logs51) = self.histories53(*next(self.histories51()))
        for client in (A, B):
            helper, ref, answer, target = self.helper53(pause, client)
            handlers, row, _, log53 = self.logs49(routed.ROUTES[client], ref, answer, target)
            args = prefix, resumed, exchange51, ref, handlers, answer, row, target
            logs = logs49[1], logs51[1], log53
            for queued, done in zip((False, True), self.delivery53(helper)[2:], strict=True):
                original = self.finish53(done)[0]
                reads, proof = self.walk(original)
                cases.append(evidence(args, queued, "local54", reads.views[0], proof, *logs))
                for writer, when in (("local54", 21399), ("local52", 21400), ("resume53", 21400)):
                    # Substitute throughout the journal and marker. Reusing
                    # an earlier writer here simulates a damaged receipt.
                    other = self.apply(done, "agent", ["Step"], writer, when, "Ask")
                    self.assertTrue(self.view(other, ["RouteAsk54"], 21400))
                    if not queued and writer != "local54":
                        with self.assertRaises(ValueError):
                            self.walk(other)
                        continue
                    changed, rebuilt = self.walk(other)
                    self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                    self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                    rows, _ = evidence(args, queued, "local54", changed.views[0], rebuilt, *logs)
                    cases.append((rows, None))
        self.assertEqual(len(cases), 12)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=4, withheld=8))

    def test_first_read_after_pause54_needs_the_fifth_seal_even_after_rollback(self):
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21400, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            # Rebuild the grant from the sealed store. The live store
            # can already have rolled back when this worker arrives.
            if job:
                prefix = []
            elif events:
                prefix = [*state[7][:2], []]
            else:
                prefix = state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21400, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start53)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses():
            helper, _, _, target = self.helper53(previous, client)
            confirm = ["Confirm", "held53", [target]]
            for buffered, pending in zip((False, True), self.delivery53(helper)[:2], strict=True):
                twins = []
                for when in (21370, 21371):
                    done = self.apply(pending, "owner", confirm, "owner53", when, "Recorded")
                    step, pause = self.finish53(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk54"], 21400)
                    self.assertEqual(view[11][2][1], ["Recorded", "owner53", when])
                    self.assertEqual(self.view(pause, ["RouteAsk54"], 21400), [])
                    short = self.view(pause, ["RouteArchive"], 21400)
                    events = [*view[11][2], ["Pause", "pause54", 21400]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[11][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[9], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 21400, "Ignored")
                        # Empty private replay prefixes cannot establish Event.
                        for old in (projected[3], projected[4][3], projected[4][7], projected[4][8][3]):
                            self.assertEqual(old, [])
                        for old in (view[12], view[3], view[7], view[8][3]):
                            self.assertEqual(old, ["Unknown"])
                    else:
                        self.assertEqual(projected[3:], [view[12], view[:9]])
                        restored = self.apply(pause, "owner", rollback, "roll", 21400, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 21400), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 32))
