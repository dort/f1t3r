"""First observation after Pause 66 with only the surviving journal."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause66 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask66 import Ask66Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result65 import DESTINATIONS, OUTCOMES, evidence as outcome_evidence
from .test_model_spend_route_send65 import requests


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None,
             destination="DestinationAfter66", displaced=False, pause_writer="pause66",
             step_at=22000, pause_at=22000):
    """Compare the submitted Pause and delivery decision with the two readings and nine logs."""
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
                                     logs[:8], arrival, atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome65"], proof["rest66"]
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, pause_writer]
    rows.extend([
        ("Copies66", *copy(repeated), *copy(prior[0])),
        ("Confirmed65", atom(["helper", "send65", 21948]), atom([target]),
         atom(["OwnerConfirmed", "send65", "held65", "owner65"])),
        ("Pause66", "helper", "66", "Rests", pause_writer, atom(cursor)),
        ("Sealed65", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read65", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter66", str(at), str(number), atom(job), atom(events)),
        ("Rest66", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[8])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest66", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, step_at], ["Pause", pause_writer, pause_at]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        sources = [r.full[2][1] for r in requests(args, ref)]
        pending = ["held65", "input67", "query-send"]
        expected = [["Buffered", "input67", 21970], ["Recorded", "owner65", when], *suffix]
        rows.extend([
            ("Buffer67", *sources, atom(pending)),
            ("Queued67", atom(job[1] if job else [])),
            ("BufferedAt67", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt65", "resume65", atom(suffix), writer))
    else:
        writer = "Unknown"
    *history, _, _, route, step, start_id = verdict
    return rows, ("Delivered" if logs[8] else "NoArrival", *history, route, step, start_id, "Paused", pause_writer, writer)


class Pause66Fixture(Ask66Fixture):
    model = pause.MODEL
    pages = Reads
    recovery = staticmethod(pause.recover)

    def examples66(self):
        _, _, previous = self.examples64()
        helper, ref, *_ = self.helper65(previous, B)
        direct, queued = (self.finish65(done)[1] for done in self.delivery65(helper)[2:])
        return ref, direct, queued

    def pauses66(self):
        for client, previous in self.pauses64():
            helper = self.helper65(previous, client)[0]
            for done in self.delivery65(helper)[2:]:
                yield client, self.finish65(done)[1]

    def submissions65(self):
        helper63, commands, earlier = next(self.submissions63())
        for done in self.delivery63(helper63)[2:]:
            previous = self.finish63(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper65(previous, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
                yield helper, submissions, earlier + (delivered,)


class Pause66Tests(Pause66Fixture):
    def test_rendered_pause_reconstructs_the_grant_even_after_rollback(self):
        def history():
            for client, previous in self.pauses64():
                asked = self.after_pause64(previous, client)[1]
                won, _, phases = self.outcomes65(asked, client)
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send65"]
                yield won, target, self.delivery65(phases[-1])[:2]

        counts = self.check_rendered_pause(66, 30, 22000, 33, history(), self.finish65, 21970)
        self.assertEqual(counts, (12288, 2048, 8))

    def test_direct_through_rollback_or_outcome_31(self):
        self.check_gaps(False)

    def test_buffered_through_outcome_31(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Exercise every surviving input journal with both earlier
        # winners, both new winners and both response encodings.
        examples = {}
        for client, previous in self.pauses64():
            examples.setdefault((client, previous[7][0][1]), previous)
        self.assertEqual(len(examples), 22)
        races = replays = 0
        for previous, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper = self.helper65(previous, client, encoding)[0]
            state = self.finish65(self.delivery65(helper)[2 + buffered])[1]
            changes = self.after_pause66(state, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RoutePause66"], self.later_at), [])
            if not buffered:
                rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 22021, "Restored")
                changes = (*changes, rollback)
            schedules, runs = self.replay_gaps(state, changes, heads=(30, 31))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (9240 if buffered else 11_088, 3696))

    def test_first_peek_survives_reused_reply_and_four_consecutive_writes(self):
        for previous, client, buffered in product(self.examples64()[1:], (A, B), (False, True)):
            helper = self.helper65(previous, client)[0]
            state = self.finish65(self.delivery65(helper)[2 + buffered])[1]
            heard, asked, won, _, noted = self.after_pause66(state, client)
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
                self.assertEqual(proof["rest66"], expected["rest66"])
                self.assertEqual(proof["outcome65"], expected["outcome65"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_timeouts_heads_and_fourteenth_request_capacity(self):
        ref, direct, queued = self.examples66()
        for state in (direct, queued):
            self.check_timeouts(state)
            self.check_request_capacity(state, ref, "outcome65")
            self.check_heads(state, self.after_pause66(state, B)[-1], head=30)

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

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # After comparing exact bytes the two encodings project
            # alike. With direct input and no Buffer both writers disappear.
            distinct = 320 + 2 * (32 + 352)
            controls = mutations + 45 * 24 + 2 * distinct + 768
            self.assertEqual(counts, dict(Delivered=256 * distinct, NoArrival=256 * distinct, withheld=controls))

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.pause_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:9], v[-1]), verify)
        # Of 704 histories, 64 resumed at 65. For each writer the
        # journal survives those 64 and all 704 with Buffer 67.
        arrivals = product(("Delivered", "NoArrival"), repeat=9)
        writers = {"local66": 768, "alternate66": 768, "Unknown": 1280}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        self.assertEqual(layouts, 24)
        self.assertEqual(withheld, mutations + 45 * layouts + 2 * 2816 + 1536)

    def pause_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper65(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, held in zip((False, True), self.delivery65(helper)[:2], strict=True):
            when = 21970 + encoding
            done = self.apply(held, "owner", ["Confirm", "held65", [target]], "owner65", when, "Recorded")
            twins = []
            for writer in ("local66", "alternate66"):
                local, state = self.finish65(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 22000, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause66"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 30, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 22000))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk66"], 22000)[:33])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "rest66"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual("pending_input" in item, key == "outcome65")
                item = proof["outcome65"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 30, 30, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send65", "held65", "owner65"])
                pending = ["held65", "input67", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input67", 21970], ["Recorded", "owner65", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 22000], ["Pause", "pause66", 22000]])
                self.assertEqual(proof["rest66"], dict(observed=22000, number=66, job=job, events=events,
                    pause="pause66", step=writer if events else None, confirmed=when if buffered else None))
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
                                                   recover=pause.recover, height=22000)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAfter66"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler65", destination) else r for r in rows], None, False
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest66"], changed["rest66"])
                    self.assertEqual(dict(proof, rest66=changed["rest66"]), changed)
                    yield evidence(submissions, buffered, writer, when, view, changed, full)[0], None, False

    def test_submitted_pause_and_visible_heights_against_the_same_fourteen_requests(self):
        cases = []
        for helper, submissions, full in self.submissions65():
            target = submissions[-1]
            for buffered, held in zip((False, True), self.delivery65(helper)[:2], strict=True):
                def finish(when=21970, writer="pause66", at=22000):
                    done = self.apply(held, "owner", ["Confirm", "held65", [target]], "owner65", when, "Recorded")
                    local = self.apply(done, "agent", ["Step"], "local66", 22000, "Ask")
                    command = ["Answer", ["Number", 66], ["Rests"]]
                    return self.apply(local, "helper", command, writer, at, "Pause")

                original = finish()
                reads, proof = self.walk(original, at=22001)
                expected = submissions, buffered, "local66", 21970
                facts, decision = evidence(*expected, reads.views[0], proof, full)
                cases.append((facts, decision))
                cases.append(([r for r in facts if r[0] != "PendingAtRest66"], None))
                for kind in ("DestinationSend65", "DestinationAt66"):
                    cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter66" else r for r in facts], None))
                for other, retained in ((finish(writer="otherPause"), True), (finish(21971), buffered),
                                        (finish(at=22001), buffered or submissions[1])):
                    self.assertEqual(other != original, retained)
                    if retained:
                        moved, changed = self.walk(other, at=22001)
                        self.assertNotEqual(changed["rest66"], proof["rest66"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(changed[key]["request_body"], proof[key]["request_body"])
                        cases.append((evidence(*expected, moved.views[0], changed, full)[0], None))
        self.assertEqual(len(cases), 100)
        self.check_sample(cases, dict(Delivered=16, withheld=84))

    def test_pending_67_excludes_intact_journals_even_with_the_same_fourteen_requests(self):
        cases = []
        for helper, submissions, full in self.submissions65():
            direct, queued = (self.finish65(done)[1] for done in self.delivery65(helper)[2:])
            intact, old = self.walk(direct)
            current, proof = self.walk(queued)
            a, b = intact.views[0], current.views[0]
            self.assertEqual(a[:2], b[:2])
            for key in (*KEYS, *OUTCOMES):
                self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
            expected = submissions, True, "local66", 21970
            cases.append(evidence(*expected, b, proof, full))

            # Keep the live job and events. Substitute the entire
            # history from the schedule without Buffer 67.
            mixed = [*b[:3], *a[3:]]
            invented = dict(old, rest66=proof["rest66"], outcome65=dict(proof["outcome65"], buffer=a[3]))

            def splice(command, reply):
                if command == ["RoutePause66"]:
                    reply["details"][1] = mixed

            with self.assertRaises(ValueError):
                self.walk(queued, edit=splice)
            cases.append((evidence(*expected, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 16)
        self.check_sample(cases, dict(Delivered=8, withheld=8))

    def test_runner_only_at_rest_and_no_repeat_after_rollback(self):
        for client, previous in zip((A, B), self.examples64()[1:], strict=True):
            earlier = self.after_pause64(previous, client)
            helper, _, _, target = self.helper65(previous, client)
            held, queued, done, recorded = self.delivery65(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause66"], 22000), [])
            for pending in (done, recorded):
                local, state = self.finish65(pending)
                self.assertEqual(self.view(local, ["RoutePause66"], 22000), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause66"], "read", 22000),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 22000, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 22000, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 22000, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 22000, "Ignored")

    def test_same_width_step_and_pause_replies_are_not_interchangeable(self):
        # Step, Pause and the helper outcome all return 37 fields at
        # head 30. The Step also shares the entire private prefix.
        for previous, client in product(self.examples64()[1:], (A, B)):
            helper = self.helper65(previous, client)[0]
            outcome = self.view(helper, ["RouteResult65"], self.observed)
            for done in self.delivery65(helper)[2:]:
                local, rested = self.finish65(done)
                step = self.view(local, ["RouteAsk66"], self.observed)
                closed = self.view(rested, ["RoutePause66"], self.observed)
                self.assertEqual((len(step), len(closed), len(outcome)), (37, 37, 37))
                self.assertEqual(step[:33], closed[4:])
                for wrong in (outcome, step, step[:4] + closed[4:], closed[:4] + step[4:]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RoutePause66"])
                        reply["details"][1] = wrong

                    reads = Reads(rested, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        pause.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RoutePause66"]])

    def test_missing_and_reused_journal_writers_stop_before_paging(self):
        _, direct, queued = self.examples66()
        for state, path in ((direct, (2, 2, 0, 1)), (direct, (3, 1, 4, 1)), (queued, (2, 2, 2, 1))):
            for writer in (None, [], {}, False, "", "send65", "pause66", "input65"):
                def edit(command, reply):
                    self.assertEqual(command, ["RoutePause66"])
                    replace(reply["details"][1], path, writer)

                reads = Reads(state, self.observed, edit)
                with self.subTest(path=path, writer=writer), self.assertRaisesRegex(ValueError, "writer"):
                    pause.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RoutePause66"]])

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause66"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause66(", (
                ("index.nth(0) == 30", "true"), ('["Number", 67]', '["Number", 65]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart65!(", "routeStart63!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 33)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal58", "journal56", "journal54", "journal52", "journal50", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_delayed_peek_distinguishes_observation_from_retained_local_heights(self):
        cases = []
        for helper, submissions, logs in self.submissions65():
            for done in self.delivery65(helper)[2:]:
                step = self.apply(done, "agent", ["Step"], "local66", 21999, "Ask")
                command = ["Answer", ["Number", 66], ["Rests"]]
                state = self.apply(step, "helper", command, "laterPause", 22001, "Pause")
                reads, proof = self.walk(state, at=22020)
                rest = proof["rest66"]
                self.assertEqual((rest["pause"], rest["observed"]), ("laterPause", 22020))
                args = submissions, bool(done[2]), "local66", 21970, reads.views[0], proof, logs
                submitted = dict(pause_writer="laterPause", step_at=21999, pause_at=22001)
                original = evidence(*args, **submitted)
                cases.append(original)
                for field in ("step_at", "pause_at"):
                    wrong = evidence(*args, **dict(submitted, **{field: 22020}))
                    if submissions[1] or done[2]:
                        self.assertNotEqual(original[0], wrong[0])
                        cases.append((wrong[0], None))
                    else:
                        # Direct input without Buffer loses both heights.
                        self.assertEqual(rest["events"], [])
                        self.assertEqual(original, wrong)
        self.assertEqual(len(cases), 40)
        self.check_sample(cases, dict(Delivered=16, withheld=24))

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 128):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i + 128]))
            self.assertEqual(counts, expected)

    def test_all_nine_destinations_are_independent_of_the_surviving_step(self):
        cases = []
        # Give each earlier log mask to both Step writers and both
        # outcomes of send65. Cover direct, resumed and displaced turns.
        for code, (helper, submissions, full) in enumerate(self.submissions65()):
            for buffered, done in enumerate(self.delivery65(helper)[2:]):
                for writer in ("local66", "alternate66"):
                    state = self.finish65(done, writer)[1]
                    reads, proof = self.walk(state)

                    def make(logs):
                        return evidence(submissions, buffered, writer, 21970, reads.views[0], proof, logs)

                    empty = ([],) * 9
                    rows, _ = make(full)
                    cuts = self.destination_logs(make, make(full), full, empty,
                                                 [*DESTINATIONS, "DestinationAfter66"], challenge=False)
                    for mask, case in enumerate(cuts):
                        # Bit zero is send65. Exercise every mask on the
                        # buffered path and on both input paths without it.
                        if (mask >> 1) % 4 == code % 4 and (not buffered or (mask >> 3) % 2 == code // 4):
                            cases.append(case)
                    for name in ("Copies66", "Confirmed65", "Pause66", "Sealed65", "Read65",
                                 "PendingAtRest66", "PeekAfter66", "Rest66", "DestinationAfter66"):
                        cases.append(([r for r in rows if r[0] != name], None))
                    for route in submissions[3]:
                        cases.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler65", route) else r
                                       for r in rows], None))
                    cases.append((make((*full[:8], full[7]))[0], None))
                    cases.append((make((*full[:8], full[8] * 2))[0], None))
        cuts = product(*[("Delivered", "NoArrival")] * 9, ("local66", "alternate66", "Unknown"))
        self.assertEqual(Counter((*v[:9], v[-1]) for _, v in cases if v), dict.fromkeys(cuts, 2))
        self.check_sample(cases, dict(Delivered=1536, NoArrival=1536, withheld=416))

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.examples66()
        extra = []
        for n, turn in zip(range(27, 31), range(59, 66, 2), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RoutePause66"], direct, queued, extra=extra)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 29),
            (direct, (4, 0), 31), (direct, (4, 2, "Send"), ["helper", "send63", 21848]),
            (direct, (4, 2, "s65"), ["Released"]),
            (direct, (8, ("note65", "send65")), direct[8]["note63", "send63"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 31)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 31)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 30)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send63"), (direct, (7, 2, 2), "held63"),
            (direct, (7, 2, 3), "owner63"), (direct, (7, 2, 5), 21947), (direct, (7, 2, 6, 2), 21999),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21969),
            (queued, (7, 1, 3, 1), "pause64"), (queued, (7, 1, 3, 2), 22001),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause66"], 22000), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause66"], 22000))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_worker_rejects_mixed_seals_and_invented_trails_before_paging(self):
        _, direct, queued = self.examples66()
        lost = [(3,), (36, 2, 1), (36, 2, 2), (36, 3)]
        for offset in range(4, 36, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        turns = [(i,) for i in range(0, 36, 4)] + [(36, 0)]
        overlaps = [side for i, turn in enumerate(turns[1:]) for side in ((4 * i + 1,), turn)]
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause54"), (direct, (0, 1, 0), 21999),
            (direct, (0, 1, 2), 31), (direct, (0, 1, 4, 0, 1), "s53"),
            *((direct, (*side, 1, 0), 21999) for side in overlaps),
            *((direct, (*side, 1, 2), 30 - i // 2 - 1 - i % 2) for i, side in enumerate(overlaps)),
            *((direct, (*side, 0, 0, 3), "other") for side in overlaps),
            *((direct, (*side, 1, 3, 6), 21220) for side in overlaps),
            *((direct, (*side, 1, 4, 1, 2, 1), "send45") for side in overlaps),
            (direct, (36, 1, 1, 2), 22), (direct, (36,), []), (direct, (36,), None),
            (direct, (2, 0, 1), 64), (direct, (2, 0, 1), 66.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21947), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21999), (direct, (2, 2, 1, 2), 22001), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause66"), (direct, (3, 1, 1, 2), 21901),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner63"),
            (queued, (2, 2, 2, 1), "input67"), (queued, (2, 2, 2, 1), "input65"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), f"pause{n}") for n in range(46, 67, 2)),
            *((direct, (2, 2, 0, 1), f"send{n}") for n in range(45, 66, 2)),
        ):
            def edit(command, reply):
                self.assertEqual(command, ["RoutePause66"])
                before = reply["details"][1]
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                replace(reply["details"][1], path, value)

            reads = Reads(state, self.observed, edit)
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.fail("accepted a changed first observation")

    def wide_pauses66(self):
        for width, inputs, state, ref in self.wide_deliveries65():
            job = state[2]
            if job and (job[0] == "Held" or job[2]):
                continue
            step = self.apply(state, "agent", ["Step"], "24".zfill(width), 22000, "Ask")
            command = ["Answer", ["Number", 66], ["Rests"]]
            yield width, inputs, self.apply(step, "helper", command, "25".zfill(width), 22000, "Pause"), ref

    def test_wide_pause_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, inputs, state, ref in self.wide_pauses66():
            counts[width, inputs, bool(state[2])] += 1
            self.check_request_capacity(state, ref, "outcome65")
            _, proof = self.walk(state)
            rest = proof["rest66"]
            self.assertEqual(rest["pause"], "25".zfill(width))
            self.assertEqual(rest["step"], "24".zfill(width) if inputs[1] or state[2] else None)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), product((False, True), repeat=2), (False, True)), 4))

    def test_first_read_at_input67_needs_all_eleven_seals(self):
        # Restore the consumed job only inside a private reconstruction
        # of the earlier Rest. The live input has already consumed it.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 22022)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause66"], 22022)

        checked = restored = caught = 0
        for client, state in self.pauses66():
            expected = self.view(state, ["RoutePause66"], 22022)
            self.assertEqual(len(expected), 37)
            for opened, live in enumerate(self.after_pause66(state, client)[:2]):
                self.assertEqual(self.view(live, ["RoutePause66"], 22022), [])
                self.assertEqual(self.view(live, ["RouteInput65"], 22022), [])
                short = self.view(live, ["RouteOpening"], 22022)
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
                    self.assertEqual(self.view(wrong, ["RouteOpening"], 22022), short)
                    self.assertEqual(project(wrong), [])
                    caught += 1
            if not state[2]:
                rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 22000, "Restored")
                event = ["Event", ["Number", 67], "roll", "query-send"]
                heard = self.apply(rolled, "agent", event, "event67", 22022, "Hear")
                self.assertEqual(self.view(heard, ["RouteInput"], 22022)[-1], ["Restored", rolled[1]])
                self.assertEqual(project(heard), expected)
                asked = self.apply(heard, "agent", ["Step"], "ask67", 22022, "Ask")
                self.assertEqual(asked[2], ["Question", "event67", "ask67"])
                self.assertEqual(self.view(asked, ["RouteInput"], 22022), [])
                restored += 1
        self.assertEqual((checked, restored, caught), (8192, 2048, 4))

    def test_a_writer_alone_cannot_switch_event_and_resume(self):
        # Keep the submitted input and all eleven seals. Give the local
        # peek and worker a matching but impossible account of Step.
        cases = []
        for helper, submissions, logs in self.submissions65():
            state = self.finish65(self.delivery65(helper)[2])[1]
            reads, proof = self.walk(state)
            rows, verdict = evidence(submissions, False, "local66", 21970, reads.views[0], proof, logs)
            cases.append((rows, verdict))
            if submissions[1]:
                # Resume preserved Step. An extra Event with the same
                # writer must not make the two empty journals admissible.
                extra = ("Event65", "resume65", "query-send", "Empty")
                events, writer = "Empty", "Unknown"
            else:
                # Event erased Step. A row claiming that writer resumed
                # cannot restore an otherwise plausible pair of events.
                events, writer = "localEvents", "local66"
                extra = ("ResumedAt65", "event65", events, writer)
            mixed = [extra]
            for row in rows:
                if row[0] == "PeekAfter66":
                    row = (*row[:4], events)
                if row[0] == "Rest66":
                    row = (*row[:4], events, row[5], writer, row[7])
                mixed.append(row)
            cases.append((mixed, None))
        self.check_sample(cases, dict(Delivered=8, withheld=8))
