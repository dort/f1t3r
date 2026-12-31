"""Lose the first winner at 40 before and after the handler reads the same in-memory POST."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_claim as claimed, model_spend_route_fresh as fresh, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_fresh import FreshFixture, Prefix, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = claimed.MODEL


def evidence(mode, prefix, path, view, proof):
    """Only the oracle sees the original Start, previous writers, prepared bytes and handler logs."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def grant(pos):
        record = prefix.verdicts[pos - 1]
        return "Grant", str(pos), atom([record[3], record[0]])

    def reservation(kind, fields):
        writer, (_, n), event, step, (repair, recipe, route), who, at = fields
        return kind, writer, str(n), event, step, atom(repair), recipe, route, who, str(at)

    def ask(kind, query):
        (_, _, claim, recipe), _, (_, (_, n), (_, store, (_, event, step), _)) = query
        return kind, str(n), event, step, atom(store[1]), recipe, *map(str, claim)

    saved, (phase, _, head, previous, debit, frozen), latest, prior = view
    event, spent, limit, key, _ = debit
    request = path.request
    facts = [
        ("Input", mode, "event40" if mode == "Event" else "input40"),
        grant(16), grant(14),
        ("Owner", "15", atom(prefix.decisions[15])), ("Owner", "13", atom(prefix.decisions[13])),
        ("Pairs", str(latest[1][0]), atom(latest[5]), atom(latest[7][3][3]), atom(latest[3]),
         str(prior[1][0]), atom(prior[5]), atom(prior[7][3][3])),
        (phase, str(head), atom(previous), event, str(spent), str(limit), *key),
        ask("Ask", path.opened), ask("Frozen", frozen),
        reservation(path.win["kind"], path.win["details"]), reservation("Saved", saved),
        ("Prepared", request["request_id"], path.route, atom(request["payload"].hex())),
        ("Rebuilt", proof["status"], str(proof["number"]), proof["event"], *proof["key"], atom(proof["repair"]),
         proof["recipe"], proof["client"], str(proof["started"]), proof["model_route"], atom(proof["request_body"]),
         "Unknown" if proof["provider"] is None else "Known"),
    ]
    for name, rows in path.logs.items():
        facts.append(("Handler", name, str(path.counts[name]), "Received" if rows else "Empty"))
        for row in rows:
            facts.append(("Arrival", name, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
                          str(row["status"])))
    label = "Arrival" if path.logs[path.route] else "NoArrivalYet"
    yield facts, (label, path.route, *key)
    yield from broken_relay_evidence(facts)
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in fact) for fact in facts], None


