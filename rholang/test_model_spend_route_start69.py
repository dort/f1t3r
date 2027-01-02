"""First runner read after Start 69, without any receipt or saved client request."""
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_route_actions import check_actions
from . import (helpers, model_body, model_encoding_worker, model_flat, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_result as result, model_spend_route_start69 as started,
               query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input69 import Input69Fixture, Reads as Original, evidence as input_evidence, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause68 import evidence as pause_evidence
from .test_model_spend_route_result67 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send67 import requests
from .test_model_spend_route_start57 import handler_rows
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


DESTINATION_LOGS = [*DESTINATIONS, "DestinationStart69"]


class Reads(Original):
    model = started.MODEL


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None, *, resume_at=22122, atom=None):
    """Bind the first peek to submissions and logs unavailable to the replacement."""
    atom = atom or atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local68", 22070, prior, proof, logs,
                                   atom=atom, destination="DestinationStart69")
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [], resume_at=resume_at)
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    item = proof["grant"]
    pending = sum("pending_input" in proof[k] for k in (*KEYS, *OUTCOMES, "grant"))
    actions = {"command", "relay", "offer"} & item.keys()
    rows.extend([
        ("Key67", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome67"]["key"])),
        ("Claim69", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
        ("SpentOnly69", str(pending), str(int("heard" in proof)), str(int("asked" in proof)), str(len(actions))),
    ])
    rows.extend((name + "69", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    handler_rows(rows, atom, ref, handlers, arrival, number=69)
    observation = "Arrival" if arrival else "NoArrivalYet"
    return rows, (*verdict, writer, observation, ref.command[4][2], ref.step, ref.grant[0])


class Start69Fixture(Input69Fixture):
    model = started.MODEL
    pages = Reads
    recovery = staticmethod(started.recover)
    observed, later_at = 22127, 22148

    def outcomes69(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 22127, number=69, height=22122)
        claim = [*start(asked)[1:], "s69"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s69")[encoding]]
        held = self.apply(won, client, report, "report69", 22148, "ModelReported")
        late = self.apply(held, client, answer, "late69", 22148, "LateAnswer")
        noted = self.apply(won, client, answer, "note69", 22148, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send69", 22148, "Started")
        return won, ref, (held, late, noted, helper)

    def histories69(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper67(previous, client, encoding)
        handlers, row, *logs67 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery67(helper)[2:]:
            yield self.finish67(done)[1], commands, (*logs, logs67)

    def wide_grants69(self):
        for width, inputs, buffered, _, _, asked in self.wide_inputs69():
            writer = "40".zfill(width)
            ref = self.written(asked, "39".zfill(width), 22122, 22122)
            won = self.apply(asked, B, tagged(start(asked), routed.ROUTES[B]), writer, 22127, "ModelStarted")
            assignment = [A, 22126, [B, writer, 22127]]
            ref.request = model_encoding_worker.reconstruct(
                RUN, linked(["AwaitAnswer", ["Number", 69], ref.full]), assignment, ref.fields[3])
            yield width, inputs, buffered, asked, won, ref


class Start69Tests(Start69Fixture):
    def test_rendered_debit_question_and_private_pause(self):
        counts = self.check_rendered_start(69, 22127, 22100, self.pauses68(), self.after_pause68)
        self.assertEqual(counts, (192, 8))

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(69)

    def test_timeouts_heads_and_sixteenth_request_capacity(self):
        for pause in self.examples68()[1:]:
            asked = self.after_pause68(pause, B)[1]
            won, ref, later = self.outcomes69(asked, B)
            self.check_request_capacity(won, ref, "grant")
            self.check_timeouts(won)
            for state in later:
                self.check_heads(won, state, head=31)

    def test_wide_grants_at_exact_request_capacity(self):
        counts = Counter()
        for width, inputs, buffered, _, won, ref in self.wide_grants69():
            counts[width, inputs, buffered] += 1
            self.check_request_capacity(won, ref, "grant")
            grant = self.walk(won)[1]["grant"]
            self.assertEqual(grant["key"], ["39".zfill(width), "40".zfill(width)])
            self.assertEqual(grant["event"], ("34" if buffered else "38").zfill(width))
        flags = (False, True)
        paths = product((140, 142), product(product(flags, repeat=2), flags), flags)
        self.assertEqual(counts, dict.fromkeys(paths, 8))

    def test_event_through_outcome_32(self):
        self.check_gaps(False)

    def test_resume_through_outcome_32(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Cover each surviving journal with each prior winner. A report,
        # late answer, Note or helper claim can land in any paging gap.
        earlier = {}
        for winner, previous in self.pauses66():
            earlier.setdefault((winner, previous[7][0][1]), previous)
        self.assertEqual(len(earlier), 24)
        schedules = replays = 0
        for previous, client, encoding in product(earlier.values(), (A, B), (0, 1)):
            helper = self.helper67(previous, client, encoding)[0]
            pause = self.finish67(self.delivery67(helper)[2 + buffered])[1]
            for winner in (A, B):
                asked = self.after_pause68(pause, winner)[1]
                won, _, changes = self.outcomes69(asked, winner, encoding)
                for later in changes:
                    self.assertEqual(self.view(later, ["RouteStart69"], 22148), [])
                count, runs = self.replay_gaps(won, changes, heads=(32,))
                schedules += count
                replays += runs
        self.assertEqual((schedules, replays), (16_128, 4032))

    def test_original_grant_survives_reused_reply_and_buffer71(self):
        for pause, client, encoding in product(self.examples68()[1:], (A, B), (0, 1)):
            asked = self.after_pause68(pause, client)[1]
            won, _, (report, late, noted, sent) = self.outcomes69(asked, client, encoding)
            offer = model_flat.pack(noted[2][1])
            held = self.apply(sent, "owner", ["Unknown", offer, "send69"], "held69", 22148, "Held")
            queued = self.apply(held, "agent", ["Buffer", "held69", "query-send"], "input71", 22148, "Buffered")
            self.assertEqual(queued[7][0][1], "input71")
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
                    self.assertEqual(commands[3][:3], ["ReleaseHistory", "Continue", 31])
                    if gap < 3:
                        commands[3][2] = 32
                    self.assertEqual(reads.commands, commands)
                    self.assertEqual(proof.keys(), expected.keys())
                    for key in proof.keys() - set(KEYS):
                        self.assertEqual(proof[key], expected[key])
                    for key in KEYS:
                        self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_grant_and_hear_each_have_one_live_field(self):
        # A direct Event leaves the same twelve seals at Hear and Start.
        # Keep only the worker's two historical counts. Adding the
        # other read must neither replace it nor produce a second action.
        cases = []
        for helper, submissions, logs in self.submissions67():
            pause = self.finish67(self.delivery67(helper)[2])[1]
            for client in (A, B):
                heard, asked = self.after_pause68(pause, client)[:2]
                won, ref = self.reference_grant(asked, client, 22127, number=69, height=22122)
                handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
                reads, grant = self.walk(won)
                earlier = Reads(heard, 22127)
                live = Input69Fixture.recovery(RUN, earlier, [], capacity=CAPACITY)
                self.assertEqual(earlier.views[0][:-1], reads.views[0][:-1])
                before = input_evidence(submissions, False, None, [], earlier.views[0], live, logs, at=22127)
                after = evidence(submissions, False, ref, reads.views[0], grant, logs, handlers)
                for (rows, action), (other, _), required in (
                    (before, after, "Heard69"), (after, before, "Claim69"),
                ):
                    counts = {"OutcomeOnly65", "OutcomeOnly67"}
                    stale = [r for r in other if r not in rows and r[0] not in counts]
                    for mixed in (rows + stale, stale + rows):
                        cases.append((mixed, action))
                        # Neither read owns the private job at Pause 68.
                        extra = [("PendingAtRest68", "22127", "Empty"),
                                 ("DestinationAfter68", *next(r[1:] for r in rows if r[0] in
                                       ("DestinationAfter69", "DestinationStart69")))]
                        cases.append((mixed + extra, action))
                        cases.append(([r for r in mixed if r[0] != required], None))
                        for name in sorted(counts):
                            substitute, = (r for r in other if r[0] == name)
                            cases.append(([substitute if r[0] == name else r for r in mixed], None))
        self.check_sample(cases, dict(Delivered=128, withheld=192))

    def test_spent_grant_and_private_pause_must_have_one_observation_height(self):
        # Re-read the same unreported grant one height later. The request,
        # the Start height and the verdict are identical. A replacement
        # still cannot splice the second observation onto the first Pause.
        cases = []
        for helper, commands, logs in self.submissions67():
            for done, client in product(self.delivery67(helper)[2:], (A, B)):
                pause = self.finish67(done)[1]
                asked = self.after_pause68(pause, client)[1]
                won, ref = self.reference_grant(asked, client, 22127, number=69, height=22122)
                handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}

                def observe(at):
                    reads, proof = self.walk(won, at=at)
                    return evidence(commands, bool(pause[2]), ref, reads.views[0], proof, logs, handlers)

                rows, action = observe(22127)
                later, same = observe(22128)
                self.assertEqual(same, action)
                live = {"Claim69", "Rebuilt69"}
                early = [r for r in rows if r[0] in live]
                late = [r for r in later if r[0] in live]
                self.assertEqual([r[0] for r in early], ["Claim69", "Rebuilt69"])
                for first, second, pos in zip(early, late, (2, 1), strict=True):
                    self.assertEqual(first[pos], "22127")
                    self.assertEqual(second, (*first[:pos], "22128", *first[pos + 1:]))
                prior = [r for r in rows if r[0] not in live]
                cases.extend([(rows, action), (later, same), (rows + late, action),
                              (prior + late, None), (prior + [early[0], late[1]], None),
                              (prior + [late[0], early[1]], None)])
        self.check_sample(cases, dict(Delivered=96, withheld=96))

    def test_runner_only_and_replayed_ask_cannot_start_again(self):
        for pause in self.examples68()[1:]:
            heard, asked, won, held, noted = self.after_pause68(pause, B)
            original = deepcopy(won)
            for state in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(state, ["RouteStart69"], 22127), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart69"], "read", 22127),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart69"], 22126), [])
            self.assertEqual(self.view(won, ["RouteInput69"], 22127), [])
            replay = self.before_start(won, at=22127)
            self.assertEqual(replay, asked)
            for client in (A, B):
                command = tagged(start(replay), routed.ROUTES[client])
                self.assertEqual(self.apply(won, client, command, "again", 22128, "Ignored"), original)
            for state in self.outcomes69(asked, B)[2]:
                for client in (A, B):
                    repeat = tagged(start(asked), routed.ROUTES[client])
                    self.assertEqual(self.apply(state, client, repeat, "again", 22149, "Ignored"), state)
            reads, proof = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart69", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "grant", "prior_rest", "rest",
                                          *(f"rest{n}" for n in range(52, 69, 2))})
            if pause[2]:
                self.assertEqual(proof["rest68"]["job"], pause[2])
                self.assertEqual(proof["rest68"]["events"], won[7][1][:4])
                resume = ["Resume", proof["rest68"]["job"][1]]
                self.assertEqual(self.apply(won, "agent", resume, "repeat", 22128, "Ignored"), original)
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
            self.assertEqual(won, original)

    def test_preference_boundary_and_both_start_orders(self):
        for pause in self.examples68()[1:]:
            asked = self.after_pause68(pause, A)[1]
            commands = {who: tagged(start(asked), routed.ROUTES[who]) for who in (A, B)}
            through = asked[2][3]
            self.assertEqual(through, 22126)
            self.assertEqual(self.apply(asked, B, commands[B], "early", through, "Ignored"), asked)
            for at, winner, peer in ((through, A, B), (through + 1, A, B), (through + 1, B, A)):
                won, ref = self.reference_grant(asked, winner, at, number=69, height=22122)
                self.assertEqual(self.apply(won, peer, commands[peer], "late", at, "Ignored"), won)
                self.assertEqual(self.apply(won, peer, commands[winner], "wrong-route", at, "Ignored"), won)
                grant = self.walk(won, at=at)[1]["grant"]
                self.assertEqual((grant["client"], grant["started"], grant["spent"]), (winner, at, 1))
                self.assertEqual(grant["request_body"], ref.request["payload"].hex())

    def test_start_can_share_pause_height_but_ask_cannot_precede_it(self):
        _, direct, _ = self.examples68()
        heard = self.apply(direct, "agent", ["Event", ["Number", 69], direct[1][1], "query-send"],
                           "event69", 22100, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask69", 22100, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s69", 22100, "ModelStarted")
        self.assertEqual(self.walk(won, at=22100)[1]["grant"]["started"], 22100)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 22100))
        self.assertEqual(self.view(early, ["RouteStart69"], 22100), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart69"])
            reply["details"][1][-1][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=22100, edit=edit)

    def reject_first(self, state, wrong, *, recovery=started.recover):
        def substitute(command, reply):
            reply["details"][1] = wrong

        reads = Reads(state, 22127, substitute)
        with self.assertRaises(ValueError):
            recovery(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(len(reads.commands), 1)

    def test_input_and_grant_share_41_fields_but_cannot_replace_each_other(self):
        for previous in self.examples66()[1:]:
            for first, client in product((A, B), repeat=2):
                helper = self.helper67(previous, first)[0]
                for done in self.delivery67(helper)[2:]:
                    pause = self.finish67(done)[1]
                    heard, asked, won, *_ = self.after_pause68(pause, client)
                    grant = self.view(won, ["RouteStart69"], 22127)
                    self.assertEqual(len(grant), 42)
                    for state in (heard, asked):
                        prior = self.view(state, ["RouteInput69"], 22127)
                        self.assertEqual(prior[:-1], grant[:-1])
                        if state is asked:
                            self.assertEqual(prior[-1][2], grant[-1][2])
                        self.reject_first(won, prior)
                        self.reject_first(state, grant, recovery=Input69Fixture.recovery)

    def test_missing_private_records_or_a_different_live_index(self):
        extra = []
        for position, turn in zip(range(27, 32), range(59, 68, 2), strict=True):
            extra.extend([(5, position), (5, "routes", position), (5, "sends", position - 1),
                          (9, position - 4), (8, (f"note{turn}", f"send{turn}"))])
        for pause in self.examples68()[1:]:
            _, opened, won, *_ = self.after_pause68(pause, B)
            self.check_missing_records(["RouteStart69"], won, extra=extra)
            for path, value in (
                ((2, 4, 1), "s67"), ((4, 1), ["ask65", "s65"]), ((4, 2, "s69"), ["Released"]),
                ((4, 2, "Route"), opened[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), opened[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s67"), ((6,), opened[6]),
                ((5, "routes", 31, 0), "s69"), ((7, 1, 3, 1), "pause62"), ((7, 1, 5, 1), "ask65"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertNotEqual(changed, won)
                    self.assertEqual(self.view(changed, ["RouteStart69"], 22127), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 22126
            self.assertEqual(self.view(early, ["RouteStart69"], 22127), [])

    def test_splicing_a_different_input_stops_before_paging(self):
        event, resume = (self.after_pause68(pause, A)[2] for pause in self.examples68()[1:])
        a, b = (self.view(state, ["RouteStart69"], 22127) for state in (event, resume))
        self.assertEqual(a[:2], b[:2])
        for state, original, other in ((event, a, b), (resume, b, a)):
            for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteReservation"], 22127),
                          [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                self.reject_first(state, wrong)

    def test_worker_checks_all_overlaps_grant_and_surviving_writers(self):
        won = self.after_pause68(self.examples68()[2], B)[2]
        view = self.view(won, ["RouteStart69"], 22127)
        lost = [(3,), (40, 2, 1), (40, 2, 2), (40, 3)]
        for offset in range(4, 40, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for path, value in (
            ((0, 1, 0), 22126), ((0, 1, 2), 32), ((40, 0, 1, 2), 22),
            *(((i, 1, 2), 30 - i // 4) for i in range(1, 40) if i % 4 < 2),
            *(((i, 0, 0, 3), "other") for i in range(1, 38, 4)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event69"), ((2, 2, 1, 2), 22128), ((2, 2, 3, 1), "pause66"),
            ((41, 0, 1, 1), 67), ((41, 0, 2), "event69"), ((41, 0, 4, 2), "East1"), ((41, 0, 6), 22126),
            ((41, 1, 0), "Held"), ((41, 1, 1), 22126), ((41, 1, 2), 32), ((41, 1, 3, 1), "s65"),
            ((41, 1, 4, 1), True), ((41, 1, 4, 2), 3), ((41, 1, 4, 3, 0), "ask67"), ((41, 1, 4, 4), ["prior"]),
            ((41, 1, 5, 0, 2), []), ((41, 1, 5, 0, 2, 0), A), ((41, 1, 5, 0, 1), 22127),
            ((41, 1, 5, 2, 1, 1), 67), ((41, 1, 5, 2, 2, 3, 1, 1), 27),
            ((41, 1, 5, 2, 2, 3, 1, 3), "pause66"), ((41, 1, 5, 2, 2, 2, 1), "resume69"),
            ((41, 2), []), ((41, 2, 0, 0), "held65"), *(((41, 2, 1, i, 1), "other") for i in range(4)),
            ((41, 2, 1, 3, 2), 22101), ((41, 2, 1, 4, 2), True), ((41, 2, 1, 4, 2), 22123),
            ((41, 2, 1, 5, 1), "ask67"), ((41, 2, 1, 5, 2), 22121),
            *(((41, 2, 1, 4, 1), name) for name in ("", "s69", "local68", "input69", "send47", "peek-22127")),
        ):
            changed = deepcopy(view)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                before = view
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                self.reject_first(won, changed)

        for reused in ("owner67", "resume69", "peek-22127", "s67"):
            changed = deepcopy(view)
            saved, claim, _ = changed[-1]
            saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused
            self.reject_first(won, changed)

    def test_start_and_resume_must_also_be_distinct_from_later_page_writers(self):
        won = self.after_pause68(self.examples68()[2], B)[2]
        # These IDs are absent from the first peek. The complete walk
        # includes the old Start at 40 and the next 21 runner deploys.
        for field, writer in product(("Start", "Resume"), ("s40", *(f"peek-{at}" for at in range(22128, 22149)))):
            def edit(command, reply):
                if command == ["RouteStart69"]:
                    saved, claim, trail = reply["details"][1][-1]
                    if field == "Start":
                        saved[0] = claim[4][3][1] = claim[5][0][2][1] = writer
                    else:
                        trail[1][4][1] = writer

            reads = Reads(won, 22127, edit)
            with self.subTest(field=field, writer=writer):
                with self.assertRaises(ValueError):
                    self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.assertGreater(len(reads.commands), 1)

    def test_submitted_resume_step_and_start_against_sixteen_requests(self):
        cases = []
        for helper, commands, full in self.submissions67():
            pause = self.finish67(self.delivery67(helper)[-1])[1]
            for client in (A, B):
                self.check_submissions(cases, pause, commands, full, client)
        self.assertEqual(len(cases), 32 * 13)
        self.check_sample(cases, dict(Delivered=16, NoArrival=16, withheld=384))

    def check_submissions(self, cases, pause, commands, full, client):
        heard, asked = self.after_pause68(pause, client)[:2]
        won, ref = self.reference_grant(asked, client, 22127, number=69, height=22122)
        reads, proof = self.walk(won, at=22128)
        self.assertEqual(proof["outcome67"]["buffer"], ["Unknown"])
        self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume69", 22122])
        handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        controls = []
        # A new Buffer displaced the earlier writers. Substitute only the
        # Resume in the observation, keeping all request bytes unchanged.
        for field, value in ((1, "local66"), (1, "resume67"), (1, "other69"), (2, 22121)):
            changed = deepcopy(won)
            changed[7][1][4][field] = value
            moved, other = self.walk(changed, at=22128)
            self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
            self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        step = self.apply(heard, "agent", ["Step"], "other69", 22122, "Ask")
        peer = B if client == A else A
        for question, who, writer, when in (
            (step, client, "s69", 22127), (asked, client, "other69", 22127),
            (asked, peer, "s69", 22127), (asked, client, "s69", 22128),
        ):
            command = tagged(start(question), routed.ROUTES[who])
            alternate = self.apply(question, who, command, writer, when, "ModelStarted")
            moved, other = self.walk(alternate, at=22128)
            self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
            self.assertEqual(dict(other, grant=proof["grant"]), proof)
            controls.append((moved.views[0], other))

        for log in ([], full[-1]):
            cuts = (*full[:-1], log)
            rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
            cases.append((rows, verdict))
            for view, rebuilt in controls:
                cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
            for alias in ("DestinationSend67", "DestinationAt68", "DestinationAfter68", "DestinationAfter69"):
                cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart69" else r for r in rows], None))

    def test_delayed_observation_cannot_revive_private_jobs_or_dispatch(self):
        cases = []
        for helper, commands, logs in self.submissions67():
            pause = self.finish67(self.delivery67(helper)[-1])[1]
            heard = self.apply(pause, "agent", ["Resume", pause[2][1]], "resume69", 22121, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask69", 22122, "Ask")
            for client in (A, B):
                won, ref = self.reference_grant(asked, client, 22127, number=69, height=22122)
                reads, proof = self.walk(won, at=22131)
                self.assertEqual((proof["grant"]["started"], proof["grant"]["observed"]), (22127, 22131))
                handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}

                def compare(worker, resume_at=22121):
                    return evidence(commands, True, ref, reads.views[0], worker, logs, handlers, resume_at=resume_at)

                cases.append(compare(proof))
                for key, job in (("outcome67", pause[2][1]), ("outcome65", []), ("grant", [])):
                    changed = {**proof, key: dict(proof[key], pending_input=job)}
                    cases.append((compare(changed)[0], None))
                for field in ("heard", "asked"):
                    cases.append((compare({**proof, field: {}})[0], None))
                for field in ("command", "offer", "relay"):
                    changed = dict(proof, grant={**proof["grant"], field: ref.command})
                    cases.append((compare(changed)[0], None))
                cases.append((compare(proof, resume_at=22131)[0], None))
        self.assertEqual(len(cases), 160)
        self.check_sample(cases, dict(Delivered=16, withheld=144))

    def test_first_read_of_outcome_32_needs_the_twelve_seals(self):
        # A private replay can explain the grant. Only RouteObservation
        # supplies the actual phase until a combined outcome peek exists.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=68)
            return [*view[-1], view[:-1]] if view else view

        def project(state):
            return model_flat.pack(self.model.route_result(state, RUN, 22148, "other", A, winner=prior))

        checked = caught = 0
        for client, pause in self.pauses68():
            asked = self.after_pause68(pause, client)[1]
            won, _, phases = self.outcomes69(asked, client)
            expected = self.view(won, ["RouteStart69"], 22148)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 22148)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[-1][0], expected[-1][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:41])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 22148), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual((checked, caught), (768, 32))

    def test_outcome_32_against_the_predecessor_saved_at_start(self):
        for previous in self.examples66()[1:]:
            helper = self.helper67(previous, B)[0]
            for done in self.delivery67(helper)[2:]:
                pause = self.finish67(done)[1]
                for client in (A, B):
                    asked = self.after_pause68(pause, client)[1]
                    won, _, states = self.outcomes69(asked, client)
                    proof = self.walk(won)[1]
                    for state in states:
                        phase, saved, outcome, _ = self.view(state, ["RouteObservation"], 22148)[5:]

                        def check(view, position):
                            return result.checked_outcome(RUN, "read", 22148, phase, saved, view,
                                                          proof["outcome67"], [], position=position)[0]

                        item = check(outcome, 32)
                        self.assertEqual((item["key"], item["head"]), (proof["grant"]["key"], 32))
                        if phase != "Held":
                            continue
                        _, _, head, link, entry = outcome[3]
                        self.assertEqual((head, link, entry[1][1][2][2][3][1][1]), (32, ["ask67", "s67"], 28))
                        # 69 = position + page + 9 holds at three pairs.
                        for wrong, page in ((30, 30), (31, 29)):
                            altered = deepcopy(outcome)
                            altered[3][2] = wrong
                            altered[3][4][1][1][2][2][3][1][1] = page
                            self.assertEqual(spend.first_report(RUN, "read", 22148, wrong, link, altered[3][4]),
                                             [wrong, "ask69", "s69"])
                            for position in (32, wrong):
                                with self.assertRaises(ValueError):
                                    check(altered, position)

    def test_ten_logs_and_both_handlers(self):
        # Exercise every arrival mask in the engine. Split the masks
        # across eight histories, preserving both outcomes for send67
        # in each. The larger offline comparison crosses all 1,024 masks.
        cases, paths = [], Counter()
        for code, (helper, commands, full) in enumerate(self.submissions67()):
            logs = [([], log) for log in full]
            for done, client in product(self.delivery67(helper)[2:], (A, B)):
                pause = self.finish67(done)[1]
                for rows, verdict, _ in self.compare_grant(pause, commands, logs, client):
                    if verdict is None:
                        cases.append((rows, None))
                        continue
                    # The newest destination occupies the low bit.
                    mask = sum(1 << i for i, v in enumerate(verdict[:10]) if v == "Delivered")
                    if (mask >> 1) % 8 == code:
                        paths[verdict[:10], verdict[-5], verdict[-4], verdict[-3]] += 1
                        cases.append((rows, verdict))
                    if mask == 0:
                        for name in (*DESTINATION_LOGS, "Key67", "Claim69", "SpentOnly69", "OutcomeOnly67"):
                            cases.append(([r for r in rows if r[0] != name], None))
        self.assertEqual((len(paths), set(paths.values())), (1024 * 8, {1}))
        self.check_sample(cases, dict(Delivered=4096, NoArrival=4096, withheld=64 * 14 + 32 * 5))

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
            for before, earlier, prefix in self.histories67(previous, args, logs, client, encoding):
                for who in (A, B):
                    for pause, prior, records in self.histories69(before, earlier, prefix, who, encoding):
                        for current in (A, B):
                            for rows, verdict, first in self.compare_grant(pause, prior, records, current, seen):
                                if first:
                                    mutations += sum(map(len, rows))
                                yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # 88 histories through 67, Event or Resume, either winner
            # and both cuts around its POST. Group only after byte checks.
            distinct = 88 * 2 * 2 * 2
            self.assertEqual(counts, dict(Delivered=512 * distinct, NoArrival=512 * distinct,
                                          withheld=mutations + 55 * 52 + 5 * 352))

        def key(verdict):
            return (*verdict[:10], verdict[-5], verdict[-4])

        outcomes, layouts, withheld = self.compare_at65(client53, client55, scenarios, key, verify)
        paths = product(*[("Delivered", "NoArrival")] * 10, ("event69", "resume69"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(paths, 352))
        # Twelve journals survive Event. Buffer 69 displaces them all.
        # Challenge each layout with each client on either side of the POST.
        self.assertEqual(layouts, 13 * 2 * 2)
        self.assertEqual(withheld, mutations + 55 * layouts + 5 * 704)

    def compare_grant(self, pause, commands, logs, client, seen=None):
        script = commands
        for _ in OUTCOMES:
            script = script[0]
        buffered = bool(pause[2])
        asked = self.after_pause68(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 22127, number=69, height=22122)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart69"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 31, [20, "ask45", "s45"]])
        self.assertEqual(view[:41], self.view(pause, ["RoutePause68"], 22127))
        self.assertEqual(view[41], self.view(won, ["RouteGrant"], 22127)[:3])
        self.assertEqual((view[41][0], view[41][1][5]), (ref.grant, ref.live))
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        previous = requests(commands[0], commands[2])
        for key, original in zip((*OUTCOMES, "grant"), (*previous, ref), strict=True):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (31, 69, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertEqual((grant["previous"], grant["key"]), (["ask67", "s67"], ["ask69", "s69"]))
        self.assertTrue({"report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        blank, full = zip(*logs, strict=True)
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s69")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                self.assertNotIn("PendingAtRest68", {r[0] for r in rows})
                self.assertEqual((len(complete[1]), complete[1][10][0], len(complete[1][10])), (23, "History66", 52))
                layout = tuple(r[0] for r in rows), client
                challenge = seen is not None and layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=22127)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                cuts = self.destination_logs(make, complete, full, blank, DESTINATION_LOGS, challenge=challenge)
                for i, case in enumerate(cuts):
                    yield *case, challenge and i == 0
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("69") else r for r in rows], None, False
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None, False
            for dest in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler69", dest) else r for r in rows], None, False
