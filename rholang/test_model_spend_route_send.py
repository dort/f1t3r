"""First runner read during delivery of 51, independent of both destination logs."""
import base64
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_send as send
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_observation import ObservationFixture, Reads as Original, evidence as outcome_evidence
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = send.MODEL


def evidence(script, prior, body, accepted, buffered, cursor, handlers, arrival, ref, answer, target,
             confirmed, queued, view, proof, log49, current, received, log51, *, atom=None, at_step=False):
    """Only the comparison sees the submitted commands, exchanges and destination logs."""
    atom = atom or atoms()
    *archive, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*archive, "Helper", saved, head, trail]
    rows, (_, *previous) = outcome_evidence(
        script, prior, body, accepted, buffered, cursor, handlers, arrival, ref, answer, status,
        snapshot, proof, log49, current, received, atom=atom, displaced=queued)
    phase = [status, "send51", "held51", *(["owner51"] if confirmed else [])]
    expected = [["Buffered", "input53", 21280]] if queued else [["Held", "held51", 21280]]
    if confirmed:
        expected.append(["Recorded", "owner51", 21280])
    job = ["held51", "input53", "query-send"] if queued else []
    if queued:
        rows.append(("Buffer53", prior.full[2][1], ref.full[2][1], atom(job)))
    _, note, delivery, _ = head[2][1]
    item = proof["outcome51"]
    rows.extend([
        ("HelperStart51", atom(target[2]), atom(["helper", "send51", 21279]), atom([target])),
        ("Decision51", atom([target]), status, atom(phase), atom(job), atom(expected)),
        ("Receipt51", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered51", atom(item["delivery_status"]), atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt52" if at_step else "DestinationSend51", atom([target]), atom(log51)),
    ])
    delivery, *writers = previous
    return rows, ("Delivered" if log51 else "NoArrival", delivery, status, *writers)


