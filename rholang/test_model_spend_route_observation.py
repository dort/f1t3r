"""Lose Start 51 and observe the first outcome with no earlier runner receipts."""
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
               model_spend_route_observation as observation)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_archive import evidence as archive_evidence
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_opening import input_rows
from .test_model_spend_route_pair import replace
from .test_model_spend_route_reservation import Reads as Original, ReservationFixture
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = observation.MODEL


def evidence(script, prior, body, accepted, buffered, cursor, handlers, arrival, ref, answer, label,
             view, proof, log, current, received, *, atom=None, displaced=False):
    """Only this comparison sees the original commands and both independent logs."""
    atom = atom or atoms()
    *archive, phase, saved, head, journal = view
    rows, (delivery, old, writer, _, _, local) = archive_evidence(
        script, prior, body, accepted, buffered, "local50", cursor, archive, proof, handlers, arrival, log,
        atom=atom, displaced=displaced)
    if displaced:
        who = "Unknown"
    else:
        who, _ = input_rows(rows, atom, buffered, journal, ref, [])
    item = proof["outcome51"]
    previous = archive[0][1][3]
    response = atom(model_body.response_bytes(answer).hex())
    if phase == "Held":
        _, author, lost, (_, at, count, link, (_, (_, frozen, report, when), _, ((reason,), debit))), late = head
        expected = ["late51", 21279, answer] if label == "Late" else []
        rows.extend([
            ("ReportModel51", ref.client, ref.step, ref.grant[0], atom(["report51", 21279]), "NoReply"),
            ("ModelReport51", atom([author, lost]), atom([report, when]), reason, atom(late)),
            ("Reported51", atom(item["report"][:2]), item["report"][2][0], atom(item["late"])),
            ("ExpectedLate51", atom(expected)),
        ])
        if expected:
            rows.append(("LateAnswer51", atom(expected), response))
        elif received:
            rows.append(("Unrecorded51", response))
    else:
        at, count, (link, (_, record, claim, (raw, debit))), _, _ = head
        _, fields, base, context, offer, prediction, noted = record
        frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        rows.extend([
            ("AnswerModel51", ref.client, ref.step, ref.grant[0], atom(["note51", 21279]),
             atom([["Ids", ["A", "C", "D"]], []]), response),
            ("ModelNote51", atom([offer[6], noted]), atom([offer[7], prediction]),
             atom(model_body.response_bytes(raw).hex()), atom(claim)),
            ("Answer51", atom([item["note"], item["at"]]), atom([item["value"], item["prediction"]]),
             atom(item["client_response"]["body"]), atom(item["delivery"])),
        ])
        if label == "Started":
            rows.append(("Started51", atom(["helper", "send51", 21279])))
    rows.extend([
        ("Key49", atom([prior.step, prior.grant[0]]), atom([previous[3], previous[0]]), atom(proof["outcome"]["key"])),
        ("Head51", str(at), str(count), atom(link), atom(journal), phase),
    ])
    rows.extend((name + "51", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    route = ref.command[4][2]
    for target, handler in current.items():
        rows.append(("Handler51", target, str(handler.served), "Received" if received and target == route else "Empty"))
    if received:
        rows.append(("Exchange51", route, received["request_deploy_id"], atom(base64.b64decode(received["body"]).hex()),
                     str(received["status"]), atom(base64.b64decode(received["response_body"]).hex())))
    return rows, (label, delivery, old, writer, local, who, route, ref.step)


class ObservationFixture(ReservationFixture):
    model = observation.MODEL
    pages = Reads

    def walk(self, state, *, at=21279, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21300
            return reads(commands)

        return reads, observation.recover(RUN, batch, [], capacity=capacity)

    def delivery51(self, helper, at):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send51"], "held51", at, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held51", "query-send"], "input53", at, "Buffered")
        confirm = ["Confirm", "held51", [["Accepted", RUN, offer, "send51"]]]
        done = self.apply(held, "owner", confirm, "owner51", at, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner51", at, "Recorded")
        local = self.apply(recorded, "agent", ["Step"], "local52", at, "Ask")
        sealed = self.apply(local, "helper", ["Answer", ["Number", 52], ["Rests"]], "pause52", at, "Pause")
        return held, queued, done, recorded, local, sealed


class ObservationTests(ObservationFixture):
    def test_seven_requests_and_independent_provider_and_destination_logs(self):
        cases, controls = [], []
        for args in self.histories51():
            self.compare_outcomes(*args, cases, controls)
        self.assertEqual(len(cases), 1920)
        seen = set()
        swap = {"East1": "West1", "West1": "East1"}
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows), verdict
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            controls.append(([tuple(swap.get(x, x) for x in row) if row[0].endswith("51") else row
                              for row in rows], None))
            if verdict[0] != "NoArrivalYet":
                controls.append(([(*row[:2], "2", row[3]) if row[:2] == ("Handler51", verdict[-2]) else row
                                  for row in rows], None))
        self.assertEqual(len(seen), 100)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(10):
                group = cases[part::10] + controls[part::10]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(NoArrivalYet=384, Arrived=384, Late=384, Offered=384, Started=384,
                                          withheld=len(controls)))

    def compare_outcomes(self, script, prior, body, accepted, logs, rested, asked, client, encoding, cases, controls):
        handlers, arrival, empty, delivered = logs
        won, ref, phases = self.outcomes51(asked, client, encoding)
        answer = model_body.reports("s51")[encoding]
        *archive, (saved, _, journal) = self.view(won, ["RouteReservation"], 21279)
        cursor = model_flat.pack(rested[0][3][1])[0]
        args = script, prior, body, accepted, bool(rested[2]), cursor, handlers, arrival, ref, answer
        route = routed.ROUTES[client]
        current = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            row = None
            for label, state in zip(("NoArrivalYet", "Late", "Offered", "Started"), phases, strict=True):
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=observation.recover, height=21279)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteObservation"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 23, [20, "ask45", "s45"]])
                view = reads.views[0]
                phase, (grant, head, seal), trail = self.view(state, ["RouteResult"], 21279)
                self.assertEqual(view, [*archive, phase, saved, head, journal])
                self.assertEqual((grant, trail), (saved, journal))
                self.assertEqual(seal, [archive[0][0], [21279, 22, 23, *archive[0][1][3:]]])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "outcome", "outcome51"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                self.assertEqual(proof["outcome"]["request_body"], prior.request["payload"].hex())
                self.assertNotIn("pending_input", proof["outcome"])
                item = proof["outcome51"]
                self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                self.assertEqual((item["buffer"], item["model_route"], item["position"]), (journal, route, 23))
                self.assertEqual((item["spent"], item["cap"], item["provider"], item["destination"]),
                                 (1, 2, None, "Unknown"))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if phase == "Held":
                    self.assertEqual((item["status"], item["report"]), ("Held", ["report51", 21279, ["NoReply"]]))
                    self.assertEqual(item["late"], ["late51", 21279, answer] if label == "Late" else [])
                    self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
                else:
                    self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                    self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                    self.assertEqual(item["delivery"], ["helper", "send51", 21279] if label == "Started" else [])
                for log in (empty, delivered):
                    cases.append(evidence(*args, label, view, proof, log, current, row))
                controls.append((evidence(*args, label, view, proof, delivered * 2, current, row)[0], None))
                if rested[2]:
                    changed = deepcopy(state)
                    changed[7][1][4][1] = "other51"
                    other, rebuilt = self.walk(changed)
                    self.assertEqual(rebuilt["outcome51"]["request_body"], item["request_body"])
                    controls.append((evidence(*args, label, other.views[0], rebuilt, delivered, current, row)[0], None))
                if row is None:
                    # Even changing both readings to Unreported must not turn head 23 into a first debit.
                    rows = cases[-1][0]
                    controls.append(([
                        (*r[:-1], "Unreported") if r[0] == "Head51" else
                        (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt51" else r for r in rows], None))
                    path = Path(root) / route
                    response = model_body.response_bytes(answer)
                    self.assertEqual(helpers.finish_exchange(current[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertEqual(self.walk(state)[1], proof)
                    label = "Arrived"
                    for log in (empty, delivered):
                        cases.append(evidence(*args, label, view, proof, log, current, row))
                other_bytes = model_body.response_bytes(model_body.reports("s51")[1 - encoding])
                wrong = dict(row, response_body=base64.b64encode(other_bytes).decode())
                controls.append((evidence(*args, label, view, proof, delivered, current, wrong)[0], None))

    def test_the_first_outcome_survives_changes_in_every_gap(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(done)
                asked = self.after_pause50(rested, client)[1]
                _, _, (held, late, offered, helper) = self.outcomes51(asked, client)
                # A write at 21300 can land in any of the 21 gaps.
                answer = ["AnswerModel", *start(asked)[1:], "s51", ["Wants", "open_tasks"],
                          model_body.reports("s51")[0]]
                delayed = self.apply(held, client, answer, "late51", 21300, "LateAnswer")
                older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 21300, "LateAnswer")
                send = ["Start", model_flat.pack(offered[2][1])]
                started = self.apply(offered, "helper", send, "send51", 21300, "Started")
                delivery = self.delivery51(helper, 21300)
                for state in delivery:
                    self.assertEqual(self.view(state, ["RouteObservation"], 21300), [])
                for initial, changes in ((held, [delayed]), (late, [older]), (offered, [started]), (helper, delivery)):
                    reads, expected = self.walk(initial)
                    for later, gap in product(changes, range(1, 22)):
                        with self.subTest(phase=initial[2][0], later=later[2][:1], gap=gap):
                            moved, proof = self.walk(initial, later=later, gap=gap)
                            self.assertEqual(moved.commands, reads.commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("outcome51", "outcome", "result", "prior_rest", "rest"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_after_an_outcome_can_read_all_three_seals(self):
        for client in (A, B):
            _, rested = self.finish49(self.confirmed49(True, False, client)[0])
            asked = self.after_pause50(rested, client)[1]
            won, _, phases = self.outcomes51(asked, client)
            self.assertEqual(self.view(won, ["RouteObservation"], 21279), [])
            for state in phases:
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteObservation"], "read", 21279),
                                     ("Ignored", state, ["Quiet"], []))
                for role in (A, B):
                    self.apply(state, role, tagged(start(asked), routed.ROUTES[role]), "again", 21280, "Ignored")
                self.assertEqual(self.view(state, ["RouteObservation"], 21278), [])
                self.assertTrue(self.view(state, ["RouteObservation"], 21279))
                changed = deepcopy(state)
                changed[7][2][1] = "send45"
                short = self.view(state, ["RouteSnapshot"], 21279)
                self.assertTrue(short)
                self.assertEqual(self.view(changed, ["RouteSnapshot"], 21279), short)
                self.assertEqual(self.view(changed, ["RouteObservation"], 21279), [])
                self.assertEqual(state, original)

    def test_bad_live_evidence_and_missing_private_records(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        _, _, phases = self.outcomes51(asked, B)
        for state in phases:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 1, 0), "ask49"), ((4, 2, "s51"), ["Released"]),
                ((4, 2, "Send"), ["helper", "send49", 21207]), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 3, 1), 2), ((4, 3, 3, 1), "s49"), ((5, 23, 1, 0), "ask47"), ((5, "routes", 23, 6), 21257),
                ((5, "sends", 22, 1), []), ((5, "sends", 21, 1), []), ((5, "sends", 20, 1), []),
                ((6,), asked[6]), ((7, 1, 3, 1), "pause48"), ((7, 1, 4, 2), 21254), ((7, 1, 5, 1), "ask49"),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21279), [])
            missing = [(5, p) for p in range(20, 24)] + [(5, "routes", p) for p in range(20, 24)]
            missing += [(5, "sends", p) for p in range(20, 23)] + [(9, p) for p in (17, 18, 19)]
            missing += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49)]
            for path in missing:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteObservation"], "read", 21279))

    def test_every_timeout_stops_the_worker_and_the_seventh_request_must_fit(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        _, ref, phases = self.outcomes51(asked, B)
        for stop in range(22):
            reads = Reads(phases[-1], 21279)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                observation.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in phases:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            sizes = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: sizes.append(levels(reply)))
            self.assertEqual(sizes[0], 17)
            self.assertEqual(proof["outcome51"]["request_body"], ref.request["payload"].hex())

    def test_worker_binds_the_actual_head_to_its_predecessor_and_journal(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        _, _, (held, late, offered, helper) = self.outcomes51(asked, B)
        for state, path, value in (
            (held, (5,), "Unreported"), (held, (6, 1, 1), 49), (held, (7, 3, 2), 22),
            (held, (7, 3, 3, 0), "ask47"), (held, (7, 3, 4, 3, 1, 1), True),
            (held, (7, 3, 4, 1, 1, 2, 2, 3, 1, 1), 18), (held, (7, 1), "other"),
            (late, (7, 4, 0), "resume51"), (late, (7, 4, 1), 21278), (late, (7, 4, 1), 21280),
            (late, (7, 4, 2), model_body.reports("s49")[0]), (offered, (6, 4, 2), "East1"),
            (offered, (7, 0), 21278), (offered, (7, 1), 22), (offered, (7, 2, 1, 3, 1, 3, 1), "s49"),
            (offered, (7, 4, 1, 6), "other"), (helper, (5,), "Offered"),
            (helper, (7, 4), ["Held", "send51", "hold"]), (helper, (7, 4, 1), "send49"),
            (helper, (7, 2, 1, 2, 2), 21278), (held, (8,), []), (held, (8, 1, 4, 1), "report51"),
            (late, (8, 1, 4, 1), "late51"), (offered, (8, 1, 4, 1), "note51"),
            (helper, (8, 1, 4, 1), "send51"), (helper, (8, 1, 5, 2), 21254),
            (helper, (0, 1, 0), 21278), (held, (1, 1, 2), 21), (late, (2, 2, 3, 1), "pause48"),
            (offered, (3,), []), (helper, (4, 0, 1, 2), 22), (helper, (4, 2, 1), []),
            *((helper, (8, 1, 4, 1), writer) for writer in ("s40", "local50", "peek-21280", "peek-21300")),
        ):
            def edit(command, reply):
                if command == ["RouteObservation"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_no_later_page_can_lower_the_observed_head_or_skip_a_turn(self):
        _, rested = self.finish49(self.confirmed49()[0])
        asked = self.after_pause50(rested, B)[1]
        _, _, phases = self.outcomes51(asked, B)
        for state, count in product(phases, (22, 24)):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, edit=edit)

    def test_one_peek_and_only_the_private_prefix_restores_send(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteObservation"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                       ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeObservation(", (
                ("journal.nth(2) == []", "true"), ("routeChange!(", "routeResult!("),
                ("at < lost", "false"), ("at > height", "false"), ("count == index.nth(0)", "true"),
                ("debit == index.nth(3)", "true"), ("index.nth(1) == debit.nth(3)", "true"),
                ("routeReservation!(", "routeWinner!("), ("position, previous, index", "count, previous, index"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("slot.nth(1).nth(2)), debit", "slot.nth(1).nth(2)), []"),
                ("grant == saved", "true"), ("attempt == choice.nth(2)", "true"),
                ("position, position", "position, count"), ("seal, _, _, _, _,", "_, seal, _, _, _,"),
                ("result.slice(0, 5)", "result"), ("view.nth(1).nth(1), trail", "result.nth(5), []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_a_first_observation_during_delivery_of_51_can_recover(self):
        # Only the comparison can see both sides of the hold. At 23 the
        # existing RouteTransit checks two seals, leaving 47 outside it.
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(done)
                asked = self.after_pause50(rested, client)[1]
                _, ref, (_, _, _, helper) = self.outcomes51(asked, client)
                expected = self.view(helper, ["RouteObservation"], 21280)
                for state in self.delivery51(helper, 21280)[:4]:
                    self.assertEqual(self.view(state, ["RouteObservation"], 21280), [])
                    short = self.view(state, ["RouteTransit"], 21280)
                    saved, head, (trail, pending, _), _ = short
                    self.assertEqual((saved, head[:4]), (expected[6], expected[7][:4]))
                    self.assertEqual(trail, ["Unknown"] if pending else expected[8])
                    facts, store, _, decisions, index, slots = state[:6]
                    if head[4][0] == "OwnerConfirmed":
                        _, row, tail = facts[3][1]
                        self.assertEqual(row, state[8]["note51", "send51"])
                        facts = [*facts[:3], ["Past", tail], facts[4]]
                    job = ["Started", slots[23][2][4], index[2]["Send"][1]]
                    copy = [facts, store, job, decisions, index, slots, [], [] if pending else state[7], *state[8:]]
                    replay = self.view(copy, ["RouteObservation"], 21280)
                    self.assertEqual(replay[5:8], expected[5:8])
                    if pending:
                        # The empty prefix recovers the bytes, but can
                        # make all three inputs appear to be Events.
                        self.assertEqual((replay[8], replay[3], replay[4][3]), ([], [], []))
                        self.assertEqual(replay == expected, not (resumed or queued or rested[2]))
                        self.assertEqual(self.walk(copy, at=21280)[1]["outcome51"]["request_body"],
                                         ref.request["payload"].hex())
                    else:
                        self.assertEqual(replay, expected)
                        if resumed and not queued and not rested[2]:
                            wrong = deepcopy(state)
                            wrong[7][2][1] = "send45"
                            self.assertEqual(self.view(wrong, ["RouteTransit"], 21280), short)
                            changed = [*copy[:7], wrong[7], *copy[8:]]
                            self.assertEqual(self.view(changed, ["RouteObservation"], 21280), [])

    def test_buffer_53_erases_the_last_resume_writer_without_state_edits(self):
        # Vary one accepted Resume, with ordinary Events after it. No
        # private state edits. Hold alone must leave the writer intact.
        def branch(number, writer, first, second, third):
            def opened(rest, n, at):
                if n == number:
                    command, source = ["Resume", rest[2][1]], writer
                else:
                    command, source = ["Event", ["Number", n], rest[1][1], "query-send"], f"event{n}"
                heard = self.apply(rest, "agent", command, source, at, "Hear")
                return self.apply(heard, "agent", ["Step"], f"ask{n}", at, "Ask")

            (_, _, ask47), _ = self.turns(number == 47, writer=writer if number == 47 else None)
            _, _, outcomes = self.outcomes47(ask47, first)
            _, (_, done, _, buffered) = self.deliveries(outcomes[-1])
            _, rest, _ = self.close_turn(buffered if number == 49 else done)
            _, _, _, outcomes = self.results49(opened(rest, 49, 21200), second)
            _, (_, done, _, buffered) = self.deliveries49(outcomes[-1])
            _, rest = self.finish49(buffered if number == 51 else done)
            _, _, outcomes = self.outcomes51(opened(rest, 51, 21253), third)
            helper = outcomes[-1]
            _, proof = self.walk(helper)
            return proof, self.delivery51(helper, 21280)

        for (number, key), clients in product(((47, "result"), (49, "outcome"), (51, "outcome51")),
                                              product((A, B), repeat=3)):
            with self.subTest(number=number, clients=clients):
                proof, states = branch(number, "resume", *clients)
                other, alternatives = branch(number, "alternate", *clients)
                self.assertEqual(proof[key]["buffer"][1][4][1], "resume")
                # The only difference in the proof is the writer, even
                # when comparing the full contexts and all seven bodies.
                copy = deepcopy(proof)
                copy[key]["buffer"][1][4][1] = "alternate"
                self.assertEqual(copy, other)
                for index, (left, right) in enumerate(zip(states, alternatives, strict=True)):
                    if index in (0, 2):  # Hold or confirmation without a new Buffer.
                        self.assertNotEqual(left[7], right[7])
                        self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                        a, b = (self.view(s, ["RouteTransit"], 21280) for s in (left, right))
                        self.assertTrue(a and b)
                        self.assertEqual(a == b, number == 47)
                    else:
                        self.assertEqual(left, right)
