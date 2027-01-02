"""First observation after Pause 68 with only the surviving journal."""
from collections import Counter
from copy import deepcopy
from itertools import product

from experiments.gslt.check_route_actions import check_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause68 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask68 import Ask68Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result67 import DESTINATIONS, OUTCOMES, evidence as outcome_evidence
from .test_model_spend_route_send67 import requests


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None,
             destination="DestinationAfter68", displaced=False, pause_writer="pause68",
             step_at=22100, pause_at=22100):
    """Compare the submitted Pause and delivery decision with the two readings and ten logs."""
    atom = atom or atoms()

    def copy(seal):
        page, (at, pos, count, saved, slot) = seal
        return str(at), str(pos), str(count), atom([page, saved, slot])

    args, resumed, ref, handlers, answer, arrival, target = commands
    (page, (at, pos, count, saved, slot)), repeated, ((_, number), job, events), trail, *prior = view
    _, accepted, hold, owner = page[1][1][2]
    phase = ["OwnerConfirmed", accepted[3], hold, owner]
    snapshot = [*prior, "Sealed", saved, [at, count, slot, [], phase], trail]
    rows, verdict = outcome_evidence(args, resumed, ref, handlers, answer, "Archived", snapshot, proof,
                                     logs[:9], arrival, atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome67"], proof["rest68"]
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, pause_writer]
    rows.extend([
        ("Copies68", *copy(repeated), *copy(prior[0])),
        ("Confirmed67", atom(["helper", "send67", 22048]), atom([target]),
         atom(["OwnerConfirmed", "send67", "held67", "owner67"])),
        ("Pause68", "helper", "68", "Rests", pause_writer, atom(cursor)),
        ("Sealed67", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read67", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter68", str(at), str(number), atom(job), atom(events)),
        ("Rest68", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[9])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest68", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, step_at], ["Pause", pause_writer, pause_at]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        sources = [r.full[2][1] for r in requests(args, ref)]
        pending = ["held67", "input69", "query-send"]
        expected = [["Buffered", "input69", 22070], ["Recorded", "owner67", when], *suffix]
        rows.extend([
            ("Buffer69", *sources, atom(pending)),
            ("BufferedAt69", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt67", "resume67", atom(suffix), writer))
    else:
        writer = "Unknown"
    *history, _, _, route, step, start_id = verdict
    return rows, ("Delivered" if logs[9] else "NoArrival", *history, route, step, start_id, "Paused", pause_writer, writer)


class Pause68Fixture(Ask68Fixture):
    model = pause.MODEL
    pages = Reads
    recovery = staticmethod(pause.recover)

    def examples68(self):
        _, _, previous = self.examples66()
        helper, ref, *_ = self.helper67(previous, B)
        direct, queued = (self.finish67(done)[1] for done in self.delivery67(helper)[2:])
        return ref, direct, queued

    def pauses68(self):
        for _, client, _, _, (_, _, phases) in self.samples67():
            for done in self.delivery67(phases[-1])[2:]:
                yield client, self.finish67(done)[1]

    def submissions67(self):
        helper65, commands, earlier = next(self.submissions65())
        for done in self.delivery65(helper65)[2:]:
            previous = self.finish65(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper67(previous, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
                yield helper, submissions, earlier + (delivered,)


class Pause68Tests(Pause68Fixture):
    def test_rendered_pause_reconstructs_the_grant_even_after_rollback(self):
        def history():
            for _, _, _, _, (won, _, phases) in self.samples67():
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send67"]
                yield won, target, self.delivery67(phases[-1])[:2]

        counts = self.check_rendered_pause(68, 31, 22100, 37, history(), self.finish67, 22070)
        self.assertEqual(counts, (576, 96, 32))

    def test_direct_through_rollback_or_outcome_32(self):
        self.check_gaps(False)

    def test_buffered_through_outcome_32(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Exercise every surviving input journal with both earlier
        # winners, both new winners and both response encodings.
        examples = {}
        for client, previous in self.pauses66():
            examples.setdefault((client, previous[7][0][1]), previous)
        self.assertEqual(len(examples), 24)
        races = replays = 0
        for previous, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper = self.helper67(previous, client, encoding)[0]
            state = self.finish67(self.delivery67(helper)[2 + buffered])[1]
            changes = self.after_pause68(state, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RoutePause68"], self.later_at), [])
            if not buffered:
                rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 22121, "Restored")
                changes = (*changes, rollback)
            schedules, runs = self.replay_gaps(state, changes, heads=(31, 32))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (10_080 if buffered else 12_096, 4032))

    def test_first_peek_survives_reused_reply_and_four_consecutive_writes(self):
        for previous, client, buffered in product(self.examples66()[1:], (A, B), (False, True)):
            helper = self.helper67(previous, client)[0]
            state = self.finish67(self.delivery67(helper)[2 + buffered])[1]
            heard, asked, won, _, noted = self.after_pause68(state, client)
            original, expected = self.walk(state)
            for gap in (1, 2, 3, 18):
                reads = Reads(state, self.observed)
                changes = dict(enumerate((heard, asked, won, noted), gap))

                def batch(commands):
                    index = len(reads.commands)
                    if index == 1:
                        reads.views[0].clear()
                    if index in changes:
                        reads.state, reads.height = changes[index], self.later_at
                    return reads(commands)

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIs(reads.state, noted)
                self.assertEqual(reads.commands, original.commands)
                self.assertEqual(proof["rest68"], expected["rest68"])
                self.assertEqual(proof["outcome67"], expected["outcome67"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_timeouts_heads_and_fifteenth_request_capacity(self):
        ref, direct, queued = self.examples68()
        for state in (direct, queued):
            self.check_timeouts(state)
            self.check_request_capacity(state, ref, "outcome67")
            self.check_heads(state, self.after_pause68(state, B)[-1], head=31)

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
            # As in the outcome comparison, rotate the winners at 57 to
            # 63 while varying the last two grants independently.
            if (args[0][0][0][2].client, args[0][0][2].client, args[0][2].client, args[2].client) != (
                    client, client53, client55, B if client == A else A):
                return
            for pause, prior, records in self.histories67(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.pause_cases(pause, prior, records, current, encoding, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Both encodings project alike after comparison. Event with no
            # Buffer also erases both Step submissions from the evidence.
            visible = 44 + 88
            distinct = 44 + 2 * visible
            controls = mutations + 55 * 26 + 2 * distinct + 2 * visible
            self.assertEqual(counts, dict(Delivered=512 * distinct, NoArrival=512 * distinct, withheld=controls))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:10], v[-1]), verify)
        # 88 of 176 histories resume at 67. All 176 keep Step with Buffer.
        arrivals = product(("Delivered", "NoArrival"), repeat=10)
        writers = {"local68": 264, "alternate68": 264, "Unknown": 176}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        self.assertEqual(layouts, 26)
        self.assertEqual(withheld, mutations + 55 * layouts + 2 * 704 + 2 * 264)

    def pause_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper67(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, held in zip((False, True), self.delivery67(helper)[:2], strict=True):
            when = 22070 + encoding
            done = self.apply(held, "owner", ["Confirm", "held67", [target]], "owner67", when, "Recorded")
            twins = []
            for writer in ("local68", "alternate68"):
                local, state = self.finish67(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 22100, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause68"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 31, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 22100))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk68"], 22100)[:37])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "rest66")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "rest68"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual("pending_input" in item, key == "outcome67")
                item = proof["outcome67"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 31, 31, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send67", "held67", "owner67"])
                pending = ["held67", "input69", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input69", 22070], ["Recorded", "owner67", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 22100], ["Pause", "pause68", 22100]])
                self.assertEqual(proof["rest68"], dict(observed=22100, number=68, job=job, events=events,
                    pause="pause68", step=writer if events else None, confirmed=when if buffered else None))
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in rests:
                        self.assertIsNone(proof[key]["step"])
                        self.assertIsNone(proof[key]["confirmed"])
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))

                def make(cuts):
                    return evidence(submissions, buffered, writer, when, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=pause.recover, height=22100)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAfter68"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler67", destination) else r for r in rows], None, False
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest68"], changed["rest68"])
                    self.assertEqual(dict(proof, rest68=changed["rest68"]), changed)
                    yield evidence(submissions, buffered, writer, when, view, changed, full)[0], None, False

    def test_submitted_pause_and_visible_heights_against_the_same_fifteen_requests(self):
        cases = []
        for helper, submissions, full in self.submissions67():
            target = submissions[-1]
            for buffered, held in zip((False, True), self.delivery67(helper)[:2], strict=True):
                def finish(when=22070, writer="pause68", at=22100):
                    done = self.apply(held, "owner", ["Confirm", "held67", [target]], "owner67", when, "Recorded")
                    local = self.apply(done, "agent", ["Step"], "local68", 22100, "Ask")
                    command = ["Answer", ["Number", 68], ["Rests"]]
                    return self.apply(local, "helper", command, writer, at, "Pause")

                original = finish()
                reads, proof = self.walk(original, at=22101)
                expected = submissions, buffered, "local68", 22070
                facts, decision = evidence(*expected, reads.views[0], proof, full)
                cases.append((facts, decision))
                cases.append(([r for r in facts if r[0] != "PendingAtRest68"], None))
                for kind in ("DestinationSend67", "DestinationAt68"):
                    cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter68" else r for r in facts], None))
                for other, retained in ((finish(writer="otherPause"), True), (finish(22071), buffered),
                                        (finish(at=22101), buffered or submissions[1])):
                    self.assertEqual(other != original, retained)
                    if retained:
                        moved, changed = self.walk(other, at=22101)
                        self.assertNotEqual(changed["rest68"], proof["rest68"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(changed[key]["request_body"], proof[key]["request_body"])
                        cases.append((evidence(*expected, moved.views[0], changed, full)[0], None))
        self.assertEqual(len(cases), 100)
        self.check_sample(cases, dict(Delivered=16, withheld=84))

    def test_pending_69_excludes_intact_journals_even_with_the_same_fifteen_requests(self):
        cases = []
        for helper, submissions, full in self.submissions67():
            direct, queued = (self.finish67(done)[1] for done in self.delivery67(helper)[2:])
            intact, old = self.walk(direct)
            current, proof = self.walk(queued)
            a, b = intact.views[0], current.views[0]
            self.assertEqual(a[:2], b[:2])
            for key in (*KEYS, *OUTCOMES):
                self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
            expected = submissions, True, "local68", 22070
            cases.append(evidence(*expected, b, proof, full))

            # Keep the live job and events. Substitute the entire
            # history from the schedule without Buffer 69.
            mixed = [*b[:3], *a[3:]]
            invented = dict(old, rest68=proof["rest68"], outcome67=dict(proof["outcome67"], buffer=a[3]))

            def splice(command, reply):
                if command == ["RoutePause68"]:
                    reply["details"][1] = mixed

            with self.assertRaises(ValueError):
                self.walk(queued, edit=splice)
            cases.append((evidence(*expected, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 16)
        self.check_sample(cases, dict(Delivered=8, withheld=8))

    def test_runner_only_at_rest_and_no_repeat_after_rollback(self):
        for client, previous in zip((A, B), self.examples66()[1:], strict=True):
            earlier = self.after_pause66(previous, client)
            helper, _, _, target = self.helper67(previous, client)
            held, queued, done, recorded = self.delivery67(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause68"], 22100), [])
            for pending in (done, recorded):
                local, state = self.finish67(pending)
                self.assertEqual(self.view(local, ["RoutePause68"], 22100), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause68"], "read", 22100),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 22100, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 22100, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 22100, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 22100, "Ignored")

    def test_same_width_step_and_pause_replies_are_not_interchangeable(self):
        # Step, Pause and the helper outcome all return 41 fields at
        # head 31. The Step also shares the entire private prefix.
        for previous, client in product(self.examples66()[1:], (A, B)):
            helper = self.helper67(previous, client)[0]
            outcome = self.view(helper, ["RouteResult67"], self.observed)
            for done in self.delivery67(helper)[2:]:
                local, rested = self.finish67(done)
                step = self.view(local, ["RouteAsk68"], self.observed)
                closed = self.view(rested, ["RoutePause68"], self.observed)
                self.assertEqual((len(step), len(closed), len(outcome)), (41, 41, 41))
                self.assertEqual(step[:37], closed[4:])
                for wrong in (outcome, step, step[:4] + closed[4:], closed[:4] + step[4:]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RoutePause68"])
                        reply["details"][1] = wrong

                    reads = Reads(rested, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        pause.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RoutePause68"]])

    def test_missing_and_reused_journal_writers_stop_before_paging(self):
        _, direct, queued = self.examples68()
        for state, path in ((direct, (2, 2, 0, 1)), (direct, (3, 1, 4, 1)), (queued, (2, 2, 2, 1))):
            for writer in (None, [], {}, False, "", "send67", "pause68", "input67"):
                def edit(command, reply):
                    self.assertEqual(command, ["RoutePause68"])
                    replace(reply["details"][1], path, writer)

                reads = Reads(state, self.observed, edit)
                with self.subTest(path=path, writer=writer), self.assertRaisesRegex(ValueError, "writer"):
                    pause.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RoutePause68"]])

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause68"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause68(", (
                ("index.nth(0) == 31", "true"), ('["Number", 69]', '["Number", 67]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart67!(", "routeStart65!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 37)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal60", "journal58", "journal56", "journal54", "journal52", "journal50", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_delayed_peek_distinguishes_observation_from_retained_local_heights(self):
        cases = []
        for helper, submissions, logs in self.submissions67():
            for done in self.delivery67(helper)[2:]:
                step = self.apply(done, "agent", ["Step"], "local68", 22099, "Ask")
                command = ["Answer", ["Number", 68], ["Rests"]]
                state = self.apply(step, "helper", command, "laterPause", 22101, "Pause")
                reads, proof = self.walk(state, at=22120)
                rest = proof["rest68"]
                self.assertEqual((rest["pause"], rest["observed"]), ("laterPause", 22120))
                args = submissions, bool(done[2]), "local68", 22070, reads.views[0], proof, logs
                submitted = dict(pause_writer="laterPause", step_at=22099, pause_at=22101)
                original = evidence(*args, **submitted)
                cases.append(original)
                for field in ("step_at", "pause_at"):
                    wrong = evidence(*args, **dict(submitted, **{field: 22120}))
                    if submissions[1] or done[2]:
                        self.assertNotEqual(original[0], wrong[0])
                        cases.append((wrong[0], None))
                    else:
                        # Direct input without Buffer loses both heights.
                        self.assertEqual(rest["events"], [])
                        self.assertEqual(original, wrong)
        self.assertEqual(len(cases), 40)
        self.check_sample(cases, dict(Delivered=16, withheld=24))

    def test_all_ten_destinations_are_independent_of_the_surviving_step(self):
        cases = []
        # Give each earlier log mask to both Step writers and both
        # outcomes of send67. Cover direct, resumed and displaced turns.
        for code, (helper, submissions, full) in enumerate(self.submissions67()):
            for buffered, done in enumerate(self.delivery67(helper)[2:]):
                for writer in ("local68", "alternate68"):
                    state = self.finish67(done, writer)[1]
                    reads, proof = self.walk(state)

                    def make(logs):
                        return evidence(submissions, buffered, writer, 22070, reads.views[0], proof, logs)

                    empty = ([],) * 10
                    rows, _ = make(full)
                    cuts = self.destination_logs(make, make(full), full, empty,
                                                 [*DESTINATIONS, "DestinationAfter68"], challenge=False)
                    for mask, case in enumerate(cuts):
                        # Bit zero is send67. Exercise every mask on the
                        # buffered path and on both input paths without it.
                        if (mask >> 1) % 4 == code % 4 and (not buffered or (mask >> 3) % 2 == code // 4):
                            cases.append(case)
                    for name in ("Copies68", "Confirmed67", "Pause68", "Sealed67", "Read67",
                                 "PendingAtRest68", "PeekAfter68", "Rest68", "DestinationAfter68"):
                        cases.append(([r for r in rows if r[0] != name], None))
                    for route in submissions[3]:
                        cases.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler67", route) else r
                                       for r in rows], None))
                    cases.append((make((*full[:9], full[8]))[0], None))
                    cases.append((make((*full[:9], full[9] * 2))[0], None))
        cuts = product(*[("Delivered", "NoArrival")] * 10, ("local68", "alternate68", "Unknown"))
        self.assertEqual(Counter((*v[:10], v[-1]) for _, v in cases if v), dict.fromkeys(cuts, 2))
        self.check_sample(cases, dict(Delivered=3072, NoArrival=3072, withheld=416))

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.examples68()
        extra = []
        for n, turn in zip(range(27, 32), range(59, 68, 2), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RoutePause68"], direct, queued, extra=extra)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 30),
            (direct, (4, 0), 32), (direct, (4, 2, "Send"), ["helper", "send65", 21948]),
            (direct, (4, 2, "s67"), ["Released"]),
            (direct, (8, ("note67", "send67")), direct[8]["note65", "send65"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 32)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 32)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 31)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send65"), (direct, (7, 2, 2), "held65"),
            (direct, (7, 2, 3), "owner65"), (direct, (7, 2, 5), 22047), (direct, (7, 2, 6, 2), 22099),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 22069),
            (queued, (7, 1, 3, 1), "pause66"), (queued, (7, 1, 3, 2), 22101),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause68"], 22100), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause68"], 22100))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_worker_rejects_mixed_seals_and_invented_trails_before_paging(self):
        _, direct, queued = self.examples68()
        lost = [(3,), (40, 2, 1), (40, 2, 2), (40, 3)]
        for offset in range(4, 40, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        turns = [(i,) for i in range(0, 40, 4)] + [(40, 0)]
        overlaps = [side for i, turn in enumerate(turns[1:]) for side in ((4 * i + 1,), turn)]
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause54"), (direct, (0, 1, 0), 22099),
            (direct, (0, 1, 2), 32), (direct, (0, 1, 4, 0, 1), "s53"),
            *((direct, (*side, 1, 0), 22099) for side in overlaps),
            *((direct, (*side, 1, 2), 31 - i // 2 - 1 - i % 2) for i, side in enumerate(overlaps)),
            *((direct, (*side, 0, 0, 3), "other") for side in overlaps),
            *((direct, (*side, 1, 3, 6), 21220) for side in overlaps),
            *((direct, (*side, 1, 4, 1, 2, 1), "send45") for side in overlaps),
            (direct, (40, 1, 1, 2), 22), (direct, (40,), []), (direct, (40,), None),
            (direct, (2, 0, 1), 66), (direct, (2, 0, 1), 68.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 22047), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 22099), (direct, (2, 2, 1, 2), 22101), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause68"), (direct, (3, 1, 1, 2), 22001),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner65"),
            (queued, (2, 2, 2, 1), "input69"), (queued, (2, 2, 2, 1), "input67"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), f"pause{n}") for n in range(46, 69, 2)),
            *((direct, (2, 2, 0, 1), f"send{n}") for n in range(45, 68, 2)),
        ):
            def edit(command, reply):
                self.assertEqual(command, ["RoutePause68"])
                before = reply["details"][1]
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                replace(reply["details"][1], path, value)

            reads = Reads(state, self.observed, edit)
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.fail("accepted a changed first observation")

    def wide_pauses68(self):
        for width, inputs, state, ref in self.wide_deliveries67():
            job = state[2]
            if job and (job[0] == "Held" or job[2]):
                continue
            step = self.apply(state, "agent", ["Step"], "36".zfill(width), 22100, "Ask")
            command = ["Answer", ["Number", 68], ["Rests"]]
            yield width, inputs, self.apply(step, "helper", command, "37".zfill(width), 22100, "Pause"), ref

    def test_wide_pause_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, inputs, state, ref in self.wide_pauses68():
            counts[width, inputs, bool(state[2])] += 1
            self.check_request_capacity(state, ref, "outcome67")
            _, proof = self.walk(state)
            rest = proof["rest68"]
            self.assertEqual(rest["pause"], "37".zfill(width))
            self.assertEqual(rest["step"], "36".zfill(width) if inputs[1] or state[2] else None)
        flags = (False, True)
        histories = product(product(flags, repeat=2), flags)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), histories, flags), 8))

    def test_first_read_at_input69_needs_all_twelve_seals(self):
        # Restore the consumed job only inside a private reconstruction
        # of the earlier Rest. The live input has already consumed it.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 22122)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause68"], 22122)

        checked = restored = caught = 0
        for client, state in self.pauses68():
            expected = self.view(state, ["RoutePause68"], 22122)
            self.assertEqual(len(expected), 41)
            for opened, live in enumerate(self.after_pause68(state, client)[:2]):
                self.assertEqual(self.view(live, ["RoutePause68"], 22122), [])
                self.assertEqual(self.view(live, ["RouteInput67"], 22122), [])
                short = self.view(live, ["RouteOpening"], 22122)
                self.assertEqual(short[:4], expected[:4])
                self.assertEqual(bool(short[5][3]), bool(opened))
                self.assertEqual(project(live), expected)
                checked += 1
                if state[2]:
                    self.assertEqual(len(short[5][2][1]), 5 + opened)
                    self.assertEqual(short[5][2][1][:4], expected[2][2])
                elif state[7] and state[7][2][1] == "send47":
                    wrong = deepcopy(live)
                    wrong[7][2][1] = "send45"
                    self.assertEqual(self.view(wrong, ["RouteOpening"], 22122), short)
                    self.assertEqual(project(wrong), [])
                    caught += 1
            if not state[2]:
                rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 22100, "Restored")
                event = ["Event", ["Number", 69], "roll", "query-send"]
                heard = self.apply(rolled, "agent", event, "event69", 22122, "Hear")
                self.assertEqual(self.view(heard, ["RouteInput"], 22122)[-1], ["Restored", rolled[1]])
                self.assertEqual(project(heard), expected)
                asked = self.apply(heard, "agent", ["Step"], "ask69", 22122, "Ask")
                self.assertEqual(asked[2], ["Question", "event69", "ask69"])
                self.assertEqual(self.view(asked, ["RouteInput"], 22122), [])
                restored += 1
        self.assertEqual((checked, restored, caught), (384, 96, 16))

    def test_a_writer_alone_cannot_switch_event_and_resume(self):
        # Keep the submitted input and all twelve seals. Give the local
        # peek and worker a matching but impossible account of Step.
        cases = []
        for helper, submissions, logs in self.submissions67():
            state = self.finish67(self.delivery67(helper)[2])[1]
            reads, proof = self.walk(state)
            rows, verdict = evidence(submissions, False, "local68", 22070, reads.views[0], proof, logs)
            cases.append((rows, verdict))
            if submissions[1]:
                # Resume preserved Step. An extra Event with the same
                # writer must not make the two empty journals admissible.
                extra = [("Event67", "resume67", "query-send", "Empty")]
                journal = "Empty"
                events, writer = "Empty", "Unknown"
            else:
                # Event erased Step. A row claiming that writer resumed
                # cannot restore an otherwise plausible pair of events.
                events, writer = "localEvents", "local68"
                journal = "otherJournal"
                extra = [("Resume67", "otherPending", "otherJob", "otherSource", "event67", journal),
                         ("ResumedAt67", "event67", events, writer)]
            # Even a second head at the same height with the requested
            # journal cannot supply it in place of the one checked at Start.
            head, = (r for r in rows if r[0] == "Head67")
            self.assertNotEqual(head[4], journal)
            mixed = [*extra, (*head[:4], journal, *head[5:])]
            for row in rows:
                if row[0] == "PeekAfter68":
                    row = (*row[:4], events)
                if row[0] == "Rest68":
                    row = (*row[:4], events, row[5], writer, row[7])
                mixed.append(row)
            cases.append((mixed, None))
        self.check_sample(cases, dict(Delivered=8, withheld=8))

    def test_one_worker_among_two_pause_heights_and_a_displaced_journal(self):
        cases = []
        worker = {"Read67", "PendingAtRest68", "Rest68", "OutcomeOnly67"}
        for helper, submitted, logs in self.observations():
            atom = atoms()
            views = {}
            for buffered, done in enumerate(self.delivery67(helper)[2:]):
                for writer, at in product(("local68", "alternate68"), (22100, 22101)):
                    state = self.finish67(done, writer)[1]
                    reads, proof = self.walk(state, at=at)
                    views[buffered, writer, at] = evidence(
                        submitted, buffered, writer, 22070, reads.views[0], proof, logs, atom=atom)

            for (buffered, writer, at), (rows, action) in views.items():
                other = "alternate68" if writer == "local68" else "local68"
                for key in ((1 - buffered, writer, at), (buffered, other, at)):
                    # A spare private replay must not displace an intact
                    # journal or name Step when the two writers look alike.
                    stale = views[key][0]
                    mixed = rows + [r for r in stale if r[0] not in worker]
                    cases.append((mixed, action))
                    for name in worker:
                        cases.append(([r for r in mixed if r[0] != name], None))

                # The later seal, peek and worker agree, but they belong
                # to a different observation from the verified history.
                later = views[buffered, writer, 22101 if at == 22100 else 22100][0]
                suffix = {"Copies68", "Sealed67", "Read67", "PendingAtRest68", "PeekAfter68", "Rest68"}
                earlier = [r for r in rows if r[0] not in suffix]
                cases.append((earlier + [r for r in later if r[0] in suffix | {"Head67"}], None))
        self.check_sample(cases, dict(Delivered=64, withheld=288))
