"""Recover the local Step before Pause 66 can erase its writer."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask66 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send65 import (DESTINATIONS, OUTCOMES, Reads as Original, Send65Fixture,
                                           evidence as delivery_evidence, requests)


class Reads(Original):
    model = ask.MODEL


def evidence(submissions, buffered, writer, view, proof, logs, *, submitted_at=22000):
    """Keep the submitted Step separate from both the peek and the reconstructed local Ask."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    receipt = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, verdict = delivery_evidence(*submissions, True, buffered, job, receipt, proof, logs, atom=atom, at_step=True)
    pending = ["held65", "input67", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step66", atom(pending), atom(expected), writer, str(submitted_at)),
        row("Peek66", head[0], number, job, events),
        row("Local66", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # Nine independent arrivals. Confirmation is a prerequisite for Step.
    return rows, (*verdict[:9], *verdict[10:], writer)


class Ask66Fixture(Send65Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)
    observed, later_at = 22000, 22027

    def steps66(self):
        _, _, pause = self.examples64()
        helper, ref, *_ = self.helper65(pause, B)
        direct, queued = (self.finish65(done)[0] for done in self.delivery65(helper)[2:])
        return ref, direct, queued

    def after_pause66(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume67"
        else:
            command, writer = ["Event", ["Number", 67], rested[1][1], "query-send"], "event67"
        heard = self.apply(rested, "agent", command, writer, 22022, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask67", 22022, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s67", 22027, "ModelStarted")
        target = [*start(asked)[1:], "s67"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s67")[0]]
        held = self.apply(won, client, report, "report67", 22027, "ModelReported")
        noted = self.apply(won, client, answer, "note67", 22027, "Note")
        return heard, asked, won, held, noted


class Ask66Tests(Ask66Fixture):
    def test_direct_through_the_next_outcome(self):
        self.check_gaps(False)

    def test_buffered_through_the_next_outcome(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Cover each surviving input journal for each previous winner.
        examples = {}
        for previous, pause in self.pauses64():
            examples.setdefault((previous, pause[7][0][1]), pause)
        self.assertEqual(len(examples), 22)
        races = replays = 0
        for pause, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper = self.helper65(pause, client, encoding)[0]
            step, rested = self.finish65(self.delivery65(helper)[2 + buffered])
            changes = (rested, *self.after_pause66(rested, client))
            for later in changes:
                self.assertEqual(self.view(later, ["RouteAsk66"], self.later_at), [])
            schedules, runs = self.replay_gaps(step, changes, heads=(30, 31))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (11_088, 3696))

    def test_pinned_step_survives_reused_reply_storage_and_five_writes(self):
        # Lose the caller's copy immediately after the first read. Advance
        # from Pause through the next Note in consecutive gaps between pages.
        for previous, client, buffered in product(self.examples64()[1:], (A, B), (False, True)):
            helper = self.helper65(previous, client)[0]
            confirmed = self.delivery65(helper)[2 + buffered]
            step, paused = self.finish65(confirmed)
            heard, asked, won, _, noted = self.after_pause66(paused, client)
            original, expected = self.walk(step)
            for gap in (1, 2, 3, 17):
                reads = Reads(step, self.observed)
                changes = dict(enumerate((paused, heard, asked, won, noted), gap))

                def batch(commands):
                    index = len(reads.commands)
                    if index == 1:
                        reads.views[0].clear()
                    if index in changes:
                        reads.state, reads.height = changes[index], self.later_at
                    return reads(commands)

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIs(reads.state, noted)
                self.assertEqual(reads.commands, original.commands)
                self.assertEqual(proof["local"], expected["local"])
                self.assertEqual(proof["outcome65"], expected["outcome65"])
                self.assertEqual(proof["rest64"], expected["rest64"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery65(self.helper65(pause, client)[0])[2:]) for client, pause in self.pauses64())
        self.assertEqual(self.check_rendered_steps(cases, self.finish65, 66, 22000), (8192, 4, 1024))

    def test_guard_the_joint_peek_private_step_and_ten_seals(self):
        journals = [(f"journal{n}, input{n}", f"[], input{n}") for n in range(58, 48, -2)]
        self.check_step_guards(66, 30, *journals, ("input50, prior, grant, head", "evidence, prior, grant, head"))

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples64()[1:], strict=True):
            earlier = self.after_pause64(pause, client)
            helper, _, _, target = self.helper65(pause, client)
            held, queued, done, recorded = self.delivery65(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk66"], 22000), [])
            for blocked in (held, queued):
                self.assertEqual(issue(self.model, blocked, "agent", ["Step"], "early", 21970),
                                 ("Ignored", blocked, ["Quiet"], []))
            for pending in (done, recorded):
                for at in (21969, 21970):
                    trial = self.apply(pending, "agent", ["Step"], "local66", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk66"], 21970)), at == 21970)
                state, paused = self.finish65(pending)
                original = deepcopy(state)
                self.assertEqual(issue(self.model, state, "agent", ["Step"], "twice", 22000),
                                 ("Ignored", original, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteAsk66"], 21999), [])
                self.assertEqual(self.view(state, ["RouteSend65"], 22000), [])
                self.assertEqual(self.view(paused, ["RouteAsk66"], 22000), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk66"], "read", 22000),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 66], old[2], "local66", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 22000, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 22000, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteAsk66", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, original)

    def test_timeouts_heads_and_fourteenth_request_capacity(self):
        ref, direct, queued = self.steps66()
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome65")
            pause = self.apply(state, "helper", ["Answer", ["Number", 66], ["Rests"]], "pause66", 22021, "Pause")
            later = self.after_pause66(pause, B)[-1]
            self.check_heads(state, later, head=30)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.steps66()
        extra = []
        for n, turn in zip(range(27, 31), (59, 61, 63, 65), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteAsk66"], direct, queued, extra=extra)
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 29),
            (direct, (4, 0), 31), (queued, (4, 2, "Send"), ["helper", "send63", 21848]),
            (queued, (5, 30, 1, 0), "ask51"), (queued, (8, ("note65", "send65")), queued[8]["note63", "send63"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 21969), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send63"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 21999), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 21969), (queued, (7, 0, 1), "other"), (queued, (6,), [["held65", 21970]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk66"], 22000), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.steps66()
        lost = [(36,), (32, 2, 1), (32, 2, 2), (32, 3)]
        for offset in range(0, 32, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (direct, (35, 0), ["Number", 64]), (direct, (35, 2, 1, 1), "other"),
            (direct, (35, 2, 2, 0), "Pause"), (direct, (35, 2, 2, 2), True),
            (direct, (35, 2, 2, 2), 21969), (direct, (35, 2, 2, 2), 22001),
            (direct, (34, 0), 21999), (direct, (34, 1), 31), (direct, (34, 4, 1), "other"),
            (direct, (34, 4), ["Held", "send65", "held65"]), (direct, (33, 4, 2), "East1"),
            (direct, (1, 1, 2), 28), (direct, (32, 0, 1, 2), 22),
            *((direct, (offset, 1, 2), 30 - offset // 4) for offset in range(0, 32, 4)),
            (direct, (2, 2, 2, 1), "local66"), (direct, (36, 1, 4, 1), "local66"),
            (queued, (35, 1, 1, 1), "other"), (queued, (35, 2, 0, 1), "other"),
            (queued, (35, 2, 2, 1), "input67"), (queued, (35, 2, 2, 1), "input65"),
            *((queued, path, []) for path in lost),
            *((direct, (35, 2, 2, 1), w) for w in (
                "owner65", "held65", "send65", "note65", "s65", "ask65", "resume65", "pause64", "local64",
                "send63", "pause62", "send61", "pause60", "send59", "pause58", "send57", "pause56",
                "send55", "pause54", "send53", "pause52", "send51", "pause50", "owner49", "pause48", "send47", "send45",
                "peek-22000", "peek-22021", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk66"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_same_length_outcome_or_private_delivery_cannot_replace_the_ask(self):
        # The helper outcome is also 37 fields. A private delivery
        # reconstruction shares even the head and confirmation.
        for pause, client in product(self.examples64()[1:], (A, B)):
            helper = self.helper65(pause, client)[0]
            outcome = self.view(helper, ["RouteResult65"], 22000)
            for done in self.delivery65(helper)[2:]:
                step, _ = self.finish65(done)
                view = self.view(step, ["RouteAsk66"], 22000)
                delivery = self.view(done, ["RouteSend65"], 22000)
                self.assertEqual(len(view), len(outcome))
                self.assertEqual(len(view), 37)
                self.assertEqual(view[:35], delivery[:35])
                self.assertEqual(view[33], outcome[34])
                self.assertEqual(view[34][:4], outcome[35][:4])
                for other in (outcome, delivery, [*view[:34], outcome[35], *view[35:]],
                              [*delivery[:35], delivery[35], view[36]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteAsk66"])
                        reply["details"][1] = other

                    reads = Reads(step, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        ask.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteAsk66"]])

    def wide_steps66(self):
        for width, resumed, state, ref in self.wide_deliveries65():
            # A held delivery is still waiting for confirmation.
            job = state[2]
            if job and (job[0] == "Held" or job[2]):
                continue
            writer = "24".zfill(width)
            step = self.apply(state, "agent", ["Step"], writer, self.observed, "Ask")
            yield width, resumed, step, ref

    def test_wide_step_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, step, ref in self.wide_steps66():
            counts[width, resumed, bool(step[2])] += 1
            self.check_request_capacity(step, ref, "outcome65")
            _, proof = self.walk(step)
            self.assertEqual(proof["local"]["events"][-1], ["Ask", "24".zfill(width), self.observed])
        self.assertEqual(counts, dict.fromkeys(product((140, 142), product((False, True), repeat=2), (False, True)), 4))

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
            self.assertEqual(counts, dict(Delivered=360_448, NoArrival=360_448,
                                          withheld=mutations + 45 * 24 + 1408 * 3))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:9], v[-1]), verify)
        cuts = product(*[("Delivered", "NoArrival")] * 9, ("local66", "alternate66"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 1408))
        # Eleven intact journals or Buffer 67 with either client. Per
        # layout omit each premise, edit each argument and swap or
        # double logs. Per recovery alter both handler counts and Step.
        self.assertEqual(layouts, 24)
        self.assertEqual(withheld, mutations + 45 * layouts + 2816 * 3)

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper65(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery65(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend65"], 22000)
            twins = []
            for writer in ("local66", "alternate66"):
                state, paused = self.finish65(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk66"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 30, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 22000]]
                self.assertEqual(view, [*prior, [["Number", 66], job, path], trail])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "local"})
                self.assertEqual(proof["local"], dict(observed=22000, number=66, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome65"]
                self.assertEqual(item["context"], ref.full)
                response = model_body.response_bytes(answer).hex()
                self.assertEqual(item["client_response"], dict(status=200, body=response))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 30, 30, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]),
                                 (pending, events, trail))
                self.assertEqual((item["status"], item["delivery_status"]), ("OwnerConfirmed", prior[-1][4]))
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
                                                   recover=ask.recover, height=22000)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAt66"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler65", destination) else r for r in rows], None, False
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None, False

    def test_step_identity_and_pending_input_are_independent_of_all_fourteen_bodies(self):
        cases = []
        helper63, commands, earlier = next(self.submissions63())
        for done in self.delivery63(helper63)[2:]:
            pause = self.finish63(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper65(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = earlier + (delivered,)
                pair = []
                for buffered, state in zip((False, True), self.delivery65(helper)[2:], strict=True):
                    local = self.finish65(state)[0]
                    reads, proof = self.walk(local)
                    view = reads.views[0]
                    pair.append((local, view, proof))
                    rows, verdict = evidence(submissions, buffered, "local66", view, proof, full)
                    cases.append((rows, verdict))
                    # A private replay cannot give a public RouteSend65 observation.
                    cases.append(([("DestinationSend65", *r[1:]) if r[0] == "DestinationAt66" else r
                                   for r in rows], None))
                    cases.append(([(r[0], "RouteSend65", *r[2:]) if r[0] == "Recovered65" else r
                                   for r in rows], None))

                    # Even exchanging both type labels cannot manufacture a
                    # public Job65 observation from the Step.
                    cases.append(([("DestinationSend65", *r[1:]) if r[0] == "DestinationAt66" else
                                  ("Recovered65", "RouteSend65", *r[2:]) if r[0] == "Recovered65" else r
                                  for r in rows], None))

                    changes = [("other66", 22000), ("local66", 21999)]
                    if pause[2]:
                        changes += [("local64", 22000), ("resume65", 22000)]
                    for writer, when in changes:
                        other = self.apply(state, "agent", ["Step"], writer, when, "Ask")
                        self.assertTrue(self.view(other, ["RouteAsk66"], 22000))
                        if not buffered and writer in ("local64", "resume65"):
                            with self.assertRaises(ValueError):
                                self.walk(other)
                            continue
                        moved, rebuilt = self.walk(other)
                        self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                        self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                        altered = evidence(submissions, buffered, "local66", moved.views[0], rebuilt, full)
                        cases.append((altered[0], None))

                # Keep the real pending job and Step, but splice back
                # the whole history erased by Buffer 67 in both copies.
                (_, intact, old), (queued, current, proof) = pair
                self.assertEqual(intact[33:35], current[33:35])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
                mixed = [*intact[:33], *current[33:36], intact[36]]
                invented = dict(old, local=proof["local"], outcome65=dict(proof["outcome65"], buffer=intact[36]))

                def splice(command, reply):
                    if command == ["RouteAsk66"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(queued, edit=splice)
                cases.append((evidence(submissions, True, "local66", mixed, invented, full)[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=96))

    def test_delayed_peek_keeps_the_step_height_through_rollback(self):
        # Step can coincide with confirmation or precede the peek by
        # one height. After direct input, Pause erases the difference.
        # Check the earlier observation against the submitted height.
        cases = []
        previous, commands, earlier = next(self.submissions63())
        for done in self.delivery63(previous)[2:]:
            pause = self.finish63(done)[1]
            for client in (A, B):
                helper, ref, answer, target = self.helper65(pause, client)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                inputs = commands, bool(pause[2]), ref, handlers, answer, row, target
                confirmed = self.delivery65(helper)[2]
                twins = []
                for when in (21970, 21999):
                    step = self.apply(confirmed, "agent", ["Step"], "local66", when, "Ask")
                    rested = self.apply(step, "helper", ["Answer", ["Number", 66], ["Rests"]],
                                        "pause66", 22021, "Pause")
                    restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", 22021, "Restored")
                    self.assertNotEqual(restored[1], step[1])
                    self.assertEqual(self.replay_gaps(step, [restored], heads=(30,)), (21, 21))
                    reads, proof = self.walk(step, later=restored)
                    local = proof["local"]
                    self.assertEqual((local["observed"], local["events"][-1]), (22000, ["Ask", "local66", when]))
                    self.assertEqual(proof["outcome65"]["request_body"], ref.request["payload"].hex())
                    args = inputs, False, "local66", reads.views[0], proof, earlier + (delivered,)
                    cases.append(evidence(*args, submitted_at=when))
                    cases.append((evidence(*args, submitted_at=22000)[0], None))
                    twins.append(restored)
                self.assertEqual(twins[0] == twins[1], not pause[2])
        self.check_sample(cases, dict(Delivered=8, withheld=8))

    def test_first_read_after_pause66_loses_the_live_confirmation(self):
        # With no earlier Ask receipt, use the store from the sealed
        # Note for a private replay, even if the live tool was rolled back.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 22000, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 22000, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start65)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses64():
            helper, _, _, target = self.helper65(previous, client)
            confirm = ["Confirm", "held65", [target]]
            for buffered, pending in zip((False, True), self.delivery65(helper)[:2], strict=True):
                twins = []
                for when in (21970, 21971):
                    done = self.apply(pending, "owner", confirm, "owner65", when, "Recorded")
                    step, pause = self.finish65(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk66"], 22000)
                    self.assertEqual(view[35][2][1], ["Recorded", "owner65", when])
                    self.assertEqual(self.view(pause, ["RouteAsk66"], 22000), [])
                    self.assertEqual(self.view(pause, ["RoutePause64"], 22000), [])
                    short = self.view(pause, ["RouteArchive"], 22000)
                    events = [*view[35][2], ["Pause", "pause66", 22000]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[35][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[33], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 22000, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:32:4], projected[4][32][3]], [[]] * 10)
                        self.assertEqual([view[36], *view[3:32:4], view[32][3]], [["Unknown"]] * 10)
                    else:
                        self.assertEqual(projected[3:], [view[36], view[:33]])
                        restored = self.apply(pause, "owner", rollback, "roll", 22000, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 22000), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 2048))

    def test_step_with_each_of_the_nine_destination_verdicts(self):
        # Pair every earlier mask with both outcomes at 65 and both Step
        # writers. Vary the two inputs and client independently of the last log.
        previous, commands, earlier = next(self.submissions63())
        cases = []
        paths = product(self.delivery63(previous)[2:], (A, B), (False, True))
        for code, (done, client, buffered) in enumerate(paths):
            pause = self.finish63(done)[1]
            helper, ref, answer, target = self.helper65(pause, client, code % 2)
            handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            submitted = commands, bool(pause[2]), ref, handlers, answer, row, target
            full, blank = earlier + (delivered,), (empty,) * 9
            confirmed = self.delivery65(helper)[2 + buffered]
            for writer in ("local66", "alternate66"):
                state = self.finish65(confirmed, writer)[0]
                reads, proof = self.walk(state)

                def make(logs):
                    return evidence(submitted, buffered, writer, reads.views[0], proof, logs)

                cuts = self.destination_logs(make, make(full), full, blank,
                                             [*DESTINATIONS, "DestinationAt66"], challenge=False)
                for mask, case in enumerate(cuts):
                    if ((mask >> 6) ^ (mask >> 2)) & 7 == code:
                        cases.append(case)
                rows, _ = make(blank)
                for name in ("Step66", "Peek66", "Local66", "Decision65", "DestinationAt66"):
                    cases.append(([r for r in rows if r[0] != name], None))
                cases.append((make(earlier + (earlier[-1],))[0], None))
                cases.append((make(earlier + (delivered * 2,))[0], None))
                # One reader cannot supply the other one's live job.
                self.assertFalse(any(r[0] == "Job65" for r in rows))
                wrong = dict(proof, local=dict(proof["local"], job=helper[2]))
                cases.append((evidence(submitted, buffered, writer, reads.views[0], wrong, blank)[0], None))
        self.assertEqual(len({(*v[:9], v[-1]) for _, v in cases if v}), 1024)
        self.check_sample(cases, dict(Delivered=512, NoArrival=512, withheld=128))

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 128):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i + 128]))
            self.assertEqual(counts, expected)
