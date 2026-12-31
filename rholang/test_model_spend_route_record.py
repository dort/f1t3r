"""A cold runner checks Start 38 on either side of a simulated handler acceptance."""
import base64
from contextlib import closing
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_record as record, model_spend_supersede_worker as worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import RouteFixture, RouteReads, tagged
from .test_query_start import CHECKOUT


class Reads(RouteReads):
    model = record.MODEL


def evidence(grant, view, proof):
    """No handler or winning receipt is supplied to the worker."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(tag, details):
        writer, (_, n), event, step, (repair, recipe, route), client, at = details
        return tag, writer, str(n), atom(event), step, atom(repair), recipe, route, client, str(at)

    saved, (release, _) = view
    owner, _, (_, (_, number), source, _, version, *_) = release[5]
    phase, step, (_, _, (client, winner, at), recipe), (event, spent, limit, key, _), *tail = release[7]
    item = proof["second"]
    facts = [
        reservation(grant.receipt["kind"], grant.receipt["details"]),
        reservation("Saved", saved),
        ("Released", str(number), atom(source), atom(version), owner),
        ("Claim", step, client, winner, str(at), recipe, atom(event), str(spent), str(limit), *key),
        ("Prepared", grant.request["request_id"], grant.route, atom(grant.request["payload"].hex())),
        ("Rebuilt", str(item["number"]), *item["key"], item["client"], str(item["started"]), item["model_route"],
         atom(item["request_body"]), atom(proof["repair"]), proof["decision"][0],
         "Unknown" if item["provider"] is None else "Known"),
    ]
    body = "None"
    if phase == "Noted":
        facts.extend([(phase, tail[0][6], atom(model_body.response_bytes(tail[3]).hex())), ("Note", item["note"])])
        body = atom(item["client_response"]["body"])
    elif phase == "Reported":
        writer, _, late = tail
        facts.extend([(phase, writer, atom(model_body.response_bytes(late[2]).hex()) if late else "None"),
                      ("Hold", item["report"][0])])
        if item["late"]:
            body = atom(model_body.response_bytes(item["late"][2]).hex())
    else:
        facts.append((phase,))
    facts.append(("Status", item["status"], body))
    for route, rows in grant.logs.items():
        facts.append(("Handler", route, str(len(rows))))
        for row in rows:
            arrival = ("Arrival", route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
                       str(row["status"]))
            if body != "None":
                arrival += (atom(base64.b64decode(row["response_body"]).hex()),)
            facts.append(arrival)
    label = "Answer" if body != "None" else "Arrival" if grant.logs[grant.route] else "NoArrival"
    yield facts, (label, grant.route, winner)
    yield from broken_relay_evidence(facts)
    # Swap the whole route consistently, including which handler saw the bytes.
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(value, value) for value in fact) for fact in facts], None


class RecordFixture(RouteFixture):
    route_reads = Reads

    def exchange(self, client, accept):
        route = routed.ROUTES[client]
        live, won, _, _, command, receipt, after = self.session(client, lambda: route)
        selected, request = live.send(("s38", receipt, after))
        self.assertEqual(selected, route)
        handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
        answer = None
        with TemporaryDirectory() as directory:
            logs = {name: Path(directory) / name for name in handlers}
            with closing(helpers.send_request(**request)) as wire:
                if accept:
                    body = model_body.response_bytes(model_body.reports("s38")[0 if client == A else 1])
                    reply = helpers.finish_exchange(handlers[selected], logs[selected], wire, body)
                    answer = live.send(reply)
            rows = {name: helpers.read(path) if path.exists() else [] for name, path in logs.items()}
        live.close()
        for name, handler in handlers.items():
            count = int(accept and name == route)
            self.assertEqual((handler.served, len(rows[name])), (count, count))
        report = ["ReportModel", *command[1:4], command[4][:2], "s38", ["NoReply"]]
        held = self.apply(won, client, report, "lost38", 21060, "ModelReported")
        return SimpleNamespace(won=won, held=held, answer=answer, receipt=receipt, request=request,
                               route=route, logs=rows)


class RecordTests(RecordFixture):
    def recover(self, state, grant):
        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                      recover=record.recover, height=21300)
        self.assertEqual((len(reads.commands), reads.commands[0]), (15, ["SpendRoute"]))
        self.assertEqual(reads.views[0][0], grant.receipt["details"])
        item = proof["second"]
        self.assertEqual((item["request_body"], item["model_route"], item["spent"], item["provider"]),
                         (grant.request["payload"].hex(), grant.route, 2, None))
        self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
        return reads.views, proof

    def test_the_same_peek_survives_both_stops_and_finds_the_winning_answer(self):
        cases = []
        for client, peer in ((A, B), (B, A)):
            before, after = self.exchange(client, False), self.exchange(client, True)
            self.assertEqual((before.request, before.won, before.held), (after.request, after.won, after.held))
            for name, status in (("won", "Unreported"), ("held", "Held")):
                results = []
                for grant in (before, after):
                    state = getattr(grant, name)
                    views, proof = self.recover(state, grant)
                    self.assertEqual(proof["second"]["status"], status)
                    results.append((views, proof))
                    cases.extend(evidence(grant, views[0], proof))
                    for role in (client, peer):
                        self.apply(state, role, tagged(start(self.reference.awake), routed.ROUTES[role]),
                                   "again", 21320, "Ignored")
                        with self.assertRaises(ValueError):
                            next(routed.live_start(self.observe(state, role, "restart", 21321), Reads(state, 21322),
                                                   capacity=CAPACITY, current_route=lambda: routed.ROUTES[role]))
                self.assertEqual(*results)
            for base, kind, status in ((after.won, "Note", "Noted"), (after.held, "LateAnswer", "Held")):
                state = self.apply(base, client, after.answer, "answer38", 21061, kind)
                self.apply(state, client, after.answer, "copy", 21062, "Ignored")
                views, proof = self.recover(state, after)
                self.assertEqual(proof["second"]["status"], status)
                if kind == "Note":
                    self.check_rules(SimpleNamespace(source=self.source, state=self.reference.awake),
                                     after.won, after.answer, state)
                    self.assertEqual(proof["second"]["note"], "answer38")
                else:
                    self.assertEqual(state[:2], after.won[:2])
                    self.assertEqual(proof["second"]["late"][0], "answer38")
                cases.extend(evidence(after, views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_record.mm2", cases)
            self.assertEqual(counts, dict(NoArrival=4, Arrival=4, Answer=4, withheld=820))

    def test_substitution_in_the_job_alone_changes_bytes_on_the_original_copy(self):
        grant = self.exchange(A, False)
        cases = []
        for client, at in ((A, 21056), (B, 21055)):
            changed = deepcopy(grant.won)
            changed[2][4] = [client, "s38", at]
            with self.subTest(client=client, at=at):
                old = deepcopy(changed)
                del old[4][2]["Route"]
                prior = worker.interrupted(RUN, RouteReads(old, 21300), [], capacity=CAPACITY)
                payload = bytes.fromhex(prior["second"]["request_body"])
                self.assertNotEqual(payload, grant.request["payload"])
                self.assertEqual(len(payload), len(grant.request["payload"]))
                with self.assertRaisesRegex(ValueError, "missing SpendRoute"):
                    record.recover(RUN, Reads(changed, 21300), [], capacity=CAPACITY)
                # Changing both copies consistently also changes the reconstructed
                # body. The independent verdict or handler log is still necessary.
                _, _, _, _, version, _, _ = changed[4][2]["Route"]
                version[2] = routed.ROUTES[client]
                changed[4][2]["Route"][5:] = [client, at]
                reads = Reads(changed, 21300)
                proof = record.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(proof["second"]["request_body"], payload.hex())
                # Withhold the live request as a control too. The original
                # ModelStarted must suffice to detect the two changed records.
                facts, _ = next(evidence(grant, reads.views[0], proof))
                changed_request = ("Prepared", "wake38", routed.ROUTES[client],
                                   next(row[7] for row in facts if row[0] == "Rebuilt"))
                cases.append(([changed_request if row[0] == "Prepared" else row for row in facts], None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_record.mm2", cases)
            self.assertEqual(counts, dict(withheld=2))

    def test_runner_checks_each_field_and_waits_on_missing_private_records(self):
        grant = self.exchange(A, True)
        noted = self.apply(grant.won, A, grant.answer, "answer38", 21061, "Note")

        def peek(state, role="runner"):
            return issue(self.model, state, role, ["SpendRoute"], "reader", 21300)

        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(grant.won, role), ("Ignored", grant.won, ["Quiet"], []))
        for state in (grant.won, grant.held, noted):
            missing = deepcopy(state)
            del missing[4][2]["Route"]
            self.assertEqual(peek(missing), ("SpendRoute", missing, ["Quiet"], ["reader", []]))
            for slot in range(13, state[4][0] + 1):
                missing = deepcopy(state)
                del missing[5][slot]
                self.assertIsNone(peek(missing))
            for path, wrong in (((0,), "other"), ((1,), ["Next", ["Zero"]]), ((2,), "old-input"),
                                ((3,), "old-step"), ((4, 0), "old-repair"), ((4, 1), "Spaced1"),
                                ((4, 2), "West1"), ((5,), B), ((6,), 21056)):
                def alter(details):
                    for index in path[:-1]:
                        details = details[index]
                    details[path[-1]] = wrong

                def edit(command, reply):
                    if command == ["SpendRoute"]:
                        alter(reply["details"][1][0])

                with self.subTest(path=path, job=state[2][0]):
                    changed = deepcopy(state)
                    alter(changed[4][2]["Route"])
                    self.assertEqual(peek(changed)[3], ["reader", []])
                    reads = Reads(state, 21300, edit)
                    with self.assertRaises(ValueError):
                        record.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["SpendRoute"]])

    def test_only_the_next_winning_grant_displaces_the_record(self):
        grant = self.exchange(A, True)
        state = self.apply(grant.won, A, grant.answer, "answer38", 21061, "Note")
        offer = model_flat.pack(state[2][1])
        for at, (role, command, writer, expected) in enumerate((
            ("helper", ["Start", offer], "send38", "Started"),
            ("owner", ["Unknown", offer, "send38"], "hold38", "Held"),
            ("owner", ["Confirm", "hold38", [["Accepted", RUN, offer, "send38"]]], "owner38", "Recorded"),
            ("agent", ["Step"], "local39", "Ask"),
            ("helper", ["Answer", ["Number", 39], ["Rests"]], "pause39", "Pause"),
            ("agent", ["Event", ["Number", 40], state[1][1], "query-send"], "event40", "Hear"),
            ("agent", ["Step"], "ask40", "Ask"),
        ), 21100):
            state = self.apply(state, role, command, writer, at, expected)
            self.assertEqual(state[4][2]["Route"], grant.won[4][2]["Route"])
            view = issue(self.model, state, "runner", ["SpendRoute"], "reader", at + 1)[3][1]
            self.assertEqual(bool(view), at < 21104)
        stale = tagged(start(state), routed.ROUTES[A])
        self.apply(state, B, stale, "wrong", 21111, "Ignored")
        fresh = tagged(start(state), routed.ROUTES[B])
        self.apply(state, B, fresh, "early", 21110, "Ignored")
        new = self.apply(state, B, fresh, "s40", 21112, "ModelStarted")
        self.assertEqual(model_flat.pack(new[4][2]["Route"]), ["s40", *fresh[1:], B, 21112])
        self.assertEqual(new[4][3], ["event40", 1, 2, ["ask40", "s40"], []])
        self.assertEqual(issue(self.model, new, "runner", ["SpendRoute"], "reader", 21113)[3], ["reader", []])

    def test_the_first_observation_survives_an_answer_during_reconstruction(self):
        grant = self.exchange(B, True)
        noted = self.apply(grant.won, B, grant.answer, "answer38", 21301, "Note")
        early = record.recover(RUN, Reads(grant.won, 21300), [], capacity=CAPACITY)
        for gap in range(1, 15):
            reads = Reads(grant.won, 21300)

            def advance(commands):
                if len(reads.commands) == gap:
                    reads.state = noted
                return reads(commands)

            self.assertEqual(record.recover(RUN, advance, [], capacity=CAPACITY), early)
            self.assertIs(reads.state, noted)
        late = record.recover(RUN, Reads(noted, 21320), [], capacity=CAPACITY)
        self.assertEqual((early["second"]["status"], late["second"]["status"]), ("Unreported", "Noted"))
        for field in ("key", "started", "model_route", "request_body"):
            self.assertEqual(early["second"][field], late["second"][field])

    def test_rendered_write_and_both_read_branches(self):
        for original, changed in (
            ('recipe, "East1"', 'recipe, "West1"'),
            ('signal.nth(4), actor, height', 'signal.nth(4), preferred, height'),
            ('.set("Route", details)', ''),
            ('.set("Route", details)', '.set("Route", waiting)'),
            ('["SpendRoute"]] => {\n              for (@actor <- role) {\n                if (actor == "runner")',
             '["SpendRoute"]] => {\n              for (@actor <- role) {\n                if (actor == "agent")'),
            ('["ModelJob" ...rest] => spendInterrupted!', '["ModelJob" ...rest] => spendOutcome!'),
            ('_ => spendOutcome!', '_ => spendInterrupted!'),
            ('client == "clientB" and route == "West1"', 'client == "clientB" and route == "East1"'),
            ('debit == index.nth(3) and\n                      index.nth(2).get("Route")',
             'true and index.nth(2).get("Route")'),
            ('[repair, recipe, route], client, at]', '[repair, recipe, route], client, height]'),
            ('out!([index.nth(2).get("Route"), pair])', 'out!([[], pair])'),
        ):
            with self.subTest(original=original):
                self.assertEqual(self.source.count(original), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(self.source.replace(original, changed))
