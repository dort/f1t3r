"""First runner read of Start 59 without earlier receipts or client files."""
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_start59 as started, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input59 import Input59Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause58 import evidence as pause_evidence
from .test_model_spend_route_start57 import handler_rows
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None):
    """Compare the grant with actual submissions and logs kept outside the recovery."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local58", 21570, prior, proof, logs,
                                   atom=atom, destination="DestinationStart59")
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [])
    previous, old = commands[2], prior[0][1][3]
    item = proof["grant"]
    key = [previous.step, previous.grant[0]]
    rows.extend([
        ("Key57", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome57"]["key"])),
        ("Claim59", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
    ])
    rows.extend((name + "59", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    handler_rows(rows, atom, ref, handlers, arrival, number=59)
    return rows, (*verdict, writer, "Arrival" if arrival else "NoArrivalYet", ref.command[4][2], ref.step, ref.grant[0])


class Start59Fixture(Input59Fixture):
    model = started.MODEL
    pages = Reads
    recovery = staticmethod(started.recover)
    observed, later_at = 21627, 21648

    def outcomes59(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21627, number=59, height=21622)
        claim = [*start(asked)[1:], "s59"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s59")[encoding]]
        held = self.apply(won, client, report, "report59", 21648, "ModelReported")
        late = self.apply(held, client, answer, "late59", 21648, "LateAnswer")
        noted = self.apply(won, client, answer, "note59", 21648, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send59", 21648, "Started")
        return won, ref, (held, late, noted, helper)

    def histories59(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper57(previous, client, encoding)
        handlers, row, *logs57 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery57(helper)[2:]:
            yield self.finish57(done)[1], commands, (*logs, logs57)


class Start59Tests(Start59Fixture):
    def test_first_grant_survives_each_gap_through_outcome_27(self):
        races = replays = 0
        for client, pause in self.pauses58():
            asked = self.after_pause58(pause, client)[1]
            won, _, changes = self.outcomes59(asked, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RouteStart59"], 21648), [])
            count, runs = self.replay_gaps(won, changes, heads=(27,))
            races += count
            replays += runs
        self.assertEqual((races, replays), (21_504, 5_376))

    def test_rendered_debit_question_and_private_pause(self):
        counts = self.check_rendered_start(59, 21627, 21600, self.pauses58(), self.after_pause58)
        self.assertEqual(counts, (256, 2))

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(59)

    def test_timeouts_and_eleventh_request_capacity(self):
        _, direct, queued = self.samples()
        for pause in (direct, queued):
            asked = self.after_pause58(pause, B)[1]
            won, ref, _ = self.outcomes59(asked, B)
            self.check_request_capacity(won, ref, "grant")
            self.check_timeouts(won)

    def test_no_regression_or_jump_beyond_outcome_27(self):
        for pause in self.samples()[1:]:
            _, asked, won, *_ = self.after_pause58(pause, B)
            for later in self.outcomes59(asked, B)[2]:
                self.check_heads(won, later)

    def test_runner_only_after_start_and_neither_client_can_repeat(self):
        for pause in self.samples()[1:]:
            heard, asked, won, held, noted = self.after_pause58(pause, B)
            original = deepcopy(won)
            for state in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(state, ["RouteStart59"], 21627), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart59"], "read", 21627),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart59"], 21626), [])
            self.assertEqual(self.view(won, ["RouteInput59"], 21627), [])
            for client in (A, B):
                self.apply(won, client, tagged(start(asked), routed.ROUTES[client]), "again", 21628, "Ignored")
            reads, proof = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart59", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(won, original)
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56", "rest58",
                                          "outcome", "outcome51", "outcome53", "outcome55", "outcome57", "grant"})
            if pause[2]:
                self.assertEqual(proof["rest58"]["job"], pause[2])
                self.assertEqual(proof["rest58"]["events"], won[7][1][:4])
                for key in ("result", "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])

    def test_preference_boundary_and_both_start_orders(self):
        for pause in self.samples()[1:]:
            asked = self.after_pause58(pause, A)[1]
            commands = {who: tagged(start(asked), routed.ROUTES[who]) for who in (A, B)}
            through = asked[2][3]
            self.assertEqual(through, 21626)
            self.assertEqual(self.apply(asked, B, commands[B], "early", through, "Ignored"), asked)
            for at, winner, peer in ((through, A, B), (through + 1, A, B), (through + 1, B, A)):
                won, ref = self.reference_grant(asked, winner, at, number=59, height=21622)
                self.assertEqual(self.apply(won, peer, commands[peer], "late", at, "Ignored"), won)
                self.assertEqual(self.apply(won, peer, commands[winner], "wrong-route", at, "Ignored"), won)
                grant = self.walk(won, at=at)[1]["grant"]
                self.assertEqual((grant["client"], grant["started"], grant["spent"]), (winner, at, 1))
                self.assertEqual(grant["request_body"], ref.request["payload"].hex())

    def test_east55_after_east53(self):
        self.compare_histories(A, A)

    def test_east55_after_west53(self):
        self.compare_histories(B, A)

    def test_west55_after_east53(self):
        self.compare_histories(A, B)

    def test_west55_after_west53(self):
        self.compare_histories(B, B)

    def compare_histories(self, client53, client55):
        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_grants, lambda v: (*v[:5], v[-5], v[-4]), histories=self.prior_examples())
        paths = product(*[("Delivered", "NoArrival")] * 5, ("event59", "resume59"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(paths, 256))
        self.assertEqual(layouts, 32)
        # Per layout, omit each premise, edit each argument, swap or duplicate logs.
        # Per grant, swap routes, change both counts and substitute a previous POST.
        self.assertEqual(withheld, 32_244 + 15 * layouts + 5 * 512)

    def compare_grants(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for winner in (A, B):
                for pause, submissions, records in self.histories59(rested, commands, cuts, winner, encoding):
                    for who in (A, B):
                        yield from self.compare_grant(pause, submissions, records, who, seen)

    def compare_grant(self, pause, commands, logs, client, seen):
        script, first, *_, second, _ = commands[0][0][0][0]
        buffered = bool(pause[2])
        asked = self.after_pause58(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21627, number=59, height=21622)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart59"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 26, [20, "ask45", "s45"]])
        self.assertEqual(view[:21], self.view(pause, ["RoutePause58"], 21627))
        self.assertEqual(view[21], self.view(won, ["RouteGrant"], 21627)[:3])
        self.assertEqual((view[21][0], view[21][1][5]), (ref.grant, ref.live))
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        for key, original in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][0][3]),
                              ("outcome55", commands[0][2]), ("outcome57", commands[2]), ("grant", ref)):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (26, 59, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertTrue({"report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        blank, full = zip(*logs, strict=True)
        names = ["Destination51", "DestinationAfter53", "DestinationAfter55",
                 "DestinationResult57", "DestinationStart59"]
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s59")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                self.assertNotIn("PendingAtRest58", {r[0] for r in rows})
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=21627)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                yield from self.destination_logs(make, complete, full, blank, names, challenge=challenge)
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("59") else r for r in rows], None
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None
            for dest in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler59", dest) else r for r in rows], None

    def test_grant_cannot_repair_a_bad_live_index_or_a_missing_private_record(self):
        _, direct, queued = self.samples()
        event, resume = (self.after_pause58(pause, B)[2] for pause in (direct, queued))
        self.check_missing_records(["RouteStart59"], event, resume)
        for pause, won in ((direct, event), (queued, resume)):
            opened = self.after_pause58(pause, B)[1]
            for path, value in (
                ((2, 4, 1), "s57"), ((4, 1), ["ask55", "s55"]), ((4, 2, "s59"), ["Released"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), opened[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s57"), ((6,), opened[6]),
                ((5, "routes", 26, 0), "s59"), ((7, 1, 3, 1), "pause54"), ((7, 1, 5, 1), "ask55"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertEqual(self.view(changed, ["RouteStart59"], 21627), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21626
            self.assertEqual(self.view(early, ["RouteStart59"], 21627), [])

    def test_splicing_a_different_input_stops_before_paging(self):
        _, direct, queued = self.samples()
        event, resume = (self.after_pause58(pause, A)[2] for pause in (direct, queued))
        a, b = (self.view(state, ["RouteStart59"], 21627) for state in (event, resume))
        self.assertEqual(a[:2], b[:2])
        for state, original, other in ((event, a, b), (resume, b, a)):
            for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteReservation"], 21627),
                          [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                def splice(command, reply):
                    self.assertEqual(command, ["RouteStart59"])
                    reply["details"][1] = wrong

                with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                    self.walk(state, edit=splice)

    def test_start_can_share_the_pause_height_but_ask_cannot_precede_it(self):
        _, direct, _ = self.samples()
        heard = self.apply(direct, "agent", ["Event", ["Number", 59], direct[1][1], "query-send"],
                           "event59", 21600, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask59", 21600, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s59", 21600, "ModelStarted")
        self.assertEqual(self.walk(won, at=21600)[1]["grant"]["started"], 21600)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21600))
        self.assertEqual(self.view(early, ["RouteStart59"], 21600), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart59"])
            reply["details"][1][21][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21600, edit=edit)

    def test_worker_rejects_mixed_seals_grants_and_writers(self):
        _, _, queued = self.samples()
        won = self.after_pause58(queued, B)[2]
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (20, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for path, value in (
            ((0, 1, 0), 21626), ((0, 1, 2), 27), ((20, 0, 1, 2), 22),
            *(((i, 1, 2), 25 - i // 4) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17)),
            *(((i, 0, 0, 3), "other") for i in (1, 5, 9, 13, 17)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event59"), ((2, 2, 1, 2), 21628), ((2, 2, 3, 1), "pause56"),
            ((21, 0, 1, 1), 57), ((21, 0, 2), "event59"), ((21, 0, 4, 2), "East1"), ((21, 0, 6), 21626),
            ((21, 1, 0), "Held"), ((21, 1, 1), 21626), ((21, 1, 2), 27), ((21, 1, 3, 1), "s55"),
            ((21, 1, 4, 1), True), ((21, 1, 4, 2), 3), ((21, 1, 4, 3, 0), "ask57"), ((21, 1, 4, 4), ["prior"]),
            ((21, 1, 5, 0, 2), []), ((21, 1, 5, 0, 2, 0), A), ((21, 1, 5, 0, 1), 21627),
            ((21, 1, 5, 2, 1, 1), 57), ((21, 1, 5, 2, 2, 3, 1, 1), 22),
            ((21, 1, 5, 2, 2, 3, 1, 3), "pause56"), ((21, 1, 5, 2, 2, 2, 1), "resume59"),
            ((21, 2), []), ((21, 2, 0, 0), "held55"), *(((21, 2, 1, i, 1), "other") for i in range(4)),
            ((21, 2, 1, 3, 2), 21601), ((21, 2, 1, 4, 2), True), ((21, 2, 1, 4, 2), 21623),
            ((21, 2, 1, 5, 1), "ask57"), ((21, 2, 1, 5, 2), 21621),
            *(((21, 2, 1, 4, 1), name) for name in ("", "s59", "local58", "input59", "send47", "peek-21648")),
        ):
            def edit(command, reply):
                if command == ["RouteStart59"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner57", "resume59", "peek-21628"):
            def collide(command, reply):
                if command == ["RouteStart59"]:
                    saved, claim, _ = reply["details"][1][21]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_first_read_of_outcome_27_needs_the_seven_seals(self):
        # Only the private replay uses an Unreported grant after a report or Note.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=58)
            return [*view[21], view[:21]] if view else view

        def project(state):
            return model_flat.pack(self.model.route_result(state, RUN, 21648, "other", A, winner=prior))

        checked = caught = 0
        for client, pause in self.pauses58():
            asked = self.after_pause58(pause, client)[1]
            won, _, phases = self.outcomes59(asked, client)
            expected = self.view(won, ["RouteStart59"], 21648)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21648)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[21][0], expected[21][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:21])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21648), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual((checked, caught), (1024, 8))

    def test_eleven_requests_identify_the_grant_but_not_the_resume_writer(self):
        cases = []
        for client53, client55, client57, client in product((A, B), repeat=4):
            prefix = next(self.histories55(client53, next(self.histories51())))
            previous = list(self.histories57(*prefix, client55, 0))[-1]
            pause, commands, logs = list(self.histories59(*previous, client57, 0))[-1]
            self.assertTrue(commands[1] and pause[2])
            heard, asked = self.after_pause58(pause, client)[:2]
            won, ref = self.reference_grant(asked, client, 21627, number=59, height=21622)
            reads, proof = self.walk(won, at=21628)
            self.assertEqual(proof["outcome57"]["buffer"], ["Unknown"])
            self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume59", 21622])
            handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
            controls = []
            # The two earlier writers have already been displaced. These are
            # substitutions in a read, not real deploys that reuse an ID.
            for field, value in ((1, "local56"), (1, "resume57"), (1, "other59"), (2, 21621)):
                changed = deepcopy(won)
                changed[7][1][4][field] = value
                moved, other = self.walk(changed, at=21628)
                self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
                self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
                self.assertEqual(dict(other, grant=proof["grant"]), proof)
                controls.append((moved.views[0], other))

            step = self.apply(heard, "agent", ["Step"], "other59", 21622, "Ask")
            peer = B if client == A else A
            for question, who, writer, when in (
                (step, client, "s59", 21627), (asked, client, "other59", 21627),
                (asked, peer, "s59", 21627), (asked, client, "s59", 21628),
            ):
                command = tagged(start(question), routed.ROUTES[who])
                alternate = self.apply(question, who, command, writer, when, "ModelStarted")
                moved, other = self.walk(alternate, at=21628)
                self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
                self.assertEqual(dict(other, grant=proof["grant"]), proof)
                controls.append((moved.views[0], other))

            for log in logs[4]:
                cuts = (*[pair[1] for pair in logs[:4]], log)
                rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
                cases.append((rows, verdict))
                for view, rebuilt in controls:
                    cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
                for alias in ("DestinationSend57", "DestinationAt58", "DestinationAfter58", "DestinationAfter59"):
                    cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart59" else r for r in rows], None))
        self.assertEqual(len(cases), 416)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=384))
