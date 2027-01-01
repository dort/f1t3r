"""A replacement after Start 43 sees neither client's files nor a pre-Start observation."""
import base64
from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_encoding_worker, model_flat,
               model_spend_route as routed, model_spend_route_started as started)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_asked import AskedFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(path, other, decision, turn, win, view, proof, handlers, row):
    """The comparison alone sees the submissions, Pause writes and both handler counts."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, details):
        writer, (_, n), event, ask, (repair, recipe, route), who, at = details
        return kind, writer, str(n), event, ask, atom(repair), recipe, route, who, str(at)

    saved, (phase, height, head, previous, debit, frozen), _, page, first, history, pair = view
    event, spent, cap, key, _ = debit
    (_, through, claim, recipe), _, (_, (_, n), (_, store, (_, source, step), _)) = frozen
    command, (_, number), target, ask, (version, encoding, route) = win.command
    ref, request = win.ref, win.request
    heard, current = proof["heard"], proof["current"]
    facts = [
        ("Owner", "40", atom(decision)),
        ("Keyed", str(win.pair[1][0]), str(win.pair[1][1]), atom(win.pair)),
        ("Joined", str(history[0]), str(history[1]), atom(view[4:]), atom([first[3], first[0]]),
         atom([history[3][3], history[3][0]]), atom(pair[0][5]), atom(page)),
        ("Pause", atom(turn.page)),
        ("Step", str(ref.number), turn.source, ref.step, str(ref.fields[1]), atom(ref.store[1]),
         ref.fields[3], atom(turn.page), atom([turn.saved, turn.rows, []] if turn.saved else [])),
        ("Heard", str(heard["observed"]), heard["source"], atom([heard["checkpoint"], page[1]]),
         atom(heard["buffer"])),
        ("Frozen", str(n), source, step, str(through), atom(store[1]), recipe, *map(str, claim)),
        (phase, str(height), str(head), atom(previous), event, str(spent), str(cap), *key),
        (command, str(number), target, ask, atom(version), encoding, route, win.client),
        reservation(win.kind, win.grant), reservation("Reserved", saved),
        ("Current", str(current["observed"]), current["status"], str(current["number"]), current["event"],
         *current["key"], current["client"], current["model_route"], str(current["started"]),
         str(current["through"]), atom(current["previous"]), str(current["spent"]), str(current["cap"]),
         "Unknown" if current["provider"] is None else "Known", atom(current["request_body"])),
        ("Unpaged", turn.source, ref.step, atom(ref.full), atom(ref.prompt)),
        ("Expanded", current["event"], current["key"][0], atom(current["context"]),
         atom(json.loads(bytes.fromhex(current["request_body"]))["messages"][0]["content"])),
        ("Prepared", win.route, request["request_id"], atom(request["payload"].hex())),
    ]
    for old, name in ((path, "first"), (other, "second")):
        grant, (_, number), _, step, *_ = old.receipt["details"]
        item = proof[name]
        facts.extend([
            ("Won", str(number), atom([step, grant]), atom(old.request["payload"].hex())),
            ("Rebuilt", str(item["observed"]), str(item["number"]), item["status"], atom(item["key"]),
             atom(item["request_body"]), str(item["spent"]), str(item["cap"])),
        ])
    for name, handler in handlers.items():
        facts.append(("Handler", name, str(handler.served), "Received" if row and name == win.route else "Empty"))
    if row:
        facts.append(("Arrival", win.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
                      str(row["status"])))
    return facts, ("Arrival" if row else "NoArrivalYet", win.route, ref.step, win.grant[0])


class StartedFixture(AskedFixture):
    model = started.MODEL
    pages = Reads

    def win43(self, opened, client, at=21149, writer="s43"):
        route = routed.ROUTES[client]
        command = tagged(start(opened), route)
        kind, won, effect, grant = issue(self.model, opened, client, command, writer, at)
        self.assertEqual((kind, effect, won[6]), ("ModelStarted", ["Quiet"], []))
        self.assertEqual(model_flat.pack(grant), [writer, *command[1:], client, at])
        self.assertEqual(won[4][0:2], [18, ["ask41", "s41"]])
        self.assertEqual(won[4][3], [command[2], 1, 2, [command[3], writer], []])
        self.assertEqual(won[5], opened[5])
        return won, SimpleNamespace(client=client, route=route, command=command, kind=kind, grant=model_flat.pack(grant))

    def read_started(self, state, at=21150, role="runner"):
        return self.peek(state, role, at, "RouteStarted")

    def independent(self, opened, won, win):
        # The original client has its winning receipt and an independent expansion
        # of the pre-Start Step from the actual Pause writes. None enter recover.
        win.ref = self.written(opened, at=21148)
        fields, origin, wait = self.observe(won, win.client, "check43", 21150)["receipt"]["details"][2]
        self.assertEqual([fields[:2] + [[], fields[3]], origin, wait], win.ref.query)
        self.assertEqual(fields[2], [win.client, win.grant[0], win.grant[-1]])
        win.request = model_encoding_worker.reconstruct(RUN, linked([*wait[:2], win.ref.full]), fields[:3], fields[3])
        win.pair = model_flat.pack(issue(self.model, won, "runner", ["RoutePair", 18], "pair", 21150)[3][1])
        win.claim = model_flat.pack(self.peek(won, at=21150, kind="RouteClaim")[3][1])


class StartedTests(StartedFixture):
    def test_cold_reconstruction_before_and_after_the_original_request_arrives(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late = None if who == client else (21034 if style else 21102)
                decision, other, _, _, sent = self.note41(path, client, who, 1 - style, late)
                for mode in ("Event", "Resume"):
                    turn = self.intake(sent, mode)
                    opened = self.opened43(turn)
                    for winner in (A, B):
                        won, win = self.win43(opened, winner)
                        self.independent(opened, won, win)
                        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                        with TemporaryDirectory() as root, closing(helpers.send_request(**win.request)) as wire:
                            reads, proof = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                          recover=started.recover, height=21150)
                            self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteStarted"]))
                            view = reads.views[0]
                            self.assertEqual(view[:2], win.claim[:2])
                            self.assertEqual(view[4:], win.pair)
                            self.assertEqual((view[6][0][:-1], view[6][1]), (win.claim[2][:-1], win.claim[3]))
                            self.assertEqual((view[0], view[3]), (win.grant, turn.page))
                            current = proof["current"]
                            self.assertEqual(current["context"], win.ref.full)
                            self.assertEqual((len(win.ref.full[3]), len(win.ref.prompt), len(win.request["payload"])),
                                             (71, 21063, 23477))
                            for grant, key in ((path, "first"), (other, "second"), (win, "current")):
                                self.assertEqual(proof[key]["request_body"], grant.request["payload"].hex())
                                self.assertEqual(proof[key]["model_route"], grant.route)
                            self.assertEqual((current["status"], current["spent"], current["cap"], current["provider"]),
                                             ("Unreported", 1, 2, None))
                            forbidden = {"command", "relay", "offer", "delivery", "client_response"}
                            self.assertTrue(forbidden.isdisjoint(current))
                            for role in (A, B):
                                retry = tagged(start(opened), routed.ROUTES[role])
                                self.apply(won, role, retry, "repeat", 21167, "Ignored")
                            # Complete the same in-memory POST after the first walk. No resend.
                            for arrived in (False, True):
                                row = None
                                if arrived:
                                    log = Path(root) / win.route
                                    body = model_body.response_bytes(model_body.reports("s43")[style])
                                    response = helpers.finish_exchange(handlers[win.route], log, wire, body)
                                    self.assertEqual(response, (200, body))
                                    row, = helpers.read(log)
                                    self.assertEqual(base64.b64decode(row["body"]), win.request["payload"])
                                    self.assertEqual(started.recover(RUN, Reads(won, 21150), [], capacity=CAPACITY), proof)
                                self.assertEqual(sum(h.served for h in handlers.values()), int(arrived))
                                facts, expected = evidence(path, other, decision, turn, win, view, proof, handlers, row)
                                cases.append((facts, expected))
                                cases.extend(broken_relay_evidence(facts))
                                swap = {"East1": "West1", "West1": "East1"}
                                cases.append(([tuple(swap.get(v, v) for v in f) for f in facts], None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_started.mm2", cases)
            self.assertEqual(counts, dict(Arrival=64, NoArrivalYet=64, withheld=18368))

    def test_prior_late_answer_and_outcome_43_in_every_read_gap(self):
        for (_, client, style), path in self.paths.items():
            winner = B if client == A else A
            _, _, _, _, sent = self.note41(path, client, client, style)
            for mode in ("Event", "Resume"):
                opened = self.opened43(self.intake(sent, mode))
                won, win = self.win43(opened, winner)
                expected = started.recover(RUN, Reads(won, 21150), [], capacity=CAPACITY)
                self.assertEqual(expected["first"]["late"], [])
                refs = [*win.command[1:4], win.command[4][:2], "s43"]
                answer = ["AnswerModel", *refs, ["Wants", "open_tasks"], model_body.reports("s43")[style]]
                missing = ["ReportModel", *refs, ["NoReply"]]
                for gap in range(1, 17):
                    at = 21150 + gap
                    late = self.apply(won, client, path.answer, "late40", at, "LateAnswer")
                    self.assertEqual(self.read_started(late, at)[3][1][6][0][6][:2], ["late40", at])
                    for signal, kind in ((answer, "Note"), (missing, "ModelReported")):
                        later = self.apply(late, winner, signal, "outcome43", at + 1, kind)
                        self.assertEqual(self.read_started(later, at + 2)[3], ["peek", []])
                        self.assertEqual(later[4][0], 19)
                        self.assertEqual(later[4][3], won[4][3])
                        reads = Reads(won, 21150)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state = later
                                reads.height += 2
                            return reads(commands)

                        with self.subTest(mode=mode, client=client, gap=gap, kind=kind):
                            self.assertEqual(started.recover(RUN, advance, [], capacity=CAPACITY), expected)
                            self.assertEqual([r[2] for r in reads.views[1]], [19, 19] if gap == 1 else [18, 18])

    def test_winning_receipt_distinguishes_consistent_substitutions(self):
        cases = []
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            decision, other, _, _, sent = self.note41(path, client, peer, style)
            for mode in ("Event", "Resume"):
                turn = self.intake(sent, mode)
                opened = self.opened43(turn)
                won, win = self.win43(opened, client)
                self.independent(opened, won, win)
                # A different winner, writer or height changes only the request metadata.
                for alternative in (self.win43(opened, peer), self.win43(opened, client, at=21148),
                                    self.win43(opened, client, writer="another43")):
                    reads = Reads(alternative[0], 21150)
                    proof = started.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(proof["current"]["context"], win.ref.full)
                    self.assertNotEqual(proof["current"]["request_body"], win.request["payload"].hex())
                    facts, _ = evidence(path, other, decision, turn, win, reads.views[0], proof, handlers, None)
                    cases.append((facts, None))
                if turn.saved:
                    # Loss of the Buffer journal need not affect any request bytes.
                    reads = Reads([*won[:7], [], *won[8:]], 21150)
                    proof = started.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(proof["current"]["request_body"], win.request["payload"].hex())
                    facts, _ = evidence(path, other, decision, turn, win, reads.views[0], proof, handlers, None)
                    cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_started.mm2", cases)
            self.assertEqual(counts, dict(withheld=56))

    def test_live_reservation_and_previous_debit_are_checked_separately(self):
        *_, sent = self.note41(self.paths["Buffer", B, 1], B, A, 0)
        opened = self.opened43(self.intake(sent, "Resume"))
        won, _ = self.win43(opened, B)
        self.assertEqual(self.read_started(opened)[3], ["peek", []])
        self.assertEqual(self.read_started(won, 21148)[3], ["peek", []])
        self.assertEqual(self.read_started(won)[1:3], (won, ["Quiet"]))
        self.assertEqual(self.read(won, 21150)[3], ["peek", []])
        for role in ("agent", "owner", "helper", A, B):
            self.assertEqual(self.read_started(won, role=role), ("Ignored", won, ["Quiet"], []))
        # At the boundary the preferred client can still win. The peer must wait.
        through = opened[2][3]
        self.apply(opened, B, tagged(start(opened), "West1"), "early", through, "Ignored")
        for role, at in ((A, 21131), (A, through), (B, through + 1)):
            state, _ = self.win43(opened, role, at=at)
            self.assertTrue(self.read_started(state, at)[3][1])
        for indices, wrong in (
            ((0, 3, 1, 1, 1), "changed"), ((1, 4), []), ((2, 1, 2), "ask40"),
            ((2, 2), B), ((2, 3), 21136), ((2, 4, 0), A), ((2, 4, 1), "s40"), ((2, 4, 2), 21148),
            ((2, 5), "Spaced1"), ((3,), {}), ((4, 1, 0), "ask40"), ((4, 2, "Route"), won[5]["routes"][18]),
            ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []), ((4, 3, 1), 2), ((4, 3, 3, 1), "s41"),
            ((5, 18, 3, 1, 1), 1), ((5, "routes", 17, 0), "s43"), ((5, "routes", 18, 0), "s43"),
            ((6,), opened[6]), ((7, 1, 5, 1), "ask41"), ((7, 1, 5, 2), 21130),
        ):
            state = deepcopy(won)
            replace(state, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.read_started(state)[3], ["peek", []])
        early = deepcopy(won)
        early[2][4][2] = early[4][2]["Route"][6] = through
        self.assertEqual(self.read_started(early)[3], ["peek", []])

    def test_missing_private_evidence_and_timeout(self):
        *_, sent = self.note41(self.paths["Event", A, 0], A, B, 1)
        won, _ = self.win43(self.opened43(self.intake(sent, "Event")), B)
        for index, table, key in ((9, None, 15), (8, None, ("note41", "send41")), (5, "routes", 17),
                                  (5, "routes", 18), (5, None, 17), (5, None, 18), (5, "sends", 17)):
            state = deepcopy(won)
            target = state[index]
            del (target[table] if table else target)[key]
            self.assertIsNone(self.read_started(state))
            del state[4][2]["Route"]
            self.assertEqual(self.read_started(state)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RouteStarted"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            started.recover(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_worker_binds_all_three_keys_even_if_the_prompt_matches(self):
        *_, sent = self.note41(self.paths["Buffer", A, 0], A, B, 0)
        won, _ = self.win43(self.opened43(self.intake(sent, "Resume")), B)
        for indices, wrong in (
            ((0, 1, 1), 40), ((0, 4, 2), "East1"), ((0, 5), A), ((0, 6), 21148),
            ((1, 0), "Reported"), ((1, 1), 21149), ((1, 2), 17), ((1, 3), ["ask40", "s40"]),
            ((1, 4, 0), "input40"), ((1, 4, 1), True), ((1, 4, 2), 3), ((1, 4, 3, 1), "s41"),
            ((1, 5, 0, 1), 21149), ((1, 5, 0, 2), []), ((1, 5, 0, 3), "Spaced1"),
            ((1, 5, 1), "another"), ((1, 5, 2, 1, 1), 40), ((1, 5, 2, 2, 3, 1, 1), 14),
            ((2, 2, 1, 4, 2), 21132), ((3, 1, 2, 2), ["Ids", ["A", "D"]]),
            ((4, 4, 2), "West1"), ((5, 2), 19), ((6, 0, 1, 0), 15),
        ):
            def edit(command, reply):
                if command == ["RouteStarted"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                started.recover(RUN, Reads(won, 21150, edit), [], capacity=CAPACITY)
        for writer in ("s40", "s41", "local42", "pause42", "resume43", "ask43", "peek-21150", "peek-21166"):
            def duplicate(command, reply):
                if command == ["RouteStarted"]:
                    saved, claim, *_ = reply["details"][1]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                started.recover(RUN, Reads(won, 21150, duplicate), [], capacity=CAPACITY)
        for limit in (True, 0, 23476):
            with self.assertRaisesRegex(ValueError, "capacity"):
                started.recover(RUN, Reads(won, 21150), [], capacity=limit)
        started.recover(RUN, Reads(won, 21150), [], capacity=23477)

    def test_rendered_reader_only_replays_on_a_private_copy(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteStarted"]]', 'actor == "runner"', 'actor == "agent"'),
            ('["RouteStarted"]]', '@journal <<- cell', '@journal <- cell'),
            ('["RouteStarted"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteStarted"]]', 'index, height, *result', 'index, 0, *result'),
            ("contract routeStarted(", 'journal.nth(2)', '[]'),
            ("contract routeStarted(", 'route == "East1"', 'true'),
            ("contract routeStarted(", 'at > through', 'true'),
            ("contract routeStarted(", 'not (at < (through - 4))', 'true'),
            ("contract routeStarted(", 'not (at > height)', 'true'),
            ("contract routeStarted(", 'recipe, route], client, at', 'recipe, route], client, height'),
            ("contract routeStarted(", 'job, journal, index, height', 'job, journal, index, at'),
            ("contract routeStarted(", '["ModelAsk", step', '["ModelAsk", start'),
            ("contract routeStarted(", 'step, (through - 4)', 'step, at'),
            ("contract routeStarted(", 'journal.nth(1)', '[]'),
            ("contract routeStarted(", 'index.nth(2), spent', 'index.nth(2), index.nth(3)'),
            ("contract routeStarted(", 'index.nth(0), index.nth(1)', 'index.nth(0) + 1, index.nth(1)'),
            ("contract routeStarted(", 'origin == base', 'true'),
            ("contract routeStarted(", 'question == wait', 'true'),
            ("contract routeStarted(", 'result.nth(0)] ++ history', 'result.nth(1)] ++ history'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
