"""Observe outcome 24 without any saved grant or earlier runner observation."""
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
               model_spend_route_result53 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input53 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause52 import evidence as pause_evidence
from .test_model_spend_route_start53 import Reads as Original, Start53Fixture
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = result.MODEL


def evidence(prefix, queued, exchange51, ref, handlers, answer, label, view, proof, log49, log51, arrival, *,
             atom=None, displaced=False):
    """Only this comparison sees the submitted commands, original bytes and independent logs."""
    atom = atom or atoms()
    prior, journal = view[:-4], view[-1]
    rows, verdict = pause_evidence(*prefix, queued, "local52", 21280, prior, proof, log49, *exchange51,
                                   log51, atom=atom, displaced=displaced)
    if displaced:
        who = "Unknown"
    else:
        who, _ = input_rows(rows, atom, queued, journal, ref, [])
    *_, previous, _ = prefix[0]
    old = prior[0][1][3]
    item = proof["outcome53"]
    rows.append(("Key51", atom([previous.step, previous.grant[0]]), atom([old[3], old[0]]),
                 atom(proof["outcome51"]["key"])))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, item, arrival,
                         number=53, reported_at=21346, answered_at=21347, started_at=21348)
    return rows, (label, *verdict, who, route, ref.step)


def outcome_rows(rows, atom, ref, handlers, answer, label, view, item, arrival, *,
                 number, reported_at, answered_at, started_at):
    """Compare the first outcome with its own commands and handler exchange at either depth."""
    phase, saved, head, journal = view[-4:]
    response = atom(model_body.response_bytes(answer).hex())
    if phase == "Held":
        _, author, lost, (_, at, count, link, (_, (_, frozen, report, when), _, ((reason,), debit))), late = head
        expected = [f"late{number}", answered_at, answer] if label == "Late" else []
        rows.extend([
            (f"ReportModel{number}", ref.client, ref.step, ref.grant[0], atom([f"report{number}", reported_at]), "NoReply"),
            (f"ModelReport{number}", atom([author, lost]), atom([report, when]), reason, atom(late)),
            (f"Reported{number}", atom(item["report"][:2]), item["report"][2][0], atom(item["late"])),
            (f"ExpectedLate{number}", atom(expected)),
        ])
        if expected:
            rows.append((f"LateAnswer{number}", ref.client, ref.step, ref.grant[0], atom(expected), response))
        elif arrival:
            rows.append((f"Unrecorded{number}", response))
    else:
        at, count, (link, (_, record, claim, (raw, debit))), _, job = head
        _, fields, base, context, offer, prediction, noted = record
        frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        # Only the exact offer establishes an empty helper status.
        # A missing job would otherwise also intern as Empty.
        observed = [] if job == ["Offered", offer] else job or ["Missing"]
        rows.extend([
            (f"AnswerModel{number}", ref.client, ref.step, ref.grant[0], atom([f"note{number}", answered_at]),
             atom([["Ids", ["A", "C", "D"]], []]), response),
            (f"ModelNote{number}", atom([offer[6], noted]), atom([offer[7], prediction]),
             atom(model_body.response_bytes(raw).hex()), atom(claim), atom(observed)),
            (f"Answer{number}", atom([item["note"], item["at"]]), atom([item["value"], item["prediction"]]),
             atom(item["client_response"]["body"]), atom(item["delivery"]), atom(item.get("delivery_status", []))),
        ])
        if label == "Started":
            sender = f"send{number}"
            rows.append((f"Started{number}", atom(["helper", sender, started_at]), atom(["Started", sender])))
    rows.append((f"Head{number}", str(at), str(count), atom(link), atom(journal), phase,
                 str(item["position"]), str(item["head"])))
    rows.extend((name + str(number), *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    route = ref.command[4][2]
    for target, handler in handlers.items():
        status = "Received" if arrival and target == route else "Empty"
        rows.append((f"Handler{number}", target, str(handler.served), status))
    if arrival:
        request = ref.request
        headers = [arrival[k] for k in ("session", "attempt", "path", "has_authorization")]
        rows.extend([
            (f"Headers{number}", route, request["request_id"],
             atom([request["run"], str(request["attempt"]), "/chat/completions", False])),
            (f"Exchange{number}", route, arrival["request_deploy_id"], atom(headers),
             atom(base64.b64decode(arrival["body"]).hex()), str(arrival["status"]),
             atom(base64.b64decode(arrival["response_body"]).hex())),
        ])
    return route


class Result53Fixture(Start53Fixture):
    model = result.MODEL
    pages = Reads

    def walk(self, state, *, at=21348, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21370
            return reads(commands)

        return reads, result.recover(RUN, batch, [], capacity=capacity)

    def delivery53(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send53"], "held53", 21370, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held53", "query-send"], "input55", 21370, "Buffered")
        confirm = ["Confirm", "held53", [["Accepted", RUN, offer, "send53"]]]
        done = self.apply(held, "owner", confirm, "owner53", 21370, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner53", 21370, "Recorded")
        return held, queued, done, recorded


class Result53Tests(Result53Fixture):
    def test_east_outcomes_and_three_logs(self):
        self.compare_histories(A)

    def test_west_outcomes_and_three_logs(self):
        self.compare_histories(B)

    def compare_histories(self, client):
        cases, controls = [], []
        for history in self.histories51():
            for args in self.histories53(*history):
                self.compare_outcomes(*args, client, 1 - history[-1], cases, controls)
        self.assertEqual(len(cases), 7680)
        seen = set()
        swap = {"East1": "West1", "West1": "East1"}
        for rows, verdict in cases:
            # Omit each premise and change each field for each fact layout and outcome.
            signature = tuple(row[0] for row in rows), verdict[0]
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            controls.append(([tuple(swap.get(x, x) for x in row) if row[0].endswith("53") else row
                              for row in rows], None))
            if verdict[0] != "NoArrivalYet":
                controls.append(([(*row[:2], "2", row[3]) if row[:2] == ("Handler53", verdict[-2]) else row
                                  for row in rows], None))
        self.assertEqual((len(seen), len(controls)), (25, 29_641))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(16):
                group = cases[part::16] + controls[part::16]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(NoArrivalYet=1536, Arrived=1536, Late=1536, Offered=1536, Started=1536,
                                          withheld=len(controls)))

    def compare_outcomes(self, queued, pause, prefix, logs49, exchange51, logs51, client, encoding, cases, controls):
        script, prior, *_, previous, _ = prefix[0]
        asked = self.after_pause52(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21326, number=53, height=21321)
        archive = self.view(pause, ["RoutePause52"], 21348)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        responses = model_body.reports("s53")
        answer, other = responses[encoding], responses[1 - encoding]
        claim = [*start(asked)[1:], "s53"]
        report = ["ReportModel", *claim, ["NoReply"]]
        returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
        args = prefix, queued, exchange51, ref, handlers, answer

        def compare(label, state, row):
            reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                          recover=result.recover, height=21348)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult53"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 24, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (grant, head, seal), trail = self.view(state, ["RouteResult"], 21348)
            self.assertEqual(view, [*archive, phase, ref.grant, head, trail])
            self.assertEqual(grant, ref.grant)
            self.assertEqual(seal, [archive[0][0], [21348, 23, 24, *archive[0][1][3:]]])
            self.assertEqual(set(proof), {*KEYS, "outcome", "outcome51", "outcome53", "prior_rest", "rest", "rest52"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, original in (("outcome", prior), ("outcome51", previous), ("outcome53", ref)):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertNotIn("pending_input", item)
            item = proof["outcome53"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["cap"]), (24, 24, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report53", 21346, ["NoReply"]]))
                self.assertEqual(item["late"], ["late53", 21347, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send53", 21348] if label == "Started" else [])
            for old, new in product(logs49, logs51):
                cases.append(evidence(*args, label, view, proof, old, new, row))
            old, new = logs49[1], logs51[1]
            controls.append((evidence(*args, label, view, proof, new, old, row)[0], None))
            if row:
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                controls.append((evidence(*args, label, view, proof, old, new, wrong)[0], None))
            return view, proof

        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            held = self.apply(won, client, report, "report53", 21346, "ModelReported")
            view, proof = compare("NoArrivalYet", held, None)
            # Deliver just the already prepared POST after NoReply. The
            # same first peek is compatible with both independent counts.
            path = Path(root) / route
            body = model_body.response_bytes(answer)
            self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, body), (200, body))
            row, = helpers.read(path)
            self.assertTrue(query_start_worker.matches_bytes([row], ref.request, body, status=200))
            self.assertEqual(self.walk(held)[1], proof)
            for old, new in product(logs49, logs51):
                cases.append(evidence(*args, "Arrived", view, proof, old, new, row))
            wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
            controls.append((evidence(*args, "Arrived", view, proof, logs49[1], logs51[1], wrong)[0], None))
            late = self.apply(held, client, returned, "late53", 21347, "LateAnswer")
            compare("Late", late, row)
            # On the other branch the answer wins before any report.
            noted = self.apply(won, client, returned, "note53", 21347, "Note")
            compare("Offered", noted, row)
            send = ["Start", model_flat.pack(noted[2][1])]
            helper = self.apply(noted, "helper", send, "send53", 21348, "Started")
            compare("Started", helper, row)

    def test_first_observation_survives_a_write_in_every_gap(self):
        # At 21348 plus twenty, even the last possible preceding
        # peek still predates the write at 21370.
        for client, pause in self.pauses():
            asked = self.after_pause52(pause, client)[1]
            _, _, (held, late, offered, helper) = self.outcomes53(asked, client)
            returned = ["AnswerModel", *start(asked)[1:], "s53", ["Wants", "open_tasks"], model_body.reports("s53")[1]]
            delayed = self.apply(held, client, returned, "late53", 21370, "LateAnswer")
            older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 21370, "LateAnswer")
            send = ["Start", model_flat.pack(offered[2][1])]
            started = self.apply(offered, "helper", send, "send53", 21370, "Started")
            for initial, changes in ((held, [delayed]), (late, [older]), (offered, [started]),
                                     (helper, self.delivery53(helper))):
                reads, expected = self.walk(initial)
                for later, gap in product(changes, range(1, 22)):
                    with self.subTest(phase=initial[2][0], later=later[2][:1], gap=gap):
                        moved, proof = self.walk(initial, later=later, gap=gap)
                        self.assertEqual(moved.commands, reads.commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        for key in ("outcome53", "rest52", "outcome51", "rest", "outcome", "prior_rest", "result"):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_runner_can_see_the_outcome_and_it_never_reopens_start(self):
        for client, pause in self.pauses():
            heard, asked, *_ = self.after_pause52(pause, client)
            won, _, phases = self.outcomes53(asked, client)
            for state in (pause, heard, asked, won, *self.delivery53(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult53"], 21370), [])
            original = self.view(won, ["RouteStart53"], 21348)
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult53"], "read", 21348),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult53"], 21345), [])
                self.assertEqual(self.view(state, ["RouteStart53"], 21348), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21349, "Ignored")
                view = self.view(state, ["RouteResult53"], 21348)
                self.assertEqual(view[:9], original[:9])
                self.assertEqual((view[10], view[12]), (original[9][0], original[9][2]))
                self.assertEqual(view[9:], self.view(state, ["RouteObservation"], 21348)[5:])
                self.assertEqual(state, before)
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21348)[5:], view[9:])
                    self.assertEqual(self.view(changed, ["RouteResult53"], 21348), [])

    def test_bad_live_job_or_debit_and_missing_private_records(self):
        _, pause = self.examples()
        asked = self.after_pause52(pause, B)[1]
        _, _, phases = self.outcomes53(asked, B)
        paths = [(5, p) for p in range(20, 25)] + [(5, "routes", p) for p in range(20, 25)]
        paths += [(5, "sends", p) for p in range(20, 24)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51)]
        for state in phases:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 23), ((4, 0), 25), ((4, 1, 0), "ask51"),
                ((4, 2, "s53"), ["Released"]), ((4, 2, "Send"), ["helper", "send51", 21279]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s51"),
                ((5, 24, 1, 0), "ask49"), ((5, "routes", 24, 6), 21325), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause50"), ((7, 1, 4, 2), 21322), ((7, 1, 5, 1), "ask51"),
                *(((5, "sends", p, 1), []) for p in range(20, 24)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteResult53"], 21348), [])
            for path in paths:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteResult53"], "read", 21348))

    def test_worker_rejects_a_private_grant_or_a_mixed_history(self):
        _, pause = self.examples()
        asked = self.after_pause52(pause, B)[1]
        won, _, (held, late, offered, helper) = self.outcomes53(asked, B)
        private = self.view(won, ["RouteStart53"], 21348)[9][1]
        for state, path, value in (
            (held, (9,), "Unreported"), (held, (10, 1, 1), 51), (held, (11,), private),
            (held, (11, 3, 2), 23), (held, (11, 3, 3, 0), "ask49"), (held, (11, 3, 4, 3, 1, 1), True),
            (held, (11, 3, 4, 1, 1, 2, 2, 3, 1, 1), 19), (held, (11, 1), "other"),
            (late, (11, 4, 0), "resume53"), (late, (11, 4, 1), 21345), (late, (11, 4, 1), 21349),
            (late, (11, 4, 2), model_body.reports("s51")[0]), (offered, (10, 4, 2), "East1"),
            (offered, (11, 0), 21347), (offered, (11, 1), 23), (offered, (11, 2, 1, 3, 1, 3, 1), "s51"),
            (offered, (11, 4, 1, 6), "other"), (offered, (11, 4), []), (helper, (9,), "Offered"),
            (helper, (11, 4), ["Held", "send53", "hold"]), (helper, (11, 4, 1), "send51"),
            (helper, (11, 2, 1, 2, 2), 21345), (held, (12,), []), (held, (12, 1, 4, 1), "report53"),
            (late, (12, 1, 4, 1), "late53"), (offered, (12, 1, 4, 1), "note53"),
            (helper, (12, 1, 4, 1), "send53"), (helper, (12, 1, 5, 2), 21322),
            (helper, (0, 1, 0), 21347), (held, (1, 1, 2), 22), (late, (2, 2, 3, 1), "pause50"),
            (offered, (3,), []), (helper, (4, 1, 2), 23), (helper, (5, 1, 2), 21),
            (helper, (6, 1), []), (late, (7,), []), (helper, (8, 0, 1, 2), 22), (held, (8, 2, 2), []),
            *((helper, (12, 1, 4, 1), writer) for writer in ("s40", "local52", "peek-21349", "peek-21369")),
        ):
            def edit(command, reply):
                if command == ["RouteResult53"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_no_later_page_can_change_the_observed_head(self):
        _, pause = self.examples()
        asked = self.after_pause52(pause, B)[1]
        _, _, phases = self.outcomes53(asked, B)
        for state, count in product(phases, (23, 25)):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, edit=edit)

    def test_each_timeout_stops_the_worker_and_the_eighth_request_must_fit(self):
        _, pause = self.examples()
        asked = self.after_pause52(pause, B)[1]
        _, ref, phases = self.outcomes53(asked, B)
        for stop in range(22):
            reads = Reads(phases[-1], 21348)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                result.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in phases:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome53"]["request_body"], ref.request["payload"].hex())

    def test_guard_the_peek_and_private_replay(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteResult53"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                    ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeResult53(", (
                ("index.nth(0) == 24", "index.nth(0) > 1"), ("journal.nth(2) == []", "true"),
                ("routeChange!(", "routeResult!("), ("at < lost", "false"), ("at > height", "false"),
                ("count == index.nth(0)", "true"), ("debit == index.nth(3)", "true"),
                ("index.nth(1) == debit.nth(3)", "true"), ("routeStart53!(", "routeReservation!("),
                ("position, previous, index", "count, previous, index"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("slot.nth(1).nth(2)), debit", "slot.nth(1).nth(2)), []"),
                ("grant == saved", "true"), ("attempt == choice.nth(2)", "true"),
                ("position, position", "position, count"), ("seal, _, _, _, _,", "_, seal, _, _, _,"),
                ("result.slice(0, 9)", "result"), ("view.nth(1).nth(1), trail", "result.nth(9), []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_correlated_changes_of_writer_keep_the_original_request(self):
        # Each branch is reachable. The worker has no original commands
        # to distinguish a consistent replacement of the writer.
        cases, controls = [], []
        for queued, pause, prefix, logs49, exchange51, logs51 in self.histories53(*next(self.histories51())):
            for client, encoding in product((A, B), (0, 1)):
                asked = self.after_pause52(pause, client)[1]
                won, ref = self.reference_grant(asked, client, 21326, number=53, height=21321)
                answer = model_body.reports("s53")[encoding]
                claim = [*start(asked)[1:], "s53"]
                report = ["ReportModel", *claim, ["NoReply"]]
                returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
                held = self.apply(won, client, report, "report53", 21346, "ModelReported")
                noted = self.apply(won, client, returned, "note53", 21347, "Note")
                send = ["Start", model_flat.pack(noted[2][1])]
                helper = self.apply(noted, "helper", send, "send53", 21348, "Started")
                target = ["Accepted", RUN, send[1], "send53"]
                handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                for label, state, other, key in (
                    ("Arrived", held, self.apply(won, client, report, "different", 21346, "ModelReported"), "report"),
                    ("Late", self.apply(held, client, returned, "late53", 21347, "LateAnswer"),
                     self.apply(held, client, returned, "different", 21347, "LateAnswer"), "late"),
                    ("Offered", noted, self.apply(won, client, returned, "different", 21347, "Note"), "note"),
                    ("Started", helper, self.apply(noted, "helper", send, "different", 21348, "Started"), "delivery"),
                ):
                    reads, proof = self.walk(state)
                    changed, rebuilt = self.walk(other)
                    self.assertEqual(rebuilt["outcome53"]["request_body"], ref.request["payload"].hex())
                    self.assertNotEqual(proof["outcome53"][key], rebuilt["outcome53"][key])
                    args = prefix, queued, exchange51, ref, handlers, answer, label
                    logs = logs49[1], logs51[1], row
                    cases.append(evidence(*args, reads.views[0], proof, *logs))
                    controls.append((evidence(*args, changed.views[0], rebuilt, *logs)[0], None))
                    if label == "Offered":
                        missing = deepcopy(reads.views[0])
                        missing[11][4] = []
                        controls.append((evidence(*args, missing, proof, *logs)[0], None))
                    # Even replacing both phase fields cannot convert a
                    # head at 24 into a first debit at 23.
                    controls.append(([
                        (*r[:5], "Unreported", *r[6:]) if r[0] == "Head53" else
                        (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt53" else r for r in cases[-1][0]], None))
                    for key in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                        wrong = dict(row, **{key: "different"})
                        controls.append((evidence(*args, reads.views[0], proof, *logs[:2], wrong)[0], None))
        self.assertEqual((len(cases), len(controls)), (32, 232))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases + controls)
            self.assertEqual(counts, dict(Arrived=8, Late=8, Offered=8, Started=8, withheld=232))

    def test_delivery_after_the_first_helper_claim_can_displace_all_four_journals(self):
        # Model-only comparison for a first read during delivery. A
        # private empty journal can check immutable pages but cannot
        # establish that any of the four inputs came from an Event.
        for client, pause in self.pauses():
            asked = self.after_pause52(pause, client)[1]
            _, ref, phases = self.outcomes53(asked, client)
            helper = phases[-1]
            expected = self.view(helper, ["RouteResult53"], 21370)
            for state in self.delivery53(helper):
                self.assertEqual(self.view(state, ["RouteResult53"], 21370), [])
                short = self.view(state, ["RouteSend"], 21370)
                saved, head, (trail, pending, _) = short[5:]
                self.assertEqual((saved, head[:4]), (expected[10], expected[11][:4]))
                self.assertEqual(trail, ["Unknown"] if pending else expected[12])
                facts, store, _, decisions, index, slots = state[:6]
                if head[4][0] == "OwnerConfirmed":
                    _, row, tail = facts[3][1]
                    self.assertEqual(row, state[8]["note53", "send53"])
                    facts = [*facts[:3], ["Past", tail], facts[4]]
                job = ["Started", slots[24][2][4], index[2]["Send"][1]]
                copy = [facts, store, job, decisions, index, slots, [], [] if pending else state[7], *state[8:]]
                replay = self.view(copy, ["RouteResult53"], 21370)
                self.assertEqual(replay[9:12], expected[9:12])
                if pending:
                    self.assertEqual([replay[12], replay[3], replay[7], replay[8][3]], [[], [], [], []])
                    self.assertEqual(self.walk(copy, at=21370)[1]["outcome53"]["request_body"],
                                     ref.request["payload"].hex())
                else:
                    self.assertEqual(replay, expected)
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21370), short)
                        self.assertEqual(self.view([*copy[:7], changed[7], *copy[8:]], ["RouteResult53"], 21370), [])

    def test_earlier_resume_at_53_survives_the_hold_but_not_buffer_55(self):
        _, pause = self.examples()
        for client in (A, B):
            histories = []
            for writer in ("resume53", "other53"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21321, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask53", 21321, "Ask")
                helper = self.outcomes53(asked, client)[2][-1]
                item = self.walk(helper)[1]["outcome53"]
                self.assertEqual(item["buffer"][1][4][1], writer)
                histories.append(self.delivery53(helper))
            for i, (left, right) in enumerate(zip(*histories, strict=True)):
                if i in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)
