"""Recover the local Step before Pause 60 can erase its writer."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask60 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send59 import (DESTINATIONS, OUTCOMES, Reads as Original, Send59Fixture,
                                           evidence as delivery_evidence, requests)


class Reads(Original):
    model = ask.MODEL


def evidence(submissions, buffered, writer, view, proof, logs):
    """Keep the submitted Step separate from both the peek and the reconstructed local Ask."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    receipt = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, verdict = delivery_evidence(*submissions, True, buffered, receipt, proof, logs, atom=atom, at_step=True)
    pending = ["held59", "input61", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step60", atom(pending), atom(expected), writer, "21700"),
        row("Peek60", head[0], number, job, events),
        row("Local60", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # Six independent arrivals. Confirmation is a prerequisite for Step.
    return rows, (*verdict[:6], *verdict[7:], writer)


class Ask60Fixture(Send59Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)
    observed, later_at = 21700, 21727

    def steps60(self):
        _, _, pause = self.samples()
        helper, ref, *_ = self.helper59(pause, B)
        direct, queued = (self.finish59(done)[0] for done in self.delivery59(helper)[2:])
        return ref, direct, queued

    def after_pause60(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume61"
        else:
            command, writer = ["Event", ["Number", 61], rested[1][1], "query-send"], "event61"
        heard = self.apply(rested, "agent", command, writer, 21722, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask61", 21722, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s61", 21727, "ModelStarted")
        target = [*start(asked)[1:], "s61"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s61")[0]]
        held = self.apply(won, client, report, "report61", 21727, "ModelReported")
        noted = self.apply(won, client, answer, "note61", 21727, "Note")
        return heard, asked, won, held, noted


class Ask60Tests(Ask60Fixture):
    def test_first_step_survives_every_gap_through_outcome_28(self):
        races = replays = 0
        for client, pause in self.pauses58():
            helper = self.helper59(pause, client)[0]
            for done in self.delivery59(helper)[2:]:
                state = self.finish59(done)[0]
                command = ["Answer", ["Number", 60], ["Rests"]]
                rested = self.apply(state, "helper", command, "pause60", 21721, "Pause")
                changes = (rested, *self.after_pause60(rested, client))
                for later in changes:
                    self.assertEqual(self.view(later, ["RouteAsk60"], 21727), [])
                schedules, runs = self.replay_gaps(state, changes, heads=(27, 28))
                races += schedules
                replays += runs
        self.assertEqual((races, replays), (64_512, 21_504))

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery59(self.helper59(pause, client)[0])[2:]) for client, pause in self.pauses58())
        self.assertEqual(self.check_rendered_steps(cases, self.finish59, 60, 21700), (1024, 4, 128))

    def test_guard_the_joint_peek_private_step_and_seven_seals(self):
        self.check_step_guards(60, 27, ("latest52, previous52, journal52, input52", "latest52, previous52, [], input52"),
                               ("initial, previous50, journal50, input50", "initial, previous50, [], input50"),
                               ("input50, prior, grant, head", "evidence, prior, grant, head"))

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
            self.assertEqual(counts, dict(Delivered=32_768, NoArrival=32_768, withheld=22_816))

        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_steps, lambda v: (*v[:6], v[-1]),
            histories=self.prior_examples(), verify=verify)
        cuts = product(*[("Delivered", "NoArrival")] * 6, ("local60", "alternate60"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 1024))
        # Eight surviving trail shapes or Buffer 61, for each client.
        # Per layout omit each premise, edit each argument, swap or double
        # logs. Per walk alter both handler counts and exchange Step writers.
        self.assertEqual(layouts, 18)
        self.assertEqual(withheld, 19_366 + 21 * layouts + 2048 * 3)

    def compare_steps(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                for history in self.histories59(rested, commands, cuts, who, encoding):
                    for winner in (A, B):
                        yield from self.step_cases(*history, winner, encoding, seen)

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands[0][0][0][0][0]
        helper, ref, answer, target = self.helper59(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery59(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend59"], 21700)
            twins = []
            for writer in ("local60", "alternate60"):
                state, paused = self.finish59(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk60"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 27, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 21700]]
                self.assertEqual(view, [*prior, [["Number", 60], job, path], trail])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "local"})
                self.assertEqual(proof["local"], dict(observed=21700, number=60, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome59"]
                self.assertEqual(item["context"], ref.full)
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 27, 27, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]), (pending, events, trail))
                self.assertEqual(item["status"], "OwnerConfirmed")
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in rests:
                        self.assertIsNone(proof[key]["step"])
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))

                def make(cuts):
                    return evidence(submissions, buffered, writer, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=ask.recover, height=21700)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAt60"],
                                                 challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler59", destination) else r for r in rows], None
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.samples()[1:], strict=True):
            earlier = self.after_pause58(pause, client)
            helper, _, _, target = self.helper59(pause, client)
            held, queued, done, recorded = self.delivery59(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk60"], 21700), [])
            for pending in (done, recorded):
                for at in (21669, 21670):
                    trial = self.apply(pending, "agent", ["Step"], "local60", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk60"], 21670)), at == 21670)
                state, paused = self.finish59(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk60"], 21699), [])
                self.assertEqual(self.view(state, ["RouteSend59"], 21700), [])
                self.assertEqual(self.view(paused, ["RouteAsk60"], 21700), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk60"], "read", 21700),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 60], old[2], "local60", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 21700, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21700, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteAsk60", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, original)

    def test_timeouts_heads_and_eleventh_request_capacity(self):
        ref, direct, queued = self.steps60()
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome59")
            pause = self.apply(state, "helper", ["Answer", ["Number", 60], ["Rests"]], "pause60", 21721, "Pause")
            later = self.after_pause60(pause, B)[-1]
            self.check_heads(state, later, head=27)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.steps60()
        self.check_missing_records(["RouteAsk60"], direct, queued, extra=(
            (5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23), (8, ("note59", "send59"))))
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 26),
            (direct, (4, 0), 28), (queued, (4, 2, "Send"), ["helper", "send57", 21548]),
            (queued, (5, 27, 1, 0), "ask51"), (queued, (8, ("note59", "send59")), queued[8]["note57", "send57"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 21669), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send57"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 21699), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 21669), (queued, (7, 0, 1), "other"), (queued, (6,), [["held59", 21670]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk60"], 21700), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.steps60()
        lost = [(24,)]
        for prefix, offset in (((), 0), ((), 4), ((), 8), ((), 12), ((), 16), ((20,), 0)):
            lost.extend([(*prefix, offset + 2, 1), (*prefix, offset + 2, 2), (*prefix, offset + 3)])
        for state, path, value in (
            (direct, (23, 0), ["Number", 58]), (direct, (23, 2, 1, 1), "other"),
            (direct, (23, 2, 2, 0), "Pause"), (direct, (23, 2, 2, 2), True),
            (direct, (23, 2, 2, 2), 21669), (direct, (23, 2, 2, 2), 21701),
            (direct, (22, 0), 21699), (direct, (22, 1), 28), (direct, (22, 4, 1), "other"),
            (direct, (22, 4), ["Held", "send59", "held59"]), (direct, (21, 4, 2), "East1"),
            (direct, (0, 1, 2), 27), (direct, (1, 1, 2), 25), (direct, (4, 1, 2), 26),
            (direct, (8, 1, 2), 25), (direct, (12, 1, 2), 24), (direct, (16, 1, 2), 23),
            (direct, (20, 0, 1, 2), 22), (direct, (2, 2, 2, 1), "local60"), (direct, (24, 1, 4, 1), "local60"),
            (queued, (23, 1, 1, 1), "other"), (queued, (23, 2, 0, 1), "other"),
            (queued, (23, 2, 2, 1), "input61"), (queued, (23, 2, 2, 1), "input59"),
            *((queued, path, []) for path in lost),
            *((direct, (23, 2, 2, 1), w) for w in (
                "owner59", "held59", "send59", "note59", "s59", "ask59", "resume59", "pause58", "local58",
                "send57", "pause56", "send55", "pause54", "send53", "pause52", "send51", "pause50", "owner49",
                "pause48", "send47", "send45", "peek-21700", "peek-21721", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk60"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_submitted_step_and_read_kind_are_independent_of_the_eleven_bodies(self):
        prefix = next(self.histories55(A, next(self.histories51())))
        previous = next(self.histories57(*prefix, B, 0))
        cases = []
        for client, encoding in product((A, B), (0, 1)):
            for pause, commands, logs in self.histories59(*previous, B, encoding):
                helper, ref, answer, target = self.helper59(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = tuple(pair[1] for pair in logs) + (delivered,)
                for buffered, done in zip((False, True), self.delivery59(helper)[2:], strict=True):
                    original = self.finish59(done)[0]
                    reads, proof = self.walk(original)
                    rows, verdict = evidence(submissions, buffered, "local60", reads.views[0], proof, full)
                    cases.append((rows, verdict))
                    # Neither the older public read nor its destination
                    # log can replace the evidence for this observation.
                    cases.append(([("DestinationSend59", *r[1:]) if r[0] == "DestinationAt60" else r
                                   for r in rows], None))
                    cases.append(([(r[0], "RouteSend59", *r[2:]) if r[0] == "Recovered59" else r
                                   for r in rows], None))
                    changes = [("other60", 21700), ("local60", 21699)]
                    if pause[2]:
                        changes += [("local58", 21700), ("resume59", 21700)]
                    for writer, when in changes:
                        other = self.apply(done, "agent", ["Step"], writer, when, "Ask")
                        self.assertTrue(self.view(other, ["RouteAsk60"], 21700))
                        if not buffered and writer in ("local58", "resume59"):
                            with self.assertRaises(ValueError):
                                self.walk(other)
                            continue
                        moved, rebuilt = self.walk(other)
                        self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                        self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                        altered = evidence(submissions, buffered, "local60", moved.views[0], rebuilt, full)
                        cases.append((altered[0], None))
        self.assertEqual(len(cases), 88)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=72))

    def test_first_read_after_pause60_loses_the_live_confirmation(self):
        # With no earlier Ask receipt, use the store from the sealed
        # Note for a private replay, even if the live tool was rolled back.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21700, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21700, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start59)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses58():
            helper, _, _, target = self.helper59(previous, client)
            confirm = ["Confirm", "held59", [target]]
            for buffered, pending in zip((False, True), self.delivery59(helper)[:2], strict=True):
                twins = []
                for when in (21670, 21671):
                    done = self.apply(pending, "owner", confirm, "owner59", when, "Recorded")
                    step, pause = self.finish59(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk60"], 21700)
                    self.assertEqual(view[23][2][1], ["Recorded", "owner59", when])
                    self.assertEqual(self.view(pause, ["RouteAsk60"], 21700), [])
                    self.assertEqual(self.view(pause, ["RoutePause58"], 21700), [])
                    short = self.view(pause, ["RouteArchive"], 21700)
                    events = [*view[23][2], ["Pause", "pause60", 21700]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[23][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[21], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 21700, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:20:4], projected[4][20][3]], [[]] * 7)
                        self.assertEqual([view[24], *view[3:20:4], view[20][3]], [["Unknown"]] * 7)
                    else:
                        self.assertEqual(projected[3:], [view[24], view[:21]])
                        restored = self.apply(pause, "owner", rollback, "roll", 21700, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 21700), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 256))

    def test_pending_61_excludes_the_intact_step_history_even_when_all_bodies_match(self):
        prefix = next(self.histories55(A, next(self.histories51())))
        previous = next(self.histories57(*prefix, B, 0))
        cases = []
        for client, encoding in product((A, B), (0, 1)):
            for pause, commands, logs in self.histories59(*previous, B, encoding):
                helper, ref, answer, target = self.helper59(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = tuple(pair[1] for pair in logs) + (delivered,)
                direct, queued = (self.finish59(done)[0] for done in self.delivery59(helper)[2:])
                intact, old = self.walk(direct)
                current, proof = self.walk(queued)
                a, b = intact.views[0], current.views[0]
                self.assertEqual(a[21:23], b[21:23])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
                cases.append(evidence(submissions, True, "local60", b, proof, full))

                # Copy the entire surviving history of the alternative
                # schedule, keeping the real pending job and Step events.
                mixed = [*a[:21], *b[21:24], a[24]]
                invented = dict(old, local=proof["local"], outcome59=dict(proof["outcome59"], buffer=a[24]))

                def splice(command, reply):
                    if command == ["RouteAsk60"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(queued, edit=splice)
                cases.append((evidence(submissions, True, "local60", mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 16)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=8))
