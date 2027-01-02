"""First runner read of Start 61 without earlier receipts or client files."""
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import (helpers, model_body, model_encoding_worker, model_flat, model_spend_route as routed,
               model_spend_route_start61 as started, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input61 import Input61Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause60 import evidence as pause_evidence
from .test_model_spend_route_result59 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send59 import requests
from .test_model_spend_route_start57 import handler_rows
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None):
    """Compare the grant with actual submissions and logs kept outside the recovery."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local60", 21670, prior, proof, logs,
                                   atom=atom, destination="DestinationStart61")
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [])
    previous, old = commands[2], prior[0][1][3]
    item = proof["grant"]
    key = [previous.step, previous.grant[0]]
    rows.extend([
        ("Key59", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome59"]["key"])),
        ("Claim61", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
    ])
    rows.extend((name + "61", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    handler_rows(rows, atom, ref, handlers, arrival, number=61)
    return rows, (*verdict, writer, "Arrival" if arrival else "NoArrivalYet", ref.command[4][2], ref.step, ref.grant[0])


class Start61Fixture(Input61Fixture):
    model = started.MODEL
    pages = Reads
    recovery = staticmethod(started.recover)
    observed, later_at = 21727, 21748

    def outcomes61(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21727, number=61, height=21722)
        claim = [*start(asked)[1:], "s61"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s61")[encoding]]
        held = self.apply(won, client, report, "report61", 21748, "ModelReported")
        late = self.apply(held, client, answer, "late61", 21748, "LateAnswer")
        noted = self.apply(won, client, answer, "note61", 21748, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send61", 21748, "Started")
        return won, ref, (held, late, noted, helper)

    def histories61(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper59(previous, client, encoding)
        handlers, row, *logs59 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery59(helper)[2:]:
            yield self.finish59(done)[1], commands, (*logs, logs59)


class Start61Tests(Start61Fixture):
    def test_first_grant_survives_each_gap_through_outcome_28(self):
        races = replays = 0
        for client, pause in self.pauses60():
            asked = self.after_pause60(pause, client)[1]
            won, _, changes = self.outcomes61(asked, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RouteStart61"], 21748), [])
            count, runs = self.replay_gaps(won, changes, heads=(28,))
            races += count
            replays += runs
        self.assertEqual((races, replays), (43_008, 10_752))

    def test_rendered_debit_question_and_private_pause(self):
        counts = self.check_rendered_start(61, 21727, 21700, self.pauses60(), self.after_pause60)
        self.assertEqual(counts, (512, 2))

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(61)

    def test_timeouts_and_twelfth_request_capacity(self):
        _, direct, queued = self.examples60()
        for pause in (direct, queued):
            asked = self.after_pause60(pause, B)[1]
            won, ref, _ = self.outcomes61(asked, B)
            self.check_request_capacity(won, ref, "grant")
            self.check_timeouts(won)

    def test_twelfth_request_capacity_with_wider_writers(self):
        # Exercise the actual writes. Padding an already reconstructed
        # request would miss the journal and the frozen assignment.
        _, _, prior = self.samples()
        helper, _, _, target = self.helper59(prior, B)
        held = self.delivery59(helper)[0]
        for width, buffered in product((140, 142), (False, True)):
            def writer(n):
                return str(n).zfill(width)

            before = self.apply(held, "agent", ["Buffer", "held59", "query-send"], writer(1),
                                21670, "Buffered") if buffered else held
            done = self.apply(before, "owner", ["Confirm", "held59", [target]], "owner59", 21670, "Recorded")
            local = self.apply(done, "agent", ["Step"], writer(2), 21700, "Ask")
            pause = self.apply(local, "helper", ["Answer", ["Number", 60], ["Rests"]], writer(3), 21700, "Pause")
            command = ["Resume", pause[2][1]] if buffered else ["Event", ["Number", 61], pause[1][1], "query-send"]
            heard = self.apply(pause, "agent", command, writer(4), 21722, "Hear")
            asked = self.apply(heard, "agent", ["Step"], writer(5), 21722, "Ask")
            ref = self.written(asked, writer(5), 21722, 21722)
            won = self.apply(asked, B, tagged(start(asked), routed.ROUTES[B]), writer(6), 21727, "ModelStarted")
            assignment = [A, 21726, [B, writer(6), 21727]]
            ref.request = model_encoding_worker.reconstruct(
                RUN, linked(["AwaitAnswer", ["Number", 61], ref.full]), assignment, ref.fields[3])
            with self.subTest(width=width, buffered=buffered):
                self.check_request_capacity(won, ref, "grant")

    def test_no_regression_or_jump_beyond_outcome_28(self):
        for pause in self.examples60()[1:]:
            _, asked, won, *_ = self.after_pause60(pause, B)
            for later in self.outcomes61(asked, B)[2]:
                self.check_heads(won, later, head=27)

    def test_runner_only_after_start_and_neither_client_can_repeat(self):
        for pause in self.examples60()[1:]:
            heard, asked, won, held, noted = self.after_pause60(pause, B)
            original = deepcopy(won)
            for state in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(state, ["RouteStart61"], 21727), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart61"], "read", 21727),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart61"], 21726), [])
            self.assertEqual(self.view(won, ["RouteInput61"], 21727), [])
            for client in (A, B):
                self.apply(won, client, tagged(start(asked), routed.ROUTES[client]), "again", 21728, "Ignored")
            reads, proof = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart61", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(won, original)
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60",
                                          *OUTCOMES, "grant"})
            if pause[2]:
                self.assertEqual(proof["rest60"]["job"], pause[2])
                self.assertEqual(proof["rest60"]["events"], won[7][1][:4])
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])

    def test_preference_boundary_and_both_start_orders(self):
        for pause in self.examples60()[1:]:
            asked = self.after_pause60(pause, A)[1]
            commands = {who: tagged(start(asked), routed.ROUTES[who]) for who in (A, B)}
            through = asked[2][3]
            self.assertEqual(through, 21726)
            self.assertEqual(self.apply(asked, B, commands[B], "early", through, "Ignored"), asked)
            for at, winner, peer in ((through, A, B), (through + 1, A, B), (through + 1, B, A)):
                won, ref = self.reference_grant(asked, winner, at, number=61, height=21722)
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
        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            self.assertEqual(counts, dict(Delivered=65_536, NoArrival=65_536, withheld=48_456))

        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_grants, lambda v: (*v[:6], v[-5], v[-4]),
            histories=self.prior_examples(), verify=verify)
        paths = product(*[("Delivered", "NoArrival")] * 6, ("event61", "resume61"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(paths, 1024))
        # Nine surviving journals (no Resume, or last Resume at 47 to 61),
        # two clients and a log before or after the original POST.
        self.assertEqual(layouts, 9 * 2 * 2)
        # Per layout, omit each premise, edit each argument, swap or duplicate logs.
        # Per grant, swap routes, change both counts and substitute a previous POST.
        self.assertEqual(withheld, 42_580 + 21 * layouts + 5 * 2048)

    def compare_grants(self, previous, args, logs, client, encoding, seen):
        def extend(histories, advance):
            for history in histories:
                for who in (A, B):
                    yield from advance(*history, who, encoding)

        before57 = self.histories57(previous, args, logs, client, encoding)
        before59 = extend(before57, self.histories59)
        for pause, prior, records in extend(before59, self.histories61):
            for current in (A, B):
                yield from self.compare_grant(pause, prior, records, current, seen)

    def compare_grant(self, pause, commands, logs, client, seen):
        # Each submission links to the preceding commands back to the initial five requests.
        script = commands
        for _ in OUTCOMES:
            script = script[0]
        buffered = bool(pause[2])
        asked = self.after_pause60(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21727, number=61, height=21722)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart61"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 27, [20, "ask45", "s45"]])
        self.assertEqual(view[:25], self.view(pause, ["RoutePause60"], 21727))
        self.assertEqual(view[25], self.view(won, ["RouteGrant"], 21727)[:3])
        self.assertEqual((view[25][0], view[25][1][5]), (ref.grant, ref.live))
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        previous = requests(commands[0], commands[2])
        for key, original in zip((*OUTCOMES, "grant"), (*previous, ref), strict=True):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (27, 61, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertEqual((grant["previous"], grant["key"]), (["ask59", "s59"], ["ask61", "s61"]))
        self.assertTrue({"report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        blank, full = zip(*logs, strict=True)
        names = [*DESTINATIONS, "DestinationStart61"]
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s61")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                self.assertNotIn("PendingAtRest60", {r[0] for r in rows})
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=21727)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                yield from self.destination_logs(make, complete, full, blank, names, challenge=challenge)
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("61") else r for r in rows], None
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None
            for dest in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler61", dest) else r for r in rows], None

    def test_grant_cannot_repair_a_bad_live_index_or_a_missing_private_record(self):
        _, direct, queued = self.examples60()
        event, resume = (self.after_pause60(pause, B)[2] for pause in (direct, queued))
        self.check_missing_records(["RouteStart61"], event, resume,
                                   extra=((5, 27), (5, "routes", 27), (5, "sends", 26),
                                          (9, 23), (8, ("note59", "send59"))))
        for pause, won in ((direct, event), (queued, resume)):
            opened = self.after_pause60(pause, B)[1]
            for path, value in (
                ((2, 4, 1), "s59"), ((4, 1), ["ask57", "s57"]), ((4, 2, "s61"), ["Released"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), opened[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s59"), ((6,), opened[6]),
                ((5, "routes", 27, 0), "s61"), ((7, 1, 3, 1), "pause56"), ((7, 1, 5, 1), "ask57"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertEqual(self.view(changed, ["RouteStart61"], 21727), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21726
            self.assertEqual(self.view(early, ["RouteStart61"], 21727), [])

    def test_splicing_a_different_input_stops_before_paging(self):
        _, direct, queued = self.examples60()
        event, resume = (self.after_pause60(pause, A)[2] for pause in (direct, queued))
        a, b = (self.view(state, ["RouteStart61"], 21727) for state in (event, resume))
        self.assertEqual(a[:2], b[:2])
        for state, original, other in ((event, a, b), (resume, b, a)):
            for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteReservation"], 21727),
                          [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                def splice(command, reply):
                    self.assertEqual(command, ["RouteStart61"])
                    reply["details"][1] = wrong

                with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                    self.walk(state, edit=splice)

    def test_start_can_share_the_pause_height_but_ask_cannot_precede_it(self):
        _, direct, _ = self.examples60()
        heard = self.apply(direct, "agent", ["Event", ["Number", 61], direct[1][1], "query-send"],
                           "event61", 21700, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask61", 21700, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s61", 21700, "ModelStarted")
        self.assertEqual(self.walk(won, at=21700)[1]["grant"]["started"], 21700)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21700))
        self.assertEqual(self.view(early, ["RouteStart61"], 21700), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart61"])
            reply["details"][1][25][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21700, edit=edit)

    def test_worker_rejects_mixed_seals_grants_and_writers(self):
        _, _, queued = self.examples60()
        won = self.after_pause60(queued, B)[2]
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (22,), (24, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for path, value in (
            ((0, 1, 0), 21726), ((0, 1, 2), 28), ((24, 0, 1, 2), 22),
            *(((i, 1, 2), 26 - i // 4) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17, 20, 21)),
            *(((i, 0, 0, 3), "other") for i in (1, 5, 9, 13, 17, 21)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event61"), ((2, 2, 1, 2), 21728), ((2, 2, 3, 1), "pause58"),
            ((25, 0, 1, 1), 59), ((25, 0, 2), "event61"), ((25, 0, 4, 2), "East1"), ((25, 0, 6), 21726),
            ((25, 1, 0), "Held"), ((25, 1, 1), 21726), ((25, 1, 2), 28), ((25, 1, 3, 1), "s57"),
            ((25, 1, 4, 1), True), ((25, 1, 4, 2), 3), ((25, 1, 4, 3, 0), "ask59"), ((25, 1, 4, 4), ["prior"]),
            ((25, 1, 5, 0, 2), []), ((25, 1, 5, 0, 2, 0), A), ((25, 1, 5, 0, 1), 21727),
            ((25, 1, 5, 2, 1, 1), 59), ((25, 1, 5, 2, 2, 3, 1, 1), 23),
            ((25, 1, 5, 2, 2, 3, 1, 3), "pause58"), ((25, 1, 5, 2, 2, 2, 1), "resume61"),
            ((25, 2), []), ((25, 2, 0, 0), "held57"), *(((25, 2, 1, i, 1), "other") for i in range(4)),
            ((25, 2, 1, 3, 2), 21701), ((25, 2, 1, 4, 2), True), ((25, 2, 1, 4, 2), 21723),
            ((25, 2, 1, 5, 1), "ask59"), ((25, 2, 1, 5, 2), 21721),
            *(((25, 2, 1, 4, 1), name) for name in ("", "s61", "local60", "input61", "send47", "peek-21748")),
        ):
            def edit(command, reply):
                if command == ["RouteStart61"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner59", "resume61", "peek-21728"):
            def collide(command, reply):
                if command == ["RouteStart61"]:
                    saved, claim, _ = reply["details"][1][25]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_first_read_of_outcome_28_needs_the_eight_seals(self):
        # Only the private replay uses an Unreported grant after a report or Note.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=60)
            return [*view[25], view[:25]] if view else view

        def project(state):
            return model_flat.pack(self.model.route_result(state, RUN, 21748, "other", A, winner=prior))

        checked = caught = 0
        for client, pause in self.pauses60():
            asked = self.after_pause60(pause, client)[1]
            won, _, phases = self.outcomes61(asked, client)
            expected = self.view(won, ["RouteStart61"], 21748)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21748)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[25][0], expected[25][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:25])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21748), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual((checked, caught), (2048, 8))

    def test_submitted_writers_against_all_twelve_request_bodies(self):
        cases = []
        for helper, commands, full in self.submissions59():
            pause = self.finish59(self.delivery59(helper)[-1])[1]
            for client in (A, B):
                self.check_submissions(cases, pause, commands, full, client)
        self.assertEqual(len(cases), 416)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=384))

    def check_submissions(self, cases, pause, commands, full, client):
        heard, asked = self.after_pause60(pause, client)[:2]
        won, ref = self.reference_grant(asked, client, 21727, number=61, height=21722)
        reads, proof = self.walk(won, at=21728)
        self.assertEqual(proof["outcome59"]["buffer"], ["Unknown"])
        self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume61", 21722])
        handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        controls = []
        # The two earlier writers have already been displaced. These are
        # substitutions in a read, not real deploys that reuse an ID.
        for field, value in ((1, "local58"), (1, "resume59"), (1, "other61"), (2, 21721)):
            changed = deepcopy(won)
            changed[7][1][4][field] = value
            moved, other = self.walk(changed, at=21728)
            self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
            self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        step = self.apply(heard, "agent", ["Step"], "other61", 21722, "Ask")
        peer = B if client == A else A
        for question, who, writer, when in (
            (step, client, "s61", 21727), (asked, client, "other61", 21727),
            (asked, peer, "s61", 21727), (asked, client, "s61", 21728),
        ):
            command = tagged(start(question), routed.ROUTES[who])
            alternate = self.apply(question, who, command, writer, when, "ModelStarted")
            moved, other = self.walk(alternate, at=21728)
            self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        for log in ([], full[-1]):
            cuts = (*full[:-1], log)
            rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
            cases.append((rows, verdict))
            for view, rebuilt in controls:
                cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
            for alias in ("DestinationSend59", "DestinationAt60", "DestinationAfter60", "DestinationAfter61"):
                cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart61" else r for r in rows], None))
