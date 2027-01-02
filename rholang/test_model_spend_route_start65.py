"""First runner read after Start 65, without any receipt or saved client request."""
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
               model_spend_route as routed, model_spend_route_result as result, model_spend_route_start65 as started,
               query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input65 import Input65Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause64 import evidence as pause_evidence
from .test_model_spend_route_result63 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send63 import requests
from .test_model_spend_route_start57 import handler_rows
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None, *, resume_at=21922):
    """Bind the first peek to submissions and logs unavailable to the replacement."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local64", 21870, prior, proof, logs,
                                   atom=atom, destination="DestinationStart65")
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [], resume_at=resume_at)
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    item = proof["grant"]
    pending = sum("pending_input" in proof[k] for k in (*KEYS, *OUTCOMES, "grant"))
    actions = {"command", "relay", "offer"} & item.keys()
    rows.extend([
        ("Key63", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome63"]["key"])),
        ("Claim65", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
        ("SpentOnly65", str(pending), str(int("heard" in proof)), str(int("asked" in proof)), str(len(actions))),
    ])
    rows.extend((name + "65", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    handler_rows(rows, atom, ref, handlers, arrival, number=65)
    return rows, (*verdict, writer, "Arrival" if arrival else "NoArrivalYet", ref.command[4][2], ref.step, ref.grant[0])


class Start65Fixture(Input65Fixture):
    model = started.MODEL
    pages = Reads
    recovery = staticmethod(started.recover)
    observed, later_at = 21927, 21948

    def outcomes65(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21927, number=65, height=21922)
        claim = [*start(asked)[1:], "s65"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s65")[encoding]]
        held = self.apply(won, client, report, "report65", 21948, "ModelReported")
        late = self.apply(held, client, answer, "late65", 21948, "LateAnswer")
        noted = self.apply(won, client, answer, "note65", 21948, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send65", 21948, "Started")
        return won, ref, (held, late, noted, helper)

    def histories65(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper63(previous, client, encoding)
        handlers, row, *logs63 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery63(helper)[2:]:
            yield self.finish63(done)[1], commands, (*logs, logs63)

    def wide_grants65(self):
        for width, resumed, buffered, _, _, asked in self.wide_inputs65():
            writer = "16".zfill(width)
            ref = self.written(asked, "15".zfill(width), 21922, 21922)
            won = self.apply(asked, B, tagged(start(asked), routed.ROUTES[B]), writer, 21927, "ModelStarted")
            assignment = [A, 21926, [B, writer, 21927]]
            ref.request = model_encoding_worker.reconstruct(
                RUN, linked(["AwaitAnswer", ["Number", 65], ref.full]), assignment, ref.fields[3])
            yield width, resumed, buffered, asked, won, ref


class Start65Tests(Start65Fixture):
    def test_event_through_outcome_30_after_east(self):
        self.check_gaps(A, False)

    def test_event_through_outcome_30_after_west(self):
        self.check_gaps(B, False)

    def test_resume_through_outcome_30_after_east(self):
        self.check_gaps(A, True)

    def test_resume_through_outcome_30_after_west(self):
        self.check_gaps(B, True)

    def check_gaps(self, previous, buffered):
        schedules = replays = 0
        for client, pause in self.pauses64():
            if client != previous or bool(pause[2]) != buffered:
                continue
            # Both clients can win after preference expires. Vary the
            # current winner independently of the route in the seal.
            for winner in (A, B):
                asked = self.after_pause64(pause, winner)[1]
                won, _, changes = self.outcomes65(asked, winner)
                for later in changes:
                    self.assertEqual(self.view(later, ["RouteStart65"], 21948), [])
                count, runs = self.replay_gaps(won, changes, heads=(30,))
                schedules += count
                replays += runs
        self.assertEqual((schedules, replays), (86_016, 21_504))

    def test_rendered_debit_question_and_private_pause(self):
        counts = self.check_rendered_start(65, 21927, 21900, self.pauses64(), self.after_pause64)
        self.assertEqual(counts, (2048, 2))

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(65)

    def test_timeouts_heads_and_fourteenth_request_capacity(self):
        for pause in self.examples64()[1:]:
            asked = self.after_pause64(pause, B)[1]
            won, ref, later = self.outcomes65(asked, B)
            self.check_request_capacity(won, ref, "grant")
            self.check_timeouts(won)
            for state in later:
                self.check_heads(won, state, head=29)

    def test_wide_grants_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, buffered, _, won, ref in self.wide_grants65():
            counts[width, resumed, buffered] += 1
            self.check_request_capacity(won, ref, "grant")
            grant = self.walk(won)[1]["grant"]
            self.assertEqual(grant["key"], ["15".zfill(width), "16".zfill(width)])
            self.assertEqual(grant["event"], ("10" if buffered else "14").zfill(width))
        self.assertEqual(counts, dict.fromkeys(product((140, 142), (False, True), (False, True)), 2))

    def test_east55_after_east53(self):
        self.compare_histories(A, A)

    def test_east55_after_west53(self):
        self.compare_histories(B, A)

    def test_west55_after_east53(self):
        self.compare_histories(A, B)

    def test_west55_after_west53(self):
        self.compare_histories(B, B)

    def compare_histories(self, client53, client55):
        mutations = 0

        def scenarios(previous, args, logs, client, encoding, seen):
            nonlocal mutations
            for pause, prior, records in self.histories65(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.compare_grant(pause, prior, records, current, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Ten prior journals, sixteen earlier routes, two inputs,
            # two winners and two observations of the winning handler.
            # After byte comparison both encodings have the same facts.
            distinct = 10 * 16 * 2 * 2 * 2
            self.assertEqual(counts, dict(Delivered=128 * distinct, NoArrival=128 * distinct,
                                          withheld=mutations + 36 * 44 + 5 * 640))

        def key(verdict):
            return (*verdict[:8], verdict[-5], verdict[-4])

        outcomes, layouts, withheld = self.compare_at63(client53, client55, scenarios, key, verify)
        paths = product(*[("Delivered", "NoArrival")] * 8, ("event65", "resume65"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(paths, 640))
        # Buffer 65 displaces every earlier journal. Check all premises,
        # individual arguments, swaps and doubled logs for each layout.
        self.assertEqual(layouts, 11 * 2 * 2)
        self.assertEqual(withheld, mutations + 36 * layouts + 5 * 1280)

    def compare_grant(self, pause, commands, logs, client, seen):
        script = commands
        for _ in OUTCOMES:
            script = script[0]
        buffered = bool(pause[2])
        asked = self.after_pause64(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21927, number=65, height=21922)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart65"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 29, [20, "ask45", "s45"]])
        self.assertEqual(view[:33], self.view(pause, ["RoutePause64"], 21927))
        self.assertEqual(view[33], self.view(won, ["RouteGrant"], 21927)[:3])
        self.assertEqual((view[33][0], view[33][1][5]), (ref.grant, ref.live))
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        previous = requests(commands[0], commands[2])
        for key, original in zip((*OUTCOMES, "grant"), (*previous, ref), strict=True):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (29, 65, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertEqual((grant["previous"], grant["key"]), (["ask63", "s63"], ["ask65", "s65"]))
        self.assertTrue({"report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        blank, full = zip(*logs, strict=True)
        names = [*DESTINATIONS, "DestinationStart65"]
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s65")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                self.assertNotIn("PendingAtRest64", {r[0] for r in rows})
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=21927)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                for i, case in enumerate(self.destination_logs(make, complete, full, blank, names, challenge=challenge)):
                    yield *case, challenge and i == 0
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("65") else r for r in rows], None, False
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None, False
            for dest in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler65", dest) else r for r in rows], None, False

    def test_runner_only_and_replayed_ask_cannot_start_again(self):
        for pause in self.examples64()[1:]:
            heard, asked, won, held, noted = self.after_pause64(pause, B)
            original = deepcopy(won)
            for state in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(state, ["RouteStart65"], 21927), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart65"], "read", 21927),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart65"], 21926), [])
            self.assertEqual(self.view(won, ["RouteInput65"], 21927), [])
            replay = self.before_start(won, at=21927)
            self.assertEqual(replay, asked)
            for client in (A, B):
                command = tagged(start(replay), routed.ROUTES[client])
                self.assertEqual(self.apply(won, client, command, "again", 21928, "Ignored"), original)
            reads, proof = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart65", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "grant", "prior_rest", "rest",
                                          "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64"})
            if pause[2]:
                self.assertEqual(proof["rest64"]["job"], pause[2])
                self.assertEqual(proof["rest64"]["events"], won[7][1][:4])
                resume = ["Resume", proof["rest64"]["job"][1]]
                self.assertEqual(self.apply(won, "agent", resume, "repeat", 21928, "Ignored"), original)
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
            self.assertEqual(won, original)

    def test_preference_boundary_and_both_start_orders(self):
        for pause in self.examples64()[1:]:
            asked = self.after_pause64(pause, A)[1]
            commands = {who: tagged(start(asked), routed.ROUTES[who]) for who in (A, B)}
            through = asked[2][3]
            self.assertEqual(through, 21926)
            self.assertEqual(self.apply(asked, B, commands[B], "early", through, "Ignored"), asked)
            for at, winner, peer in ((through, A, B), (through + 1, A, B), (through + 1, B, A)):
                won, ref = self.reference_grant(asked, winner, at, number=65, height=21922)
                self.assertEqual(self.apply(won, peer, commands[peer], "late", at, "Ignored"), won)
                self.assertEqual(self.apply(won, peer, commands[winner], "wrong-route", at, "Ignored"), won)
                grant = self.walk(won, at=at)[1]["grant"]
                self.assertEqual((grant["client"], grant["started"], grant["spent"]), (winner, at, 1))
                self.assertEqual(grant["request_body"], ref.request["payload"].hex())

    def test_start_can_share_pause_height_but_ask_cannot_precede_it(self):
        _, direct, _ = self.examples64()
        heard = self.apply(direct, "agent", ["Event", ["Number", 65], direct[1][1], "query-send"],
                           "event65", 21900, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask65", 21900, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s65", 21900, "ModelStarted")
        self.assertEqual(self.walk(won, at=21900)[1]["grant"]["started"], 21900)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21900))
        self.assertEqual(self.view(early, ["RouteStart65"], 21900), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart65"])
            reply["details"][1][-1][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21900, edit=edit)

    def reject_first(self, state, wrong, *, recovery=started.recover):
        def substitute(command, reply):
            reply["details"][1] = wrong

        reads = Reads(state, 21927, substitute)
        with self.assertRaises(ValueError):
            recovery(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(len(reads.commands), 1)

    def test_input_and_grant_share_33_fields_but_cannot_replace_each_other(self):
        for previous in self.examples62()[1:]:
            for first, client in product((A, B), repeat=2):
                helper = self.helper63(previous, first)[0]
                for done in self.delivery63(helper)[2:]:
                    pause = self.finish63(done)[1]
                    heard, asked, won, *_ = self.after_pause64(pause, client)
                    grant = self.view(won, ["RouteStart65"], 21927)
                    self.assertEqual(len(grant), 34)
                    for state in (heard, asked):
                        prior = self.view(state, ["RouteInput65"], 21927)
                        self.assertEqual(prior[:-1], grant[:-1])
                        if state is asked:
                            self.assertEqual(prior[-1][2], grant[-1][2])
                        self.reject_first(won, prior)
                        self.reject_first(state, grant, recovery=Input65Fixture.recovery)

    def test_missing_private_records_or_a_different_live_index(self):
        extra = []
        for position, turn in ((27, 59), (28, 61), (29, 63)):
            extra.extend([(5, position), (5, "routes", position), (5, "sends", position - 1),
                          (9, position - 4), (8, (f"note{turn}", f"send{turn}"))])
        for pause in self.examples64()[1:]:
            _, opened, won, *_ = self.after_pause64(pause, B)
            self.check_missing_records(["RouteStart65"], won, extra=extra)
            for path, value in (
                ((2, 4, 1), "s63"), ((4, 1), ["ask61", "s61"]), ((4, 2, "s65"), ["Released"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), opened[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s63"), ((6,), opened[6]),
                ((5, "routes", 29, 0), "s65"), ((7, 1, 3, 1), "pause60"), ((7, 1, 5, 1), "ask61"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertNotEqual(changed, won)
                    self.assertEqual(self.view(changed, ["RouteStart65"], 21927), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21926
            self.assertEqual(self.view(early, ["RouteStart65"], 21927), [])

    def test_splicing_a_different_input_stops_before_paging(self):
        event, resume = (self.after_pause64(pause, A)[2] for pause in self.examples64()[1:])
        a, b = (self.view(state, ["RouteStart65"], 21927) for state in (event, resume))
        self.assertEqual(a[:2], b[:2])
        for state, original, other in ((event, a, b), (resume, b, a)):
            for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteReservation"], 21927),
                          [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                self.reject_first(state, wrong)

    def test_worker_checks_all_overlaps_grant_and_surviving_writers(self):
        won = self.after_pause64(self.examples64()[2], B)[2]
        view = self.view(won, ["RouteStart65"], 21927)
        lost = [(3,), (32, 2, 1), (32, 2, 2), (32, 3)]
        for offset in range(4, 32, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for path, value in (
            ((0, 1, 0), 21926), ((0, 1, 2), 30), ((32, 0, 1, 2), 22),
            *(((i, 1, 2), 28 - i // 4) for i in range(1, 32) if i % 4 < 2),
            *(((i, 0, 0, 3), "other") for i in range(1, 30, 4)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event65"), ((2, 2, 1, 2), 21928), ((2, 2, 3, 1), "pause62"),
            ((33, 0, 1, 1), 63), ((33, 0, 2), "event65"), ((33, 0, 4, 2), "East1"), ((33, 0, 6), 21926),
            ((33, 1, 0), "Held"), ((33, 1, 1), 21926), ((33, 1, 2), 30), ((33, 1, 3, 1), "s61"),
            ((33, 1, 4, 1), True), ((33, 1, 4, 2), 3), ((33, 1, 4, 3, 0), "ask63"), ((33, 1, 4, 4), ["prior"]),
            ((33, 1, 5, 0, 2), []), ((33, 1, 5, 0, 2, 0), A), ((33, 1, 5, 0, 1), 21927),
            ((33, 1, 5, 2, 1, 1), 63), ((33, 1, 5, 2, 2, 3, 1, 1), 25),
            ((33, 1, 5, 2, 2, 3, 1, 3), "pause62"), ((33, 1, 5, 2, 2, 2, 1), "resume65"),
            ((33, 2), []), ((33, 2, 0, 0), "held61"), *(((33, 2, 1, i, 1), "other") for i in range(4)),
            ((33, 2, 1, 3, 2), 21901), ((33, 2, 1, 4, 2), True), ((33, 2, 1, 4, 2), 21923),
            ((33, 2, 1, 5, 1), "ask63"), ((33, 2, 1, 5, 2), 21921),
            *(((33, 2, 1, 4, 1), name) for name in ("", "s65", "local64", "input65", "send47", "peek-21927")),
        ):
            changed = deepcopy(view)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                before = view
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                self.reject_first(won, changed)

        for reused in ("owner63", "resume65", "peek-21927", "s63"):
            changed = deepcopy(view)
            saved, claim, _ = changed[-1]
            saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused
            self.reject_first(won, changed)

    def test_start_and_resume_must_also_be_distinct_from_later_page_writers(self):
        won = self.after_pause64(self.examples64()[2], B)[2]
        # These IDs are absent from the first peek. The complete walk
        # includes the old Start at 40 and the next 21 runner deploys.
        for field, writer in product(("Start", "Resume"), ("s40", *(f"peek-{at}" for at in range(21928, 21949)))):
            def edit(command, reply):
                if command == ["RouteStart65"]:
                    saved, claim, trail = reply["details"][1][-1]
                    if field == "Start":
                        saved[0] = claim[4][3][1] = claim[5][0][2][1] = writer
                    else:
                        trail[1][4][1] = writer

            reads = Reads(won, 21927, edit)
            with self.subTest(field=field, writer=writer):
                with self.assertRaises(ValueError):
                    self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.assertGreater(len(reads.commands), 1)

    def test_submitted_resume_step_and_start_against_fourteen_requests(self):
        cases = []
        for helper, commands, full in self.submissions63():
            pause = self.finish63(self.delivery63(helper)[-1])[1]
            for client in (A, B):
                self.check_submissions(cases, pause, commands, full, client)
        self.assertEqual(len(cases), 32 * 13)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, NoArrival=16, withheld=384))

    def check_submissions(self, cases, pause, commands, full, client):
        heard, asked = self.after_pause64(pause, client)[:2]
        won, ref = self.reference_grant(asked, client, 21927, number=65, height=21922)
        reads, proof = self.walk(won, at=21928)
        self.assertEqual(proof["outcome63"]["buffer"], ["Unknown"])
        self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume65", 21922])
        handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        controls = []
        # A new Buffer displaced the earlier writers. Substitute only the
        # Resume in the observation, keeping all request bytes unchanged.
        for field, value in ((1, "local62"), (1, "resume63"), (1, "other65"), (2, 21921)):
            changed = deepcopy(won)
            changed[7][1][4][field] = value
            moved, other = self.walk(changed, at=21928)
            self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
            self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        step = self.apply(heard, "agent", ["Step"], "other65", 21922, "Ask")
        peer = B if client == A else A
        for question, who, writer, when in (
            (step, client, "s65", 21927), (asked, client, "other65", 21927),
            (asked, peer, "s65", 21927), (asked, client, "s65", 21928),
        ):
            command = tagged(start(question), routed.ROUTES[who])
            alternate = self.apply(question, who, command, writer, when, "ModelStarted")
            moved, other = self.walk(alternate, at=21928)
            self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        for log in ([], full[-1]):
            cuts = (*full[:-1], log)
            rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
            cases.append((rows, verdict))
            for view, rebuilt in controls:
                cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
            for alias in ("DestinationSend63", "DestinationAt64", "DestinationAfter64", "DestinationAfter65"):
                cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart65" else r for r in rows], None))

    def test_delayed_observation_cannot_revive_private_jobs_or_dispatch(self):
        cases = []
        for helper, commands, logs in self.submissions63():
            pause = self.finish63(self.delivery63(helper)[-1])[1]
            heard = self.apply(pause, "agent", ["Resume", pause[2][1]], "resume65", 21921, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask65", 21922, "Ask")
            for client in (A, B):
                won, ref = self.reference_grant(asked, client, 21927, number=65, height=21922)
                reads, proof = self.walk(won, at=21931)
                self.assertEqual((proof["grant"]["started"], proof["grant"]["observed"]), (21927, 21931))
                handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}

                def compare(worker, resume_at=21921):
                    return evidence(commands, True, ref, reads.views[0], worker, logs, handlers, resume_at=resume_at)

                cases.append(compare(proof))
                for key, job in (("outcome63", pause[2][1]), ("outcome61", []), ("grant", [])):
                    changed = {**proof, key: dict(proof[key], pending_input=job)}
                    cases.append((compare(changed)[0], None))
                for field in ("heard", "asked"):
                    cases.append((compare({**proof, field: {}})[0], None))
                for field in ("command", "offer", "relay"):
                    changed = dict(proof, grant={**proof["grant"], field: ref.command})
                    cases.append((compare(changed)[0], None))
                cases.append((compare(proof, resume_at=21931)[0], None))
        self.assertEqual(len(cases), 160)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=144))

    def test_first_read_of_outcome_30_needs_the_ten_seals(self):
        # A private replay can explain the grant. Only RouteObservation
        # supplies the actual phase until a combined outcome peek exists.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=64)
            return [*view[-1], view[:-1]] if view else view

        def project(state):
            return model_flat.pack(self.model.route_result(state, RUN, 21948, "other", A, winner=prior))

        checked = caught = 0
        for client, pause in self.pauses64():
            asked = self.after_pause64(pause, client)[1]
            won, _, phases = self.outcomes65(asked, client)
            expected = self.view(won, ["RouteStart65"], 21948)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21948)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[-1][0], expected[-1][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:33])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21948), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual((checked, caught), (8192, 8))

    def test_outcome_30_against_the_predecessor_saved_at_start(self):
        for previous in self.examples62()[1:]:
            helper = self.helper63(previous, B)[0]
            for done in self.delivery63(helper)[2:]:
                pause = self.finish63(done)[1]
                for client in (A, B):
                    asked = self.after_pause64(pause, client)[1]
                    won, _, states = self.outcomes65(asked, client)
                    proof = self.walk(won)[1]
                    for state in states:
                        phase, saved, outcome, _ = self.view(state, ["RouteObservation"], 21948)[5:]

                        def check(view, position):
                            return result.checked_outcome(RUN, "read", 21948, phase, saved, view,
                                                          proof["outcome63"], [], position=position)[0]

                        item = check(outcome, 30)
                        self.assertEqual((item["key"], item["head"]), (proof["grant"]["key"], 30))
                        if phase != "Held":
                            continue
                        _, _, head, link, entry = outcome[3]
                        self.assertEqual((head, link, entry[1][1][2][2][3][1][1]), (30, ["ask63", "s63"], 26))
                        # 65 = position + page + 9 holds at three pairs.
                        for wrong, page in ((28, 28), (29, 27)):
                            altered = deepcopy(outcome)
                            altered[3][2] = wrong
                            altered[3][4][1][1][2][2][3][1][1] = page
                            self.assertEqual(spend.first_report(RUN, "read", 21948, wrong, link, altered[3][4]),
                                             [wrong, "ask65", "s65"])
                            for position in (30, wrong):
                                with self.assertRaises(ValueError):
                                    check(altered, position)
