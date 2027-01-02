"""Recover a spent Start 55 without observing an earlier input or a later outcome."""
import base64
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_start55 as started, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input55 import Input55Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause54 import evidence as pause_evidence
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(args, queued, ref, view, proof, logs, handlers, arrival=None):
    """The original submissions, prepared bytes and logs stay outside recovery."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(args, queued, "local54", 21370, prior, proof, *logs, atom=atom)
    writer, _ = input_rows(rows, atom, queued, journal, ref, [])
    previous = args[3]
    old = prior[0][1][3]
    item = proof["grant"]
    rows.extend([
        ("Key53", atom([previous.step, previous.grant[0]]), atom([old[3], old[0]]), atom(proof["outcome53"]["key"])),
        ("Claim55", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
    ])
    rows.extend((name + "55", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    route = ref.command[4][2]
    for target, handler in handlers.items():
        rows.append(("Handler55", target, str(handler.served), "Received" if arrival and target == route else "Empty"))
    if arrival:
        headers = [arrival[k] for k in ("session", "attempt", "path", "has_authorization")]
        rows.extend([
            ("Headers55", route, ref.request["request_id"],
             atom([ref.request["run"], str(ref.request["attempt"]), "/chat/completions", False])),
            ("Arrival55", route, arrival["request_deploy_id"], atom(headers),
             atom(base64.b64decode(arrival["body"]).hex()), str(arrival["status"])),
        ])
    return rows, ("Arrival" if arrival else "NoArrivalYet", *verdict, writer, route, ref.step, ref.grant[0])


class Start55Fixture(Input55Fixture):
    model = started.MODEL
    pages = Reads

    def walk(self, state, *, at=21427, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21448
            return reads(commands)

        return reads, started.recover(RUN, batch, [], capacity=capacity)

    def outcomes55(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21427, number=55, height=21422)
        claim = [*start(asked)[1:], "s55"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s55")[encoding]]
        held = self.apply(won, client, report, "report55", 21448, "ModelReported")
        late = self.apply(held, client, answer, "late55", 21448, "LateAnswer")
        noted = self.apply(won, client, answer, "note55", 21448, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send55", 21448, "Started")
        return won, ref, (held, late, noted, helper)

    def histories55(self, previous, history):
        for resumed, before, prefix, logs49, exchange51, logs51 in self.histories53(*history):
            helper, ref, answer, target = self.helper53(before, previous, 1 - history[-1])
            handlers, row, *logs53 = self.logs49(routed.ROUTES[previous], ref, answer, target)
            args = prefix, resumed, exchange51, ref, handlers, answer, row, target
            for done in self.delivery53(helper)[2:]:
                yield self.finish53(done)[1], args, (logs49, logs51, logs53)


class Start55Tests(Start55Fixture):
    def test_first_grant_survives_every_gap_through_outcome_25(self):
        races = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            won, _, phases = self.outcomes55(asked, client)
            reads, expected = self.walk(won)
            for phase, later in enumerate(phases):
                self.assertEqual(later[4][0], 25)
                self.assertEqual(self.view(later, ["RouteStart55"], 21448), [])
                for gap in range(1, 22):
                    with self.subTest(client=client, queued=bool(pause[2]), phase=phase, gap=gap):
                        moved, proof = self.walk(won, later=later, gap=gap)
                        commands = deepcopy(reads.commands)
                        if gap < 3:
                            commands[3][2] = 25
                        self.assertEqual(moved.commands, commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        self.assertEqual(proof.keys(), expected.keys())
                        for key in ("grant", "rest54", "outcome53", "rest52", "outcome51",
                                    "rest", "outcome", "prior_rest", "result"):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                        races += 1
        self.assertEqual(races, 5376)

    def test_east_after_east(self):
        self.compare_histories(A, A)

    def test_east_after_west(self):
        self.compare_histories(B, A)

    def test_west_after_east(self):
        self.compare_histories(A, B)

    def test_west_after_west(self):
        self.compare_histories(B, B)

    def compare_histories(self, previous, client):
        cases, controls, seen = [], [], set()
        for history in self.histories51():
            for pause, args, logs in self.histories55(previous, history):
                self.compare_grant(pause, args, logs, client, cases, controls, seen)
        outcomes = product(("NoArrivalYet", "Arrival"), *[("Delivered", "NoArrival")] * 3)
        self.assertEqual(Counter(v[:4] for _, v in cases), dict.fromkeys(outcomes, 768))
        self.assertEqual(len(seen), 12)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(24):
                group = cases[part::24] + controls[part::24]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(NoArrivalYet=6144, Arrival=6144, withheld=len(controls)))

    def compare_grant(self, pause, args, logs, client, cases, controls, seen):
        script, first, *_, second, _ = args[0][0]
        queued = bool(pause[2])
        asked = self.after_pause54(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21427, number=55, height=21422)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart55"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 24, [20, "ask45", "s45"]])
        self.assertEqual(view[:13], self.view(pause, ["RoutePause54"], 21427))
        self.assertEqual(view[13], self.view(won, ["RouteGrant"], 21427)[:3])
        self.assertEqual((view[13][0], view[13][1][5]), (ref.grant, ref.live))
        self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54",
                                      "outcome", "outcome51", "outcome53", "grant"})
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        for key, original in (("outcome", first), ("outcome51", second), ("outcome53", args[3]), ("grant", ref)):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertNotIn("pending_input", item)
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (24, 55, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if queued else [], route, ref.full))
        self.assertTrue({"command", "relay", "offer", "report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        reference = args, queued, ref, view, proof
        a, b, c = (pair[1] for pair in logs)
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s55")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)
                for destinations in product(*logs):
                    cases.append(evidence(*reference, destinations, handlers, row))
                rows, _ = cases[-1]
                layout = tuple(r[0] for r in rows)
                if layout not in seen:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=21427)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                    controls.extend(broken_relay_evidence(rows))
                # A consistent route swap still contradicts the winning client.
                swap = {"East1": "West1", "West1": "East1"}
                controls.append(([tuple(swap.get(x, x) for x in r) if r[0].endswith("55") else r for r in rows], None))
            for wrong in ((a * 2, b, c), (a, b * 2, c), (a, b, c * 2), (b, a, c), (a, c, b), (c, b, a)):
                controls.append((evidence(*reference, wrong, handlers, row)[0], None))
            controls.append((evidence(*reference, (a, b, c), handlers, dict(row, body=args[6]["body"]))[0], None))
            controls.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler55", route) else r for r in rows], None))

    def test_rendered_projection_and_reply_against_the_actual_pause(self):
        # Evaluate the ground expressions in the rendered reader. Supply
        # RouteGrant and RoutePause54 independently from the two states.
        tracker = Trackers(self.source)
        begin = tracker.tokens.index("routeStart55", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)

        def locate(*tokens):
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        locate("match", "view", "{")
        tracker.pos += 3
        pattern = tracker.expression("=>")
        locate("if", "(", "trail")
        tracker.take("if")
        condition = tracker.expression("{")
        choices = []
        for i in range(begin, end):
            if tracker.tokens[i:i + 3] == ["history", "!", "("]:
                tracker.pos = i + 3
                choices.append(tracker.expression(")"))
        self.assertEqual(len(choices), 2)
        locate("routePause54", "!", "(")
        tracker.pos += 3
        arguments = []
        for _ in range(6):
            arguments.append(tracker.expression(","))
            tracker.take(",")
        self.assertEqual(tracker.until((")",)), "*found")
        locate("match", "prior", "{")
        branch = tracker.action()

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21427])

        checked = 0
        for client, pause in self.pauses54():
            won = self.after_pause54(pause, client)[2]
            view = self.view(won, ["RouteGrant"], 21427)
            prior = self.view(pause, ["RoutePause54"], 21427)
            _, store, _, journal, index, height = snapshot(won)
            env = dict(view=view, prior=prior, store=store, journal=journal, index=index, height=height)
            self.assertTrue(bind(pattern, view, env))
            env["before"] = read(choices[0 if read(condition, env) else 1], env)
            self.assertEqual([read(arg, env) for arg in arguments], snapshot(pause))
            self.assertEqual(index, snapshot(won)[4])
            expected = self.view(won, ["RouteStart55"], 21427)
            self.assertEqual(expected, [*prior, view[:3]])
            self.assertEqual(tracker.evaluate(branch, env), expected)
            self.assertEqual(tracker.evaluate(branch, dict(env, prior=prior[:-1])), [])
            different = deepcopy(prior)
            different[0][0][0][3] = "wrong"
            self.assertEqual(tracker.evaluate(branch, dict(env, prior=different)), [])
            if prior[2][2]:
                through = 21400 + model_clients.WINDOW
                self.assertEqual(tracker.evaluate(branch, dict(env, through=through)), expected)
                self.assertEqual(tracker.evaluate(branch, dict(env, through=through - 1)), [])
            checked += 1
        self.assertEqual(checked, 64)

    def test_first_read_of_outcome_25_needs_the_five_seals(self):
        # A private comparison only. Keep the actual outcome in the
        # result even when replaying an Unreported grant under it.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=54)
            return [*view[13], view[:13]] if view else view

        def project(state):
            result = self.model.route_result(state, RUN, 21448, "other", A, winner=prior)
            return model_flat.pack(result)

        caught = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            won, _, phases = self.outcomes55(asked, client)
            expected = self.view(won, ["RouteStart55"], 21448)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21448)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[13][0], expected[13][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:13])
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21448), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual(caught, 8)

    def test_targeted_changes_to_resume_step_start_and_winner(self):
        # Buffer 55 erased the Resume writer at 53. Only the original
        # command can expose its reuse in otherwise consistent evidence.
        cases = []
        for previous, client in product((A, B), repeat=2):
            pause, args, logs = list(self.histories55(previous, next(self.histories51())))[-1]
            self.assertTrue(args[1] and pause[2])
            heard, asked = self.after_pause54(pause, client)[:2]
            won, ref = self.reference_grant(asked, client, 21427, number=55, height=21422)
            reads, proof = self.walk(won)
            self.assertEqual(proof["outcome53"]["buffer"], ["Unknown"])
            self.assertEqual(proof["grant"]["buffer"][1][4][1], "resume55")
            handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
            changed = deepcopy(won)
            changed[7][1][4][1] = "resume53"
            moved, other = self.walk(changed)
            self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls = [(moved.views[0], other)]
            step = self.apply(heard, "agent", ["Step"], "other55", 21422, "Ask")
            peer = B if client == A else A
            for question, who, writer in ((step, client, "s55"), (asked, client, "other55"), (asked, peer, "s55")):
                command = tagged(start(question), routed.ROUTES[who])
                alternate = self.apply(question, who, command, writer, 21427, "ModelStarted")
                moved, other = self.walk(alternate)
                self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
                controls.append((moved.views[0], other))
            for log in logs[2]:
                destinations = logs[0][1], logs[1][1], log
                cases.append(evidence(args, True, ref, reads.views[0], proof, destinations, handlers))
                for view, rebuilt in controls:
                    cases.append((evidence(args, True, ref, view, rebuilt, destinations, handlers)[0], None))
        self.assertEqual(len(cases), 40)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(NoArrivalYet=8, withheld=32))

    def test_runner_only_before_a_report_or_note(self):
        for client, pause in self.pauses54():
            heard, asked, won, held, noted = self.after_pause54(pause, client)
            original = deepcopy(won)
            for other in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(other, ["RouteStart55"], 21427), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart55"], "read", 21427),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart55"], 21426), [])
            self.assertEqual(self.view(won, ["RouteInput55"], 21427), [])
            for who in (A, B):
                self.apply(won, who, tagged(start(asked), routed.ROUTES[who]), "again", 21428, "Ignored")
            reads, _ = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart55", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(won, original)

    def test_every_read_and_the_ninth_request_must_fit(self):
        for pause in self.examples54():
            asked = self.after_pause54(pause, B)[1]
            won, ref = self.reference_grant(asked, B, 21427, number=55, height=21422)
            size = len(ref.request["payload"])
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(won, capacity=limit)
            depths = []
            _, proof = self.walk(won, edit=lambda _, reply: depths.append(levels(reply)), capacity=size)
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["grant"]["request_body"], ref.request["payload"].hex())
            self.assertLess(len(bytes.fromhex(proof["outcome53"]["request_body"])), size)
        for stop in range(22):
            reads = Reads(won, 21427)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                started.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_history_cannot_regress_or_jump_beyond_25(self):
        _, queued = self.examples54()
        _, _, won, held, noted = self.after_pause54(queued, B)
        for later in (held, noted):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                for count in (23 if name == "RouteHistory" else 24, 26):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(won, later=later, edit=edit)

    def test_missing_records_and_changed_helper_at_47(self):
        paths = [(5, p) for p in range(20, 25)] + [(5, "routes", p) for p in range(20, 25)]
        paths += [(5, "sends", p) for p in range(20, 24)] + [(9, p) for p in range(17, 22)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53)]
        for pause in self.examples54():
            won = self.after_pause54(pause, B)[2]
            for path in paths:
                missing = deepcopy(won)
                data = missing
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteStart55"], "read", 21427))

        caught = 0
        for client, pause in self.pauses54():
            if pause[2] or not pause[7] or pause[7][2][1] != "send47":
                continue
            won = self.after_pause54(pause, client)[2]
            short = self.view(won, ["RouteReservation"], 21427)
            self.assertTrue(short and self.view(won, ["RouteStart55"], 21427))
            changed = deepcopy(won)
            changed[7][2][1] = "send45"
            self.assertEqual(self.view(changed, ["RouteReservation"], 21427), short)
            self.assertEqual(self.view(changed, ["RouteStart55"], 21427), [])
            with self.assertRaises(ValueError):
                self.walk(changed)
            caught += 1
        self.assertEqual(caught, 2)

    def test_current_route_and_debit_cannot_be_repaired_by_replay(self):
        for pause in self.examples54():
            _, asked, won, *_ = self.after_pause54(pause, B)
            for path, value in (
                ((2, 4, 1), "s53"), ((4, 1), ["ask51", "s51"]), ((4, 2, "s55"), ["Released"]),
                ((4, 2, "Route"), asked[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), asked[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s53"), ((6,), asked[6]),
                ((5, "routes", 24, 0), "s55"), ((7, 1, 3, 1), "pause50"), ((7, 1, 5, 1), "ask51"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertEqual(self.view(changed, ["RouteStart55"], 21427), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21426
            self.assertEqual(self.view(early, ["RouteStart55"], 21427), [])

    def test_same_height_allowed_but_ask_before_pause_refused(self):
        direct, _ = self.examples54()
        heard = self.apply(direct, "agent", ["Event", ["Number", 55], direct[1][1], "query-send"],
                           "event55", 21400, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask55", 21400, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s55", 21400, "ModelStarted")
        self.assertEqual(self.walk(won, at=21400)[1]["grant"]["started"], 21400)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21400))
        self.assertEqual(self.view(early, ["RouteStart55"], 21400), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart55"])
            reply["details"][1][13][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21400, edit=edit)

    def test_worker_rejects_mixed_seals_grants_and_writers(self):
        _, queued = self.examples54()
        won = self.after_pause54(queued, B)[2]
        for path, value in (
            ((0, 1, 0), 21426), ((1, 1, 2), 23), ((4, 1, 2), 24), ((5, 1, 2), 22),
            ((8, 1, 2), 23), ((9, 1, 2), 21), ((12, 0, 1, 2), 22),
            *((path, []) for path in ((3,), (6, 1), (6, 2), (7,), (10, 1), (10, 2), (11,),
                                       (12, 2, 1), (12, 2, 2), (12, 3))),
            ((2, 1, 1, 1), "event55"), ((2, 2, 1, 2), 21428), ((2, 2, 3, 1), "pause52"),
            ((13, 0, 1, 1), 53), ((13, 0, 2), "event55"), ((13, 0, 4, 2), "East1"), ((13, 0, 6), 21426),
            ((13, 1, 1), 21426), ((13, 1, 2), 25), ((13, 1, 3, 1), "s51"), ((13, 1, 4, 1), True),
            ((13, 1, 4, 2), 3), ((13, 1, 4, 3, 0), "ask53"), ((13, 1, 4, 4), ["prior"]),
            ((13, 1, 5, 0, 2), []), ((13, 1, 5, 0, 2, 0), A), ((13, 1, 5, 0, 1), 21427),
            ((13, 1, 5, 2, 1, 1), 53), ((13, 1, 5, 2, 2, 3, 1, 1), 20),
            ((13, 1, 5, 2, 2, 3, 1, 3), "pause52"), ((13, 1, 5, 2, 2, 2, 1), "resume55"),
            ((13, 2), []), ((13, 2, 0, 0), "held51"), *(((13, 2, 1, i, 1), "other") for i in range(4)),
            ((13, 2, 1, 3, 2), 21401), ((13, 2, 1, 4, 2), True), ((13, 2, 1, 4, 2), 21423),
            ((13, 2, 1, 5, 1), "ask53"), ((13, 2, 1, 5, 2), 21421),
            *(((13, 2, 1, 4, 1), name) for name in ("", "s55", "local54", "input55", "send47", "peek-21448")),
        ):
            def edit(command, reply):
                if command == ["RouteStart55"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner53", "resume55", "peek-21428"):
            def collide(command, reply):
                if command == ["RouteStart55"]:
                    saved, claim, _ = reply["details"][1][13]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_guard_the_single_peek_and_private_index(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteStart55"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeStart55(", (
                ("routeGrant!(", "routeReservation!("), ("journal, index, height", "journal, index, 0"),
                ("index.nth(2).contains(saved.nth(0))", "false"), ("[], journal.nth(1)", "[], []"),
                ("slice(0, 4)", "slice(0, 5)"), ("routePause54!(", "routePause52!("),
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
