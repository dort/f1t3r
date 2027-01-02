"""First runner read of Start 63 without earlier receipts or client files."""
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import (helpers, model_body, model_encoding_worker, model_flat, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_result as result, model_spend_route_start63 as started,
               query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input63 import Input63Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause62 import evidence as pause_evidence
from .test_model_spend_route_result61 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send61 import requests
from .test_model_spend_route_start57 import handler_rows
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None):
    """Compare the grant with actual submissions and logs kept outside the recovery."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local62", 21770, prior, proof, logs,
                                   atom=atom, destination="DestinationStart63")
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [])
    previous, old = commands[2], prior[0][1][3]
    item = proof["grant"]
    key = [previous.step, previous.grant[0]]
    rows.extend([
        ("Key61", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome61"]["key"])),
        ("Claim63", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
    ])
    rows.extend((name + "63", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    handler_rows(rows, atom, ref, handlers, arrival, number=63)
    return rows, (*verdict, writer, "Arrival" if arrival else "NoArrivalYet", ref.command[4][2], ref.step, ref.grant[0])


class Start63Fixture(Input63Fixture):
    model = started.MODEL
    pages = Reads
    recovery = staticmethod(started.recover)
    observed, later_at = 21827, 21848

    def outcomes63(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21827, number=63, height=21822)
        claim = [*start(asked)[1:], "s63"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s63")[encoding]]
        held = self.apply(won, client, report, "report63", 21848, "ModelReported")
        late = self.apply(held, client, answer, "late63", 21848, "LateAnswer")
        noted = self.apply(won, client, answer, "note63", 21848, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send63", 21848, "Started")
        return won, ref, (held, late, noted, helper)

    def histories63(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper61(previous, client, encoding)
        handlers, row, *logs61 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery61(helper)[2:]:
            yield self.finish61(done)[1], commands, (*logs, logs61)

    def wide_grants63(self):
        # Exercise the actual writes. Padding an already reconstructed
        # request would miss the journal and the frozen assignment.
        _, _, prior = self.examples60()
        helper, _, _, target = self.helper61(prior, B)
        held = self.delivery61(helper)[0]
        for width, buffered in product((140, 142), (False, True)):
            def writer(n):
                return str(n).zfill(width)

            before = self.apply(held, "agent", ["Buffer", "held61", "query-send"], writer(1),
                                21770, "Buffered") if buffered else held
            done = self.apply(before, "owner", ["Confirm", "held61", [target]], "owner61", 21770, "Recorded")
            local = self.apply(done, "agent", ["Step"], writer(2), 21800, "Ask")
            pause = self.apply(local, "helper", ["Answer", ["Number", 62], ["Rests"]], writer(3), 21800, "Pause")
            command = ["Resume", pause[2][1]] if buffered else ["Event", ["Number", 63], pause[1][1], "query-send"]
            heard = self.apply(pause, "agent", command, writer(4), 21822, "Hear")
            asked = self.apply(heard, "agent", ["Step"], writer(5), 21822, "Ask")
            ref = self.written(asked, writer(5), 21822, 21822)
            won = self.apply(asked, B, tagged(start(asked), routed.ROUTES[B]), writer(6), 21827, "ModelStarted")
            assignment = [A, 21826, [B, writer(6), 21827]]
            ref.request = model_encoding_worker.reconstruct(
                RUN, linked(["AwaitAnswer", ["Number", 63], ref.full]), assignment, ref.fields[3])
            yield width, buffered, asked, won, ref


class Start63Tests(Start63Fixture):
    def test_first_grant_survives_each_gap_through_outcome_29(self):
        races = replays = 0
        for client, pause in self.pauses62():
            asked = self.after_pause62(pause, client)[1]
            won, _, changes = self.outcomes63(asked, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RouteStart63"], 21848), [])
            count, runs = self.replay_gaps(won, changes, heads=(29,))
            races += count
            replays += runs
        self.assertEqual((races, replays), (86_016, 21_504))

    def test_rendered_debit_question_and_private_pause(self):
        counts = self.check_rendered_start(63, 21827, 21800, self.pauses62(), self.after_pause62)
        self.assertEqual(counts, (1024, 2))

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(63)

    def test_timeouts_and_thirteenth_request_capacity(self):
        _, direct, queued = self.examples62()
        for pause in (direct, queued):
            asked = self.after_pause62(pause, B)[1]
            won, ref, _ = self.outcomes63(asked, B)
            self.check_request_capacity(won, ref, "grant")
            self.check_timeouts(won)

    def test_thirteenth_request_capacity_with_wider_writers(self):
        for width, buffered, _, won, ref in self.wide_grants63():
            with self.subTest(width=width, buffered=buffered):
                self.check_request_capacity(won, ref, "grant")

    def test_no_regression_or_jump_beyond_outcome_29(self):
        for pause in self.examples62()[1:]:
            _, asked, won, *_ = self.after_pause62(pause, B)
            for later in self.outcomes63(asked, B)[2]:
                self.check_heads(won, later, head=28)

    def test_runner_only_after_start_and_neither_client_can_repeat(self):
        for pause in self.examples62()[1:]:
            heard, asked, won, held, noted = self.after_pause62(pause, B)
            original = deepcopy(won)
            for state in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(state, ["RouteStart63"], 21827), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart63"], "read", 21827),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart63"], 21826), [])
            self.assertEqual(self.view(won, ["RouteInput63"], 21827), [])
            for client in (A, B):
                self.apply(won, client, tagged(start(asked), routed.ROUTES[client]), "again", 21828, "Ignored")
            reads, proof = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart63", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(won, original)
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56",
                                          "rest58", "rest60", "rest62", *OUTCOMES, "grant"})
            if pause[2]:
                self.assertEqual(proof["rest62"]["job"], pause[2])
                self.assertEqual(proof["rest62"]["events"], won[7][1][:4])
                replay = ["Resume", proof["rest62"]["job"][1]]
                self.assertEqual(self.apply(won, "agent", replay, "repeat", 21828, "Ignored"), original)
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])

    def test_input_and_grant_share_the_entire_prefix_but_cannot_replace_each_other(self):
        def reject(state, recover, wrong):
            def substitute(command, reply):
                reply["details"][1] = wrong

            reads = Reads(state, 21827, substitute)
            with self.assertRaises(ValueError):
                recover(RUN, reads, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), 1)

        for previous in self.examples60()[1:]:
            helper = self.helper61(previous, B)[0]
            for done in self.delivery61(helper)[2:]:
                pause = self.finish61(done)[1]
                for client in (A, B):
                    heard, asked, won, *_ = self.after_pause62(pause, client)
                    grant = self.view(won, ["RouteStart63"], 21827)
                    self.assertEqual(len(grant), 30)
                    for state in (heard, asked):
                        prior = self.view(state, ["RouteInput63"], 21827)
                        self.assertEqual(prior[:-1], grant[:-1])
                        # Even the journal at Ask matches. Only the final
                        # field distinguishes this reply from a spent grant.
                        if state is asked:
                            self.assertEqual(prior[-1][2], grant[-1][2])
                        reject(won, self.recovery, prior)
                        reject(state, Input63Fixture.recovery, grant)

    def test_preference_boundary_and_both_start_orders(self):
        for pause in self.examples62()[1:]:
            asked = self.after_pause62(pause, A)[1]
            commands = {who: tagged(start(asked), routed.ROUTES[who]) for who in (A, B)}
            through = asked[2][3]
            self.assertEqual(through, 21826)
            self.assertEqual(self.apply(asked, B, commands[B], "early", through, "Ignored"), asked)
            for at, winner, peer in ((through, A, B), (through + 1, A, B), (through + 1, B, A)):
                won, ref = self.reference_grant(asked, winner, at, number=63, height=21822)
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
        # Each surviving journal and response encoding through 61,
        # with both input paths, winners and handler cuts at 63.
        mutations = 0

        def scenarios(previous, args, logs, client, encoding, seen):
            nonlocal mutations
            for pause, prior, records in self.histories63(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.compare_grant(pause, prior, records, current, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Two encodings have identical facts once the bytes match.
            self.assertEqual(counts, dict(Delivered=36_864, NoArrival=36_864,
                                          withheld=mutations + 28 * 40 + 5 * 288))

        def key(verdict):
            return (*verdict[:7], verdict[-5], verdict[-4])

        outcomes, layouts, withheld = self.compare_at61(client53, client55, scenarios, key, verify)
        paths = product(*[("Delivered", "NoArrival")] * 7, ("event63", "resume63"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(paths, 288))
        # Ten journals, two routes, two handler observations. Challenge
        # every premise, argument, log swap and doubled destination.
        self.assertEqual(layouts, 10 * 2 * 2)
        self.assertEqual(withheld, mutations + 28 * layouts + 5 * 576)

    def compare_grant(self, pause, commands, logs, client, seen):
        # Each submission links to the preceding commands back to the initial five requests.
        script = commands
        for _ in OUTCOMES:
            script = script[0]
        buffered = bool(pause[2])
        asked = self.after_pause62(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21827, number=63, height=21822)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart63"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 28, [20, "ask45", "s45"]])
        self.assertEqual(view[:29], self.view(pause, ["RoutePause62"], 21827))
        self.assertEqual(view[29], self.view(won, ["RouteGrant"], 21827)[:3])
        self.assertEqual((view[29][0], view[29][1][5]), (ref.grant, ref.live))
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        previous = requests(commands[0], commands[2])
        for key, original in zip((*OUTCOMES, "grant"), (*previous, ref), strict=True):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (28, 63, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertEqual((grant["previous"], grant["key"]), (["ask61", "s61"], ["ask63", "s63"]))
        self.assertTrue({"report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        blank, full = zip(*logs, strict=True)
        names = [*DESTINATIONS, "DestinationStart63"]
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s63")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                self.assertNotIn("PendingAtRest62", {r[0] for r in rows})
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=21827)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                for i, case in enumerate(self.destination_logs(make, complete, full, blank, names, challenge=challenge)):
                    yield *case, challenge and i == 0
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("63") else r for r in rows], None, False
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None, False
            for dest in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler63", dest) else r for r in rows], None, False

    def test_grant_cannot_repair_a_bad_live_index_or_a_missing_private_record(self):
        _, direct, queued = self.examples62()
        event, resume = (self.after_pause62(pause, B)[2] for pause in (direct, queued))
        self.check_missing_records(["RouteStart63"], event, resume,
                                   extra=((5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23),
                                          (5, 28), (5, "routes", 28), (5, "sends", 27), (9, 24),
                                          (8, ("note59", "send59")), (8, ("note61", "send61"))))
        for pause, won in ((direct, event), (queued, resume)):
            opened = self.after_pause62(pause, B)[1]
            for path, value in (
                ((2, 4, 1), "s61"), ((4, 1), ["ask59", "s59"]), ((4, 2, "s63"), ["Released"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), opened[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s61"), ((6,), opened[6]),
                ((5, "routes", 28, 0), "s63"), ((7, 1, 3, 1), "pause58"), ((7, 1, 5, 1), "ask59"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertEqual(self.view(changed, ["RouteStart63"], 21827), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21826
            self.assertEqual(self.view(early, ["RouteStart63"], 21827), [])

    def test_splicing_a_different_input_stops_before_paging(self):
        _, direct, queued = self.examples62()
        event, resume = (self.after_pause62(pause, A)[2] for pause in (direct, queued))
        a, b = (self.view(state, ["RouteStart63"], 21827) for state in (event, resume))
        self.assertEqual(a[:2], b[:2])
        for state, original, other in ((event, a, b), (resume, b, a)):
            for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteReservation"], 21827),
                          [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                def splice(command, reply):
                    self.assertEqual(command, ["RouteStart63"])
                    reply["details"][1] = wrong

                with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                    self.walk(state, edit=splice)

    def test_start_can_share_the_pause_height_but_ask_cannot_precede_it(self):
        _, direct, _ = self.examples62()
        heard = self.apply(direct, "agent", ["Event", ["Number", 63], direct[1][1], "query-send"],
                           "event63", 21800, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask63", 21800, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s63", 21800, "ModelStarted")
        self.assertEqual(self.walk(won, at=21800)[1]["grant"]["started"], 21800)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21800))
        self.assertEqual(self.view(early, ["RouteStart63"], 21800), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart63"])
            reply["details"][1][29][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21800, edit=edit)

    def test_worker_rejects_mixed_seals_grants_and_writers(self):
        _, _, queued = self.examples62()
        won = self.after_pause62(queued, B)[2]
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (22,), (26,), (28, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for path, value in (
            ((0, 1, 0), 21826), ((0, 1, 2), 29), ((28, 0, 1, 2), 22),
            *(((i, 1, 2), 27 - i // 4) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17, 20, 21, 24, 25)),
            *(((i, 0, 0, 3), "other") for i in (1, 5, 9, 13, 17, 21, 25)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event63"), ((2, 2, 1, 2), 21828), ((2, 2, 3, 1), "pause60"),
            ((29, 0, 1, 1), 61), ((29, 0, 2), "event63"), ((29, 0, 4, 2), "East1"), ((29, 0, 6), 21826),
            ((29, 1, 0), "Held"), ((29, 1, 1), 21826), ((29, 1, 2), 29), ((29, 1, 3, 1), "s59"),
            ((29, 1, 4, 1), True), ((29, 1, 4, 2), 3), ((29, 1, 4, 3, 0), "ask61"), ((29, 1, 4, 4), ["prior"]),
            ((29, 1, 5, 0, 2), []), ((29, 1, 5, 0, 2, 0), A), ((29, 1, 5, 0, 1), 21827),
            ((29, 1, 5, 2, 1, 1), 61), ((29, 1, 5, 2, 2, 3, 1, 1), 24),
            ((29, 1, 5, 2, 2, 3, 1, 3), "pause60"), ((29, 1, 5, 2, 2, 2, 1), "resume63"),
            ((29, 2), []), ((29, 2, 0, 0), "held59"), *(((29, 2, 1, i, 1), "other") for i in range(4)),
            ((29, 2, 1, 3, 2), 21801), ((29, 2, 1, 4, 2), True), ((29, 2, 1, 4, 2), 21823),
            ((29, 2, 1, 5, 1), "ask61"), ((29, 2, 1, 5, 2), 21821),
            *(((29, 2, 1, 4, 1), name) for name in ("", "s63", "local62", "input63", "send47", "peek-21848")),
        ):
            def edit(command, reply):
                if command == ["RouteStart63"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner61", "resume63", "peek-21828"):
            def collide(command, reply):
                if command == ["RouteStart63"]:
                    saved, claim, _ = reply["details"][1][29]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_first_read_of_outcome_29_needs_the_nine_seals(self):
        # Only the private replay uses an Unreported grant after a report or Note.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=62)
            return [*view[29], view[:29]] if view else view

        def project(state):
            return model_flat.pack(self.model.route_result(state, RUN, 21848, "other", A, winner=prior))

        checked = caught = 0
        for client, pause in self.pauses62():
            asked = self.after_pause62(pause, client)[1]
            won, _, phases = self.outcomes63(asked, client)
            expected = self.view(won, ["RouteStart63"], 21848)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21848)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[29][0], expected[29][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:29])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21848), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual((checked, caught), (4096, 8))

    def test_outcome_29_against_the_predecessor_saved_at_start(self):
        # This comparison has the Start read. A replacement that arrives
        # later still needs a single observation of the outcome and seals.
        for previous in self.examples60()[1:]:
            helper = self.helper61(previous, B)[0]
            for done in self.delivery61(helper)[2:]:
                pause = self.finish61(done)[1]
                for client in (A, B):
                    asked = self.after_pause62(pause, client)[1]
                    won, _, states = self.outcomes63(asked, client)
                    proof = self.walk(won)[1]
                    for state in states:
                        phase, saved, outcome, _ = self.view(state, ["RouteObservation"], 21848)[5:]

                        def check(view, position):
                            return result.checked_outcome(RUN, "read", 21848, phase, saved, view,
                                                          proof["outcome61"], [], position=position)[0]

                        item = check(outcome, 29)
                        self.assertEqual((item["key"], item["head"]), (proof["grant"]["key"], 29))
                        if phase != "Held":
                            continue
                        _, _, head, link, entry = outcome[3]
                        self.assertEqual((head, link, entry[1][1][2][2][3][1][1]), (29, ["ask61", "s61"], 25))
                        # Changing both numbers can still satisfy the report
                        # equation. Check the actual head and prior turn too.
                        for wrong, page in ((27, 27), (28, 26)):
                            altered = deepcopy(outcome)
                            altered[3][2] = wrong
                            altered[3][4][1][1][2][2][3][1][1] = page
                            self.assertEqual(spend.first_report(RUN, "read", 21848, wrong, link, altered[3][4]),
                                             [wrong, "ask63", "s63"])
                            for position in (29, wrong):
                                with self.assertRaises(ValueError):
                                    check(altered, position)

    def test_submitted_writers_against_all_thirteen_request_bodies(self):
        cases = []
        for helper, commands, full in self.submissions61():
            pause = self.finish61(self.delivery61(helper)[-1])[1]
            for client in (A, B):
                self.check_submissions(cases, pause, commands, full, client)
        self.assertEqual(len(cases), 416)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=384))

    def check_submissions(self, cases, pause, commands, full, client):
        heard, asked = self.after_pause62(pause, client)[:2]
        won, ref = self.reference_grant(asked, client, 21827, number=63, height=21822)
        reads, proof = self.walk(won, at=21828)
        self.assertEqual(proof["outcome61"]["buffer"], ["Unknown"])
        self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume63", 21822])
        handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        controls = []
        # The two earlier writers have already been displaced. These are
        # substitutions in a read, not real deploys that reuse an ID.
        for field, value in ((1, "local60"), (1, "resume61"), (1, "other63"), (2, 21821)):
            changed = deepcopy(won)
            changed[7][1][4][field] = value
            moved, other = self.walk(changed, at=21828)
            self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
            self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        step = self.apply(heard, "agent", ["Step"], "other63", 21822, "Ask")
        peer = B if client == A else A
        for question, who, writer, when in (
            (step, client, "s63", 21827), (asked, client, "other63", 21827),
            (asked, peer, "s63", 21827), (asked, client, "s63", 21828),
        ):
            command = tagged(start(question), routed.ROUTES[who])
            alternate = self.apply(question, who, command, writer, when, "ModelStarted")
            moved, other = self.walk(alternate, at=21828)
            self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        for log in ([], full[-1]):
            cuts = (*full[:-1], log)
            rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
            cases.append((rows, verdict))
            for view, rebuilt in controls:
                cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
            for alias in ("DestinationSend61", "DestinationAt62", "DestinationAfter62", "DestinationAfter63"):
                cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart63" else r for r in rows], None))
