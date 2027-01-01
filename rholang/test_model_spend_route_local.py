"""A first look at Step 50 must explain the same delivery and both preceding seals."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_local as local
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_transit import Reads as Original, TransitFixture, evidence as delivery_evidence


class Reads(Original):
    model = local.MODEL


def evidence(script, ref, body, accepted, buffered, writer, view, proof, handlers, arrival, log):
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    grant, head, prior, ((_, number), job, events), trail = view
    prefix = [grant, head, [trail, job[1] if job else [], events[:2]], prior]
    rows, (label, _, old, heard, route, step) = delivery_evidence(
        script, ref, body, accepted, buffered, True, prefix, proof, handlers, arrival, log, atom=atom)
    pending = ["held49", "input51", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if buffered else []
    recovered = proof["local"]
    rows.extend([
        ("Step50", atom(pending), atom(expected), writer, "21232"),
        row("Peek", head[0], number, job, events),
        row("Local", recovered["observed"], recovered["number"], recovered["job"], recovered["events"]),
    ])
    return rows, (label, old, heard, route, step, writer)


class LocalFixture(TransitFixture):
    model = local.MODEL
    pages = Reads

    def walk(self, state, *, at=21232, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21258
            return reads(commands)

        return reads, local.recover(RUN, batch, [], capacity=capacity)

    def confirmed49(self, resumed=True, queued=True, client=A):
        _, _, _, (_, _, _, helper) = self.results49(self.opening(resumed, queued), client)
        return self.deliveries49(helper)[1][1::2]

    def after_step(self, state, client=A):
        # The last read before the last gap is at 21252.
        pause = ["Answer", ["Number", 50], ["Rests"]]
        rested = self.apply(state, "helper", pause, "pause50", 21252, "Pause")
        return rested, *self.after_pause50(rested, client)

    def after_pause50(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume51"
        else:
            command, writer = ["Event", ["Number", 51], rested[1][1], "query-send"], "event51"
        heard = self.apply(rested, "agent", command, writer, 21253, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask51", 21253, "Ask")
        claim51 = tagged(start(asked), routed.ROUTES[client])
        if client == B:
            # The peer cannot claim the new question during A's inclusive window.
            self.apply(asked, client, claim51, "early51", 21257, "Ignored")
        won = self.apply(asked, client, claim51, "s51", 21258, "ModelStarted")
        claim = [*start(asked)[1:], "s51"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s51")[0]]
        held = self.apply(won, client, report, "report51", 21258, "ModelReported")
        noted = self.apply(won, client, answer, "note51", 21258, "Note")
        return heard, asked, won, held, noted


class LocalTests(LocalFixture):
    def test_original_step_and_independent_destination_against_fresh_workers(self):
        cases, controls = [], []
        prefix = self.first_three()
        for peer, encoding, writer in product((A, B), (0, 1), ("event47", "resume47", "alternate47")):
            for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                for client in (A, B):
                    self.compare_local(script, opened, client, 1 - encoding, cases, controls)
        self.assertEqual((len(cases), len(controls)), (384, 656))
        swap = {"East1": "West1", "West1": "East1"}
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
            controls.append(([tuple(swap.get(x, x) for x in row) for row in rows], None))
        self.assertEqual(len(controls), 81_680)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(8):
                group = cases[part::8] + controls[part::8]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(NoArrival=192, Delivered=192, withheld=len(controls)))

    def compare_local(self, script, opened, client, encoding, cases, controls):
        _, ref, body, (_, _, _, helper) = self.results49(opened, client, encoding)
        accepted, states = self.deliveries49(helper)
        handlers, arrival, empty, delivered = self.logs49(routed.ROUTES[client], ref, body, accepted)
        for buffered, pending in zip((False, True), states[1::2], strict=True):
            saved, head, (trail, queued, events), prior = self.view(pending, ["RouteTransit"], 21232)
            twins = []
            for writer in ("local50", "alternate50"):
                state = self.apply(pending, "agent", ["Step"], writer, 21232, "Ask")
                self.assertEqual((state[4:6], state[8:]), (pending[4:6], pending[8:]))
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=local.recover, height=21232)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteLocal"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 22, [20, "ask45", "s45"]])
                observed = [*events, ["Ask", writer, 21232]]
                job = ["Buffered", queued, []] if buffered else []
                view = reads.views[0]
                self.assertEqual(view, [saved, head, prior, [["Number", 50], job, observed], trail])
                self.assertEqual(set(proof), {*KEYS, "outcome", "prior_rest", "local"})
                self.assertEqual(proof["local"], dict(number=50, job=job, observed=21232, events=observed))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                item = proof["outcome"]
                self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(body).hex()))
                self.assertEqual((item["status"], item["spent"], item["cap"]), ("OwnerConfirmed", 1, 2))
                self.assertEqual((item["destination"], item["provider"]), ("Unknown", None))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]),
                                 (queued, events, trail))
                self.assertEqual(trail == ["Unknown"], buffered)
                self.assertEqual(proof["prior_rest"]["events"], ["Unknown"] if buffered else script.events)
                self.assertEqual(proof["result"]["buffer"], ["Unknown"] if buffered or script.job else script.trail)
                args = script, ref, body, accepted, buffered, writer, view, proof, handlers, arrival
                for log in (empty, delivered):
                    cases.append(evidence(*args, log))
                for wrong in (delivered * 2, [[*accepted[:-1], "send47"]]):
                    controls.append((evidence(*args, wrong)[0], None))
                if not buffered and (script.job or script.trail):
                    # A different Resume writer can produce exactly these six requests.
                    changed = deepcopy(state)
                    changed[7][1][4][1] = "otherResume"
                    moved, rebuilt = self.walk(changed)
                    for name in (*KEYS, "outcome"):
                        self.assertEqual(rebuilt[name]["request_body"], proof[name]["request_body"])
                    rows, _ = evidence(script, ref, body, accepted, buffered, writer, moved.views[0], rebuilt,
                                       handlers, arrival, delivered)
                    controls.append((rows, None))
                twins.append((writer, view, proof))
            # Either writer is self-consistent. Only the submitted Step distinguishes them.
            for (writer, _, first), (_, view, other) in (twins, twins[::-1]):
                self.assertEqual({**first, "local": other["local"]}, other)
                self.assertNotEqual(first["local"], other["local"])
                rows, _ = evidence(script, ref, body, accepted, buffered, writer, view, other,
                                   handlers, arrival, delivered)
                controls.append((rows, None))

    def test_first_observation_survives_pause_to_outcome_23_in_every_gap(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for pending in self.confirmed49(resumed, queued, client):
                state, _ = self.finish49(pending)
                reads, expected = self.walk(state)
                for stage, later in enumerate(self.after_step(state, client)):
                    self.assertEqual(self.view(later, ["RouteLocal"], 21258), [])
                    self.assertEqual(later[4][0], 23 if stage >= 4 else 22)
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=queued, stage=stage, gap=gap):
                            moved, proof = self.walk(state, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = later[4][0]  # RouteHistory has already seen this count.
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for name in ("local", "outcome", "prior_rest"):
                                self.assertEqual(proof[name], expected[name])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_replay_keeps_an_older_pause_and_checks_this_ask_against_the_same_cell(self):
        for resumed, queued in product((False, True), repeat=2):
            opened = self.opening(resumed, queued)
            _, _, _, (_, _, _, helper) = self.results49(opened, A)
            accepted, states = self.deliveries49(helper)
            for earlier in (helper, *states):
                self.assertEqual(self.view(earlier, ["RouteLocal"], 21232), [])
            for buffered, pending in zip((False, True), states[1::2], strict=True):
                state, _ = self.finish49(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteLocal"], 21231), [])
                for at in (21209, 21210):
                    same = self.apply(pending, "agent", ["Step"], "local50", at, "Ask")
                    self.assertEqual(bool(self.view(same, ["RouteLocal"], 21210)), at == 21210)
                    if at == 21210:
                        self.assertEqual(self.walk(same, at=at)[1]["local"]["events"][-1], ["Ask", "local50", at])
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteLocal"], "read", 21232),
                                     ("Ignored", state, ["Quiet"], []))
                for client in (A, B):
                    self.apply(state, client, tagged(start(opened), routed.ROUTES[client]), "again", 21232, "Ignored")
                self.apply(state, "helper", ["Start", accepted[2]], "repeat", 21232, "Ignored")
                for path in ((5, 20), (5, 21), (5, 22), (5, "sends", 20), (5, "sends", 21),
                             (5, "routes", 22), (8, ("note49", "send49")), (8, ("note47", "send47")),
                             (8, ("note45", "send45")), (9, 17), (9, 18)):
                    missing = deepcopy(state)
                    data = missing
                    for key in path[:-1]:
                        data = data[key]
                    del data[path[-1]]
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteLocal"], "read", 21232))
                changes = [
                    ((0, 2), ["At", ["Zero"]]), ((4, 3, 1), 2), ((4, 2, "Send"), ["helper", "send47", 21194]),
                    ((5, 22, 1, 0), "ask45"), ((5, "sends", 20, 1), []), ((5, "sends", 21, 1), []),
                    ((8, ("note49", "send49")), state[8]["note47", "send47"]),
                ]
                if buffered:
                    changes.extend([((7, 1, 2, 0), "Pause"), ((7, 1, 1, 1), "other"), ((7, 1, 2, 2), 21209),
                                    ((7,), pending[7]), ((7, 0, 1), "other"), ((6,), states[1][6])])
                else:
                    changes.extend([((6,), pending[6]), ((6, 1, 0), "other"), ((6, 2, 1), 21209)])
                    if queued:
                        changes.extend([((7, 2), []), ((7, 2, 1), "send47"), ((7, 2, 4), "other"),
                                        ((7, 2, 5), 21231), ((6, 2, 0), "other")])
                    elif resumed:
                        changes.extend([((7, 2, 1), "send45"), ((7, 2, 6, 1), "other"), ((7, 2, 6, 2), 21201)])
                for path, value in changes:
                    changed = deepcopy(state)
                    replace(changed, path, value)
                    with self.subTest(path=path, buffered=buffered, queued=queued, resumed=resumed):
                        self.assertEqual(self.view(changed, ["RouteLocal"], 21232), [])
                self.assertEqual(state, original)

    def test_worker_requires_one_history_and_distinct_writers(self):
        direct, buffered = (self.finish49(s)[0] for s in self.confirmed49())
        older = self.finish49(self.confirmed49(True, False)[0])[0]
        for state, path, value in (
            (direct, (3, 0), ["Number", 48]), (direct, (3, 2, 1, 1), "other"),
            (direct, (3, 2, 2, 0), "Pause"), (direct, (3, 2, 2, 2), True),
            (direct, (3, 2, 2, 2), 21209), (direct, (3, 2, 2, 2), 21233),
            (direct, (1, 0), 21231), (direct, (1, 1), 23), (direct, (1, 4, 1), "other"),
            (direct, (2, 0, 1, 2), 22), (direct, (2, 1, 1, 2), 20), (direct, (2, 2, 2, 3, 1), "other"),
            (direct, (4, 1, 4, 1), "local50"), (older, (2, 3, 1, 4, 1), "local50"),
            (buffered, (4,), []), (buffered, (2, 3), []), (buffered, (2, 2, 1), []),
            (buffered, (3, 1, 1, 1), "other"), (buffered, (3, 2, 0, 1), "other"),
            (buffered, (3, 2, 2, 1), "input51"), (buffered, (3, 2, 2, 1), "input49"),
            *((direct, (3, 2, 2, 1), writer) for writer in (
                "send49", "note49", "s49", "ask49", "resume49", "pause48", "owner47", "send45",
                "peek-21232", "peek-21253", "")),
        ):
            def edit(command, reply):
                if command == ["RouteLocal"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_counts_cannot_regress_or_jump_past_the_next_outcome(self):
        state, _ = self.finish49(self.confirmed49()[1])
        later = self.after_step(state)[-1]
        for name, path, value in (
            ("RouteHistory", (2,), 21), ("RouteHistory", (2,), 24),
            ("ReleaseHistory", (2, 2), 22), ("ReleaseHistory", (2, 2), 24),
            ("RoutePair", (1, 2), 22), ("RoutePair", (2, 0, 2), 22), ("RoutePair", (2, 1, 2), 22),
            ("SpendPrior", (0, 2), 22), ("SpendPrior", (1, 2), 22), ("SpendPrior", (1, 2), 24),
        ):
            def edit(command, reply):
                if command[0] == name:
                    replace(reply["details"][1], path, value)

            with self.subTest(name=name, path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, later=later, edit=edit)

    def test_stop_on_every_missing_read_and_at_the_sixth_request_limit(self):
        _, ref, _, (_, _, _, helper) = self.results49(self.opening(), B)
        state, _ = self.finish49(self.deliveries49(helper)[1][-1])
        for stop in range(22):
            reads = Reads(state, 21232)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                local.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(state, capacity=limit)
        self.assertEqual(self.walk(state, capacity=size)[1]["outcome"]["request_body"], ref.request["payload"].hex())

    def test_guard_the_joint_peek_and_the_private_replay(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteLocal"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                 ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeLocal(", (
                ('["Ask", _, _, _, _, _]', '["Ask", _, _, _, _, _, _]'), ("prior, [a, b]", "[], [a, b]"),
                ("[ref, [a, b], []]", "[ref, [], []]"), ('rewrite!("agent"', 'rewrite!("helper"'),
                ('trackFollowing!(trail', 'trackFollowing!([]'), ("updated == journal.nth(1)", "true"),
                ("when > height", "false"), ("routeTransit!(before", "routeReceipt!(before"),
                ("trail, marker", "trail, []"), ("when < confirmed", "false"),
                ('["Ask", writer, when]', '["Ask", owner, when]'), ("]], input]", "]], []]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_look_after_pause50_needs_the_sealed_store_and_the_earlier_helper(self):
        def replay(state):
            # Use the new Rest alone. RouteClosed has checked the two latest
            # seals, but can pass through a Pause from an even older turn.
            closed = self.model.route_closed(state, RUN, 21233, "read", A)
            latest, prior, (_, job, events), _ = closed
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            if job:
                prefix = []  # Buffer displaced both earlier inputs.
            elif events:
                prefix = [*state[7][:2], []]  # Remove only the result for 50.
            else:
                prefix = state[7]  # Event 49 may have left Pause 48 in place.
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21233, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.route_winner)
            return model_flat.pack(result)

        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            _, _, _, (_, _, _, helper) = self.results49(self.opening(resumed, queued), client)
            accepted, states = self.deliveries49(helper)
            confirm = ["Confirm", "held49", [accepted]]
            for buffered, pending in zip((False, True), states[::2], strict=True):
                pauses = []
                for when in (21210, 21211):
                    recorded = self.apply(pending, "owner", confirm, "owner49", when, "Recorded")
                    step, state = self.finish49(recorded)
                    pauses.append(state)
                    saved, _, prior, (_, job, events), trail = self.view(step, ["RouteLocal"], 21233)
                    self.assertEqual(self.view(state, ["RouteLocal"], 21233), [])
                    sealed = self.view(state, ["RouteClosed"], 21233)
                    kept = [*events, ["Pause", "pause50", 21233]]
                    self.assertEqual(sealed[2], [["Number", 50], job, kept if buffered else kept[2:] if queued else []])
                    projected = replay(state)
                    self.assertEqual((projected[1], projected[4][:2]), (saved, prior[:2]))
                    rollback = ["Rollback", state[1][1]]
                    if buffered:
                        self.apply(state, "owner", rollback, "rollback", 21233, "Ignored")
                        # The synthetic empty prefix cannot establish Event.
                        self.assertEqual((projected[3], projected[4][3]), ([], []))
                        self.assertEqual((trail, prior[3], prior[2][1:]), (["Unknown"], ["Unknown"], [["Unknown"]] * 2))
                    else:
                        self.assertEqual(projected[3:], [trail, prior])
                        restored = self.apply(state, "owner", rollback, "rollback", 21233, "Restored")
                        self.assertNotEqual(restored[1], state[1])
                        self.assertEqual(replay(restored), projected)
                        if resumed and not queued:
                            changed = deepcopy(state)
                            changed[7][2][1] = "send45"
                            self.assertEqual(self.view(changed, ["RouteClosed"], 21233), sealed)
                            self.assertEqual(replay(changed), [])
                self.assertEqual(pauses[0] == pauses[1], not buffered)
