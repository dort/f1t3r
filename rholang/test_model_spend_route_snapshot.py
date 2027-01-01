"""Start at the outcome for 49, without any earlier runner or client receipt."""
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
               model_spend_route_snapshot as snapshot)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_winner import Reads as Original, WinnerFixture, request_evidence
from .test_query_start import CHECKOUT


class Reads(Original):
    model = snapshot.MODEL


def evidence(script, ref, body, label, view, proof, handlers, arrival, *, atom=None, displaced=False):
    """Keep the original requests, submissions and independent logs outside recovery."""
    atom = atom or atoms()
    phase, saved, head, journal, closed = view
    item = proof["outcome"]
    response = atom(model_body.response_bytes(body).hex())
    if phase == "Held":
        _, _, _, (_, at, count, link, (_, (_, frozen, author, when), _, ((reason,), debit))), late = head
        scheduled = ["late49", 21207, body] if label == "Late" else []
        extra = [
            ("ReportModel", ref.client, ref.step, ref.grant[0], atom(["report49", 21206]), "NoReply"),
            ("ModelReport", atom([author, when]), reason, atom(late)),
            ("Reported", atom(item["report"][:2]), item["report"][2][0], atom(item["late"])),
            ("Expected", atom(scheduled)),
        ]
        if scheduled:
            extra.append(("LateAnswer", atom(scheduled), response))
        elif arrival:
            extra.append(("Unrecorded", response))
    else:
        at, count, (link, (_, record, delivery, (raw, debit))), _, _ = head
        _, fields, base, context, offer, prediction, noted = record
        frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        extra = [
            ("AnswerModel", ref.client, ref.step, ref.grant[0], atom(["note49", 21206]),
             atom([["Ids", ["A", "C", "D"]], []]), response),
            ("ModelNote", atom([offer[6], noted]), atom([offer[7], prediction]),
             atom(model_body.response_bytes(raw).hex()), atom(delivery)),
            ("Answer", atom([item["note"], item["at"]]), atom([item["value"], item["prediction"]]),
             atom(item["client_response"]["body"]), atom(item["delivery"])),
        ]
        if label == "Started":
            extra.append(("Started", atom(["helper", "send49", 21207])))
    rows, old, writer, route = request_evidence(script, ref, proof, atom, saved, journal, closed, debit, frozen, item,
                                                 displaced=displaced)
    rows.append(("Head", str(at), str(count), atom(link), atom(journal), phase))
    rows.extend(extra)
    for target, handler in handlers.items():
        rows.append(("Handler", target, str(handler.served), "Received" if arrival and target == route else "Empty"))
    if arrival:
        rows.append(("Exchange", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
                     str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())))
    return rows, (label, old, writer, route, ref.step)


class SnapshotFixture(WinnerFixture):
    model = snapshot.MODEL
    pages = Reads

    def walk(self, state, *, at=21207, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21227
            return reads(commands)

        return reads, snapshot.recover(RUN, batch, [], capacity=capacity)

    def results49(self, opened, client, encoding=0):
        won, ref = self.reference49(opened, client)
        claim = [*start(opened)[1:], "s49"]
        body = model_body.reports("s49")[encoding]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], body]
        report = ["ReportModel", *claim, ["NoReply"]]
        held = self.apply(won, client, report, "report49", 21206, "ModelReported")
        late = self.apply(held, client, answer, "late49", 21207, "LateAnswer")
        offered = self.apply(won, client, answer, "note49", 21206, "Note")
        send = ["Start", model_flat.pack(offered[2][1])]
        helper = self.apply(offered, "helper", send, "send49", 21207, "Started")
        return won, ref, body, (held, late, offered, helper)

    def opening(self, resumed=True, queued=True, peer=A):
        _, _, (_, done, _, recorded) = self.stages(resumed, peer)
        _, paused, _ = self.close_turn(recorded if queued else done)
        return self.later_states(paused, intake_at=21200)[1]


