"""Recover the local Step before Pause 64 can erase its writer."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask64 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send63 import (DESTINATIONS, OUTCOMES, Reads as Original, Send63Fixture,
                                           evidence as delivery_evidence, requests)


class Reads(Original):
    model = ask.MODEL


def evidence(submissions, buffered, writer, view, proof, logs, *, submitted_at=21900):
    """Keep the submitted Step separate from both the peek and the reconstructed local Ask."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    receipt = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, verdict = delivery_evidence(*submissions, True, buffered, job, receipt, proof, logs, atom=atom, at_step=True)
    pending = ["held63", "input65", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step64", atom(pending), atom(expected), writer, str(submitted_at)),
        row("Peek64", head[0], number, job, events),
        row("Local64", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # Eight independent arrivals. Confirmation is a prerequisite for Step.
    return rows, (*verdict[:8], *verdict[9:], writer)


class Ask64Fixture(Send63Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)
    observed, later_at = 21900, 21927

    def steps64(self):
        _, _, pause = self.examples62()
        helper, ref, *_ = self.helper63(pause, B)
        direct, queued = (self.finish63(done)[0] for done in self.delivery63(helper)[2:])
        return ref, direct, queued

    def after_pause64(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume65"
        else:
            command, writer = ["Event", ["Number", 65], rested[1][1], "query-send"], "event65"
        heard = self.apply(rested, "agent", command, writer, 21922, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask65", 21922, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s65", 21927, "ModelStarted")
        target = [*start(asked)[1:], "s65"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s65")[0]]
        held = self.apply(won, client, report, "report65", 21927, "ModelReported")
        noted = self.apply(won, client, answer, "note65", 21927, "Note")
        return heard, asked, won, held, noted


class Ask64Tests(Ask64Fixture):
    def test_direct_after_east_through_outcome_30(self):
        self.check_gaps(A, False)

    def test_direct_after_west_through_outcome_30(self):
        self.check_gaps(B, False)

    def test_buffered_after_east_through_outcome_30(self):
        self.check_gaps(A, True)

    def test_buffered_after_west_through_outcome_30(self):
        self.check_gaps(B, True)

    def check_gaps(self, winner, buffered):
        races = replays = 0
        for client, pause in self.pauses62():
            if client != winner:
                continue
            helper = self.helper63(pause, client)[0]
            state = self.finish63(self.delivery63(helper)[2 + buffered])[0]
            command = ["Answer", ["Number", 64], ["Rests"]]
            rested = self.apply(state, "helper", command, "pause64", 21921, "Pause")
            changes = (rested, *self.after_pause64(rested, client))
            for later in changes:
                self.assertEqual(self.view(later, ["RouteAsk64"], 21927), [])
            schedules, runs = self.replay_gaps(state, changes, heads=(29, 30))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (64_512, 21_504))

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery63(self.helper63(pause, client)[0])[2:]) for client, pause in self.pauses62())
        self.assertEqual(self.check_rendered_steps(cases, self.finish63, 64, 21900), (4096, 4, 512))

    def test_guard_the_joint_peek_private_step_and_nine_seals(self):
        self.check_step_guards(
            64, 29,
            ("latest56, previous56, journal56, input56", "latest56, previous56, [], input56"),
            ("latest54, previous54, journal54, input54", "latest54, previous54, [], input54"),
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
        mutations = 0

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.step_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # The two response encodings share one projection after
            # comparing request and response bytes.
            self.assertEqual(counts, dict(Delivered=81_920, NoArrival=81_920,
                                          withheld=mutations + 36 * 22 + 640 * 3))

        outcomes, layouts, withheld = self.compare_at63(
            client53, client55, scenarios, lambda v: (*v[:8], v[-1]), verify)
        cuts = product(*[("Delivered", "NoArrival")] * 8, ("local64", "alternate64"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 640))
        # Ten intact journals or Buffer 65 with either client. Per
        # layout omit each premise, edit each argument and swap or
        # double logs. Per recovery alter both handler counts and Step.
        self.assertEqual(layouts, 22)
        self.assertEqual(withheld, mutations + 36 * layouts + 1280 * 3)

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper63(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery63(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend63"], 21900)
            twins = []
            for writer in ("local64", "alternate64"):
                state, paused = self.finish63(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk64"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 29, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 21900]]
                self.assertEqual(view, [*prior, [["Number", 64], job, path], trail])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "local"})
                self.assertEqual(proof["local"], dict(observed=21900, number=64, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome63"]
                self.assertEqual(item["context"], ref.full)
                response = model_body.response_bytes(answer).hex()
                self.assertEqual(item["client_response"], dict(status=200, body=response))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 29, 29, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]),
                                 (pending, events, trail))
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
                                                   recover=ask.recover, height=21900)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAt64"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler63", destination) else r for r in rows], None, False
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None, False

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples62()[1:], strict=True):
            earlier = self.after_pause62(pause, client)
            helper, _, _, target = self.helper63(pause, client)
            held, queued, done, recorded = self.delivery63(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk64"], 21900), [])
            for pending in (done, recorded):
                for at in (21869, 21870):
                    trial = self.apply(pending, "agent", ["Step"], "local64", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk64"], 21870)), at == 21870)
                state, paused = self.finish63(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk64"], 21899), [])
                self.assertEqual(self.view(state, ["RouteSend63"], 21900), [])
                self.assertEqual(self.view(paused, ["RouteAsk64"], 21900), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk64"], "read", 21900),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 64], old[2], "local64", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 21900, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21900, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteAsk64", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, original)

    def test_timeouts_heads_and_thirteenth_request_capacity(self):
        ref, direct, queued = self.steps64()
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome63")
            pause = self.apply(state, "helper", ["Answer", ["Number", 64], ["Rests"]], "pause64", 21921, "Pause")
            later = self.after_pause64(pause, B)[-1]
            self.check_heads(state, later, head=29)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.steps64()
        extra = []
        for n, turn in zip((27, 28, 29), (59, 61, 63), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteAsk64"], direct, queued, extra=extra)
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 28),
            (direct, (4, 0), 30), (queued, (4, 2, "Send"), ["helper", "send61", 21748]),
            (queued, (5, 29, 1, 0), "ask51"), (queued, (8, ("note63", "send63")), queued[8]["note61", "send61"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 21869), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send61"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 21899), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 21869), (queued, (7, 0, 1), "other"), (queued, (6,), [["held63", 21870]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk64"], 21900), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.steps64()
        lost = [(32,), (28, 2, 1), (28, 2, 2), (28, 3)]
        for offset in range(0, 28, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (direct, (31, 0), ["Number", 62]), (direct, (31, 2, 1, 1), "other"),
            (direct, (31, 2, 2, 0), "Pause"), (direct, (31, 2, 2, 2), True),
            (direct, (31, 2, 2, 2), 21869), (direct, (31, 2, 2, 2), 21901),
            (direct, (30, 0), 21899), (direct, (30, 1), 30), (direct, (30, 4, 1), "other"),
            (direct, (30, 4), ["Held", "send63", "held63"]), (direct, (29, 4, 2), "East1"),
            (direct, (1, 1, 2), 27), (direct, (28, 0, 1, 2), 22),
            *((direct, (offset, 1, 2), 29 - offset // 4) for offset in range(0, 28, 4)),
            (direct, (2, 2, 2, 1), "local64"), (direct, (32, 1, 4, 1), "local64"),
            (queued, (31, 1, 1, 1), "other"), (queued, (31, 2, 0, 1), "other"),
            (queued, (31, 2, 2, 1), "input65"), (queued, (31, 2, 2, 1), "input63"),
            *((queued, path, []) for path in lost),
            *((direct, (31, 2, 2, 1), w) for w in (
                "owner63", "held63", "send63", "note63", "s63", "ask63", "resume63", "pause62", "local62",
                "send61", "pause60", "send59", "pause58", "send57", "pause56", "send55", "pause54", "send53", "pause52",
                "send51", "pause50", "owner49", "pause48", "send47", "send45", "peek-21900", "peek-21921", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk64"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_first_read_after_pause64_loses_the_live_confirmation(self):
        # With no earlier Ask receipt, use the store from the sealed
        # Note for a private replay, even if the live tool was rolled back.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21900, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21900, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start63)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses62():
            helper, _, _, target = self.helper63(previous, client)
            confirm = ["Confirm", "held63", [target]]
            for buffered, pending in zip((False, True), self.delivery63(helper)[:2], strict=True):
                twins = []
                for when in (21870, 21871):
                    done = self.apply(pending, "owner", confirm, "owner63", when, "Recorded")
                    step, pause = self.finish63(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk64"], 21900)
                    self.assertEqual(view[31][2][1], ["Recorded", "owner63", when])
                    self.assertEqual(self.view(pause, ["RouteAsk64"], 21900), [])
                    self.assertEqual(self.view(pause, ["RoutePause62"], 21900), [])
                    short = self.view(pause, ["RouteArchive"], 21900)
                    events = [*view[31][2], ["Pause", "pause64", 21900]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[31][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[29], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 21900, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:28:4], projected[4][28][3]], [[]] * 9)
                        self.assertEqual([view[32], *view[3:28:4], view[28][3]], [["Unknown"]] * 9)
                    else:
                        self.assertEqual(projected[3:], [view[32], view[:29]])
                        restored = self.apply(pause, "owner", rollback, "roll", 21900, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 21900), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 1024))

    def test_step_identity_and_pending_input_are_independent_of_all_thirteen_bodies(self):
        cases = []
        helper61, commands, earlier = next(self.submissions61())
        for done in self.delivery61(helper61)[2:]:
            pause = self.finish61(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper63(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = earlier + (delivered,)
                pair = []
                for buffered, state in zip((False, True), self.delivery63(helper)[2:], strict=True):
                    local = self.finish63(state)[0]
                    reads, proof = self.walk(local)
                    view = reads.views[0]
                    pair.append((local, view, proof))
                    rows, verdict = evidence(submissions, buffered, "local64", view, proof, full)
                    cases.append((rows, verdict))
                    # A private replay cannot give a public RouteSend63 observation.
                    cases.append(([("DestinationSend63", *r[1:]) if r[0] == "DestinationAt64" else r
                                   for r in rows], None))
                    cases.append(([(r[0], "RouteSend63", *r[2:]) if r[0] == "Recovered63" else r
                                   for r in rows], None))

                    changes = [("other64", 21900), ("local64", 21899)]
                    if pause[2]:
                        changes += [("local62", 21900), ("resume63", 21900)]
                    for writer, when in changes:
                        other = self.apply(state, "agent", ["Step"], writer, when, "Ask")
                        self.assertTrue(self.view(other, ["RouteAsk64"], 21900))
                        if not buffered and writer in ("local62", "resume63"):
                            with self.assertRaises(ValueError):
                                self.walk(other)
                            continue
                        moved, rebuilt = self.walk(other)
                        self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                        self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                        altered = evidence(submissions, buffered, "local64", moved.views[0], rebuilt, full)
                        cases.append((altered[0], None))

                # Keep the real pending job and Step, but splice back
                # the whole history erased by Buffer 65 in both copies.
                (_, intact, old), (queued, current, proof) = pair
                self.assertEqual(intact[29:31], current[29:31])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
                mixed = [*intact[:29], *current[29:32], intact[32]]
                invented = dict(old, local=proof["local"], outcome63=dict(proof["outcome63"], buffer=intact[32]))

                def splice(command, reply):
                    if command == ["RouteAsk64"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(queued, edit=splice)
                cases.append((evidence(submissions, True, "local64", mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 96)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=80))

    def test_same_length_outcome_or_private_delivery_cannot_replace_the_ask(self):
        # The helper outcome is also 33 fields. A private delivery
        # reconstruction shares even the head and confirmation.
        for pause, client in product(self.examples62()[1:], (A, B)):
            helper = self.helper63(pause, client)[0]
            outcome = self.view(helper, ["RouteResult63"], 21900)
            for done in self.delivery63(helper)[2:]:
                step, _ = self.finish63(done)
                view = self.view(step, ["RouteAsk64"], 21900)
                delivery = self.view(done, ["RouteSend63"], 21900)
                self.assertEqual(len(view), len(outcome))
                self.assertEqual(len(view), 33)
                self.assertEqual(view[:31], delivery[:31])
                self.assertEqual(view[29], outcome[30])
                self.assertEqual(view[30][:4], outcome[31][:4])
                for other in (outcome, delivery, [*view[:30], outcome[31], *view[31:]],
                              [*delivery[:31], delivery[31], view[32]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteAsk64"])
                        reply["details"][1] = other

                    reads = Reads(step, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        ask.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteAsk64"]])

    def wide_steps64(self):
        for width, resumed, state, ref in self.wide_deliveries63():
            # A held delivery is still waiting for confirmation.
            job = state[2]
            if job and (job[0] == "Held" or job[2]):
                continue
            writer = "12".zfill(width)
            step = self.apply(state, "agent", ["Step"], writer, self.observed, "Ask")
            yield width, resumed, step, ref

    def test_wide_step_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, step, ref in self.wide_steps64():
            counts[width, resumed, bool(step[2])] += 1
            self.check_request_capacity(step, ref, "outcome63")
            _, proof = self.walk(step)
            self.assertEqual(proof["local"]["events"][-1], ["Ask", "12".zfill(width), self.observed])
        self.assertEqual(counts, dict.fromkeys(product((140, 142), (False, True), (False, True)), 2))

    def test_delayed_peek_keeps_the_step_height_through_rollback(self):
        # Step can coincide with confirmation or precede the peek by
        # one height. After direct input, Pause erases the difference.
        # Check the earlier observation against the submitted height.
        cases = []
        previous, commands, earlier = next(self.submissions61())
        for done in self.delivery61(previous)[2:]:
            pause = self.finish61(done)[1]
            for client in (A, B):
                helper, ref, answer, target = self.helper63(pause, client)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                inputs = commands, bool(pause[2]), ref, handlers, answer, row, target
                confirmed = self.delivery63(helper)[2]
                twins = []
                for when in (21870, 21899):
                    step = self.apply(confirmed, "agent", ["Step"], "local64", when, "Ask")
                    rested = self.apply(step, "helper", ["Answer", ["Number", 64], ["Rests"]],
                                        "pause64", 21921, "Pause")
                    restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", 21921, "Restored")
                    self.assertNotEqual(restored[1], step[1])
                    self.assertEqual(self.replay_gaps(step, [restored], heads=(29,)), (21, 21))
                    reads, proof = self.walk(step, later=restored)
                    local = proof["local"]
                    self.assertEqual((local["observed"], local["events"][-1]), (21900, ["Ask", "local64", when]))
                    self.assertEqual(proof["outcome63"]["request_body"], ref.request["payload"].hex())
                    args = inputs, False, "local64", reads.views[0], proof, earlier + (delivered,)
                    cases.append(evidence(*args, submitted_at=when))
                    cases.append((evidence(*args, submitted_at=21900)[0], None))
                    twins.append(restored)
                self.assertEqual(twins[0] == twins[1], not pause[2])
        self.assertEqual(len(cases), 16)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=8))
