"""Recover Step 58 on the first runner peek, before Pause can displace its writer."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask58 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send57 import Reads as Original, Send57Fixture, evidence as send_evidence


class Reads(Original):
    model = ask.MODEL


def evidence(commands, buffered, writer, view, proof, logs):
    """Compare with the submitted Step and the five logs, all outside the recovery worker."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    delivery = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, verdict = send_evidence(*commands, True, buffered, delivery, proof, logs, atom=atom, at_step=True)
    pending = ["held57", "input59", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step58", atom(pending), atom(expected), writer, "21600"),
        row("Peek58", head[0], number, job, events),
        row("Local58", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # Keep all five destination verdicts. The required confirmation
    # is implicit at Step, and the final field identifies its writer.
    return rows, (*verdict[:5], *verdict[6:], writer)


class Ask58Fixture(Send57Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)

    observed, later_at = 21600, 21627

    def walk(self, state, *, at=None, later=None, gap=1, edit=None, capacity=CAPACITY, trace=None):
        reads = self.pages(state, self.observed if at is None else at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, self.later_at
            replies = reads(commands)
            if trace is not None:
                trace.append((commands, replies))
            return replies

        return reads, self.recovery(RUN, batch, [], capacity=capacity)

    def samples(self):
        _, pause = self.examples56()
        helper, ref, *_ = self.helper57(pause, B)
        direct, queued = (self.finish57(done)[0] for done in self.delivery57(helper)[2:])
        return ref, direct, queued

    def after_pause58(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume59"
        else:
            command, writer = ["Event", ["Number", 59], rested[1][1], "query-send"], "event59"
        heard = self.apply(rested, "agent", command, writer, 21622, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask59", 21622, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s59", 21627, "ModelStarted")
        target = [*start(asked)[1:], "s59"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s59")[0]]
        held = self.apply(won, client, report, "report59", 21627, "ModelReported")
        noted = self.apply(won, client, answer, "note59", 21627, "Note")
        return heard, asked, won, held, noted

    def replay_gaps(self, state, changes, *, heads=(26, 27)):
        # Capture the two schedules at which the continuation can change.
        # The third read pins the minimum head for ReleaseHistory. After
        # that read a competing Note can advance the head but cannot
        # change that command. Compare all replies before sharing a trace.
        before = []
        _, expected = self.walk(state, trace=before)
        self.assertEqual(len(before), 22)
        groups = {}
        for later in changes:
            head = later[4][0]
            early, late = [], []
            self.walk(state, later=later, trace=early)
            self.walk(state, later=later, gap=3, trace=late)
            self.assertEqual(early[0], before[0])
            self.assertEqual(early[3][0][0][1][2], head)
            self.assertEqual(late[:3], before[:3])
            self.assertEqual(late[3][0], before[3][0])
            self.assertEqual(groups.setdefault(head, (early, late)), (early, late))
        self.assertEqual(set(groups), set(heads))
        replays = 0
        for early, late in groups.values():
            for gap in range(1, 22):
                after = early if gap < 3 else late
                schedule = iter(before[:gap] + after[gap:])

                def batch(commands):
                    original, replies = next(schedule)
                    self.assertEqual(commands, original)
                    return replies

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIsNone(next(schedule, None))
                self.assertEqual(proof.keys(), expected.keys())
                for key in proof.keys() - set(KEYS):
                    self.assertEqual(proof[key], expected[key])
                for key in KEYS:
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                replays += 1
        return 21 * len(changes), replays

    def check_timeouts_and_capacity(self, samples=None):
        ref, direct, queued = self.samples() if samples is None else samples
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome57")

    def check_timeouts(self, queued):
        for stop in range(22):
            reads = self.pages(queued, self.observed)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                self.recovery(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def check_request_capacity(self, state, ref, key):
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(state, capacity=limit)
        depths = []
        _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
        self.assertEqual(depths[0], 17)
        self.assertEqual(proof[key]["request_body"], ref.request["payload"].hex())

    def check_heads(self, state, later, *, head=26):
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (head - 1 if name == "RouteHistory" else head, head + 2):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def check_missing_records(self, command, *states, extra=()):
        paths = [(5, p) for p in range(20, 27)] + [(5, "routes", p) for p in range(20, 27)]
        paths += [(5, "sends", p) for p in range(20, 26)] + [(9, p) for p in range(17, 23)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in range(45, 58, 2)]
        for state, path in product(states, [*paths, *extra]):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", command, "read", self.observed))


class Ask58Tests(Ask58Fixture):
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
            client53, client55, self.compare_steps, lambda v: (*v[:5], v[-1]), histories=self.prior_examples())
        cuts = product(*[("Delivered", "NoArrival")] * 5, ("local58", "alternate58"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 256))
        # Per layout, omit each premise, change each argument, swap
        # ten log pairs and duplicate five logs. Per recovery, alter
        # both handler counts separately and substitute the other Step.
        self.assertEqual((layouts, withheld), (8, 7204 + 15 * 8 + 3 * 512))

    def compare_steps(self, previous, args, logs, client, encoding, seen):
        for pause, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for winner in (A, B):
                yield from self.step_cases(pause, commands, cuts, winner, encoding, seen)

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script, first, *_, second, _ = commands[0][0][0]
        helper, ref, answer, target = self.helper57(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = ["Destination51", "DestinationAfter53", "DestinationAfter55",
                 "DestinationResult57", "DestinationAt58"]
        for buffered, done in zip((False, True), self.delivery57(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend57"], 21600)
            twins = []
            for writer in ("local58", "alternate58"):
                state, paused = self.finish57(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk58"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 26, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 21600]]
                self.assertEqual(view, [*prior, [["Number", 58], job, path], trail])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56", "local",
                                              "outcome", "outcome51", "outcome53", "outcome55", "outcome57"})
                self.assertEqual(proof["local"], dict(observed=21600, number=58, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][3]),
                                     ("outcome55", commands[2]), ("outcome57", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome57"]
                self.assertEqual(item["context"], ref.full)
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 26, 26, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]), (pending, events, trail))
                self.assertEqual(item["status"], "OwnerConfirmed")
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if buffered:
                    for key in ("result", "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest", "rest52", "rest54", "rest56"):
                        self.assertIsNone(proof[key]["step"])

                def make(cuts):
                    return evidence(submissions, buffered, writer, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=ask.recover, height=21600)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.destination_logs(make, complete, full, blank, names, challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler57", destination) else r for r in rows], None
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None

    def test_first_step_survives_every_gap_through_outcome_27(self):
        races = replays = 0
        for client, pause in self.pauses56():
            helper = self.helper57(pause, client)[0]
            for done in self.delivery57(helper)[2:]:
                state = self.finish57(done)[0]
                command = ["Answer", ["Number", 58], ["Rests"]]
                rested = self.apply(state, "helper", command, "pause58", 21621, "Pause")
                changes = (rested, *self.after_pause58(rested, client))
                for later in changes:
                    self.assertEqual(self.view(later, ["RouteAsk58"], 21627), [])
                schedules, runs = self.replay_gaps(state, changes)
                races += schedules
                replays += runs
        self.assertEqual((races, replays), (32_256, 10_752))

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery57(self.helper57(pause, client)[0])[2:]) for client, pause in self.pauses56())
        self.assertEqual(self.check_rendered_steps(cases, self.finish57, 58, 21600), (512, 4, 64))

    def test_guard_the_joint_peek_private_step_and_six_seals(self):
        self.check_step_guards(58, 26, ("initial, previous50, journal50, input50", "initial, previous50, [], input50"),
                               ("input50, prior, grant, head", "evidence, prior, grant, head"))

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples56(), strict=True):
            earlier = self.after_pause56(pause, client)
            helper, _, _, target = self.helper57(pause, client)
            held, queued, done, recorded = self.delivery57(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk58"], 21600), [])
            for pending in (done, recorded):
                for at in (21569, 21570):
                    trial = self.apply(pending, "agent", ["Step"], "local58", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk58"], 21570)), at == 21570)
                state, paused = self.finish57(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk58"], 21599), [])
                self.assertTrue(self.view(state, ["RouteAsk58"], 21600))
                self.assertEqual(self.view(paused, ["RouteAsk58"], 21600), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk58"], "read", 21600),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 58], old[2], "local58", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 21600, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21600, "Ignored")
                self.assertEqual(state, original)

    def test_timeouts_and_tenth_request_capacity(self):
        self.check_timeouts_and_capacity()

    def test_no_regression_or_jump_beyond_outcome_27(self):
        _, state, _ = self.samples()
        pause = self.apply(state, "helper", ["Answer", ["Number", 58], ["Rests"]], "pause58", 21621, "Pause")
        later = self.after_pause58(pause, B)[-1]
        self.check_heads(state, later)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.samples()
        self.check_missing_records(["RouteAsk58"], direct, queued)
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 25),
            (direct, (4, 0), 27), (queued, (4, 2, "Send"), ["helper", "send55", 21448]),
            (queued, (5, 26, 1, 0), "ask51"), (queued, (8, ("note57", "send57")), queued[8]["note55", "send55"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 21569), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send55"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 21599), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 21569), (queued, (7, 0, 1), "other"), (queued, (6,), [["held57", 21570]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk58"], 21600), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.samples()
        lost = [(20,)]
        for prefix, offset in (((), 0), ((), 4), ((), 8), ((), 12), ((16,), 0)):
            lost.extend([(*prefix, offset + 2, 1), (*prefix, offset + 2, 2), (*prefix, offset + 3)])
        for state, path, value in (
            (direct, (19, 0), ["Number", 56]), (direct, (19, 2, 1, 1), "other"),
            (direct, (19, 2, 2, 0), "Pause"), (direct, (19, 2, 2, 2), True),
            (direct, (19, 2, 2, 2), 21569), (direct, (19, 2, 2, 2), 21601),
            (direct, (18, 0), 21599), (direct, (18, 1), 27), (direct, (18, 4, 1), "other"),
            (direct, (18, 4), ["Held", "send57", "held57"]), (direct, (17, 4, 2), "East1"),
            (direct, (0, 1, 2), 26), (direct, (1, 1, 2), 24), (direct, (4, 1, 2), 25),
            (direct, (8, 1, 2), 24), (direct, (12, 1, 2), 23), (direct, (16, 0, 1, 2), 22),
            (direct, (2, 2, 2, 1), "local58"), (direct, (20, 1, 4, 1), "local58"),
            (queued, (19, 1, 1, 1), "other"), (queued, (19, 2, 0, 1), "other"),
            (queued, (19, 2, 2, 1), "input59"), (queued, (19, 2, 2, 1), "input57"),
            *((queued, path, []) for path in lost),
            *((direct, (19, 2, 2, 1), w) for w in (
                "owner57", "held57", "send57", "note57", "s57", "ask57", "resume57", "pause56", "local56",
                "send55", "pause54", "send53", "pause52", "send51", "pause50", "owner49", "pause48",
                "send47", "send45", "peek-21600", "peek-21621", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk58"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_original_step_and_read_kind_are_independent_of_the_ten_bodies(self):
        prefix = next(self.histories55(A, next(self.histories51())))
        cases = []
        for client, encoding in product((A, B), (0, 1)):
            for pause, commands, logs in self.histories57(*prefix, B, encoding):
                helper, ref, answer, target = self.helper57(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = tuple(pair[1] for pair in logs) + (delivered,)
                for buffered, done in zip((False, True), self.delivery57(helper)[2:], strict=True):
                    original = self.finish57(done)[0]
                    reads, proof = self.walk(original)
                    rows, verdict = evidence(submissions, buffered, "local58", reads.views[0], proof, full)
                    cases.append((rows, verdict))
                    # A private delivery projection lacks an independent live
                    # delivery read even with the right fifth destination.
                    cases.append(([("DestinationSend57", *r[1:]) if r[0] == "DestinationAt58" else r
                                   for r in rows], None))
                    cases.append(([(r[0], "RouteSend57", *r[2:]) if r[0] == "Recovered57" else r
                                   for r in rows], None))
                    changes = [("other58", 21600), ("local58", 21599)]
                    if pause[2]:
                        changes += [("local56", 21600), ("resume57", 21600)]
                    for writer, when in changes:
                        other = self.apply(done, "agent", ["Step"], writer, when, "Ask")
                        self.assertTrue(self.view(other, ["RouteAsk58"], 21600))
                        if not buffered and writer in ("local56", "resume57"):
                            with self.assertRaises(ValueError):
                                self.walk(other)
                            continue
                        moved, rebuilt = self.walk(other)
                        self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                        self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                        altered = evidence(submissions, buffered, "local58", moved.views[0], rebuilt, full)
                        cases.append((altered[0], None))
        self.assertEqual(len(cases), 88)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=72))

    def test_first_read_after_pause58_needs_the_seventh_seal(self):
        # Compare two possible confirmation heights. At Rest the
        # accepted send survives, but its height may already be gone.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21600, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            # Rollback may have changed the live store since the Note.
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21600, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start57)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses56():
            helper, _, _, target = self.helper57(previous, client)
            confirm = ["Confirm", "held57", [target]]
            for buffered, pending in zip((False, True), self.delivery57(helper)[:2], strict=True):
                twins = []
                for when in (21570, 21571):
                    done = self.apply(pending, "owner", confirm, "owner57", when, "Recorded")
                    step, pause = self.finish57(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk58"], 21600)
                    self.assertEqual(view[19][2][1], ["Recorded", "owner57", when])
                    self.assertEqual(self.view(pause, ["RouteAsk58"], 21600), [])
                    self.assertEqual(self.view(pause, ["RoutePause56"], 21600), [])
                    short = self.view(pause, ["RouteArchive"], 21600)
                    events = [*view[19][2], ["Pause", "pause58", 21600]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[19][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[17], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 21600, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:16:4], projected[4][16][3]], [[]] * 6)
                        self.assertEqual([view[20], *view[3:16:4], view[16][3]], [["Unknown"]] * 6)
                    else:
                        self.assertEqual(projected[3:], [view[20], view[:17]])
                        restored = self.apply(pause, "owner", rollback, "roll", 21600, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 21600), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 128))
