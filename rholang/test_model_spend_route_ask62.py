"""Recover the local Step before Pause 62 can erase its writer."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask62 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send61 import (DESTINATIONS, OUTCOMES, Reads as Original, Send61Fixture,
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
    pending = ["held61", "input63", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step62", atom(pending), atom(expected), writer, "21800"),
        row("Peek62", head[0], number, job, events),
        row("Local62", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # Seven independent arrivals. Confirmation is a prerequisite for Step.
    return rows, (*verdict[:7], *verdict[8:], writer)


class Ask62Fixture(Send61Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)
    observed, later_at = 21800, 21827

    def steps62(self):
        _, _, pause = self.examples60()
        helper, ref, *_ = self.helper61(pause, B)
        direct, queued = (self.finish61(done)[0] for done in self.delivery61(helper)[2:])
        return ref, direct, queued

    def after_pause62(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume63"
        else:
            command, writer = ["Event", ["Number", 63], rested[1][1], "query-send"], "event63"
        heard = self.apply(rested, "agent", command, writer, 21822, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask63", 21822, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s63", 21827, "ModelStarted")
        target = [*start(asked)[1:], "s63"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s63")[0]]
        held = self.apply(won, client, report, "report63", 21827, "ModelReported")
        noted = self.apply(won, client, answer, "note63", 21827, "Note")
        return heard, asked, won, held, noted


class Ask62Tests(Ask62Fixture):
    def test_direct_after_east_through_outcome_29(self):
        self.check_gaps(A, False)

    def test_direct_after_west_through_outcome_29(self):
        self.check_gaps(B, False)

    def test_buffered_after_east_through_outcome_29(self):
        self.check_gaps(A, True)

    def test_buffered_after_west_through_outcome_29(self):
        self.check_gaps(B, True)

    def check_gaps(self, winner, buffered):
        races = replays = 0
        for client, pause in self.pauses60():
            if client != winner:
                continue
            helper = self.helper61(pause, client)[0]
            state = self.finish61(self.delivery61(helper)[2 + buffered])[0]
            command = ["Answer", ["Number", 62], ["Rests"]]
            rested = self.apply(state, "helper", command, "pause62", 21821, "Pause")
            changes = (rested, *self.after_pause62(rested, client))
            for later in changes:
                self.assertEqual(self.view(later, ["RouteAsk62"], 21827), [])
            schedules, runs = self.replay_gaps(state, changes, heads=(28, 29))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (32_256, 10_752))

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery61(self.helper61(pause, client)[0])[2:]) for client, pause in self.pauses60())
        self.assertEqual(self.check_rendered_steps(cases, self.finish61, 62, 21800), (2048, 4, 256))

    def test_guard_the_joint_peek_private_step_and_eight_seals(self):
        self.check_step_guards(62, 28, ("latest54, previous54, journal54, input54", "latest54, previous54, [], input54"),
                               ("latest52, previous52, journal52, input52", "latest52, previous52, [], input52"),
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
            # Each pair of response encodings shares one projection.
            controls = 25_022 + 28 * 20 + 288 * 3
            self.assertEqual(counts, dict(Delivered=18_432, NoArrival=18_432, withheld=controls))

        outcomes, layouts, withheld = self.compare_at61(
            client53, client55, self.step_cases, lambda v: (*v[:7], v[-1]), verify)
        cuts = product(*[("Delivered", "NoArrival")] * 7, ("local62", "alternate62"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 288))
        # Nine intact journals or Buffer 63, with either winning client.
        # Per layout omit each premise, edit each argument, swap or double
        # logs. Per walk alter both handler counts and exchange Step writers.
        self.assertEqual(layouts, 20)
        self.assertEqual(withheld, 25_022 + 28 * layouts + 576 * 3)

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper61(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery61(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend61"], 21800)
            twins = []
            for writer in ("local62", "alternate62"):
                state, paused = self.finish61(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk62"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 28, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 21800]]
                self.assertEqual(view, [*prior, [["Number", 62], job, path], trail])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "local"})
                self.assertEqual(proof["local"], dict(observed=21800, number=62, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome61"]
                self.assertEqual(item["context"], ref.full)
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 28, 28, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]), (pending, events, trail))
                self.assertEqual(item["status"], "OwnerConfirmed")
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in rests:
                        self.assertIsNone(proof[key]["step"])
                        self.assertIsNone(proof[key]["confirmed"])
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
                                                   recover=ask.recover, height=21800)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAt62"],
                                                 challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler61", destination) else r for r in rows], None
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples60()[1:], strict=True):
            earlier = self.after_pause60(pause, client)
            helper, _, _, target = self.helper61(pause, client)
            held, queued, done, recorded = self.delivery61(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk62"], 21800), [])
            for pending in (done, recorded):
                for at in (21769, 21770):
                    trial = self.apply(pending, "agent", ["Step"], "local62", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk62"], 21770)), at == 21770)
                state, paused = self.finish61(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk62"], 21799), [])
                self.assertEqual(self.view(state, ["RouteSend61"], 21800), [])
                self.assertEqual(self.view(paused, ["RouteAsk62"], 21800), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk62"], "read", 21800),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 62], old[2], "local62", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 21800, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21800, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteAsk62", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, original)

    def test_timeouts_heads_and_twelfth_request_capacity(self):
        ref, direct, queued = self.steps62()
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome61")
            pause = self.apply(state, "helper", ["Answer", ["Number", 62], ["Rests"]], "pause62", 21821, "Pause")
            later = self.after_pause62(pause, B)[-1]
            self.check_heads(state, later, head=28)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.steps62()
        self.check_missing_records(["RouteAsk62"], direct, queued, extra=(
            (5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23), (8, ("note59", "send59")),
            (5, 28), (5, "routes", 28), (5, "sends", 27), (9, 24), (8, ("note61", "send61"))))
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 27),
            (direct, (4, 0), 29), (queued, (4, 2, "Send"), ["helper", "send59", 21648]),
            (queued, (5, 28, 1, 0), "ask51"), (queued, (8, ("note61", "send61")), queued[8]["note59", "send59"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 21769), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send59"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 21799), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 21769), (queued, (7, 0, 1), "other"), (queued, (6,), [["held61", 21770]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk62"], 21800), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.steps62()
        lost = [(28,), (24, 2, 1), (24, 2, 2), (24, 3)]
        for offset in range(0, 24, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (direct, (27, 0), ["Number", 60]), (direct, (27, 2, 1, 1), "other"),
            (direct, (27, 2, 2, 0), "Pause"), (direct, (27, 2, 2, 2), True),
            (direct, (27, 2, 2, 2), 21769), (direct, (27, 2, 2, 2), 21801),
            (direct, (26, 0), 21799), (direct, (26, 1), 29), (direct, (26, 4, 1), "other"),
            (direct, (26, 4), ["Held", "send61", "held61"]), (direct, (25, 4, 2), "East1"),
            (direct, (1, 1, 2), 26), (direct, (24, 0, 1, 2), 22),
            *((direct, (offset, 1, 2), 28 - offset // 4) for offset in range(0, 24, 4)),
            (direct, (2, 2, 2, 1), "local62"), (direct, (28, 1, 4, 1), "local62"),
            (queued, (27, 1, 1, 1), "other"), (queued, (27, 2, 0, 1), "other"),
            (queued, (27, 2, 2, 1), "input63"), (queued, (27, 2, 2, 1), "input61"),
            *((queued, path, []) for path in lost),
            *((direct, (27, 2, 2, 1), w) for w in (
                "owner61", "held61", "send61", "note61", "s61", "ask61", "resume61", "pause60", "local60",
                "send59", "pause58", "send57", "pause56", "send55", "pause54", "send53", "pause52", "send51",
                "pause50", "owner49", "pause48", "send47", "send45", "peek-21800", "peek-21821", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk62"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_first_read_after_pause62_loses_the_live_confirmation(self):
        # With no earlier Ask receipt, use the store from the sealed
        # Note for a private replay, even if the live tool was rolled back.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21800, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21800, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start61)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses60():
            helper, _, _, target = self.helper61(previous, client)
            confirm = ["Confirm", "held61", [target]]
            for buffered, pending in zip((False, True), self.delivery61(helper)[:2], strict=True):
                twins = []
                for when in (21770, 21771):
                    done = self.apply(pending, "owner", confirm, "owner61", when, "Recorded")
                    step, pause = self.finish61(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk62"], 21800)
                    self.assertEqual(view[27][2][1], ["Recorded", "owner61", when])
                    self.assertEqual(self.view(pause, ["RouteAsk62"], 21800), [])
                    self.assertEqual(self.view(pause, ["RoutePause60"], 21800), [])
                    short = self.view(pause, ["RouteArchive"], 21800)
                    events = [*view[27][2], ["Pause", "pause62", 21800]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[27][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[25], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 21800, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:24:4], projected[4][24][3]], [[]] * 8)
                        self.assertEqual([view[28], *view[3:24:4], view[24][3]], [["Unknown"]] * 8)
                    else:
                        self.assertEqual(projected[3:], [view[28], view[:25]])
                        restored = self.apply(pause, "owner", rollback, "roll", 21800, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 21800), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 512))

    def test_step_identity_and_pending_input_are_independent_of_all_twelve_bodies(self):
        cases = []
        helper59, commands, earlier = next(self.submissions59())
        for done in self.delivery59(helper59)[2:]:
            pause = self.finish59(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper61(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = earlier + (delivered,)
                pair = []
                for buffered, state in zip((False, True), self.delivery61(helper)[2:], strict=True):
                    local = self.finish61(state)[0]
                    reads, proof = self.walk(local)
                    view = reads.views[0]
                    pair.append((local, view, proof))
                    rows, verdict = evidence(submissions, buffered, "local62", view, proof, full)
                    cases.append((rows, verdict))
                    # A private replay cannot give a public RouteSend61 observation.
                    cases.append(([("DestinationSend61", *r[1:]) if r[0] == "DestinationAt62" else r
                                   for r in rows], None))
                    cases.append(([(r[0], "RouteSend61", *r[2:]) if r[0] == "Recovered61" else r
                                   for r in rows], None))

                    changes = [("other62", 21800), ("local62", 21799)]
                    if pause[2]:
                        changes += [("local60", 21800), ("resume61", 21800)]
                    for writer, when in changes:
                        other = self.apply(state, "agent", ["Step"], writer, when, "Ask")
                        self.assertTrue(self.view(other, ["RouteAsk62"], 21800))
                        if not buffered and writer in ("local60", "resume61"):
                            with self.assertRaises(ValueError):
                                self.walk(other)
                            continue
                        moved, rebuilt = self.walk(other)
                        self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                        self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                        altered = evidence(submissions, buffered, "local62", moved.views[0], rebuilt, full)
                        cases.append((altered[0], None))

                # Keep the real pending job and Step, but splice back
                # the whole history erased by Buffer 63 in both copies.
                (_, intact, old), (queued, current, proof) = pair
                self.assertEqual(intact[25:27], current[25:27])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
                mixed = [*intact[:25], *current[25:28], intact[28]]
                invented = dict(old, local=proof["local"], outcome61=dict(proof["outcome61"], buffer=intact[28]))

                def splice(command, reply):
                    if command == ["RouteAsk62"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(queued, edit=splice)
                cases.append((evidence(submissions, True, "local62", mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 96)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=80))
