"""First runner observation after Start 53, before and after a provider arrival."""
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
               model_spend_route_start53 as started, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input53 import Input53Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause52 import evidence as pause_evidence
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(prefix, queued, exchange51, ref, handlers, view, proof, log49, log51, arrival=None):
    """Only the comparison sees the original commands, prepared request and logs."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(*prefix, queued, "local52", 21280, prior, proof, log49, *exchange51,
                                   log51, atom=atom)
    who, _ = input_rows(rows, atom, queued, journal, ref, [])
    *_, previous, _ = prefix[0]
    old = prior[0][1][3]
    item = proof["grant"]
    rows.extend([
        ("Key51", atom([previous.step, previous.grant[0]]), atom([old[3], old[0]]), atom(proof["outcome51"]["key"])),
        ("Claim53", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
    ])
    rows.extend((name + "53", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    route = ref.command[4][2]
    for target, handler in handlers.items():
        rows.append(("Handler53", target, str(handler.served), "Received" if arrival and target == route else "Empty"))
    if arrival:
        rows.append(("Arrival53", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
                     str(arrival["status"])))
    return rows, ("Arrival" if arrival else "NoArrivalYet", *verdict, who, route, ref.step)


class Start53Fixture(Input53Fixture):
    model = started.MODEL
    pages = Reads

    def walk(self, state, *, at=21326, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21346
            return reads(commands)

        return reads, started.recover(RUN, batch, [], capacity=capacity)

    def outcomes53(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21326, number=53, height=21321)
        claim = [*start(asked)[1:], "s53"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s53")[encoding]]
        held = self.apply(won, client, report, "report53", 21346, "ModelReported")
        late = self.apply(held, client, answer, "late53", 21346, "LateAnswer")
        noted = self.apply(won, client, answer, "note53", 21346, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send53", 21346, "Started")
        return won, ref, (held, late, noted, helper)


class Start53Tests(Start53Fixture):
    def test_eight_original_requests_and_three_independent_logs(self):
        cases, controls = [], []
        for history in self.histories51():
            for args in self.histories53(*history):
                for client in (A, B):
                    self.compare_grant(*args, client, cases, controls)
        self.assertEqual((len(cases), len(controls)), (6144, 4224))
        seen = set()
        swap = {"East1": "West1", "West1": "East1"}
        for rows, verdict in cases:
            # Omit each premise and alter each field for every layout,
            # current route and combination of the three log results.
            signature = tuple(row[0] for row in rows), verdict[:3], verdict[-2]
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            # A paired route change still contradicts the selected client.
            controls.append(([tuple(swap.get(x, x) for x in row) if row[0].endswith("53") else row
                              for row in rows], None))
            if verdict[0] == "Arrival":
                controls.append(([(*row[:2], "2", row[3]) if row[:2] == ("Handler53", verdict[-2]) else row
                                  for row in rows], None))
        self.assertEqual((len(seen), len(controls)), (80, 52_040))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(24):
                group = cases[part::24] + controls[part::24]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Arrival=3072, NoArrivalYet=3072, withheld=len(controls)))

    def compare_grant(self, queued, pause, prefix, logs49, exchange51, logs51, client, cases, controls):
        script, prior, *_, previous, _ = prefix[0]
        _, asked, *_ = self.after_pause52(pause, client)
        won, ref = self.reference_grant(asked, client, 21326, number=53, height=21321)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            reads, proof = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                          recover=started.recover, height=21326)
            view = reads.views[0]
            self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteStart53"]))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 23, [20, "ask45", "s45"]])
            self.assertEqual(view[:9], self.view(pause, ["RoutePause52"], 21326))
            self.assertEqual(view[9], self.view(won, ["RouteGrant"], 21326)[:3])
            self.assertEqual((view[9][0], view[9][1][5]), (ref.grant, ref.live))
            self.assertEqual(set(proof), {*KEYS, "outcome", "outcome51", "prior_rest", "rest", "rest52", "grant"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, original in (("outcome", prior), ("outcome51", previous), ("grant", ref)):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertNotIn("pending_input", item)
            grant = proof["grant"]
            self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (23, 53, "Unreported", 2))
            self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]), (view[9][2], route, ref.full))
            self.assertTrue({"command", "relay", "offer", "report", "client_response"}.isdisjoint(grant))

            args = prefix, queued, exchange51, ref, handlers
            for old, new in product(logs49, logs51):
                cases.append(evidence(*args, view, proof, old, new))
            # Both alternate histories pass local checks. A different
            # Resume writer can even leave the request bytes unchanged.
            peer = B if client == A else A
            alternate = self.apply(asked, peer, tagged(start(asked), routed.ROUTES[peer]), "s53", 21326, "ModelStarted")
            moved, other = self.walk(alternate)
            self.assertNotEqual(other["grant"]["request_body"], grant["request_body"])
            controls.append((evidence(*args, moved.views[0], other, logs49[1], logs51[1])[0], None))
            if queued:
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], "other53", 21321, "Hear")
                opened = self.apply(heard, "agent", ["Step"], "ask53", 21321, "Ask")
                alternate = self.apply(opened, client, ref.command, "s53", 21326, "ModelStarted")
                moved, other = self.walk(alternate)
                self.assertEqual(other["grant"]["request_body"], grant["request_body"])
                self.assertNotEqual(other["grant"]["buffer"], grant["buffer"])
                controls.append((evidence(*args, moved.views[0], other, logs49[1], logs51[1])[0], None))

            path = Path(root) / route
            response = model_body.response_bytes(model_body.reports("s53")[0])
            self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
            row, = helpers.read(path)
            self.assertEqual(base64.b64decode(row["body"]), ref.request["payload"])
            self.assertEqual(self.walk(won)[1], proof)
            for old, new in product(logs49, logs51):
                cases.append(evidence(*args, view, proof, old, new, row))
            delivered49, delivered51 = logs49[1], logs51[1]
            for old, new in ((delivered49 * 2, delivered51), (delivered49, delivered51 * 2),
                             (delivered51, delivered49)):
                controls.append((evidence(*args, view, proof, old, new, row)[0], None))
            wrong = dict(row, body=exchange51[1]["body"])
            controls.append((evidence(*args, view, proof, delivered49, delivered51, wrong)[0], None))

    def test_identical_grants_can_have_different_provider_replies(self):
        # Two separate worlds. Each handler receives one original POST.
        # The comparison alone sees the headers and exact response bytes.
        for client, pause in self.pauses():
            asked = self.after_pause52(pause, client)[1]
            won, ref = self.reference_grant(asked, client, 21326, number=53, height=21321)
            _, proof = self.walk(won)
            request = dict(ref.request, payload=bytes.fromhex(proof["grant"]["request_body"]))
            first, second = map(model_body.response_bytes, model_body.reports("s53"))
            self.assertNotEqual(first, second)
            for response, other in ((first, second), (second, first)):
                handler = helpers.provider_handler(CHECKOUT)
                with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                    path = Path(root) / routed.ROUTES[client]
                    self.assertEqual(helpers.finish_exchange(handler, path, wire, response), (200, response))
                    row, = helpers.read(path)
                self.assertEqual(handler.served, 1)
                self.assertTrue(query_start_worker.matches_bytes([row], request, response, status=200))
                self.assertFalse(query_start_worker.matches_bytes([row], request, other, status=200))
                for field in ("session", "attempt", "request_deploy_id", "path"):
                    wrong = dict(row, **{field: "other"})
                    self.assertFalse(query_start_worker.matches_bytes([wrong], request, response, status=200))
                self.assertEqual(self.walk(won)[1], proof)

    def test_first_grant_survives_every_gap_through_outcome_24(self):
        for client, pause in self.pauses():
            asked = self.after_pause52(pause, client)[1]
            won, _, phases = self.outcomes53(asked, client)
            reads, expected = self.walk(won)
            for phase, later in enumerate(phases):
                self.assertEqual(self.view(later, ["RouteStart53"], 21346), [])
                for gap in range(1, 22):
                    with self.subTest(client=client, queued=bool(pause[2]), phase=phase, gap=gap):
                        moved, proof = self.walk(won, later=later, gap=gap)
                        commands = deepcopy(reads.commands)
                        if gap < 3:
                            commands[3][2] = 24
                        self.assertEqual(moved.commands, commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        self.assertEqual(proof.keys(), expected.keys())
                        for key in ("grant", "rest52", "outcome51", "rest", "outcome", "prior_rest", "result"):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_can_observe_a_live_first_debit(self):
        for client, pause in self.pauses():
            heard, asked, won, *_ = self.after_pause52(pause, client)
            original = deepcopy(won)
            for earlier in (pause, heard, asked):
                self.assertEqual(self.view(earlier, ["RouteStart53"], 21326), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart53"], "read", 21326),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart53"], 21325), [])
            self.assertEqual(self.view(won, ["RouteInput53"], 21326), [])
            for who in (A, B):
                self.apply(won, who, tagged(start(asked), routed.ROUTES[who]), "again", 21327, "Ignored")
            reads, _ = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart53", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(won, original)

    def test_old_helper_and_missing_private_records(self):
        paths = [(5, p) for p in range(20, 24)] + [(5, "routes", p) for p in range(20, 24)]
        paths += [(5, "sends", p) for p in range(20, 23)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51)]
        for client in (A, B):
            _, _, _, helper = next(self.before_pause52(True, False, client))
            _, pause = self.finish51(self.delivery51(helper, 21280)[2])
            won = self.after_pause52(pause, client)[2]
            short = self.view(won, ["RouteReservation"], 21326)
            self.assertTrue(short)
            self.assertTrue(self.view(won, ["RouteStart53"], 21326))
            changed = deepcopy(won)
            self.assertEqual(changed[7][2][1], "send47")
            changed[7][2][1] = "send45"
            self.assertEqual(self.view(changed, ["RouteReservation"], 21326), short)
            self.assertEqual(self.view(changed, ["RouteStart53"], 21326), [])
            with self.assertRaises(ValueError):
                self.walk(changed)
            for path in paths:
                missing = deepcopy(won)
                data = missing
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteStart53"], "read", 21326))

    def test_route_debit_and_previous_send_are_restored_only_for_replay(self):
        for pause in self.examples():
            _, asked, won, *_ = self.after_pause52(pause, B)
            for path, value in (
                ((2, 4, 1), "s51"), ((4, 1), ["ask49", "s49"]), ((4, 2, "s53"), ["Released"]),
                ((4, 2, "Route"), asked[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), asked[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s51"), ((6,), asked[6]),
                ((5, "routes", 23, 0), "s53"), ((7, 1, 3, 1), "pause48"), ((7, 1, 5, 1), "ask49"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertEqual(self.view(changed, ["RouteStart53"], 21326), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21325
            self.assertEqual(self.view(early, ["RouteStart53"], 21326), [])

    def test_start_can_share_the_pause_height_but_the_ask_cannot_precede_it(self):
        direct, _ = self.examples()
        heard = self.apply(direct, "agent", ["Event", ["Number", 53], direct[1][1], "query-send"],
                           "event53", 21300, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask53", 21300, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s53", 21300, "ModelStarted")
        self.assertEqual(self.walk(won, at=21300)[1]["grant"]["started"], 21300)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21300))
        self.assertEqual(self.view(early, ["RouteStart53"], 21300), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart53"])
            reply["details"][1][9][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21300, edit=edit)

    def test_worker_rejects_mixed_seals_debit_and_writers(self):
        _, queued = self.examples()
        won = self.after_pause52(queued, B)[2]
        for path, value in (
            ((0, 1, 0), 21325), ((1, 1, 2), 22), ((4, 1, 2), 23), ((5, 1, 2), 21), ((8, 0, 1, 2), 22),
            *((path, []) for path in ((3,), (6, 1), (6, 2), (7,), (8, 2, 1), (8, 2, 2), (8, 3))),
            ((2, 1, 1, 1), "event53"), ((2, 2, 1, 2), 21327), ((2, 2, 3, 1), "pause50"),
            ((9, 0, 1, 1), 51), ((9, 0, 2), "event53"), ((9, 0, 4, 2), "East1"), ((9, 0, 6), 21325),
            ((9, 1, 1), 21325), ((9, 1, 2), 24), ((9, 1, 3, 1), "s49"), ((9, 1, 4, 1), True),
            ((9, 1, 4, 2), 3), ((9, 1, 4, 3, 0), "ask51"), ((9, 1, 4, 4), ["prior"]),
            ((9, 1, 5, 0, 2), []), ((9, 1, 5, 0, 2, 0), A), ((9, 1, 5, 0, 1), 21326),
            ((9, 1, 5, 2, 1, 1), 51), ((9, 1, 5, 2, 2, 3, 1, 1), 19),
            ((9, 1, 5, 2, 2, 3, 1, 3), "pause50"), ((9, 1, 5, 2, 2, 2, 1), "resume53"),
            ((9, 2), []), ((9, 2, 0, 0), "held49"), *(((9, 2, 1, i, 1), "other") for i in range(4)),
            ((9, 2, 1, 3, 2), 21301), ((9, 2, 1, 4, 2), True), ((9, 2, 1, 4, 2), 21322),
            ((9, 2, 1, 5, 1), "ask51"), ((9, 2, 1, 5, 2), 21320),
            *(((9, 2, 1, 4, 1), name) for name in ("", "s53", "local52", "input53", "send47", "peek-21347")),
        ):
            def edit(command, reply):
                if command == ["RouteStart53"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner51", "resume53", "peek-21327"):
            def collide(command, reply):
                if command == ["RouteStart53"]:
                    saved, claim, _ = reply["details"][1][9]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_every_read_required_and_eighth_request_must_fit(self):
        for pause in self.examples():
            asked = self.after_pause52(pause, B)[1]
            won, ref = self.reference_grant(asked, B, 21326, number=53, height=21321)
            size = len(ref.request["payload"])
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(won, capacity=limit)
            depths = []
            _, proof = self.walk(won, edit=lambda _, reply: depths.append(levels(reply)), capacity=size)
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["grant"]["request_body"], ref.request["payload"].hex())
            self.assertLess(len(bytes.fromhex(proof["outcome51"]["request_body"])), size)
        for stop in range(22):
            reads = Reads(won, 21326)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                started.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_later_pages_must_respect_the_observed_head(self):
        _, queued = self.examples()
        _, _, won, held, noted = self.after_pause52(queued, B)
        for later in (held, noted):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                for count in (22 if name == "RouteHistory" else 23, 25):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(won, later=later, edit=edit)

    def test_guard_the_single_peek_and_private_index(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteStart53"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeStart53(", (
                ("routeGrant!(", "routeReservation!("), ("journal, index, height", "journal, index, 0"),
                ("index.nth(2).contains(saved.nth(0))", "false"), ("[], journal.nth(1)", "[], []"),
                ("slice(0, 4)", "slice(0, 5)"), ("routePause52!(", "routeArchive!("),
                ("before.nth(0)", "[]"), ("before.nth(1)", "[]"), ('.set("Route", old)', ""),
                ("old), spent", "old), index.nth(3)"), ("seal != view.nth(3)", "false"),
                ("through - 4", "height"), ("prior ++", "[] ++"), ("view.nth(1), trail", "view.nth(1), []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_observation_of_outcome_24_needs_all_four_seals(self):
        # Model-only comparison. RouteResult restores the preceding
        # helper for replay. Only the actual outcome may leave the reader.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=52)
            return [*view[9], view[:9]] if view else view

        def project(state):
            result = self.model.route_result(state, RUN, 21346, "other", A, winner=prior)
            return model_flat.pack(result)

        for client, pause in self.pauses():
            asked = self.after_pause52(pause, client)[1]
            won, _, phases = self.outcomes53(asked, client)
            expected = self.view(won, ["RouteStart53"], 21346)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21346)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[9][0], expected[9][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:9])
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21346), short)
                    self.assertEqual(project(changed), [])