class SnapshotTests(SnapshotFixture):
    def test_each_outcome_against_both_journals_and_independent_exchanges(self):
        cases, controls = [], []
        prefix = self.first_three()
        for peer, encoding in product((A, B), (0, 1)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                    _, opened, *_ = self.later_states(paused, intake_at=21200)
                    for client in (A, B):
                        self.compare_snapshot(script, opened, client, 1 - encoding, twins, cases, controls)
        self.assertEqual((len(cases), len(controls)), (240, 272))
        swap = {"East1": "West1", "West1": "East1"}
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
            controls.append(([tuple(swap.get(x, x) for x in row) for row in rows], None))
        self.assertEqual(len(controls), 40_976)
        if os.getenv("MORK_BIN"):
            # Keep the full matrix within the per-process timeout as the rule set grows.
            counts = Counter()
            for part in range(4):
                group = cases[part::4] + controls[part::4]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(NoArrivalYet=48, Arrived=48, Late=48, Offered=48, Started=48,
                                          withheld=len(controls)))

    def compare_snapshot(self, script, opened, client, encoding, twins, cases, controls):
        won, ref, body, states = self.results49(opened, client, encoding)
        saved, _, trail, prior = self.view(won, ["RouteWinner"], 21207)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            row = None
            for label, state in zip(("NoArrivalYet", "Late", "Offered", "Started"), states, strict=True):
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=snapshot.recover, height=21207)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSnapshot"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 22, [20, "ask45", "s45"]])
                view = reads.views[0]
                phase, (grant, outcome, seal), journal = self.view(state, ["RouteResult"], 21207)
                self.assertEqual(view, [phase, saved, outcome, trail, prior])
                self.assertEqual((grant, journal), (saved, trail))
                self.assertEqual(seal, [prior[0][0], [21207, 21, 22, *prior[0][1][3:]]])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "outcome"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                self.assertEqual(proof["result"]["buffer"], ["Unknown"] if script.job else script.trail)
                self.assertEqual(proof["prior_rest"]["events"], script.events)
                item = proof["outcome"]
                self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                self.assertEqual((item["buffer"], item["model_route"], item["position"]), (trail, route, 22))
                self.assertEqual((item["spent"], item["cap"], item["provider"], item["destination"]),
                                 (1, 2, None, "Unknown"))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if label in ("NoArrivalYet", "Late"):
                    self.assertEqual((item["status"], item["report"]), ("Held", ["report49", 21206, ["NoReply"]]))
                    self.assertEqual(item["late"], ["late49", 21207, body] if label == "Late" else [])
                    self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
                else:
                    self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                    self.assertEqual(item["client_response"]["body"], model_body.response_bytes(body).hex())
                    self.assertEqual(item["delivery"], ["helper", "send49", 21207] if label == "Started" else [])
                args = script, ref, body, label
                cases.append(evidence(*args, view, proof, handlers, row))
                key = bool(script.job), client, label
                if script.writer == "resume47":
                    twins[key] = view, proof
                elif script.writer == "alternate47":
                    twin = twins[key]
                    self.assertEqual((view, proof) == twin, bool(script.job))
                    if not script.job:
                        controls.append((evidence(*args, *twin, handlers, row)[0], None))
                if script.job:
                    changed = deepcopy(state)
                    changed[7][1][4][1] = "alternate49"
                    other, rebuilt = self.walk(changed)
                    self.assertEqual(rebuilt["outcome"]["request_body"], item["request_body"])
                    controls.append((evidence(*args, other.views[0], rebuilt, handlers, row)[0], None))
                if row is None:
                    log = Path(root) / route
                    response = model_body.response_bytes(body)
                    self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, response), (200, response))
                    row, = helpers.read(log)
                    self.assertEqual(self.walk(state)[1], proof)
                    cases.append(evidence(script, ref, body, "Arrived", view, proof, handlers, row))
                else:
                    # Identical tool result, different response bytes.
                    wrong = model_body.response_bytes(model_body.reports("s49")[1 - encoding])
                    altered = dict(row, response_body=base64.b64encode(wrong).decode())
                    controls.append((evidence(*args, view, proof, handlers, altered)[0], None))

    def delivery_states(self, helper, at):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send49"], "held49", at, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held49", "query-send"], "input51", at, "Buffered")
        confirm = ["Confirm", "held49", [["Accepted", RUN, offer, "send49"]]]
        done = self.apply(held, "owner", confirm, "owner49", at, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner49", at, "Recorded")
        local = self.apply(recorded, "agent", ["Step"], "local50", at, "Ask")
        sealed = self.apply(local, "helper", ["Answer", ["Number", 50], ["Rests"]], "pause50", at, "Pause")
        return held, queued, done, recorded, local, sealed

    def test_later_reports_and_delivery_cannot_replace_the_first_snapshot(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            opened = self.opening(resumed, queued)
            _, _, body, (held, late, offered, helper) = self.results49(opened, client)
            # The last observation before the change can be at height 21227.
            answer = ["AnswerModel", *start(opened)[1:], "s49", ["Wants", "open_tasks"], body]
            delayed = self.apply(held, client, answer, "late49", 21227, "LateAnswer")
            older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 21227, "LateAnswer")
            send = ["Start", model_flat.pack(offered[2][1])]
            started = self.apply(offered, "helper", send, "send49", 21227, "Started")
            delivery = self.delivery_states(helper, 21227)
            for state in delivery:
                self.assertEqual(self.view(state, ["RouteSnapshot"], 21227), [])
            for initial, changes in ((held, [delayed]), (late, [older]), (offered, [started]), (helper, delivery)):
                reads, expected = self.walk(initial)
                for later in changes:
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=queued, client=client, phase=initial[2][0], gap=gap):
                            moved, proof = self.walk(initial, later=later, gap=gap)
                            self.assertEqual(moved.commands, reads.commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("outcome", "prior_rest", "result"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_live_route_debit_and_outcome_must_agree_before_replaying_the_prior_helper(self):
        opened = self.opening()
        won, _, _, states = self.results49(opened, B)
        self.assertEqual(self.view(won, ["RouteSnapshot"], 21207), [])
        for state in states:
            original = deepcopy(state)
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, state, role, ["RouteSnapshot"], "read", 21207),
                                 ("Ignored", state, ["Quiet"], []))
            for role in (A, B):
                self.apply(state, role, tagged(start(opened), routed.ROUTES[role]), "again", 21208, "Ignored")
            self.assertEqual(self.view(state, ["RouteSnapshot"], 21205), [])
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 1, 0), "ask47"), ((4, 2, "s49"), ["Released"]),
                ((4, 2, "Send"), ["helper", "send47", 21194]), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 3, 1), 2), ((5, 22, 1, 0), "ask45"), ((5, "routes", 22, 6), 21204),
                ((5, "sends", 21, 1), []), ((5, "sends", 20, 1), []), ((6,), opened[6]),
                ((7, 1, 3, 1), "pause46"), ((7, 1, 4, 2), 21201), ((7, 1, 5, 1), "ask47"),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteSnapshot"], 21207), [])
            for path in ((5, 22), (5, 21), (5, 20), (5, "routes", 22), (5, "routes", 21), (5, "routes", 20),
                         (5, "sends", 21), (5, "sends", 20), (8, ("note45", "send45")),
                         (8, ("note47", "send47")), (9, 17), (9, 18)):
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteSnapshot"], "read", 21207))
            self.assertEqual(state, original)

    def test_surviving_pause_limits_the_opening_after_event_even_for_a_report(self):
        _, _, (_, done, _, _) = self.stages(True)
        _, paused, _ = self.close_turn(done)
        for height in (21198, 21199):
            _, opened, *_ = self.later_states(paused, intake_at=height)
            _, held, note, _ = self.outcomes49(opened, A, 21199, 21206)
            for state in (held, note):
                self.assertTrue(self.view(state, ["RouteResult"], 21207))
                self.assertEqual(bool(self.view(state, ["RouteSnapshot"], 21207)), height == 21199)
                if height == 21199:
                    self.assertEqual(self.walk(state)[1]["prior_rest"]["events"][-1], ["Pause", "pause48", 21199])
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertTrue(self.view(changed, ["RouteResult"], 21207))
                    self.assertEqual(self.view(changed, ["RouteSnapshot"], 21207), [])

    def test_worker_rejects_changed_or_regressing_evidence_and_writer_collisions(self):
        _, _, _, (held, late, offered, helper) = self.results49(self.opening(), B)
        for state, path, value in (
            (held, (0,), "Offered"), (held, (1, 1, 1), 47), (held, (2, 3, 2), 21),
            (held, (2, 3, 3, 0), "ask45"), (held, (2, 3, 4, 3, 1, 1), True),
            (late, (2, 4, 0), "resume49"), (late, (2, 4, 1), 21205), (late, (2, 4, 1), 21208),
            (late, (2, 4, 2), model_body.reports("s47")[0]), (offered, (1, 4, 2), "East1"),
            (offered, (2, 0), 21206), (offered, (2, 1), 21), (offered, (2, 2, 1, 3, 1, 3, 1), "s47"),
            (offered, (2, 4, 1, 6), "other"), (helper, (0,), "Offered"), (helper, (2, 4), ["Held", "send49", "h"]),
            (helper, (2, 4, 1), "send47"), (helper, (2, 2, 1, 2, 2), 21205),
            (held, (3,), []), (held, (3, 1, 4, 1), "report49"), (late, (3, 1, 4, 1), "late49"),
            (offered, (3, 1, 4, 1), "note49"), (helper, (3, 1, 4, 1), "send49"),
            (helper, (3, 1, 4, 1), "peek-21208"), (helper, (3, 1, 5, 2), 21201),
            (helper, (4, 0, 1, 0), 21206), (held, (4, 1, 1, 2), 22),
            (late, (4, 2, 2, 2, 1), "other48"), (offered, (4, 3), []),
        ):
            def edit(command, reply):
                if command == ["RouteSnapshot"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        def regress(command, reply):
            if command == ["RouteHistory", 19]:
                reply["details"][1][2] = 21

        for state in (held, late, offered, helper):
            with self.assertRaisesRegex(ValueError, "regressed sealed history"):
                self.walk(state, edit=regress)

    def test_every_timeout_stops_the_worker_and_the_sixth_request_must_fit(self):
        _, ref, _, (_, _, _, helper) = self.results49(self.opening(), B)
        for stop in range(22):
            reads = Reads(helper, 21207)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                snapshot.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(helper, capacity=limit)
        self.assertEqual(self.walk(helper, capacity=size)[1]["outcome"]["request_body"], ref.request["payload"].hex())

    def test_only_the_private_prefix_may_restore_the_helper(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteSnapshot"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                    ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeSnapshot(", (
                ('get("Send")', 'get("Route")'), ("journal.nth(2) == []", "true"), ("at < lost", "false"),
                ('view.nth(0) != "Held"', "true"), ("routeChange!(facts", "routeChange!([]"),
                ("position == (count - 1)", "true"), ("index.nth(1) == debit.nth(3)", "true"),
                ("debit == index.nth(3)", "true"), ('routeWinner!(', 'routeGrant!('),
                ("claim, recipe], journal", "[], recipe], journal"), ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("grant == saved", "true"), ("attempt == choice.nth(2)", "true"), ("position, position", "position, count"),
                ("trail, [seal, _, _, _]", "trail, [_, seal, _, _]"), ("view.nth(1).nth(1)", "[]"),
                ("trail, result.nth(3)", "[], result.nth(3)"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_delivery_receipt_can_hide_a_writer_before_buffer_51_erases_it(self):
        # Drive both writers through the original commands, without editing a journal.
        def branch(resume49, peer, client, writer):
            (_, _, asked), _ = self.turns(True, writer="resume47" if resume49 else writer)
            _, _, outcomes = self.outcomes47(asked, peer)
            _, (_, done, _, recorded) = self.deliveries(outcomes[-1])
            _, paused, _ = self.close_turn(recorded if resume49 else done)
            command = ["Resume", paused[2][1]] if resume49 else ["Event", ["Number", 49], paused[1][1], "query-send"]
            heard = self.apply(paused, "agent", command, writer if resume49 else "event49", 21200, "Hear")
            opened = self.apply(heard, "agent", ["Step"], "ask49", 21200, "Ask")
            _, ref, _, (_, _, _, helper) = self.results49(opened, client)
            prior = self.view(helper, ["RouteSnapshot"], 21208)
            return ref.request["payload"], prior, self.delivery_states(helper, 21208)

        for resume49, peer, client in product((False, True), (A, B), (A, B)):
            body, before, states = branch(resume49, peer, client, "resume")
            other, alternate, changed = branch(resume49, peer, client, "alternate")
            self.assertEqual(body, other)
            self.assertNotEqual(before, alternate)
            for buffered, left, right in zip((False, True, False, True), states[:4], changed[:4], strict=True):
                # At hold and confirmation only the journal can still distinguish the writers.
                self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                self.assertEqual(left[7] == right[7], buffered)
                a, b = (self.view(state, ["RouteReceipt"], 21208) for state in (left, right))
                self.assertTrue(a and b)
                self.assertEqual(a != b, resume49 and not buffered)

    def test_what_buffer_51_erases_before_the_first_delivery_read(self):
        # Only this comparison can see the private cell. A helper hold
        # replaces Started. Confirmation also prepends a row to Past.
        for resumed, queued, peer, client in product((False, True), (False, True), (A, B), (A, B)):
            opened = self.opening(resumed, queued, peer)
            _, ref, _, (_, _, _, helper) = self.results49(opened, client)
            expected = self.view(helper, ["RouteSnapshot"], 21208)
            for state in self.delivery_states(helper, 21208)[:4]:
                self.assertEqual(self.view(state, ["RouteSnapshot"], 21208), [])
                _, head, _, (trail, pending, _) = self.view(state, ["RouteReceipt"], 21208)
                self.assertEqual(head[:4], expected[2][:4])
                self.assertEqual(trail, ["Unknown"] if pending else expected[3])
                facts, store, _, decisions, index, slots = state[:6]
                if head[4][0] == "OwnerConfirmed":
                    _, row, tail = facts[3][1]
                    self.assertEqual(row, state[8]["note49", "send49"])
                    facts = [*facts[:3], ["Past", tail], facts[4]]
                started = ["Started", slots[22][2][4], index[2]["Send"][1]]
                copy = [facts, store, started, decisions, index, slots, [], [] if pending else state[7], *state[8:]]
                replay = self.view(copy, ["RouteSnapshot"], 21208)
                self.assertEqual(replay[:3], expected[:3])
                if not pending:
                    self.assertEqual(replay, expected)
                else:
                    # Clearing the new Buffer makes both inputs look
                    # like Events, even when a Resume actually won.
                    self.assertEqual((replay[3], replay[4][3], replay[4][2][2]), ([], [], []))
                    self.assertEqual(replay == expected, not resumed and not queued)
                    _, proof = self.walk(copy, at=21208)
                    self.assertEqual(proof["outcome"]["request_body"], ref.request["payload"].hex())
