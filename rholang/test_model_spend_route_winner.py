"""Recover the winning first debit at 49 without either client's files."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_flat,
               model_spend_route as routed, model_spend_route_winner as winner)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, IntakeFixture, Reads as Original, atoms, prior_evidence
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = winner.MODEL


def evidence(script, ref, view, proof, handlers, arrival=None):
    """Bind both seals to the original Start, prepared request and separate handler counts."""
    atom = atoms()
    saved, (status, at, count, link, debit, frozen), journal, closed = view
    rows, old, writer, route = request_evidence(script, ref, proof, atom, saved, journal, closed, debit, frozen,
                                                proof["grant"])
    rows.append((status, str(at), str(count), atom(link), atom(journal)))
    for target, handler in handlers.items():
        rows.append(("Handler", target, str(handler.served), "Received" if arrival and target == route else "Empty"))
    if arrival:
        rows.append(("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
                     str(arrival["status"])))
    return rows, ("Arrival" if arrival else "NoArrivalYet", old, writer, route, ref.step)


def request_evidence(script, ref, proof, atom, saved, journal, closed, debit, frozen, item, *, displaced=False):
    """Compare the original writes and request with a grant or the later outcome."""
    rows, old, _, writer = prior_evidence(script, ref, closed, journal, proof, atom, displaced=displaced)
    previous = closed[0][1][3]
    rows.append(("Link", atom(script.key), atom([previous[3], previous[0]]), atom(proof["result"]["key"])))
    rows.extend(grant_rows(ref, atom, saved, debit, frozen, item))
    return rows, old, writer, ref.command[4][2]


def grant_rows(ref, atom, saved, debit, frozen, item):
    """Use the same independent submission and receipt facts at both first debits."""
    (_, through, (who, win, when), _), _, (_, (_, n), (_, _, (_, event, step), (_, cursor))) = frozen
    command, (_, number), source, ask, (repair, recipe, route) = ref.command

    def reservation(kind, details):
        start_id, (_, num), input_id, question, (version, encoding, target), client, height = details
        return kind, str(num), input_id, question, start_id, atom([version, encoding]), target, client, str(height)

    return [
        ("Ask", str(ref.number), ref.full[2][1], ref.step, atom(ref.cursor), str(ref.fields[1]), atom(ref.full)),
        (command, str(number), source, ask, atom([repair, recipe]), route, ref.client),
        reservation("ModelStarted", ref.grant), reservation("Reserved", saved),
        ("Debit", debit[0], str(debit[1]), str(debit[2]), *debit[3], atom(debit[4])),
        ("Frozen", str(n), event, step, atom(cursor), str(through), who, win, str(when), atom(frozen)),
        ("Prepared", route, ref.request["request_id"], atom(ref.live), atom(ref.request["payload"].hex())),
        ("Rebuilt", str(item["observed"]), item["status"], str(item["number"]), atom(item["previous"]),
         item["event"], atom(item["buffer"]), *item["key"], item["client"], str(item["started"]),
         str(item["through"]), atom([item["repair"], item["recipe"]]), item["model_route"], atom(item["context"]),
         atom(item["request_body"]), str(item["spent"]), str(item["cap"]), atom(item["provider"]), item["destination"]),
    ]


class WinnerFixture(IntakeFixture):
    model = winner.MODEL
    pages = Reads

    def walk(self, state, *, at=21205, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21225
            return reads(commands)

        return reads, winner.recover(RUN, batch, [], capacity=capacity)

    def reference49(self, opened, client):
        return self.reference_grant(opened, client, 21205, number=49, height=21200)

    def outcome_phases(self, opened, client):
        won, held, noted, sealed = self.outcomes49(opened, client, 21205, 21225)
        answer = ["AnswerModel", *start(opened)[1:], "s49", ["Wants", "open_tasks"],
                  model_body.reports("s49")[0]]
        late = self.apply(held, client, answer, "late49", 21225, "LateAnswer")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])],
                            "send49", 21225, "Started")
        return won, (held, late, noted, helper), sealed


class WinnerTests(WinnerFixture):
    def test_six_original_requests_before_and_after_the_first_arrival(self):
        cases, controls = [], []
        prefix = self.first_three()
        for peer, encoding in product((A, B), (0, 1)):
            response = model_body.response_bytes(model_body.reports("s49")[encoding])
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                    _, opened, *_ = self.later_states(paused, intake_at=21200)
                    for client in (A, B):
                        self.compare_winner(paused, opened, script, client, response, twins, cases, controls)
        self.assertEqual((len(cases), len(controls)), (96, 200))
        swap = {"East1": "West1", "West1": "East1"}
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
            controls.append(([tuple(swap.get(x, x) for x in row) for row in rows], None))
        self.assertEqual(len(controls), 14_456)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases + controls)
            self.assertEqual(counts, dict(NoArrivalYet=48, Arrival=48, withheld=len(controls)))

    def compare_winner(self, paused, opened, script, client, body, twins, cases, controls):
        queued = bool(script.job)
        prior, live = self.view(opened, ["RouteIntake"], 21205)
        won, ref = self.reference49(opened, client)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            reads, proof = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                          recover=winner.recover, height=21205)
            self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteWinner"]))
            view = reads.views[0]
            self.assertEqual(view, [ref.grant, self.view(won, ["ModelClaim", "ask49"], 21205),
                                    live[2], prior])
            self.assertEqual(view[1][5], ref.live)
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "grant"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            self.assertEqual(proof["result"]["buffer"], ["Unknown"] if queued else script.trail)
            self.assertNotIn("pending_input", proof["result"])
            self.assertEqual(proof["prior_rest"]["events"], script.events)
            item = proof["grant"]
            self.assertEqual((item["context"], len(ref.full[3])), (ref.full, 83))
            self.assertEqual((item["buffer"], item["model_route"]), (live[2], route))
            self.assertEqual(item["request_body"], ref.request["payload"].hex())
            self.assertTrue({"command", "relay", "offer", "report", "client_response"}.isdisjoint(item))
            self.assertIsNone(item["provider"])
            self.assertEqual(item["destination"], "Unknown")
            cases.append(evidence(script, ref, view, proof, handlers))

            if script.writer == "resume47":
                twins[queued, client] = view, proof
            if script.writer == "alternate47":
                twin = twins[queued, client]
                self.assertEqual((view, proof) == twin, queued)
                if not queued:
                    controls.append((evidence(script, ref, *twin, handlers)[0], None))
            self.alternatives(controls, script, ref, handlers, paused, opened, won, proof)
            for role in (A, B):
                self.apply(won, role, tagged(start(opened), routed.ROUTES[role]), "again", 21206, "Ignored")

            log = Path(root) / route
            self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
            row, = helpers.read(log)
            self.assertEqual(base64.b64decode(row["body"]), ref.request["payload"])
            self.assertEqual(self.walk(won)[1], proof)
            cases.append(evidence(script, ref, view, proof, handlers, row))

    def alternatives(self, controls, script, ref, handlers, paused, opened, won, proof):
        # Every alternative still passes the worker. The independent
        # commands and the winning client's bytes distinguish them.
        def compare(other, at, same):
            reads, result = self.walk(other, at=at)
            self.assertEqual(result["grant"]["request_body"] == proof["grant"]["request_body"], same)
            controls.append((evidence(script, ref, reads.views[0], result, handlers)[0], None))

        peer = B if ref.client == A else A
        for client, when, writer in ((peer, 21205, "s49"), (ref.client, 21206, "s49"), (ref.client, 21205, "other49")):
            command = tagged(start(opened), routed.ROUTES[client])
            compare(self.apply(opened, client, command, writer, when, "ModelStarted"), when, False)
        if script.job:
            heard = self.apply(paused, "agent", ["Resume", script.job[1]], "alternate49", 21200, "Hear")
            other = self.apply(heard, "agent", ["Step"], "ask49", 21200, "Ask")
            compare(self.apply(other, ref.client, ref.command, "s49", 21205, "ModelStarted"), 21205, True)
            missing = deepcopy(won)
            missing[7] = []
            compare(missing, 21205, True)

    def test_the_grant_survives_an_outcome_in_every_read_gap(self):
        for resumed, peer in product((False, True), (A, B)):
            _, _, states = self.stages(resumed, peer)
            for pending in states[1::2]:
                _, paused, _ = self.close_turn(pending)
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                for client in (A, B):
                    # The last possible read before the change is at 21225.
                    won, phases, sealed = self.outcome_phases(opened, client)
                    reads, expected = self.walk(won)
                    for i, later in enumerate((*phases, sealed)):
                        self.assertEqual(self.view(later, ["RouteWinner"], 21225), [])
                        for gap in range(1, 22):
                            with self.subTest(resumed=resumed, peer=peer, queued=bool(paused[2]),
                                              client=client, phase=i, gap=gap):
                                moved, proof = self.walk(won, later=later, gap=gap)
                                commands = deepcopy(reads.commands)
                                if gap < 3:
                                    commands[3][2] = 22
                                self.assertEqual(moved.commands, commands)
                                self.assertEqual(moved.views[0], reads.views[0])
                                for key in ("grant", "prior_rest", "result"):
                                    self.assertEqual(proof[key], expected[key])
                                for key in KEYS:
                                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_check_the_actual_grant_before_restoring_the_route_and_debit(self):
        _, _, (_, done, _, recorded) = self.stages(True)
        for pending in (done, recorded):
            _, paused, _ = self.close_turn(pending)
            heard, opened, *_ = self.later_states(paused, intake_at=21200)
            won, *_ = self.outcomes49(opened, B, 21205, 21225)
            original = deepcopy(won)
            for state in (paused, heard, opened):
                self.assertEqual(self.view(state, ["RouteWinner"], 21205), [])
            for role in ("owner", "agent", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteWinner"], "read", 21205),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteWinner"], 21204), [])
            self.assertEqual(self.view(won, ["RouteWinner"], 21205)[3], self.view(paused, ["RouteClosed"], 21205))
            for path, value in (
                ((2, 4, 1), "s47"), ((2, 5), "Spaced1"), ((4, 1), ["ask45", "s45"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 2, "s49"), ["Released"]), ((4, 2, "Send"), []), ((4, 3), opened[4][3]),
                ((4, 3, 1), 2), ((4, 3, 3, 1), "other"), ((6,), opened[6]),
                ((5, "routes", 21, 0), "s49"), ((7, 1, 3, 1), "pause44"),
                ((7, 1, 5, 1), "ask47" if paused[2] else "ask49"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteWinner"], 21205), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21204
            self.assertEqual(self.view(early, ["RouteWinner"], 21205), [])
            for path in ((5, 21), (5, 20), (5, "routes", 21), (5, "routes", 20), (5, "sends", 20),
                         (8, ("note45", "send45")), (8, ("note47", "send47")), (9, 17), (9, 18)):
                changed = deepcopy(won)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                self.assertIsNone(issue(self.model, changed, "runner", ["RouteWinner"], "read", 21205))
            self.assertEqual(won, original)

    def test_event_must_preserve_the_prior_pause_bound_after_start(self):
        _, _, (_, done, _, _) = self.stages(True)
        _, paused, _ = self.close_turn(done)
        _, opened, *_ = self.later_states(paused, intake_at=21199)
        won, *_ = self.outcomes49(opened, A, 21199, 21225)
        self.assertEqual(self.walk(won, at=21199)[1]["grant"]["started"], 21199)
        # Change the inferred Ask time. RouteGrant has no local Pause
        # height for 48 when Event leaves a previous journal in place.
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21199))
        self.assertEqual(self.view(early, ["RouteWinner"], 21199), [])

        def edit(command, reply):
            if command == ["RouteWinner"]:
                reply["details"][1][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21199, edit=edit)
        for path, value in (((7, 2), []), ((7, 2, 1), "send45"), ((7, 2, 6, 1), "pause46")):
            changed = deepcopy(won)
            replace(changed, path, value)
            self.assertTrue(self.view(changed, ["RouteGrant"], 21199))
            self.assertEqual(self.view(changed, ["RouteWinner"], 21199), [])

    def test_worker_requires_matching_seals_live_debit_and_distinct_writers(self):
        _, _, (_, _, _, recorded) = self.stages(True)
        _, paused, _ = self.close_turn(recorded)
        _, opened, *_ = self.later_states(paused, intake_at=21200)
        won, *_ = self.outcomes49(opened, B, 21205, 21225)
        for path, value in (
            ((0, 1, 1), 47), ((0, 2), "event49"), ((0, 4, 2), "East1"), ((0, 6), 21204),
            ((1, 1), 21204), ((1, 2), 22), ((1, 3, 0), "ask45"), ((1, 4, 1), True),
            ((1, 4, 2), 3), ((1, 4, 3, 0), "ask47"), ((1, 4, 4), ["prior"]),
            ((1, 5, 0, 2), []), ((1, 5, 0, 2, 0), A), ((1, 5, 0, 1), 21205),
            ((1, 5, 2, 2, 3, 1, 3), "pause46"), ((1, 5, 2, 2, 2, 1), "resume49"),
            ((2,), []), ((2, 1, 3, 1), "pause46"), ((2, 1, 4, 1), "ask45"), ((2, 1, 4, 1), "s49"),
            ((2, 1, 4, 1), "peek-21205"), ((2, 1, 4, 2), 21201), ((2, 1, 5, 1), "ask47"),
            ((3, 0, 1, 0), 21204), ((3, 1, 1, 2), 20), ((3, 2, 2, 2, 1), "other48"), ((3, 3), []),
        ):
            def edit(command, reply):
                if command == ["RouteWinner"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "local48", "resume49", "peek-21206"):
            # Change the Start everywhere in the live claim and reservation.
            def collide(command, reply):
                if command == ["RouteWinner"]:
                    saved, claim, _, _ = reply["details"][1]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_every_timeout_stops_the_worker_and_the_last_body_must_fit(self):
        _, _, (_, _, _, recorded) = self.stages(True)
        _, opened, *_ = self.later_states(self.close_turn(recorded)[1], intake_at=21200)
        won, ref = self.reference49(opened, B)
        for stop in range(22):
            reads = Reads(won, 21205)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                winner.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for cap in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(won, capacity=cap)
        self.assertEqual(self.walk(won, capacity=size)[1]["grant"]["request_body"], ref.request["payload"].hex())

    def test_guard_the_joint_peek_and_private_history(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteWinner"]]', (('actor == "runner"', 'actor == "owner"'), ("@journal <<-", "@journal <-"),
                                  ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeWinner(", (
                ("index, height, *live", "index, 0, *live"), ("index.nth(2).contains(saved.nth(0))", "false"),
                ("[], journal.nth(1)", "[], []"), ("slice(0, 4)", "slice(0, 5)"), ("before.nth(0)", "[]"),
                ("before.nth(1)", "[]"), ('set("Route", old)', 'set("Route", saved)'),
                ("old), spent", "old), index.nth(3)"), ("seal != view.nth(3)", "false"),
                ("through - 4", "through - 3"), ("trail, prior", "[], prior"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_the_first_outcome_for_49_retains_after_losing_the_winner_receipt(self):
        # Only this comparison has the private cell and archive. RouteResult
        # can identify the outcome without exposing the earlier Resume.
        for queued, peer, client in product((False, True), (A, B), (A, B)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                (_, _, asked), _ = self.turns(writer != "event47", writer=writer)
                _, _, outcomes = self.outcomes47(asked, peer)
                _, (_, done, _, recorded) = self.deliveries(outcomes[-1])
                _, paused, _ = self.close_turn(recorded if queued else done)
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                won, phases, _ = self.outcome_phases(opened, client)
                expected = self.view(won, ["RouteWinner"], 21225)
                for i, state in enumerate(phases):
                    self.assertEqual(self.view(state, ["RouteWinner"], 21225), [])
                    _, result = issue(self.model, state, "runner", ["RouteResult"], "result", 21225)[3]
                    phase, (saved, outcome, seal), trail = result
                    self.assertEqual(phase, ("Held", "Held", "Offered", "Helper")[i])
                    self.assertEqual(model_flat.pack([saved, trail]), [expected[0], expected[2]])
                    if writer == "resume47":
                        twins[i] = result, expected
                    elif writer == "alternate47":
                        other, before = twins[i]
                        self.assertEqual(result, other)
                        self.assertEqual(expected == before, queued)

                    # Reconstruct the grant from this outcome, with the helper
                    # now sealed at 21. Keep the actual route, debit and journal.
                    if phase == "Held":
                        frozen = outcome[3][4][1][1]
                    else:
                        _, assignment, base, context, offer, _, _ = outcome[2][1][1]
                        frozen = [assignment, base, ["AwaitAnswer", offer[4], context]]
                    fields, _, (_, number, (_, _, question, rows)) = frozen
                    facts = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", rows], ["Model", number]]
                    job = ["ModelJob", question, *fields]
                    _, (_, pos, count, old, (_, (_, _, sent, _))) = seal
                    self.assertEqual((pos, count), (21, 22))
                    index = state[4]
                    previous = [pos, [old[3], old[0]], dict(index[2], Send=sent), index[3]]
                    copy = [facts, state[1], job, state[3], previous, *state[5:]]
                    self.assertEqual(self.view(copy, ["RouteWinner"], 21225), expected)
                    previous[2] = index[2]
                    self.assertEqual(self.view(copy, ["RouteWinner"], 21225), [])
