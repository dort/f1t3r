"""Recover the local Step before Pause 68 can erase its writer."""
from collections import Counter
from copy import deepcopy
from itertools import product

from experiments.gslt.check_route_actions import check_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask68 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send67 import (DESTINATIONS, OUTCOMES, Reads as Original, Send67Fixture,
                                           evidence as delivery_evidence, requests)


class Reads(Original):
    model = ask.MODEL


def evidence(submissions, buffered, writer, view, proof, logs, *, submitted_at=22100, atom=None):
    """Keep the submitted Step separate from both the peek and the reconstructed local Ask."""
    atom = atom or atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    receipt = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, verdict = delivery_evidence(*submissions, True, buffered, job, receipt, proof, logs, atom=atom, at_step=True)
    pending = ["held67", "input69", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step68", atom(pending), atom(expected), writer, str(submitted_at)),
        row("Peek68", head[0], number, job, events),
        row("Local68", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # A Step requires confirmation. Keep the writer and execution height
    # together and leave the ten independent destination verdicts intact.
    return rows, (*verdict[:10], ("AtStep", writer, str(submitted_at)), *verdict[11:])


class Ask68Fixture(Send67Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)
    observed, later_at = 22100, 22127

    def steps68(self):
        _, _, pause = self.examples66()
        helper, ref, *_ = self.helper67(pause, B)
        direct, queued = (self.finish67(done)[0] for done in self.delivery67(helper)[2:])
        return ref, direct, queued

    def after_pause68(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume69"
        else:
            command, writer = ["Event", ["Number", 69], rested[1][1], "query-send"], "event69"
        heard = self.apply(rested, "agent", command, writer, 22122, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask69", 22122, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s69", 22127, "ModelStarted")
        target = [*start(asked)[1:], "s69"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s69")[0]]
        held = self.apply(won, client, report, "report69", 22127, "ModelReported")
        noted = self.apply(won, client, answer, "note69", 22127, "Note")
        return heard, asked, won, held, noted


class Ask68Tests(Ask68Fixture):
    def test_direct_through_the_next_outcome(self):
        self.check_gaps(False)

    def test_buffered_through_the_next_outcome(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Cover each surviving input journal for each previous winner.
        examples = {}
        for previous, pause in self.pauses66():
            examples.setdefault((previous, pause[7][0][1]), pause)
        self.assertEqual(len(examples), 24)
        races = replays = 0
        for pause, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper = self.helper67(pause, client, encoding)[0]
            step, rested = self.finish67(self.delivery67(helper)[2 + buffered])
            changes = (rested, *self.after_pause68(rested, client))
            for later in changes:
                self.assertEqual(self.view(later, ["RouteAsk68"], self.later_at), [])
            schedules, runs = self.replay_gaps(step, changes, heads=(31, 32))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (12_096, 4032))

    def test_pinned_step_survives_reused_reply_storage_and_five_writes(self):
        # Lose the caller's copy immediately after the first read. Advance
        # from Pause through the next Note in consecutive gaps between pages.
        for previous, client, buffered in product(self.examples66()[1:], (A, B), (False, True)):
            helper = self.helper67(previous, client)[0]
            confirmed = self.delivery67(helper)[2 + buffered]
            step, paused = self.finish67(confirmed)
            heard, asked, won, _, noted = self.after_pause68(paused, client)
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
                self.assertEqual(proof["outcome67"], expected["outcome67"])
                self.assertEqual(proof["rest66"], expected["rest66"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery67(self.helper67(pause, client)[0])[2:]) for client, pause in self.pauses66())
        self.assertEqual(self.check_rendered_steps(cases, self.finish67, 68, 22100), (16384, 4, 2048))

    def test_guard_the_joint_peek_private_step_and_eleven_seals(self):
        journals = [(f"journal{n}, input{n}", f"[], input{n}") for n in range(60, 48, -2)]
        self.check_step_guards(
            68, 31, *journals, ("input50, prior, grant, head", "evidence, prior, grant, head"),
            ('"Ask", writer, when, []', '"Ask", writer, height, []'),
            ("index, height, *checked", "index, when, *checked"),
            ('["Ask", writer, when]', '["Ask", writer, height]'))

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples66()[1:], strict=True):
            earlier = self.after_pause66(pause, client)
            helper, _, _, target = self.helper67(pause, client)
            held, queued, done, recorded = self.delivery67(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk68"], 22100), [])
            for blocked in (held, queued):
                self.assertEqual(issue(self.model, blocked, "agent", ["Step"], "early", 22070),
                                 ("Ignored", blocked, ["Quiet"], []))
            for pending in (done, recorded):
                for at in (22069, 22070):
                    trial = self.apply(pending, "agent", ["Step"], "local68", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk68"], 22070)), at == 22070)
                state, paused = self.finish67(pending)
                original = deepcopy(state)
                self.assertEqual(issue(self.model, state, "agent", ["Step"], "twice", 22100),
                                 ("Ignored", original, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteAsk68"], 22099), [])
                self.assertEqual(self.view(state, ["RouteSend67"], 22100), [])
                self.assertEqual(self.view(paused, ["RouteAsk68"], 22100), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk68"], "read", 22100),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 68], old[2], "local68", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 22100, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 22100, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteAsk68", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, original)

    def test_timeouts_heads_and_fifteenth_request_capacity(self):
        ref, direct, queued = self.steps68()
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome67")
            pause = self.apply(state, "helper", ["Answer", ["Number", 68], ["Rests"]], "pause68", 22121, "Pause")
            later = self.after_pause68(pause, B)[-1]
            self.check_heads(state, later, head=31)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.steps68()
        extra = []
        for n, turn in zip(range(27, 32), (59, 61, 63, 65, 67), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteAsk68"], direct, queued, extra=extra)
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 30),
            (direct, (4, 0), 32), (queued, (4, 2, "Send"), ["helper", "send65", 21948]),
            (queued, (5, 31, 1, 0), "ask51"), (queued, (8, ("note67", "send67")), queued[8]["note65", "send65"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 22069), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send65"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 22099), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 22069), (queued, (7, 0, 1), "other"), (queued, (6,), [["held67", 22070]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk68"], 22100), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.steps68()
        lost = [(40,), (36, 2, 1), (36, 2, 2), (36, 3)]
        for offset in range(0, 36, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (direct, (39, 0), ["Number", 66]), (direct, (39, 2, 1, 1), "other"),
            (direct, (39, 2, 2, 0), "Pause"), (direct, (39, 2, 2, 2), True),
            (direct, (39, 2, 2, 2), 22069), (direct, (39, 2, 2, 2), 22101),
            (direct, (38, 0), 22099), (direct, (38, 1), 32), (direct, (38, 4, 1), "other"),
            (direct, (38, 4), ["Held", "send67", "held67"]), (direct, (37, 4, 2), "East1"),
            (direct, (1, 1, 2), 29), (direct, (36, 0, 1, 2), 22),
            *((direct, (offset, 1, 2), 31 - offset // 4) for offset in range(0, 36, 4)),
            (direct, (2, 2, 2, 1), "local68"), (direct, (40, 1, 4, 1), "local68"),
            (queued, (39, 1, 1, 1), "other"), (queued, (39, 2, 0, 1), "other"),
            (queued, (39, 2, 2, 1), "input69"), (queued, (39, 2, 2, 1), "input67"),
            *((queued, path, []) for path in lost),
            *((direct, (39, 2, 2, 1), w) for w in (
                "owner67", "held67", "send67", "note67", "s67", "ask67", "resume67", "pause66", "local66",
                "send65", "pause64", "send63", "pause62", "send61", "pause60", "send59", "pause58", "send57", "pause56",
                "send55", "pause54", "send53", "pause52", "send51", "pause50", "owner49", "pause48", "send47", "send45",
                "peek-22100", "peek-22121", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk68"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_same_length_outcome_or_private_delivery_cannot_replace_the_ask(self):
        # The helper outcome is also 41 fields. A private delivery
        # reconstruction shares even the head and confirmation.
        for pause, client in product(self.examples66()[1:], (A, B)):
            helper = self.helper67(pause, client)[0]
            outcome = self.view(helper, ["RouteResult67"], 22100)
            for done in self.delivery67(helper)[2:]:
                step, _ = self.finish67(done)
                view = self.view(step, ["RouteAsk68"], 22100)
                delivery = self.view(done, ["RouteSend67"], 22100)
                self.assertEqual(len(view), len(outcome))
                self.assertEqual(len(view), 41)
                self.assertEqual(view[:39], delivery[:39])
                self.assertEqual(view[37], outcome[38])
                self.assertEqual(view[38][:4], outcome[39][:4])
                for other in (outcome, delivery, [*view[:38], outcome[39], *view[39:]],
                              [*delivery[:39], delivery[39], view[40]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteAsk68"])
                        reply["details"][1] = other

                    reads = Reads(step, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        ask.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteAsk68"]])

    def wide_steps68(self):
        for width, resumed, state, ref in self.wide_deliveries67():
            # A held delivery is still waiting for confirmation.
            job = state[2]
            if job and (job[0] == "Held" or job[2]):
                continue
            writer = "36".zfill(width)
            step = self.apply(state, "agent", ["Step"], writer, self.observed, "Ask")
            yield width, resumed, step, ref

    def test_wide_step_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, step, ref in self.wide_steps68():
            counts[width, resumed, bool(step[2])] += 1
            self.check_request_capacity(step, ref, "outcome67")
            _, proof = self.walk(step)
            self.assertEqual(proof["local"]["events"][-1], ["Ask", "36".zfill(width), self.observed])
        flags = (False, True)
        histories = product(product(flags, repeat=2), flags)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), histories, flags), 8))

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

        def scenarios(previous, args, logs, client, encoding, seen):
            nonlocal mutations
            # As in the outcome comparison, rotate the winners at 57 to
            # 63 while varying the last two grants independently.
            if (args[0][0][0][2].client, args[0][0][2].client, args[0][2].client, args[2].client) != (
                    client, client53, client55, B if client == A else A):
                return
            for pause, prior, records in self.histories67(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.step_cases(pause, prior, records, current, encoding, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # The two response encodings share one projection after
            # comparing request and response bytes.
            self.assertEqual(counts, dict(Delivered=180_224, NoArrival=180_224,
                                          withheld=mutations + 55 * 26 + 352 * 3))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:10], v[10][1]), verify)
        cuts = product(*[("Delivered", "NoArrival")] * 10, ("local68", "alternate68"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 352))
        # Twelve intact journals or Buffer 69 with either client. Per
        # layout omit each premise, edit each argument and swap or
        # double logs. Per recovery alter both handler counts and Step.
        self.assertEqual(layouts, 26)
        self.assertEqual(withheld, mutations + 55 * layouts + 704 * 3)

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper67(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery67(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend67"], 22100)
            twins = []
            for writer in ("local68", "alternate68"):
                state, paused = self.finish67(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk68"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 31, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 22100]]
                self.assertEqual(view, [*prior, [["Number", 68], job, path], trail])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "rest66")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "local"})
                self.assertEqual(proof["local"], dict(observed=22100, number=68, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome67"]
                self.assertEqual(item["context"], ref.full)
                response = model_body.response_bytes(answer).hex()
                self.assertEqual(item["client_response"], dict(status=200, body=response))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 31, 31, 2))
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
                                                   recover=ask.recover, height=22100)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAt68"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler67", destination) else r for r in rows], None, False
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None, False

    def test_step_identity_and_pending_input_are_independent_of_all_fifteen_bodies(self):
        cases = []
        helper65, commands, earlier = next(self.submissions65())
        for done in self.delivery65(helper65)[2:]:
            pause = self.finish65(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper67(pause, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
                full = earlier + (delivered,)
                pair = []
                for buffered, state in zip((False, True), self.delivery67(helper)[2:], strict=True):
                    local = self.finish67(state)[0]
                    reads, proof = self.walk(local)
                    view = reads.views[0]
                    pair.append((local, view, proof))
                    rows, verdict = evidence(submissions, buffered, "local68", view, proof, full)
                    cases.append((rows, verdict))
                    # A private replay cannot give a public RouteSend67 observation.
                    cases.append(([("DestinationSend67", *r[1:]) if r[0] == "DestinationAt68" else r
                                   for r in rows], None))
                    cases.append(([(r[0], "RouteSend67", *r[2:]) if r[0] == "Recovered67" else r
                                   for r in rows], None))

                    # Even exchanging both type labels cannot manufacture a
                    # public Job67 observation from the Step.
                    cases.append(([("DestinationSend67", *r[1:]) if r[0] == "DestinationAt68" else
                                  ("Recovered67", "RouteSend67", *r[2:]) if r[0] == "Recovered67" else r
                                  for r in rows], None))

                    changes = [("other68", 22100), ("local68", 22099)]
                    if pause[2]:
                        changes += [("local66", 22100), ("resume67", 22100)]
                    for writer, when in changes:
                        other = self.apply(state, "agent", ["Step"], writer, when, "Ask")
                        self.assertTrue(self.view(other, ["RouteAsk68"], 22100))
                        if not buffered and writer in ("local66", "resume67"):
                            with self.assertRaises(ValueError):
                                self.walk(other)
                            continue
                        moved, rebuilt = self.walk(other)
                        self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                        self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                        altered = evidence(submissions, buffered, "local68", moved.views[0], rebuilt, full)
                        cases.append((altered[0], None))

                # Keep the real pending job and Step, but splice back
                # the whole history erased by Buffer 69 in both copies.
                (_, intact, old), (queued, current, proof) = pair
                self.assertEqual(intact[37:39], current[37:39])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
                mixed = [*intact[:37], *current[37:40], intact[40]]
                invented = dict(old, local=proof["local"], outcome67=dict(proof["outcome67"], buffer=intact[40]))

                def splice(command, reply):
                    if command == ["RouteAsk68"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(queued, edit=splice)
                cases.append((evidence(submissions, True, "local68", mixed, invented, full)[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=96))

    def test_delayed_peek_keeps_the_step_height_through_rollback(self):
        # Step can coincide with confirmation or precede the peek by
        # one height. After direct input, Pause erases the difference.
        # Check the earlier observation against the submitted height.
        cases = []
        previous, commands, earlier = next(self.submissions65())
        for done in self.delivery65(previous)[2:]:
            pause = self.finish65(done)[1]
            for client in (A, B):
                helper, ref, answer, target = self.helper67(pause, client)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                inputs = commands, bool(pause[2]), ref, handlers, answer, row, target
                confirmed = self.delivery67(helper)[2]
                twins = []
                for when in (22070, 22099):
                    step = self.apply(confirmed, "agent", ["Step"], "local68", when, "Ask")
                    rested = self.apply(step, "helper", ["Answer", ["Number", 68], ["Rests"]],
                                        "pause68", 22121, "Pause")
                    restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", 22121, "Restored")
                    self.assertNotEqual(restored[1], step[1])
                    self.assertEqual(self.replay_gaps(step, [restored], heads=(31,)), (21, 21))
                    reads, proof = self.walk(step, later=restored)
                    local = proof["local"]
                    self.assertEqual((local["observed"], local["events"][-1]), (22100, ["Ask", "local68", when]))
                    self.assertEqual(proof["outcome67"]["request_body"], ref.request["payload"].hex())
                    args = inputs, False, "local68", reads.views[0], proof, earlier + (delivered,)
                    cases.append(evidence(*args, submitted_at=when))
                    cases.append((evidence(*args, submitted_at=22100)[0], None))
                    twins.append(restored)
                self.assertEqual(twins[0] == twins[1], not pause[2])
        self.check_sample(cases, dict(Delivered=8, withheld=8))

    def test_delayed_buffered_step_survives_pause_and_refused_rollback(self):
        # Buffer has displaced all eleven journals. Only the pending
        # input remains. A rollback cannot clear it before Resume.
        for helper, _, _ in self.observations():
            confirmed = self.delivery67(helper)[3]
            for writer, when in (("local68", 22070), ("alternate68", 22099)):
                step = self.apply(confirmed, "agent", ["Step"], writer, when, "Ask")
                pause = self.apply(step, "helper", ["Answer", ["Number", 68], ["Rests"]],
                                   "pause68", 22121, "Pause")
                same = self.apply(pause, "owner", ["Rollback", pause[1][1]], "roll", 22121, "Ignored")
                self.assertEqual(same, pause)
                heard = self.after_pause68(same, B)[0]
                self.assertEqual(self.replay_gaps(step, [pause, heard], heads=(31,)), (42, 21))
                _, proof = self.walk(step, later=heard)
                local = proof["local"]
                self.assertEqual((local["observed"], local["events"][-1]), (22100, ["Ask", writer, when]))
                self.assertEqual(proof["outcome67"]["pending_input"], ["held67", "input69", "query-send"])
                self.assertEqual(local["job"], ["Buffered", proof["outcome67"]["pending_input"], []])
                self.assertEqual([proof[k]["buffer"] for k in ("result", *OUTCOMES)], [["Unknown"]] * 11)

    def test_first_read_after_pause68_loses_the_live_confirmation(self):
        # With no earlier Ask receipt, use the store from the sealed
        # Note for a private replay, even if the live tool was rolled back.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 22100, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 22100, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start67)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses66():
            helper, _, _, target = self.helper67(previous, client)
            confirm = ["Confirm", "held67", [target]]
            for buffered, pending in zip((False, True), self.delivery67(helper)[:2], strict=True):
                twins = []
                for when in (22070, 22071):
                    done = self.apply(pending, "owner", confirm, "owner67", when, "Recorded")
                    step, pause = self.finish67(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk68"], 22100)
                    self.assertEqual(view[39][2][1], ["Recorded", "owner67", when])
                    self.assertEqual(self.view(pause, ["RouteAsk68"], 22100), [])
                    self.assertEqual(self.view(pause, ["RoutePause66"], 22100), [])
                    short = self.view(pause, ["RouteArchive"], 22100)
                    events = [*view[39][2], ["Pause", "pause68", 22100]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[39][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[37], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 22100, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:36:4], projected[4][36][3]], [[]] * 11)
                        self.assertEqual([view[40], *view[3:36:4], view[36][3]], [["Unknown"]] * 11)
                    else:
                        self.assertEqual(projected[3:], [view[40], view[:37]])
                        restored = self.apply(pause, "owner", rollback, "roll", 22100, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 22100), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 4096))

    def test_step_with_each_of_the_ten_destination_verdicts(self):
        # Pair every earlier mask with both outcomes at 67 and both Step
        # writers. Vary the two inputs and client independently of the last log.
        previous, commands, earlier = next(self.submissions65())
        cases = []
        paths = product(self.delivery65(previous)[2:], (A, B), (False, True))
        for code, (done, client, buffered) in enumerate(paths):
            pause = self.finish65(done)[1]
            helper, ref, answer, target = self.helper67(pause, client, code % 2)
            handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            submitted = commands, bool(pause[2]), ref, handlers, answer, row, target
            full, blank = earlier + (delivered,), (empty,) * 10
            confirmed = self.delivery67(helper)[2 + buffered]
            for writer in ("local68", "alternate68"):
                state = self.finish67(confirmed, writer)[0]
                reads, proof = self.walk(state)

                def make(logs):
                    return evidence(submitted, buffered, writer, reads.views[0], proof, logs)

                cuts = self.destination_logs(make, make(full), full, blank,
                                             [*DESTINATIONS, "DestinationAt68"], challenge=False)
                for mask, case in enumerate(cuts):
                    if ((mask >> 7) ^ (mask >> 2)) & 7 == code:
                        cases.append(case)
                rows, _ = make(blank)
                for name in ("Step68", "Peek68", "Local68", "Decision67", "DestinationAt68"):
                    cases.append(([r for r in rows if r[0] != name], None))
                cases.append((make(earlier + (earlier[-1],))[0], None))
                cases.append((make(earlier + (delivered * 2,))[0], None))
                # One reader cannot supply the other one's live job.
                self.assertFalse(any(r[0] == "Job67" for r in rows))
                wrong = dict(proof, local=dict(proof["local"], job=helper[2]))
                cases.append((evidence(submitted, buffered, writer, reads.views[0], wrong, blank)[0], None))
        self.assertEqual(len({v[:11] for _, v in cases if v}), 2048)
        self.check_sample(cases, dict(Delivered=1024, NoArrival=1024, withheld=128))

    def test_one_worker_among_two_steps_two_heights_and_a_displaced_journal(self):
        cases = []
        for helper, submitted, full in self.observations():
            atom = atoms()
            snapshots = {}
            for buffered, done in enumerate(self.delivery67(helper)[2:]):
                for writer, when in (("local68", 22070), ("alternate68", 22100)):
                    state = self.apply(done, "agent", ["Step"], writer, when, "Ask")
                    for at in (22100, 22101):
                        reads, proof = self.walk(state, at=at)
                        snapshots[buffered, writer, at] = reads.views[0], proof, when

            for last in ([], full[-1]):
                logs = (*full[:-1], last)
                views = {key: evidence(submitted, key[0], key[1], view, proof, logs, submitted_at=when, atom=atom)
                         for key, (view, proof, when) in snapshots.items()}
                for (buffered, writer, at), (rows, action) in views.items():
                    # Keep one worker. Even stale commands and peeks together
                    # must not select the other writer or displace this trail.
                    other = "alternate68" if writer == "local68" else "local68"
                    worker = {"Local68", "Recovered67", "OutcomeOnly67"}
                    for key in ((buffered, other, at), (1 - buffered, writer, at)):
                        stale = views[key][0]
                        mixed = rows + [r for r in stale if r[0] not in worker]
                        cases.append((mixed, action))
                        for name in worker:
                            cases.append(([r for r in mixed if r[0] != name], None))

                    # A real second Head67 can agree with Peek and Local
                    # while the request and seals were read at the first height.
                    # Joining again on the head alone would accept this splice.
                    other_at = 22101 if at == 22100 else 22100
                    second = views[buffered, writer, other_at][0]
                    prefix = [r for r in rows if r[0] not in ("Peek68", "Local68")]
                    suffix = [r for r in second if r[0] in ("Head67", "Peek68", "Local68")]
                    cases.append((prefix + suffix, None))
        self.check_sample(cases, dict(Delivered=64, NoArrival=64, withheld=448))
