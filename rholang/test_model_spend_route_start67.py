"""First runner read after Start 67, without any receipt or saved client request."""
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
               model_spend_route as routed, model_spend_route_result as result, model_spend_route_start67 as started,
               query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input67 import Input67Fixture, Reads as Original, evidence as input_evidence, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause66 import evidence as pause_evidence
from .test_model_spend_route_result65 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send65 import requests
from .test_model_spend_route_start57 import handler_rows
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


DESTINATION_LOGS = [*DESTINATIONS, "DestinationStart67"]


class Reads(Original):
    model = started.MODEL


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None, *, resume_at=22022):
    """Bind the first peek to submissions and logs unavailable to the replacement."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local66", 21970, prior, proof, logs,
                                   atom=atom, destination="DestinationStart67")
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [], resume_at=resume_at)
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    item = proof["grant"]
    pending = sum("pending_input" in proof[k] for k in (*KEYS, *OUTCOMES, "grant"))
    actions = {"command", "relay", "offer"} & item.keys()
    rows.extend([
        ("Key65", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome65"]["key"])),
        ("Claim67", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
        ("SpentOnly67", str(pending), str(int("heard" in proof)), str(int("asked" in proof)), str(len(actions))),
    ])
    rows.extend((name + "67", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    handler_rows(rows, atom, ref, handlers, arrival, number=67)
    return rows, (*verdict[:9], ("History66", *verdict[9:]), writer,
                  "Arrival" if arrival else "NoArrivalYet", ref.command[4][2], ref.step, ref.grant[0])


class Start67Fixture(Input67Fixture):
    model = started.MODEL
    pages = Reads
    recovery = staticmethod(started.recover)
    observed, later_at = 22027, 22048

    def outcomes67(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 22027, number=67, height=22022)
        claim = [*start(asked)[1:], "s67"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s67")[encoding]]
        held = self.apply(won, client, report, "report67", 22048, "ModelReported")
        late = self.apply(held, client, answer, "late67", 22048, "LateAnswer")
        noted = self.apply(won, client, answer, "note67", 22048, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send67", 22048, "Started")
        return won, ref, (held, late, noted, helper)

    def histories67(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper65(previous, client, encoding)
        handlers, row, *logs65 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery65(helper)[2:]:
            yield self.finish65(done)[1], commands, (*logs, logs65)

    def wide_grants67(self):
        for width, inputs, buffered, _, _, asked in self.wide_inputs67():
            writer = "28".zfill(width)
            ref = self.written(asked, "27".zfill(width), 22022, 22022)
            won = self.apply(asked, B, tagged(start(asked), routed.ROUTES[B]), writer, 22027, "ModelStarted")
            assignment = [A, 22026, [B, writer, 22027]]
            ref.request = model_encoding_worker.reconstruct(
                RUN, linked(["AwaitAnswer", ["Number", 67], ref.full]), assignment, ref.fields[3])
            yield width, inputs, buffered, asked, won, ref


class Start67Tests(Start67Fixture):
    def test_rendered_debit_question_and_private_pause(self):
        counts = self.check_rendered_start(67, 22027, 22000, self.pauses66(), self.after_pause66)
        self.assertEqual(counts, (4096, 2))

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(67)

    def test_timeouts_heads_and_fifteenth_request_capacity(self):
        for pause in self.examples66()[1:]:
            asked = self.after_pause66(pause, B)[1]
            won, ref, later = self.outcomes67(asked, B)
            self.check_request_capacity(won, ref, "grant")
            self.check_timeouts(won)
            for state in later:
                self.check_heads(won, state, head=30)

    def test_wide_grants_at_exact_request_capacity(self):
        counts = Counter()
        for width, inputs, buffered, _, won, ref in self.wide_grants67():
            counts[width, inputs, buffered] += 1
            self.check_request_capacity(won, ref, "grant")
            grant = self.walk(won)[1]["grant"]
            self.assertEqual(grant["key"], ["27".zfill(width), "28".zfill(width)])
            self.assertEqual(grant["event"], ("22" if buffered else "26").zfill(width))
        paths = product((140, 142), product((False, True), repeat=2), (False, True))
        self.assertEqual(counts, dict.fromkeys(paths, 4))

    def test_event_through_outcome_31(self):
        self.check_gaps(False)

    def test_resume_through_outcome_31(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Cover each surviving journal with each prior winner. A report,
        # late answer, Note or helper claim can land in any paging gap.
        earlier = {}
        for winner, previous in self.pauses64():
            earlier.setdefault((winner, previous[7][0][1]), previous)
        self.assertEqual(len(earlier), 22)
        schedules = replays = 0
        for previous, client, encoding in product(earlier.values(), (A, B), (0, 1)):
            helper = self.helper65(previous, client, encoding)[0]
            pause = self.finish65(self.delivery65(helper)[2 + buffered])[1]
            for winner in (A, B):
                asked = self.after_pause66(pause, winner)[1]
                won, _, changes = self.outcomes67(asked, winner, encoding)
                for later in changes:
                    self.assertEqual(self.view(later, ["RouteStart67"], 22048), [])
                count, runs = self.replay_gaps(won, changes, heads=(31,))
                schedules += count
                replays += runs
        self.assertEqual((schedules, replays), (14_784, 3696))

    def test_original_grant_survives_reused_reply_and_buffer69(self):
        for pause, client, encoding in product(self.examples66()[1:], (A, B), (0, 1)):
            asked = self.after_pause66(pause, client)[1]
            won, _, (report, late, noted, sent) = self.outcomes67(asked, client, encoding)
            offer = model_flat.pack(noted[2][1])
            held = self.apply(sent, "owner", ["Unknown", offer, "send67"], "held67", 22048, "Held")
            queued = self.apply(held, "agent", ["Buffer", "held67", "query-send"], "input69", 22048, "Buffered")
            self.assertEqual(queued[7][0][1], "input69")
            original, expected = self.walk(won)
            self.assertEqual(expected["grant"]["status"], "Unreported")
            for changes in ((report, late), (noted, sent, held, queued)):
                for gap in (1, 2, 3, 22 - len(changes)):
                    reads = Reads(won, self.observed)
                    writes = dict(enumerate(changes, gap))

                    def batch(commands):
                        index = len(reads.commands)
                        if index == 1:
                            reads.views[0].clear()
                        if index in writes:
                            reads.state, reads.height = writes[index], self.later_at
                        return reads(commands)

                    proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                    self.assertIs(reads.state, changes[-1])
                    commands = deepcopy(original.commands)
                    self.assertEqual(commands[3][:3], ["ReleaseHistory", "Continue", 30])
                    if gap < 3:
                        commands[3][2] = 31
                    self.assertEqual(reads.commands, commands)
                    self.assertEqual(proof.keys(), expected.keys())
                    for key in proof.keys() - set(KEYS):
                        self.assertEqual(proof[key], expected[key])
                    for key in KEYS:
                        self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 96):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i + 96]))
            self.assertEqual(counts, expected)

    def test_grant_and_hear_each_have_one_live_field(self):
        # A direct Event leaves the same eleven seals at Hear and Start.
        # Mix the later and earlier evidence, keeping just the actual
        # worker's phase at the seal. A second verdict is a failure.
        cases = []
        for helper, submissions, logs in self.submissions65():
            pause = self.finish65(self.delivery65(helper)[2])[1]
            for client in (A, B):
                heard, asked = self.after_pause66(pause, client)[:2]
                won, ref = self.reference_grant(asked, client, 22027, number=67, height=22022)
                handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
                reads, grant = self.walk(won)
                earlier = Reads(heard, 22027)
                live = Input67Fixture.recovery(RUN, earlier, [], capacity=CAPACITY)
                self.assertEqual(earlier.views[0][:-1], reads.views[0][:-1])
                before = input_evidence(submissions, False, None, [], earlier.views[0], live, logs, at=22027)
                after = evidence(submissions, False, ref, reads.views[0], grant, logs, handlers)
                for (rows, action), (other, _), required in (
                    (before, after, "Heard67"), (after, before, "Claim67"),
                ):
                    mixed = rows + [r for r in other if r not in rows and r[0] != "OutcomeOnly65"]
                    cases.append((mixed, action))
                    # Neither live read owns the private job at Pause 66.
                    extra = [("PendingAtRest66", "22027", "Empty"),
                             ("DestinationAfter66", *next(r[1:] for r in rows if r[0] in
                                   ("DestinationAfter67", "DestinationStart67")))]
                    cases.append((mixed + extra, action))
                    # Removing only the current fact leaves the other
                    # observation complete. It must not take over.
                    cases.append(([r for r in mixed if r[0] != required], None))
        self.check_sample(cases, dict(Delivered=64, withheld=32))

    def test_runner_only_and_replayed_ask_cannot_start_again(self):
        for pause in self.examples66()[1:]:
            heard, asked, won, held, noted = self.after_pause66(pause, B)
            original = deepcopy(won)
            for state in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(state, ["RouteStart67"], 22027), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart67"], "read", 22027),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart67"], 22026), [])
            self.assertEqual(self.view(won, ["RouteInput67"], 22027), [])
            replay = self.before_start(won, at=22027)
            self.assertEqual(replay, asked)
            for client in (A, B):
                command = tagged(start(replay), routed.ROUTES[client])
                self.assertEqual(self.apply(won, client, command, "again", 22028, "Ignored"), original)
            for state in self.outcomes67(asked, B)[2]:
                for client in (A, B):
                    repeat = tagged(start(asked), routed.ROUTES[client])
                    self.assertEqual(self.apply(state, client, repeat, "again", 22049, "Ignored"), state)
            reads, proof = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart67", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "grant", "prior_rest", "rest",
                                          *(f"rest{n}" for n in range(52, 67, 2))})
            if pause[2]:
                self.assertEqual(proof["rest66"]["job"], pause[2])
                self.assertEqual(proof["rest66"]["events"], won[7][1][:4])
                resume = ["Resume", proof["rest66"]["job"][1]]
                self.assertEqual(self.apply(won, "agent", resume, "repeat", 22028, "Ignored"), original)
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
            self.assertEqual(won, original)

    def test_preference_boundary_and_both_start_orders(self):
        for pause in self.examples66()[1:]:
            asked = self.after_pause66(pause, A)[1]
            commands = {who: tagged(start(asked), routed.ROUTES[who]) for who in (A, B)}
            through = asked[2][3]
            self.assertEqual(through, 22026)
            self.assertEqual(self.apply(asked, B, commands[B], "early", through, "Ignored"), asked)
            for at, winner, peer in ((through, A, B), (through + 1, A, B), (through + 1, B, A)):
                won, ref = self.reference_grant(asked, winner, at, number=67, height=22022)
                self.assertEqual(self.apply(won, peer, commands[peer], "late", at, "Ignored"), won)
                self.assertEqual(self.apply(won, peer, commands[winner], "wrong-route", at, "Ignored"), won)
                grant = self.walk(won, at=at)[1]["grant"]
                self.assertEqual((grant["client"], grant["started"], grant["spent"]), (winner, at, 1))
                self.assertEqual(grant["request_body"], ref.request["payload"].hex())

    def test_start_can_share_pause_height_but_ask_cannot_precede_it(self):
        _, direct, _ = self.examples66()
        heard = self.apply(direct, "agent", ["Event", ["Number", 67], direct[1][1], "query-send"],
                           "event67", 22000, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask67", 22000, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s67", 22000, "ModelStarted")
        self.assertEqual(self.walk(won, at=22000)[1]["grant"]["started"], 22000)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 22000))
        self.assertEqual(self.view(early, ["RouteStart67"], 22000), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart67"])
            reply["details"][1][-1][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=22000, edit=edit)

    def reject_first(self, state, wrong, *, recovery=started.recover):
        def substitute(command, reply):
            reply["details"][1] = wrong

        reads = Reads(state, 22027, substitute)
        with self.assertRaises(ValueError):
            recovery(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(len(reads.commands), 1)

    def test_input_and_grant_share_37_fields_but_cannot_replace_each_other(self):
        for previous in self.examples64()[1:]:
            for first, client in product((A, B), repeat=2):
                helper = self.helper65(previous, first)[0]
                for done in self.delivery65(helper)[2:]:
                    pause = self.finish65(done)[1]
                    heard, asked, won, *_ = self.after_pause66(pause, client)
                    grant = self.view(won, ["RouteStart67"], 22027)
                    self.assertEqual(len(grant), 38)
                    for state in (heard, asked):
                        prior = self.view(state, ["RouteInput67"], 22027)
                        self.assertEqual(prior[:-1], grant[:-1])
                        if state is asked:
                            self.assertEqual(prior[-1][2], grant[-1][2])
                        self.reject_first(won, prior)
                        self.reject_first(state, grant, recovery=Input67Fixture.recovery)

    def test_missing_private_records_or_a_different_live_index(self):
        extra = []
        for position, turn in ((27, 59), (28, 61), (29, 63), (30, 65)):
            extra.extend([(5, position), (5, "routes", position), (5, "sends", position - 1),
                          (9, position - 4), (8, (f"note{turn}", f"send{turn}"))])
        for pause in self.examples66()[1:]:
            _, opened, won, *_ = self.after_pause66(pause, B)
            self.check_missing_records(["RouteStart67"], won, extra=extra)
            for path, value in (
                ((2, 4, 1), "s65"), ((4, 1), ["ask63", "s63"]), ((4, 2, "s67"), ["Released"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), opened[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s65"), ((6,), opened[6]),
                ((5, "routes", 30, 0), "s67"), ((7, 1, 3, 1), "pause62"), ((7, 1, 5, 1), "ask63"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertNotEqual(changed, won)
                    self.assertEqual(self.view(changed, ["RouteStart67"], 22027), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 22026
            self.assertEqual(self.view(early, ["RouteStart67"], 22027), [])

    def test_splicing_a_different_input_stops_before_paging(self):
        event, resume = (self.after_pause66(pause, A)[2] for pause in self.examples66()[1:])
        a, b = (self.view(state, ["RouteStart67"], 22027) for state in (event, resume))
        self.assertEqual(a[:2], b[:2])
        for state, original, other in ((event, a, b), (resume, b, a)):
            for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteReservation"], 22027),
                          [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                self.reject_first(state, wrong)

    def test_worker_checks_all_overlaps_grant_and_surviving_writers(self):
        won = self.after_pause66(self.examples66()[2], B)[2]
        view = self.view(won, ["RouteStart67"], 22027)
        lost = [(3,), (36, 2, 1), (36, 2, 2), (36, 3)]
        for offset in range(4, 36, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for path, value in (
            ((0, 1, 0), 22026), ((0, 1, 2), 31), ((36, 0, 1, 2), 22),
            *(((i, 1, 2), 29 - i // 4) for i in range(1, 36) if i % 4 < 2),
            *(((i, 0, 0, 3), "other") for i in range(1, 34, 4)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event67"), ((2, 2, 1, 2), 22028), ((2, 2, 3, 1), "pause64"),
            ((37, 0, 1, 1), 65), ((37, 0, 2), "event67"), ((37, 0, 4, 2), "East1"), ((37, 0, 6), 22026),
            ((37, 1, 0), "Held"), ((37, 1, 1), 22026), ((37, 1, 2), 31), ((37, 1, 3, 1), "s63"),
            ((37, 1, 4, 1), True), ((37, 1, 4, 2), 3), ((37, 1, 4, 3, 0), "ask65"), ((37, 1, 4, 4), ["prior"]),
            ((37, 1, 5, 0, 2), []), ((37, 1, 5, 0, 2, 0), A), ((37, 1, 5, 0, 1), 22027),
            ((37, 1, 5, 2, 1, 1), 65), ((37, 1, 5, 2, 2, 3, 1, 1), 26),
            ((37, 1, 5, 2, 2, 3, 1, 3), "pause64"), ((37, 1, 5, 2, 2, 2, 1), "resume67"),
            ((37, 2), []), ((37, 2, 0, 0), "held63"), *(((37, 2, 1, i, 1), "other") for i in range(4)),
            ((37, 2, 1, 3, 2), 22001), ((37, 2, 1, 4, 2), True), ((37, 2, 1, 4, 2), 22023),
            ((37, 2, 1, 5, 1), "ask65"), ((37, 2, 1, 5, 2), 22021),
            *(((37, 2, 1, 4, 1), name) for name in ("", "s67", "local66", "input67", "send47", "peek-22027")),
        ):
            changed = deepcopy(view)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                before = view
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                self.reject_first(won, changed)

        for reused in ("owner65", "resume67", "peek-22027", "s65"):
            changed = deepcopy(view)
            saved, claim, _ = changed[-1]
            saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused
            self.reject_first(won, changed)

    def test_start_and_resume_must_also_be_distinct_from_later_page_writers(self):
        won = self.after_pause66(self.examples66()[2], B)[2]
        # These IDs are absent from the first peek. The complete walk
        # includes the old Start at 40 and the next 21 runner deploys.
        for field, writer in product(("Start", "Resume"), ("s40", *(f"peek-{at}" for at in range(22028, 22049)))):
            def edit(command, reply):
                if command == ["RouteStart67"]:
                    saved, claim, trail = reply["details"][1][-1]
                    if field == "Start":
                        saved[0] = claim[4][3][1] = claim[5][0][2][1] = writer
                    else:
                        trail[1][4][1] = writer

            reads = Reads(won, 22027, edit)
            with self.subTest(field=field, writer=writer):
                with self.assertRaises(ValueError):
                    self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.assertGreater(len(reads.commands), 1)

    def test_submitted_resume_step_and_start_against_fifteen_requests(self):
        cases = []
        for helper, commands, full in self.submissions65():
            pause = self.finish65(self.delivery65(helper)[-1])[1]
            for client in (A, B):
                self.check_submissions(cases, pause, commands, full, client)
        self.assertEqual(len(cases), 32 * 13)
        self.check_sample(cases, dict(Delivered=16, NoArrival=16, withheld=384))

    def check_submissions(self, cases, pause, commands, full, client):
        heard, asked = self.after_pause66(pause, client)[:2]
        won, ref = self.reference_grant(asked, client, 22027, number=67, height=22022)
        reads, proof = self.walk(won, at=22028)
        self.assertEqual(proof["outcome65"]["buffer"], ["Unknown"])
        self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume67", 22022])
        handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        controls = []
        # A new Buffer displaced the earlier writers. Substitute only the
        # Resume in the observation, keeping all request bytes unchanged.
        for field, value in ((1, "local64"), (1, "resume65"), (1, "other67"), (2, 22021)):
            changed = deepcopy(won)
            changed[7][1][4][field] = value
            moved, other = self.walk(changed, at=22028)
            self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
            self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        step = self.apply(heard, "agent", ["Step"], "other67", 22022, "Ask")
        peer = B if client == A else A
        for question, who, writer, when in (
            (step, client, "s67", 22027), (asked, client, "other67", 22027),
            (asked, peer, "s67", 22027), (asked, client, "s67", 22028),
        ):
            command = tagged(start(question), routed.ROUTES[who])
            alternate = self.apply(question, who, command, writer, when, "ModelStarted")
            moved, other = self.walk(alternate, at=22028)
            self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        for log in ([], full[-1]):
            cuts = (*full[:-1], log)
            rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
            cases.append((rows, verdict))
            for view, rebuilt in controls:
                cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
            for alias in ("DestinationSend65", "DestinationAt66", "DestinationAfter66", "DestinationAfter67"):
                cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart67" else r for r in rows], None))

    def test_delayed_observation_cannot_revive_private_jobs_or_dispatch(self):
        cases = []
        for helper, commands, logs in self.submissions65():
            pause = self.finish65(self.delivery65(helper)[-1])[1]
            heard = self.apply(pause, "agent", ["Resume", pause[2][1]], "resume67", 22021, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask67", 22022, "Ask")
            for client in (A, B):
                won, ref = self.reference_grant(asked, client, 22027, number=67, height=22022)
                reads, proof = self.walk(won, at=22031)
                self.assertEqual((proof["grant"]["started"], proof["grant"]["observed"]), (22027, 22031))
                handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}

                def compare(worker, resume_at=22021):
                    return evidence(commands, True, ref, reads.views[0], worker, logs, handlers, resume_at=resume_at)

                cases.append(compare(proof))
                for key, job in (("outcome65", pause[2][1]), ("outcome63", []), ("grant", [])):
                    changed = {**proof, key: dict(proof[key], pending_input=job)}
                    cases.append((compare(changed)[0], None))
                for field in ("heard", "asked"):
                    cases.append((compare({**proof, field: {}})[0], None))
                for field in ("command", "offer", "relay"):
                    changed = dict(proof, grant={**proof["grant"], field: ref.command})
                    cases.append((compare(changed)[0], None))
                cases.append((compare(proof, resume_at=22031)[0], None))
        self.assertEqual(len(cases), 160)
        self.check_sample(cases, dict(Delivered=16, withheld=144))

    def test_first_read_of_outcome_31_needs_the_eleven_seals(self):
        # A private replay can explain the grant. Only RouteObservation
        # supplies the actual phase until a combined outcome peek exists.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=66)
            return [*view[-1], view[:-1]] if view else view

        def project(state):
            return model_flat.pack(self.model.route_result(state, RUN, 22048, "other", A, winner=prior))

        checked = caught = 0
        for client, pause in self.pauses66():
            asked = self.after_pause66(pause, client)[1]
            won, _, phases = self.outcomes67(asked, client)
            expected = self.view(won, ["RouteStart67"], 22048)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 22048)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[-1][0], expected[-1][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:37])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 22048), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual((checked, caught), (16_384, 8))

    def test_outcome_31_against_the_predecessor_saved_at_start(self):
        for previous in self.examples64()[1:]:
            helper = self.helper65(previous, B)[0]
            for done in self.delivery65(helper)[2:]:
                pause = self.finish65(done)[1]
                for client in (A, B):
                    asked = self.after_pause66(pause, client)[1]
                    won, _, states = self.outcomes67(asked, client)
                    proof = self.walk(won)[1]
                    for state in states:
                        phase, saved, outcome, _ = self.view(state, ["RouteObservation"], 22048)[5:]

                        def check(view, position):
                            return result.checked_outcome(RUN, "read", 22048, phase, saved, view,
                                                          proof["outcome65"], [], position=position)[0]

                        item = check(outcome, 31)
                        self.assertEqual((item["key"], item["head"]), (proof["grant"]["key"], 31))
                        if phase != "Held":
                            continue
                        _, _, head, link, entry = outcome[3]
                        self.assertEqual((head, link, entry[1][1][2][2][3][1][1]), (31, ["ask65", "s65"], 27))
                        # 67 = position + page + 9 holds at three pairs.
                        for wrong, page in ((29, 29), (30, 28)):
                            altered = deepcopy(outcome)
                            altered[3][2] = wrong
                            altered[3][4][1][1][2][2][3][1][1] = page
                            self.assertEqual(spend.first_report(RUN, "read", 22048, wrong, link, altered[3][4]),
                                             [wrong, "ask67", "s67"])
                            for position in (31, wrong):
                                with self.assertRaises(ValueError):
                                    check(altered, position)

    def test_nine_logs_and_both_handlers(self):
        # Exercise every arrival mask in the engine. Split the masks
        # across eight histories, preserving both outcomes for send65
        # in each. The larger offline comparison crosses all 512 masks.
        cases, paths = [], Counter()
        for code, (helper, commands, full) in enumerate(self.submissions65()):
            logs = [([], log) for log in full]
            for done, client in product(self.delivery65(helper)[2:], (A, B)):
                pause = self.finish65(done)[1]
                for rows, verdict, _ in self.compare_grant(pause, commands, logs, client):
                    if verdict is None:
                        cases.append((rows, None))
                        continue
                    # The newest destination occupies the low bit.
                    mask = sum(1 << i for i, v in enumerate(verdict[:9]) if v == "Delivered")
                    if (mask >> 1) % 8 == code:
                        paths[verdict[:9], verdict[10], verdict[11], verdict[12]] += 1
                        cases.append((rows, verdict))
                    if mask == 0:
                        for name in (*DESTINATION_LOGS, "Key65", "Claim67", "SpentOnly67", "OutcomeOnly65"):
                            cases.append(([r for r in rows if r[0] != name], None))
        self.assertEqual((len(paths), set(paths.values())), (512 * 8, {1}))
        self.check_sample(cases, dict(Delivered=2048, NoArrival=2048, withheld=64 * 13 + 32 * 5))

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
            # Keep every prior journal and both encodings. Rotate the
            # intermediate winners with the fixed pair and client 65.
            if (args[0][0][0][2].client, args[0][0][2].client, args[0][2].client, args[2].client) != (
                    client, client53, client55, B if client == A else A):
                return
            for pause, prior, records in self.histories67(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.compare_grant(pause, prior, records, current, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Eleven journals, two prior routes, two inputs,
            # two winners and two observations of the winning handler.
            # After byte comparison both encodings have the same facts.
            distinct = 11 * 2 * 2 * 2 * 2
            self.assertEqual(counts, dict(Delivered=256 * distinct, NoArrival=256 * distinct,
                                          withheld=mutations + 45 * 48 + 5 * 88))

        def key(verdict):
            return (*verdict[:9], verdict[-5], verdict[-4])

        outcomes, layouts, withheld = self.compare_at65(client53, client55, scenarios, key, verify)
        paths = product(*[("Delivered", "NoArrival")] * 9, ("event67", "resume67"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(paths, 88))
        # Buffer 67 displaces every earlier journal. Check all premises,
        # individual arguments, swaps and doubled logs for each layout.
        self.assertEqual(layouts, 12 * 2 * 2)
        self.assertEqual(withheld, mutations + 45 * layouts + 5 * 176)

    def compare_grant(self, pause, commands, logs, client, seen=None):
        script = commands
        for _ in OUTCOMES:
            script = script[0]
        buffered = bool(pause[2])
        asked = self.after_pause66(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 22027, number=67, height=22022)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart67"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 30, [20, "ask45", "s45"]])
        self.assertEqual(view[:37], self.view(pause, ["RoutePause66"], 22027))
        self.assertEqual(view[37], self.view(won, ["RouteGrant"], 22027)[:3])
        self.assertEqual((view[37][0], view[37][1][5]), (ref.grant, ref.live))
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        previous = requests(commands[0], commands[2])
        for key, original in zip((*OUTCOMES, "grant"), (*previous, ref), strict=True):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (30, 67, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertEqual((grant["previous"], grant["key"]), (["ask65", "s65"], ["ask67", "s67"]))
        self.assertTrue({"report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        blank, full = zip(*logs, strict=True)
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s67")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                self.assertNotIn("PendingAtRest66", {r[0] for r in rows})
                self.assertEqual((len(complete[1]), complete[1][9][0], len(complete[1][9])), (15, "History66", 52))
                layout = tuple(r[0] for r in rows), client
                challenge = seen is not None and layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=22027)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                cuts = self.destination_logs(make, complete, full, blank, DESTINATION_LOGS, challenge=challenge)
                for i, case in enumerate(cuts):
                    yield *case, challenge and i == 0
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("67") else r for r in rows], None, False
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None, False
            for dest in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler67", dest) else r for r in rows], None, False
