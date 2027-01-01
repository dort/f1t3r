"""First runner read during delivery of 49, with or without Buffer 51."""
import base64
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_transit as transit)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_snapshot import Reads as Original, SnapshotFixture, evidence as outcome_evidence
from .test_query_start import CHECKOUT


class Reads(Original):
    model = transit.MODEL


def evidence(script, ref, body, accepted, buffered, confirmed, view, proof, handlers, arrival, log, *, atom=None):
    """Compare actual submissions and logs, including an empty log after confirmation."""
    atom = atom or atoms()
    saved, head, (trail, pending, events), prior = view
    item = proof["outcome"]
    status = "OwnerConfirmed" if confirmed else "Held"
    phase = [status, "send49", "held49", *(["owner49"] if confirmed else [])]
    expected = [["Buffered", "input51", 21209]] if buffered else [["Held", "held49", 21208]]
    if confirmed:
        expected.append(["Recorded", "owner49", 21210])
    queued = ["held49", "input51", "query-send"] if buffered else []
    snapshot = ["Helper", saved, head, trail, prior]
    rows, (_, old, writer, route, step) = outcome_evidence(
        script, ref, body, status, snapshot, proof, handlers, arrival, atom=atom, displaced=buffered)
    if buffered:
        rows.extend([("Buffer51", ref.full[2][1], atom(queued)), ("Queued", atom(pending))])
    _, note, delivery, _ = head[2][1]
    rows.extend([
        ("HelperStart", atom(accepted[2]), atom(["helper", "send49", 21207]), atom([accepted])),
        ("Decision", atom([accepted]), status, atom(phase), atom(queued), atom(expected)),
        ("Receipt", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("RecoveredAtStep" if "local" in proof else "Recovered", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("Destination", atom([accepted]), atom(log)),
    ])
    return rows, ("Delivered" if log else "NoArrival", status, old, writer, route, step)


class TransitFixture(SnapshotFixture):
    model = transit.MODEL
    pages = Reads

    def walk(self, state, *, at=21210, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21233
            return reads(commands)

        return reads, transit.recover(RUN, batch, [], capacity=capacity)

    def deliveries49(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send49"], "held49", 21208, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held49", "query-send"], "input51", 21209, "Buffered")
        accepted = ["Accepted", RUN, offer, "send49"]
        confirm = ["Confirm", "held49", [accepted]]
        done = self.apply(held, "owner", confirm, "owner49", 21210, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner49", 21210, "Recorded")
        return accepted, (held, done, queued, recorded)

    def finish49(self, state):
        local = self.apply(state, "agent", ["Step"], "local50", 21232, "Ask")
        pause = ["Answer", ["Number", 50], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause50", 21233, "Pause")

    def logs49(self, route, ref, body, accepted):
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            log = Path(root) / route
            response = model_body.response_bytes(body)
            self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, response), (200, response))
            arrival, = helpers.read(log)
            destination = Path(root) / "destination"
            destination.touch()
            empty = helpers.read(destination)
            helpers.append(destination, accepted)
            delivered = helpers.read(destination)
        return handlers, arrival, empty, delivered


class TransitTests(TransitFixture):
    def test_both_seals_and_delivery_against_commands_and_separate_logs(self):
        cases, controls = [], []
        prefix = self.first_three()
        for peer, encoding in product((A, B), (0, 1)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                    _, opened, *_ = self.later_states(paused, intake_at=21200)
                    for client in (A, B):
                        self.compare_delivery(script, opened, client, 1 - encoding, twins, cases, controls)
        self.assertEqual((len(cases), len(controls)), (384, 736))
        swap = {"East1": "West1", "West1": "East1"}
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
            controls.append(([tuple(swap.get(x, x) for x in row) for row in rows], None))
        self.assertEqual(len(controls), 73_696)
        if os.getenv("MORK_BIN"):
            # Keep each comparison small enough for the debug build.
            counts = Counter()
            for part in range(8):
                group = cases[part::8] + controls[part::8]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=192, NoArrival=192, withheld=len(controls)))

    def compare_delivery(self, script, opened, client, encoding, twins, cases, controls):
        _, ref, body, (_, _, _, helper) = self.results49(opened, client, encoding)
        accepted, states = self.deliveries49(helper)
        original = self.view(helper, ["RouteSnapshot"], 21210)
        route = routed.ROUTES[client]
        handlers, arrival, empty, delivered = self.logs49(route, ref, body, accepted)
        response = model_body.response_bytes(body)
        for (buffered, confirmed), state in zip(product((False, True), repeat=2), states, strict=True):
            reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                          recover=transit.recover, height=21210)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteTransit"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 22, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21210)
            self.assertEqual(view[:3], [saved, head, journal])
            self.assertEqual(seal, [view[3][0][0], [21210, 21, 22, *view[3][0][1][3:]]])
            self.assertEqual(view[3][:2], original[4][:2])
            self.assertEqual((saved, head[:4]), (original[1], original[2][:4]))
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "outcome"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            item = proof["outcome"]
            self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
            self.assertEqual(item["client_response"], dict(status=200, body=response.hex()))
            self.assertEqual((item["model_route"], item["position"], item["spent"], item["cap"]), (route, 22, 1, 2))
            self.assertEqual((item["provider"], item["destination"]), (None, "Unknown"))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held49", "input51", "query-send"] if buffered else [])
            self.assertEqual(item["delivery_status"], head[4])
            self.assertEqual(item["delivery_events"], journal[2])
            self.assertEqual(item["buffer"], ["Unknown"] if buffered else original[3])
            self.assertEqual(proof["result"]["buffer"], ["Unknown"] if buffered or script.job else script.trail)
            rest = proof["prior_rest"]
            self.assertEqual(rest["events"], ["Unknown"] if buffered else script.events)
            self.assertEqual(rest["job"], ["Unknown"] if buffered else script.job)
            self.assertEqual(rest["pause"], "pause48")
            args = script, ref, body, accepted, buffered, confirmed
            for records in (empty, delivered):
                cases.append(evidence(*args, view, proof, handlers, arrival, records))
            for wrong in (delivered * 2, [[*accepted[:-1], "send47"]]):
                controls.append((evidence(*args, view, proof, handlers, arrival, wrong)[0], None))
            other = model_body.response_bytes(model_body.reports("s49")[1 - encoding])
            altered = dict(arrival, response_body=base64.b64encode(other).decode())
            controls.append((evidence(*args, view, proof, handlers, altered, delivered)[0], None))
            if buffered:
                # Even matching original histories are no longer supported by this peek.
                false_view = [saved, head, [original[3], *journal[1:]], original[4]]
                earlier = dict(rest, job=script.job, events=script.events, step="local48" if script.events else None,
                               confirmed=21197 if script.job else None)
                false_proof = dict(proof, outcome=dict(item, buffer=original[3]),
                                   result=dict(proof["result"], buffer=original[4][3]), prior_rest=earlier)
                controls.append((evidence(*args, false_view, false_proof, handlers, arrival, delivered)[0], None))
            else:
                self.assertEqual(view[3], original[4])
                if script.job:
                    changed = deepcopy(state)
                    changed[7][1][4][1] = "alternate49"
                    alt, rebuilt = self.walk(changed)
                    self.assertEqual(rebuilt["outcome"]["request_body"], item["request_body"])
                    controls.append((evidence(*args, alt.views[0], rebuilt, handlers, arrival, delivered)[0], None))
            key = bool(script.job), client, buffered, confirmed
            if script.writer == "resume47":
                twins[key] = state, view, proof
            elif script.writer == "alternate47":
                twin, prior, old = twins[key]
                self.assertEqual((state, view, proof) == (twin, prior, old), buffered or bool(script.job))
                if not buffered and not script.job:
                    self.assertEqual(view[:3], prior[:3])
                    self.assertNotEqual(view[3], prior[3])
                    controls.append((evidence(*args, prior, old, handlers, arrival, delivered)[0], None))

    def test_all_gaps_through_lost_journals_confirmations_and_pause(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            _, _, _, (_, _, _, helper) = self.results49(self.opening(resumed, queued), client)
            accepted, (held, done, pending, recorded) = self.deliveries49(helper)
            # The last read before any of these changes can be at 21230.
            buffer = self.apply(held, "agent", ["Buffer", "held49", "query-send"], "input51", 21230, "Buffered")
            confirm = ["Confirm", "held49", [accepted]]
            direct = self.apply(held, "owner", confirm, "owner49", 21231, "Recorded")
            later = self.apply(buffer, "owner", confirm, "owner49", 21231, "Recorded")
            updated = self.apply(pending, "owner", confirm, "owner49", 21231, "Recorded")
            for initial, changes in ((held, [buffer, direct, later, *self.finish49(later)]),
                                     (pending, [updated, *self.finish49(updated)]),
                                     (done, self.finish49(done)), (recorded, self.finish49(recorded))):
                reads, expected = self.walk(initial)
                for final in changes:
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=queued, client=client, gap=gap):
                            moved, proof = self.walk(initial, later=final, gap=gap)
                            self.assertEqual(moved.commands, reads.commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("outcome", "prior_rest", "result"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_can_read_a_matching_delivery_and_both_seals(self):
        opened = self.opening()
        won, _, _, states = self.results49(opened, B)
        accepted, delivery = self.deliveries49(states[-1])
        held, done, queued, recorded = delivery
        for state in (opened, won, *states, *self.finish49(done), *self.finish49(recorded)):
            self.assertEqual(self.view(state, ["RouteTransit"], 21233), [])
        for state in delivery:
            original = deepcopy(state)
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, state, role, ["RouteTransit"], "read", 21210),
                                 ("Ignored", state, ["Quiet"], []))
            for role in (A, B):
                self.apply(state, role, tagged(start(opened), routed.ROUTES[role]), "again", 21211, "Ignored")
            self.apply(state, "helper", ["Start", accepted[2]], "repeat", 21211, "Ignored")
            self.assertEqual(self.view(state, ["RouteTransit"], 21207), [])
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 1, 0), "ask47"), ((4, 2, "s49"), ["Released"]),
                ((4, 2, "Send"), ["helper", "send47", 21194]), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 3, 1), 2), ((5, 22, 1, 0), "ask45"), ((5, "routes", 22, 6), 21204),
                ((5, "sends", 21, 1), []), ((5, "sends", 20, 1), []), ((6,), opened[6]),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteTransit"], 21210), [])
            for path in ((5, 22), (5, 21), (5, 20), (5, "routes", 22), (5, "routes", 21), (5, "routes", 20),
                         (5, "sends", 21), (5, "sends", 20), (8, ("note45", "send45")),
                         (8, ("note47", "send47")), (9, 17), (9, 18)):
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteTransit"], "read", 21210))
            self.assertEqual(state, original)
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21206), (held, (7, 1, 4, 2), 21201),
            (done, (6,), held[6]), (done, (6, 1, 1), 21207), (done, (7, 1, 5, 1), "ask47"),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21206), (queued, (7, 2), ["Ask"]),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21208), (recorded, (7,), queued[7]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteTransit"], 21210), [])
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note49", "send49"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteTransit"], "read", 21210))
            changed = deepcopy(state)
            changed[8]["note49", "send49"] = state[8]["note47", "send47"]
            self.assertEqual(self.view(changed, ["RouteTransit"], 21210), [])

    def test_event49_preserves_the_earlier_resume_and_its_bounds(self):
        _, _, (_, done, _, _) = self.stages(True)
        _, paused, _ = self.close_turn(done)
        for at in (21198, 21199):
            _, opened, *_ = self.later_states(paused, intake_at=at)
            _, _, offered, _ = self.outcomes49(opened, A, 21199, 21206)
            send = ["Start", model_flat.pack(offered[2][1])]
            helper = self.apply(offered, "helper", send, "send49", 21207, "Started")
            for state in self.deliveries49(helper)[1][:2]:
                self.assertTrue(self.view(state, ["RouteReceipt"], 21210))
                self.assertEqual(bool(self.view(state, ["RouteTransit"], 21210)), at == 21199)
                if at == 21199:
                    self.assertEqual(self.walk(state)[1]["prior_rest"]["events"][-1], ["Pause", "pause48", at])
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertTrue(self.view(changed, ["RouteReceipt"], 21210))
                    self.assertEqual(self.view(changed, ["RouteTransit"], 21210), [])

    def test_worker_rejects_invented_histories_and_mixed_delivery_rows(self):
        _, _, _, (_, _, _, helper) = self.results49(self.opening(), B)
        _, (held, done, queued, recorded) = self.deliveries49(helper)
        for state, path, value in (
            (held, (0, 4, 2), "East1"), (held, (1, 4, 1), "other"), (held, (1, 4, 2), "other"),
            (held, (1, 4), ["Started", "send49"]), (held, (1, 1), 21), (held, (1, 0), 21209),
            (held, (2, 0), []), (held, (2, 0, 1, 4, 1), "held49"), (held, (2, 2, 0, 2), 21206),
            (held, (2, 2, 0, 2), True), (done, (2, 0, 1, 4, 1), "owner49"), (done, (1, 4, 3), "other"),
            (done, (3, 0, 1, 2), 22), (done, (3, 1, 1, 2), 20), (done, (3, 2, 2, 2, 1), "owner49"),
            (done, (2, 2, 1, 2), 21207), (done, (2, 2, 1, 2), 21211), (done, (2, 2, 1, 1), "other"),
            (queued, (2, 0), []), (queued, (2, 0), held[7]), (queued, (2, 1), []),
            (queued, (2, 1, 1), "other"), (queued, (2, 2, 0, 1), "other"), (queued, (2, 1, 0), "other"),
            (queued, (3, 3), []), (queued, (3, 2, 0), ["Number", 50]), (queued, (3, 2, 1), []),
            (recorded, (3, 2, 2), []), (recorded, (2, 2, 1, 2), 21208), (recorded, (2, 2, 0, 2), 21211),
            (recorded, (2, 2, 1, 2), False), (recorded, (1, 2, 1, 2, 2), 21205),
        ):
            def edit(command, reply):
                if command == ["RouteTransit"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        def regress(command, reply):
            if command == ["RouteHistory", 19]:
                reply["details"][1][2] = 21

        def collide(command, reply):
            if command == ["RouteTransit"]:
                _, _, (_, pending, events), _ = reply["details"][1]
                pending[1] = events[0][1] = "send47"

        for state in (held, done, queued, recorded):
            with self.assertRaisesRegex(ValueError, "regressed sealed history"):
                self.walk(state, edit=regress)
        for state in (queued, recorded):
            with self.assertRaises(ValueError):
                self.walk(state, edit=collide)

    def test_stop_at_every_lost_read_and_at_the_sixth_request_limit(self):
        _, ref, _, (_, _, _, helper) = self.results49(self.opening(), B)
        _, (_, _, _, recorded) = self.deliveries49(helper)
        for stop in range(22):
            reads = Reads(recorded, 21210)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                transit.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(recorded, capacity=limit)
        self.assertEqual(self.walk(recorded, capacity=size)[1]["outcome"]["request_body"], ref.request["payload"].hex())

    def test_only_a_checked_buffer_can_displace_the_two_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteTransit"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeTransit(", (
                ("routeHelper!(facts", "routeHelper!([]"), ("ref == queued", "true"), ("writer == owner", "true"),
                ("winner == sender", "true"), ("at < sent", "false"), ("head == count", "true"),
                ("debit == index.nth(3)", "true"), ('routeWinner!(', 'routeGrant!('),
                ("proof.nth(0), []", "[], []"), ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("grant == saved", "true"), ("position, position", "position, count"),
                ("trail, [seal, older", "trail, [older, seal"), ("queued == []", "true"),
                ("[trail, [], proof.nth(2)]", "[[], [], proof.nth(2)]"), ("result.nth(3)", "[]"),
                ('[["Unknown"], queued', '[[], queued'), ('["Unknown"], ["Unknown"]', '[], []'))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_a_first_observation_after_step50_can_still_check(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for resumed, queued, peer, client in product((False, True), (False, True), (A, B), (A, B)):
            _, _, _, (_, _, _, helper) = self.results49(self.opening(resumed, queued, peer), client)
            _, deliveries = self.deliveries49(helper)
            for buffered, pending in zip((False, True), deliveries[1::2], strict=True):
                grant, head, journal, prior = self.view(pending, ["RouteTransit"], 21232)
                pauses = []
                for writer in ("local50", "alternate50"):
                    local = self.apply(pending, "agent", ["Step"], writer, 21232, "Ask")
                    self.assertEqual(self.view(local, ["RouteTransit"], 21232), [])
                    following = self.view(local, ["RouteFollowing"], 21232)
                    self.assertEqual(following[:2], [grant, head])
                    number, job, events = following[3]
                    self.assertEqual(number, ["Number", 50])
                    self.assertEqual(events, [*journal[2], ["Ask", writer, 21232]])
                    self.assertEqual(following[4], journal[0])

                    # Recreate the prefix from the new cell alone. Only the
                    # six-field result belongs to this Ask. A seven-field
                    # result includes an older Pause and must survive.
                    facts, marker, trail = local[0], local[6], local[7]
                    before = ["State", ["Turn", ["Think"]], ["At", facts[4][1]], facts[3], ["Ready"]]
                    if buffered:
                        trail = [trail[0], trail[1][:2], []]
                    else:
                        marker = marker[:2]
                        if len(trail[2]) == 6:
                            trail = [trail[0], trail[1], []]
                    copy = [before, *local[1:6], marker, trail, *local[8:]]
                    flat = model_flat.pack(before)
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", flat, ["Step"])))
                    self.assertEqual(rule, ["Ask", model_flat.pack(facts), ["AskModel", number, flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21232, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, pending)
                    self.assertEqual(self.view(copy, ["RouteTransit"], 21232), [grant, head, journal, prior])
                    if resumed and not queued and not buffered:
                        # RouteFollowing misses a surviving writer from 47.
                        changed = deepcopy(local)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteFollowing"], 21232), following)
                        bad = [*copy[:7], changed[7], *copy[8:]]
                        self.assertEqual(self.view(bad, ["RouteTransit"], 21232), [])

                    pause = ["Answer", number, ["Rests"]]
                    paused = self.apply(local, "helper", pause, "pause50", 21233, "Pause")
                    pauses.append(paused)
                    closed = self.view(paused, ["RouteClosed"], 21233)
                    kept = [*events, ["Pause", "pause50", 21233]]
                    self.assertEqual(closed[2], [number, job, kept if buffered else kept[2:] if queued else []])
                self.assertEqual(pauses[0] == pauses[1], not buffered and not queued)