class ClaimTests(FreshFixture):
    model = claimed.MODEL

    def interrupt(self, mode, client, accepted):
        state = self.opened[mode]
        reads = Reads(state, 21013)
        handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
        with closing(self.session(state, client, reads)) as live:
            command = next(live)
            won, grant = self.win(state, client, command)
            route, request = live.send(grant)
            self.assertEqual((route, command), (routed.ROUTES[client], tagged(start(state), route)))
            with TemporaryDirectory() as root, closing(helpers.send_request(**request)) as wire:
                files = {name: Path(root) / name for name in handlers}
                if accepted:
                    handler = handlers[route]
                    body = model_body.response_bytes(model_body.reports("s40")[0])
                    handler.responses = [body]
                    # The reference handler flushes its log before starting the response.
                    with files[route].open("w") as handler.log_file, patch.object(
                            handler, "send_response", side_effect=ConnectionResetError) as respond:
                        with self.assertRaises(ConnectionResetError):
                            handler(wire.sock, ("127.0.0.1", 0), None)
                        respond.assert_called_once_with(200)
                logs = {name: helpers.read(file) if file.exists() else [] for name, file in files.items()}
        counts = {name: handler.served for name, handler in handlers.items()}
        self.assertEqual(counts, {name: int(accepted and name == route) for name in handlers})
        self.assertEqual(counts, {name: len(rows) for name, rows in logs.items()})
        if accepted:
            self.assertTrue(query_start_worker.matches_bytes(logs[route], request, body, status=200))
        return SimpleNamespace(won=won, opened=reads.views[0][0], win=grant[1], command=command,
                               route=route, request=request, logs=logs, counts=counts)

    def test_inherited_claim_and_targeted_return_still_use_the_repair_reader(self):
        script = Prefix(self.source, self.model)
        script.turns(release=True)
        script.lesson()
        script.ask()
        live, _, _ = script.grant()
        live.close()
        opened = self.opened["Event"]
        won, _ = self.win(opened, A, tagged(start(opened), "East1"))
        for state in (script.state, won):
            target = [state[4][0] + 1, *state[4][3][3]]
            for command in (["RepairClaim"], ["RepairReturn", target]):
                with self.subTest(position=target[0], command=command[0]):
                    expected = issue(fresh.MODEL, state, "runner", command, "peek", 21100)
                    if state is script.state:
                        self.assertEqual(expected[3][1][0], "Unreported")
                    self.assertEqual(issue(self.model, state, "runner", command, "peek", 21100), expected)

    def test_two_counts_and_one_identical_unreported_grant(self):
        cases = []
        for mode, client in product(self.opened, (A, B)):
            before = self.interrupt(mode, client, False)
            after = self.interrupt(mode, client, True)
            self.assertEqual((before.won, before.request), (after.won, after.request))
            results = []
            for path in (before, after):
                self.assertEqual(path.won[:2], self.opened[mode][:2])
                self.assertEqual(path.won[4][0], 16)
                self.assertNotIn(17, path.won[5])
                self.assertNotIn(17, path.won[5]["routes"])
                reads, proof = fresh_recovery(path.won, dict(capacity=CAPACITY), pages=Reads,
                                              recover=claimed.recover, height=21100)
                self.assertEqual((len(reads.commands), reads.commands[0]), (16, ["RouteClaim"]))
                self.assertEqual(reads.views[0][0], path.win["details"])
                self.assertEqual((proof["model_route"], proof["client"], proof["request_body"]),
                                 (path.route, client, path.request["payload"].hex()))
                self.assertEqual((proof["status"], proof["spent"], proof["cap"], proof["provider"],
                                  proof["destination"]), ("Unreported", 1, 2, None, "Unknown"))
                self.assertTrue({"note", "offer", "delivery", "command", "relay", "client_response"}.isdisjoint(proof))
                results.append((reads.views, proof))
                cases.extend(evidence(mode, self.prefix, path, reads.views[0], proof))
            self.assertEqual(*results)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_claim.mm2", cases)
            self.assertEqual(counts, dict(NoArrivalYet=4, Arrival=4, withheld=756))

    def test_replacement_cannot_spend_the_other_unit_or_invent_an_outcome(self):
        for mode, client in product(self.opened, (A, B)):
            state = self.opened[mode]
            command = tagged(start(state), routed.ROUTES[client])
            won, _ = self.win(state, client, command)
            self.assertEqual(won[4][1], state[4][1])
            self.assertEqual(won[5], state[5])
            for role, route in routed.ROUTES.items():
                self.apply(won, role, tagged(start(state), route), "repeat", 21050, "Ignored")
                reads = Reads(won, 21051)
                before = self.observe(won, role, "restart", 21050)
                with self.assertRaisesRegex(ValueError, "no open priority grant"):
                    next(fresh.live_start(before, reads, capacity=CAPACITY, current_route=lambda: route))
                self.assertEqual(reads.commands, [])
            peer = B if client == A else A
            claim = [*command[1:4], command[4][:2], "s40"]
            for role, command in (
                ("agent", ["Step"]), ("helper", ["Start", self.offer]),
                ("helper", ["Answer", ["Number", 40], ["Wants", "open_tasks"]]),
                (peer, ["ReportModel", *claim, ["NoReply"]]),
                (peer, ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s40")[0]]),
                ("owner", ["SupersedeModel", ["Number", 40], won[2][1][1], "ask40", won[1][1],
                           "s40", "absent", "owner"]),
            ):
                self.apply(won, role, command, "retry", 21052, "Ignored")
            with self.assertRaisesRegex(ValueError, "missing RouteHistory evidence"):
                fresh.recover(RUN, Reads(won, 21053), [], capacity=CAPACITY)

    def test_the_original_buffered_post_can_arrive_after_the_zero_count(self):
        state = self.opened["Event"]
        handler = helpers.provider_handler(CHECKOUT)
        with closing(self.session(state, A, Reads(state, 21013))) as live:
            won, grant = self.win(state, A, next(live))
            route, request = live.send(grant)
            wire = self.enterContext(closing(helpers.send_request(**request)))
        before = claimed.recover(RUN, Reads(won, 21100), [], capacity=CAPACITY)
        self.assertEqual((handler.served, before["model_route"]), (0, route))
        with TemporaryDirectory() as root:
            log = Path(root) / route
            handler.responses = [model_body.response_bytes(model_body.reports("s40")[0])]
            with log.open("w") as handler.log_file:
                handler(wire.sock, ("127.0.0.1", 0), None)
            row, = helpers.read(log)
        self.assertEqual((handler.served, base64.b64decode(row["body"]).hex()), (1, before["request_body"]))
        after = claimed.recover(RUN, Reads(won, 21120), [], capacity=CAPACITY)
        self.assertEqual(after, dict(before, observed=21120))

    def test_note_or_report_after_the_first_peek_does_not_rewrite_that_observation(self):
        path = self.interrupt("Buffer", B, True)
        # Script a competing outcome by the original winner in each order.
        claim = [*path.command[1:4], path.command[4][:2], "s40"]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s40")[0]]
        noted = self.apply(path.won, B, answer, "note40", 21101, "Note")
        self.check_rules(SimpleNamespace(source=self.source, state=self.opened["Buffer"]), path.won, answer, noted)
        baseline = Reads(path.won, 21100)
        expect = claimed.recover(RUN, baseline, [], capacity=CAPACITY)
        self.assertEqual([c[0] for c in baseline.commands],
                         ["RouteClaim", "PastPage", "PastPage"] + ["RepairPage"] * 3 + ["PastPair"] + ["PastPage"] * 9)
        self.assertEqual([c[2][0] for c in baseline.commands[3:6]], [12, 10, 9])
        self.assertEqual(baseline.commands[6][1], baseline.commands[5][2])
        report = ["ReportModel", *claim, ["NoReply"]]
        for command, writer, kind in ((answer, "note40", "Note"), (report, "lost40", "ModelReported")):
            for gap in range(1, len(baseline.commands)):
                changed = self.apply(path.won, B, command, writer, 21100 + gap, kind)
                self.assertEqual(changed[4][0], 17)
                reads = Reads(path.won, 21100)

                def advance(commands):
                    if len(reads.commands) == gap:
                        reads.state = changed
                    return reads(commands)

                with self.subTest(kind=kind, gap=gap):
                    proof = claimed.recover(RUN, advance, [], capacity=CAPACITY)
                    self.assertIs(reads.state, changed)
                    self.assertEqual(proof, expect)
                    self.assertEqual(reads.commands, baseline.commands)
                    # Only the archive counts advance. Check the nested
                    # Successor and the second half of PastPair as well.
                    expected = deepcopy(baseline.views)
                    for i in range(max(3, gap), 6):
                        expected[i][1] = 17
                    if gap <= 3:
                        expected[3][4][1][2] = 17
                    if gap <= 6:
                        expected[6][2] = expected[6][4][2] = 17
                    self.assertEqual(reads.views, expected)
            with self.assertRaisesRegex(ValueError, "missing RouteClaim evidence"):
                claimed.recover(RUN, Reads(changed, 21120), [], capacity=CAPACITY)
        self.assertEqual((expect["observed"], expect["head"], expect["status"]), (21100, 16, "Unreported"))

    def test_private_peeks_require_the_live_route_and_the_two_confirmed_pairs(self):
        state = self.opened["Event"]
        won, _ = self.win(state, A, tagged(start(state), "East1"))

        def peek(snapshot, role="runner"):
            return issue(self.model, snapshot, role, ["RouteClaim"], "peek", 21100)

        self.assertEqual(peek(state)[3], ["peek", []])
        for role in ("agent", "owner", "helper", A, B):
            self.assertEqual(peek(won, role), ("Ignored", won, ["Quiet"], []))
        saved, claim, latest, prior = model_flat.pack(peek(won)[3][1])
        self.assertEqual(claim[3], latest[7][3][3])
        self.assertEqual(latest[3], prior[7][3][3])
        keys = [(pair[7][4][6], pair[7][8][1]) for pair in (latest, prior)]
        for table, key in [(5, pos) for pos in range(13, 17)] + [(8, key) for key in keys]:
            changed = deepcopy(won)
            del changed[table][key]
            with self.subTest(table=table, key=key):
                self.assertIsNone(peek(changed))
                # An incorrect route is rejected before waiting for private data.
                changed[4][2]["Route"][4][2] = "West1"
                self.assertEqual(peek(changed)[3], ["peek", []])
        for indices, wrong in (
            ((0,), "other"), ((1,), ["Zero"]), ((2,), "input40"), ((3,), "other"), ((4, 0), "different"),
            ((4, 1), "Spaced1"), ((4, 2), "West1"), ((5,), B), ((6,), saved[-1] + 1),
        ):
            changed = deepcopy(won)
            replace(changed[4][2]["Route"], indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(peek(changed)[3], ["peek", []])
                self.reject(won, (0, *indices), wrong)
        del_route = deepcopy(won)
        del del_route[4][2]["Route"]
        self.assertEqual(peek(del_route)[3], ["peek", []])

    def reject(self, state, indices, wrong):
        def edit(command, reply):
            if command == ["RouteClaim"]:
                replace(reply["details"][1], indices, wrong)

        with self.assertRaises(ValueError):
            claimed.recover(RUN, Reads(state, 21100, edit), [], capacity=CAPACITY)

    def test_runner_checks_the_observed_claim_even_without_client_files(self):
        path = self.interrupt("Buffer", B, False)
        for indices, wrong in (
            ((1, 0), "Held"), ((1, 1), 21099), ((1, 2), 17), ((1, 3, 0), "other"),
            ((1, 4, 1), True), ((1, 4, 2), 3), ((1, 4, 3, 1), "different"),
            ((1, 5, 0, 2, 2), 21101), ((1, 5, 2, 1, 1), 39), ((1, 5, 2, 2, 2, 1), "resume40"),
            ((2, 0), 21099), ((2, 1, 0), 13), ((2, 7, 9, 3), "foreign"),
            ((3, 2), 17), ((3, 7, 3, 1), 1), ((3, 7, 9, 3), "foreign"),
        ):
            with self.subTest(indices=indices):
                self.reject(path.won, indices, wrong)
        with self.assertRaisesRegex(ValueError, "capacity"):
            claimed.recover(RUN, Reads(path.won, 21100), [], capacity=len(path.request["payload"]) - 1)

    def test_the_winning_receipt_is_needed_for_a_consistent_start_height_change(self):
        cases = []
        for client in (A, B):
            path = self.interrupt("Event", client, False)
            changed = deepcopy(path.won)
            changed[2][4][2] += 1
            changed[4][2]["Route"][6] += 1
            reads = Reads(changed, 21100)
            proof = claimed.recover(RUN, reads, [], capacity=CAPACITY)
            self.assertNotEqual(proof["request_body"], path.request["payload"].hex())
            # Give the comparison even the altered request. Only the actual receipt disagrees.
            path.request["payload"] = bytes.fromhex(proof["request_body"])
            facts, _ = next(evidence("Event", self.prefix, path, reads.views[0], proof))
            cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_claim.mm2", cases),
                             dict(withheld=2))

    def test_rendered_private_confirmation_and_route_guards(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteClaim"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteClaim"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteClaim"]]', 'index, height, *result', 'index, 0, *result'),
            ('["RouteClaim"]]', '*actual.toString(), record', '*actual.toString(), []'),
            ("contract routeClaim(", 'route == "East1"', 'route == "West1"'),
            ("contract routeClaim(", 'not (at > height)', 'true'),
            ("contract routeClaim(", '[start, number, input, step', '[start, number, step, input'),
            ("contract routeClaim(", 'count - 1, reportStep, reportStart', 'count - 1, ask, win'),
            ("contract routeClaim(", 'entry, confirmed]', 'entry, []]'),
            ("contract routeClaim(", 'view.nth(0), latest, prior', 'view.nth(0), prior, latest'),
            ("contract spendConfirmation(", 'old != step', 'true'),
            ("contract spendConfirmation(", 'spent == [source, 2, 2', 'spent == [source, 1, 2'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