class SendFixture(ObservationFixture):
    model = send.MODEL
    pages = Reads

    def walk(self, state, *, at=21280, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21300
            return reads(commands)

        return reads, send.recover(RUN, batch, [], capacity=capacity)

    def finish51(self, state, writer="local52"):
        local = self.apply(state, "agent", ["Step"], writer, 21300, "Ask")
        pause = ["Answer", ["Number", 52], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause52", 21300, "Pause")


class SendTests(SendFixture):
    def test_seven_requests_and_two_independent_destinations(self):
        cases, controls = [], []
        for args in self.histories51():
            self.compare_delivery(*args, cases, controls)
        self.assertEqual(len(cases), 3072)
        seen = set()
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows), verdict
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            controls.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler51", verdict[-2]) else r for r in rows], None))
        self.assertEqual(len(seen), 96)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(12):
                group = cases[part::12] + controls[part::12]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=1536, NoArrival=1536, withheld=len(controls)))

    def compare_delivery(self, script, prior, body, accepted, logs, rested, asked, client, encoding, cases, controls):
        handlers, arrival, empty49, delivered49 = logs
        _, ref, phases = self.outcomes51(asked, client, encoding)
        helper = phases[-1]
        answer = model_body.reports("s51")[encoding]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]
        route = routed.ROUTES[client]
        current, received, empty51, delivered51 = self.logs49(route, ref, answer, target)
        cursor = model_flat.pack(rested[0][3][1])[0]
        original = self.view(helper, ["RouteObservation"], 21280)
        for (confirmed, queued), state in zip(product((False, True), repeat=2), self.delivery51(helper, 21280)[:4],
                                              strict=True):
            reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads, recover=send.recover, height=21280)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 23, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21280)
            self.assertEqual(view[5:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21280, 22, 23, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[6], original[7][:4]))
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "outcome", "outcome51"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            self.assertEqual(proof["outcome"]["request_body"], prior.request["payload"].hex())
            item = proof["outcome51"]
            self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["spent"], item["cap"]), (route, 23, 1, 2))
            self.assertEqual((item["provider"], item["destination"]), (None, "Unknown"))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held51", "input53", "query-send"] if queued else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if queued:
                for key in ("result", "outcome", "outcome51"):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for key, n in (("prior_rest", 48), ("rest", 50)):
                    self.assertEqual(proof[key], dict(observed=21280, number=n, pause=f"pause{n}", job=["Unknown"],
                                                      events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:5], original[:5])
                self.assertEqual(item["buffer"], original[8])
            args = script, prior, body, accepted, bool(rested[2]), cursor, handlers, arrival, ref, answer, target
            for old, new in product((empty49, delivered49), (empty51, delivered51)):
                cases.append(evidence(*args, confirmed, queued, view, proof, old, current, received, new))
            other = model_body.response_bytes(model_body.reports("s51")[1 - encoding])
            altered = dict(received, response_body=base64.b64encode(other).decode())
            for old, row, new in ((delivered49 * 2, received, delivered51), (delivered49, received, delivered51 * 2),
                                  (delivered51, received, delivered49), (delivered49, altered, delivered51)):
                controls.append((evidence(*args, confirmed, queued, view, proof, old, current, row, new)[0], None))
            if queued:
                # Even a correct old journal has no support in this observation.
                invented = [*original[:5], saved, head, [original[8], *journal[1:]]]
                controls.append((evidence(*args, confirmed, queued, invented, proof, delivered49, current,
                                          received, delivered51)[0], None))
            elif rested[2] or script.job or script.trail:
                changed = deepcopy(state)
                changed[7][1][4][1] = "other"
                alt, rebuilt = self.walk(changed)
                self.assertEqual(rebuilt["outcome51"]["request_body"], item["request_body"])
                controls.append((evidence(*args, confirmed, queued, alt.views[0], rebuilt, delivered49, current,
                                          received, delivered51)[0], None))

    def test_the_first_delivery_survives_changes_in_all_21_gaps(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for recorded in self.confirmed49(resumed, queued, client):
                asked = self.after_pause50(self.finish49(recorded)[1], client)[1]
                helper = self.outcomes51(asked, client)[2][-1]
                held, pending, done, confirmed = self.delivery51(helper, 21280)[:4]
                # At the last gap the preceding read can be at 21300.
                buffer = self.apply(held, "agent", ["Buffer", "held51", "query-send"], "input53", 21300, "Buffered")
                confirm = ["Confirm", "held51", [["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]]]
                direct, later, updated = (self.apply(state, "owner", confirm, "owner51", 21300, "Recorded")
                                          for state in (held, buffer, pending))
                for initial, changes in ((held, [buffer, direct, later, *self.finish51(later)]),
                                         (pending, [updated, *self.finish51(updated)]),
                                         (done, self.finish51(done)), (confirmed, self.finish51(confirmed))):
                    reads, expected = self.walk(initial)
                    for final, gap in product(changes, range(1, 22)):
                        with self.subTest(initial=initial[2][:1], final=final[2][:1], gap=gap):
                            moved, proof = self.walk(initial, later=final, gap=gap)
                            self.assertEqual(moved.commands, reads.commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("outcome51", "outcome", "result", "prior_rest", "rest"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_can_read_the_hold_or_confirmation_and_three_seals(self):
        for client in (A, B):
            _, rested = self.finish49(self.confirmed49(True, False, client)[0])
            asked = self.after_pause50(rested, client)[1]
            won, _, phases = self.outcomes51(asked, client)
            held, queued, done, recorded, local, pause = self.delivery51(phases[-1], 21280)
            for state in (asked, won, *phases, local, pause, *self.finish51(done)):
                self.assertEqual(self.view(state, ["RouteSend"], 21300), [])
            for state in (held, queued, done, recorded):
                original = deepcopy(state)
                for role in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteSend"], "read", 21280),
                                     ("Ignored", state, ["Quiet"], []))
                for role in (A, B):
                    self.apply(state, role, tagged(start(asked), routed.ROUTES[role]), "again", 21281, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "repeat", 21281, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend"], 21279), [])
                self.assertTrue(self.view(state, ["RouteSend"], 21280))
                if state in (held, done):
                    wrong = deepcopy(state)
                    wrong[7][2][1] = "send45"
                    short = self.view(state, ["RouteTransit"], 21280)
                    self.assertTrue(short)
                    self.assertEqual(self.view(wrong, ["RouteTransit"], 21280), short)
                    self.assertEqual(self.view(wrong, ["RouteSend"], 21280), [])
                self.assertEqual(state, original)

    def test_missing_records_wait_and_inconsistent_records_refuse(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        helper = self.outcomes51(asked, B)[2][-1]
        held, queued, done, confirmed = self.delivery51(helper, 21280)[:4]
        for state in (held, queued, done, confirmed):
            missing = [(5, p) for p in range(20, 24)] + [(5, "routes", p) for p in range(20, 24)]
            missing += [(5, "sends", p) for p in range(20, 23)] + [(9, p) for p in (17, 18, 19)]
            missing += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49)]
            if state in (done, confirmed):
                missing.append((8, ("note51", "send51")))
            for path in missing:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteSend"], "read", 21280))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 1, 0), "ask49"), ((4, 2, "s51"), ["Released"]),
                ((4, 2, "Send"), ["helper", "send49", 21207]), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 3, 1), 2), ((4, 3, 3, 1), "s49"), ((5, 23, 1, 0), "ask47"), ((5, "routes", 23, 6), 21257),
                ((5, "sends", 22, 1), []), ((5, "sends", 21, 1), []), ((5, "sends", 20, 1), []),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend"], 21280), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21278), (held, (7, 1, 4, 2), 21254),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21278), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21279), (done, (7, 1, 5, 1), "ask49"),
            (confirmed, (7, 1, 1, 1), "other"), (confirmed, (7, 1, 1, 2), 21279), (confirmed, (7,), queued[7]),
            *((s, (8, ("note51", "send51")), s[8]["note49", "send49"]) for s in (done, confirmed)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend"], 21280), [])

    def test_worker_rejects_mixed_evidence_and_invented_journals(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        helper = self.outcomes51(asked, B)[2][-1]
        held, queued, done, confirmed = self.delivery51(helper, 21280)[:4]
        for state, path, value in (
            (held, (5, 4, 2), "East1"), (held, (6, 4, 1), "other"), (held, (6, 4, 2), "other"),
            (held, (6, 4), ["Started", "send51"]), (held, (6, 1), 22), (held, (6, 0), 21279),
            (held, (7, 0), []), (held, (7, 0, 1, 4, 1), "held51"), (held, (7, 2, 0, 2), 21278),
            (held, (7, 2, 0, 2), True), (done, (7, 0, 1, 4, 1), "owner51"), (done, (6, 4, 3), "other"),
            (done, (0, 1, 2), 23), (done, (1, 1, 2), 21), (done, (2, 2, 2, 1), "owner51"),
            (done, (7, 2, 1, 2), 21279), (done, (7, 2, 1, 2), 21281), (done, (7, 2, 1, 1), "other"),
            (queued, (7, 0), []), (queued, (7, 0), held[7]), (queued, (7, 1), []),
            (queued, (7, 1, 1), "other"), (queued, (7, 2, 0, 1), "other"), (queued, (7, 1, 0), "other"),
            (queued, (2, 0), ["Number", 48]), (queued, (4, 2, 0), ["Number", 50]),
            (confirmed, (7, 2, 1, 2), 21279), (confirmed, (7, 2, 0, 2), 21281),
            (confirmed, (7, 2, 1, 2), False), (confirmed, (6, 2, 1, 2, 2), 21278),
            *((confirmed, p, []) for p in ((2, 1), (2, 2), (3,), (4, 2, 1), (4, 2, 2), (4, 3), (7, 0))),
        ):
            def edit(command, reply):
                if command == ["RouteSend"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "note51", "peek-21281", "peek-21301"):
            def collide(command, reply):
                if command == ["RouteSend"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(confirmed, edit=collide)

    def test_history_bounds_timeouts_and_seventh_request_capacity(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        _, ref, phases = self.outcomes51(asked, B)
        states = self.delivery51(phases[-1], 21280)[:4]
        for stop in range(22):
            reads = Reads(states[-1], 21280)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                send.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in states:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            sizes = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: sizes.append(levels(reply)))
            self.assertEqual(sizes[0], 17)
            self.assertEqual(proof["outcome51"]["request_body"], ref.request["payload"].hex())
            for count in (22, 24):
                for name, path in (
                    ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                    ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
                ):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(state, edit=edit)

    def test_guard_the_private_replay_and_both_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteSend"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeSend(", (
                ("routeHelper!(", "routeAnswer!("), ("ref == queued", "true"), ("writer == owner", "true"),
                ("at < sent", "false"), ("at > limit", "false"), ("count == index.nth(0)", "true"),
                ("debit == index.nth(3)", "true"), ("index.nth(1) == debit.nth(3)", "true"),
                ("routeReservation!(", "routeWinner!("), ("position, previous, index", "count, previous, index"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'), ("proof.nth(0), []", "[], []"),
                ("grant == saved", "true"), ("position, position", "position, count"),
                ("seal, repeated", "repeated, seal"), ("result.slice(0, 5)", "result"),
                ('local.nth(0), ["Unknown"]', "local.nth(0), []"), ('rest.nth(0), ["Unknown"]', "rest.nth(0), []"),
                ('["Unknown"], queued', "trail, queued"), ("saved, view.nth(1)", "saved, result.nth(5)"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_only_the_commands_expose_reuse_of_a_displaced_step_writer(self):
        # A synthetic substitution, not a second execution of one deploy.
        sample = next(row for row in self.histories51() if row[5][2])
        script, prior, body, accepted, (handlers, arrival, _, old), rested, asked, client, encoding = sample
        _, ref, phases = self.outcomes51(asked, client, encoding)
        helper = phases[-1]
        answer = model_body.reports("s51")[encoding]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]
        current, received, _, log = self.logs49(routed.ROUTES[client], ref, answer, target)
        cursor = model_flat.pack(rested[0][3][1])[0]
        before = self.view(helper, ["RouteObservation"], 21280)
        self.assertEqual(before[2][2][2][1], "local50")
        cases = []
        held, pending, done, recorded = self.delivery51(helper, 21280)[:4]
        for confirmed, earlier, state in ((False, held, pending), (True, done, recorded)):
            reads, proof = self.walk(state)
            other = deepcopy(state)
            other[2][1][1] = other[7][0][1] = other[7][1][0][1] = "local50"
            changed, rebuilt = self.walk(other)
            self.assertIsNone(rebuilt["rest"]["step"])
            self.assertEqual(rebuilt["outcome51"]["pending_input"][1], "local50")
            for key in (*KEYS, "outcome", "outcome51"):
                self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
            # Also splice a real, earlier journal into both the runner
            # receipt and worker output. The new job rules out this pair.
            _, previous = self.walk(earlier)
            view = reads.views[0]
            mixed = [*before[:5], *view[5:7], [before[8], *view[7][1:]]]
            invented = dict(previous, outcome51=dict(proof["outcome51"], buffer=before[8]))

            def splice(command, reply):
                if command == ["RouteSend"]:
                    reply["details"][1] = mixed

            with self.assertRaises(ValueError):
                self.walk(state, edit=splice)
            for receipt, result in ((view, proof), (changed.views[0], rebuilt), (mixed, invented)):
                rows, verdict = evidence(script, prior, body, accepted, True, cursor, handlers, arrival, ref, answer,
                                         target, confirmed, True, receipt, result, old, current, received, log)
                cases.append((rows, verdict if receipt is view else None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=2, withheld=4))

    def test_first_read_at_step_52_must_preserve_an_older_pause(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for pending in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(pending)
                asked = self.after_pause50(rested, client)[1]
                helper = self.outcomes51(asked, client)[2][-1]
                for state in self.delivery51(helper, 21280)[2:4]:
                    view = self.view(state, ["RouteSend"], 21300)
                    source, job, events = view[7]
                    pauses = []
                    for writer in ("local52", "alternate52"):
                        local, paused = self.finish51(state, writer)
                        pauses.append(paused)
                        self.assertEqual(self.view(local, ["RouteSend"], 21300), [])
                        short = self.view(local, ["RouteLocal"], 21300)
                        self.assertEqual(short[:2], view[5:7])
                        number, buffered, path = short[3]
                        self.assertEqual(number, ["Number", 52])
                        self.assertEqual(buffered, ["Buffered", job, []] if job else [])
                        self.assertEqual(path, [*events, ["Ask", writer, 21300]])
                        self.assertEqual(short[4], source)

                        # Only the six-field result belongs to this Step.
                        # A seventh field pins an earlier Pause, possibly 48.
                        facts, marker, trail = local[0], local[6], local[7]
                        before = ["State", ["Turn", ["Think"]], ["At", facts[4][1]], facts[3], ["Ready"]]
                        if job:
                            trail = [trail[0], trail[1][:2], []]
                        else:
                            marker = marker[:2]
                            if trail and len(trail[2]) == 6:
                                trail = [trail[0], trail[1], []]
                        copy = [before, *local[1:6], marker, trail, *local[8:]]
                        flat = model_flat.pack(before)
                        rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", flat, ["Step"])))
                        self.assertEqual(rule, ["Ask", model_flat.pack(facts), ["AskModel", number, flat[3][1]], []])
                        updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21300, [], rule[1])
                        self.assertEqual(updated, model_flat.pack(local[7]))
                        self.assertEqual(copy, state)
                        self.assertEqual(self.view(copy, ["RouteSend"], 21300), view)
                        if resumed and not queued and not rested[2] and not job:
                            wrong = deepcopy(local)
                            wrong[7][2][1] = "send45"
                            self.assertEqual(self.view(wrong, ["RouteLocal"], 21300), short)
                            changed = [*copy[:7], wrong[7], *copy[8:]]
                            self.assertEqual(self.view(changed, ["RouteSend"], 21300), [])
                    self.assertEqual(pauses[0] == pauses[1], not job and not rested[2])
