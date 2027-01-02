"""First runner read after Pause 64, without a receipt for the local Step."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause64 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask64 import Ask64Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result63 import DESTINATIONS, OUTCOMES, evidence as outcome_evidence
from .test_model_spend_route_send63 import requests


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None,
             destination="DestinationAfter64", displaced=False, pause_writer="pause64",
             step_at=21900, pause_at=21900):
    """Compare the submitted Pause and delivery decision with the two readings and eight logs."""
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
                                     logs[:7], arrival, atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome63"], proof["rest64"]
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, pause_writer]
    rows.extend([
        ("Copies64", *copy(repeated), *copy(prior[0])),
        ("Confirmed63", atom(["helper", "send63", 21848]), atom([target]),
         atom(["OwnerConfirmed", "send63", "held63", "owner63"])),
        ("Pause64", "helper", "64", "Rests", pause_writer, atom(cursor)),
        ("Sealed63", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read63", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter64", str(at), str(number), atom(job), atom(events)),
        ("Rest64", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[7])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest64", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, step_at], ["Pause", pause_writer, pause_at]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        sources = [r.full[2][1] for r in requests(args, ref)]
        pending = ["held63", "input65", "query-send"]
        expected = [["Buffered", "input65", 21870], ["Recorded", "owner63", when], *suffix]
        rows.extend([
            ("Buffer65", *sources, atom(pending)),
            ("Queued65", atom(job[1] if job else [])),
            ("BufferedAt65", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt63", "resume63", atom(suffix), writer))
    else:
        writer = "Unknown"
    *history, _, _, route, step, start_id = verdict
    return rows, ("Delivered" if logs[7] else "NoArrival", *history, route, step, start_id, "Paused", pause_writer, writer)


class Pause64Fixture(Ask64Fixture):
    model = pause.MODEL
    pages = Reads
    recovery = staticmethod(pause.recover)

    def examples64(self):
        _, _, previous = self.examples62()
        helper, ref, *_ = self.helper63(previous, B)
        direct, queued = (self.finish63(done)[1] for done in self.delivery63(helper)[2:])
        return ref, direct, queued

    def pauses64(self):
        for client, previous in self.pauses62():
            helper = self.helper63(previous, client)[0]
            for done in self.delivery63(helper)[2:]:
                yield client, self.finish63(done)[1]

    def submissions63(self):
        helper61, commands, earlier = next(self.submissions61())
        for done in self.delivery61(helper61)[2:]:
            pause62 = self.finish61(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper63(pause62, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause62[2]), ref, handlers, answer, row, target
                yield helper, submissions, earlier + (delivered,)


class Pause64Tests(Pause64Fixture):
    def test_direct_after_east_through_outcome_30_or_rollback(self):
        self.check_gaps(A, False)

    def test_direct_after_west_through_outcome_30_or_rollback(self):
        self.check_gaps(B, False)

    def test_buffered_after_east_through_outcome_30(self):
        self.check_gaps(A, True)

    def test_buffered_after_west_through_outcome_30(self):
        self.check_gaps(B, True)

    def check_gaps(self, winner, buffered):
        races = replays = 0
        for client, state in self.pauses64():
            if client != winner or bool(state[2]) != buffered:
                continue
            changes = self.after_pause64(state, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RoutePause64"], 21927), [])
            if not buffered:
                rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21921, "Restored")
                changes = (*changes, rollback)
            schedules, runs = self.replay_gaps(state, changes, heads=(29, 30))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (53_760 if buffered else 64_512, 21_504))

    def test_rendered_pause_reconstructs_the_grant_even_after_rollback(self):
        def history():
            for client, previous in self.pauses62():
                asked = self.after_pause62(previous, client)[1]
                won, _, phases = self.outcomes63(asked, client)
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send63"]
                yield won, target, self.delivery63(phases[-1])[:2]

        counts = self.check_rendered_pause(64, 29, 21900, 29, history(), self.finish63, 21870)
        self.assertEqual(counts, (6144, 1024, 8))

    def test_timeouts_heads_and_thirteenth_request_capacity(self):
        ref, direct, queued = self.examples64()
        for state in (direct, queued):
            self.check_timeouts(state)
            self.check_request_capacity(state, ref, "outcome63")
            self.check_heads(state, self.after_pause64(state, B)[-1], head=29)

    def test_submitted_pause_and_visible_heights_against_the_same_thirteen_requests(self):
        cases = []
        for helper, submissions, full in self.submissions63():
            target = submissions[-1]
            for buffered, held in zip((False, True), self.delivery63(helper)[:2], strict=True):
                def finish(when=21870, writer="pause64", at=21900):
                    done = self.apply(held, "owner", ["Confirm", "held63", [target]], "owner63", when, "Recorded")
                    local = self.apply(done, "agent", ["Step"], "local64", 21900, "Ask")
                    command = ["Answer", ["Number", 64], ["Rests"]]
                    return self.apply(local, "helper", command, writer, at, "Pause")

                original = finish()
                reads, proof = self.walk(original, at=21901)
                expected = submissions, buffered, "local64", 21870
                facts, decision = evidence(*expected, reads.views[0], proof, full)
                cases.append((facts, decision))
                cases.append(([r for r in facts if r[0] != "PendingAtRest64"], None))
                for kind in ("DestinationSend63", "DestinationAt64"):
                    cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter64" else r for r in facts], None))
                for other, retained in ((finish(writer="otherPause"), True), (finish(21871), buffered),
                                        (finish(at=21901), buffered or submissions[1])):
                    self.assertEqual(other != original, retained)
                    if retained:
                        moved, changed = self.walk(other, at=21901)
                        self.assertNotEqual(changed["rest64"], proof["rest64"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(changed[key]["request_body"], proof[key]["request_body"])
                        cases.append((evidence(*expected, moved.views[0], changed, full)[0], None))
        self.assertEqual(len(cases), 100)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=84))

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
            distinct = 144 + 2 * (16 + 160)
            controls = mutations + 36 * 22 + 2 * distinct + 352
            self.assertEqual(counts, dict(Delivered=128 * distinct, NoArrival=128 * distinct, withheld=controls))

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.pause_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        outcomes, layouts, withheld = self.compare_at63(
            client53, client55, scenarios, lambda v: (*v[:8], v[-1]), verify)
        # Of 320 histories, 32 resumed at 63. For each writer the
        # journal survives those 32 and all 320 with Buffer 65.
        arrivals = product(("Delivered", "NoArrival"), repeat=8)
        writers = {"local64": 352, "alternate64": 352, "Unknown": 576}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        self.assertEqual(layouts, 22)
        self.assertEqual(withheld, mutations + 36 * layouts + 2 * 1280 + 704)

    def pause_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper63(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, held in zip((False, True), self.delivery63(helper)[:2], strict=True):
            when = 21870 + encoding
            done = self.apply(held, "owner", ["Confirm", "held63", [target]], "owner63", when, "Recorded")
            twins = []
            for writer in ("local64", "alternate64"):
                local, state = self.finish63(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21900, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause64"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 29, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21900))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk64"], 21900)[:29])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "rest64"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual("pending_input" in item, key == "outcome63")
                item = proof["outcome63"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 29, 29, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send63", "held63", "owner63"])
                pending = ["held63", "input65", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input65", 21870], ["Recorded", "owner63", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 21900], ["Pause", "pause64", 21900]])
                self.assertEqual(proof["rest64"], dict(observed=21900, number=64, job=job, events=events,
                    pause="pause64", step=writer if events else None, confirmed=when if buffered else None))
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
                                                   recover=pause.recover, height=21900)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAfter64"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler63", destination) else r for r in rows], None, False
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest64"], changed["rest64"])
                    self.assertEqual(dict(proof, rest64=changed["rest64"]), changed)
                    yield evidence(submissions, buffered, writer, when, view, changed, full)[0], None, False

    def test_pending_65_excludes_intact_journals_even_with_the_same_thirteen_requests(self):
        cases = []
        for helper, submissions, full in self.submissions63():
            direct, queued = (self.finish63(done)[1] for done in self.delivery63(helper)[2:])
            intact, old = self.walk(direct)
            current, proof = self.walk(queued)
            a, b = intact.views[0], current.views[0]
            self.assertEqual(a[:2], b[:2])
            for key in (*KEYS, *OUTCOMES):
                self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
            expected = submissions, True, "local64", 21870
            cases.append(evidence(*expected, b, proof, full))

            # Keep the live job and events. Substitute the entire
            # history from the schedule without Buffer 65.
            mixed = [*b[:3], *a[3:]]
            invented = dict(old, rest64=proof["rest64"], outcome63=dict(proof["outcome63"], buffer=a[3]))

            def splice(command, reply):
                if command == ["RoutePause64"]:
                    reply["details"][1] = mixed

            with self.assertRaises(ValueError):
                self.walk(queued, edit=splice)
            cases.append((evidence(*expected, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 16)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=8))

    def test_runner_only_at_rest_and_no_repeat_after_rollback(self):
        for client, previous in zip((A, B), self.examples62()[1:], strict=True):
            earlier = self.after_pause62(previous, client)
            helper, _, _, target = self.helper63(previous, client)
            held, queued, done, recorded = self.delivery63(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause64"], 21900), [])
            for pending in (done, recorded):
                local, state = self.finish63(pending)
                self.assertEqual(self.view(local, ["RoutePause64"], 21900), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause64"], "read", 21900),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 21900, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 21900, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 21900, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21900, "Ignored")

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.examples64()
        extra = []
        for n, turn in zip((27, 28, 29), (59, 61, 63), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RoutePause64"], direct, queued, extra=extra)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 28),
            (direct, (4, 0), 30), (direct, (4, 2, "Send"), ["helper", "send61", 21748]),
            (direct, (4, 2, "s63"), ["Released"]),
            (direct, (8, ("note63", "send63")), direct[8]["note61", "send61"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 30)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 30)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 29)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send61"), (direct, (7, 2, 2), "held61"),
            (direct, (7, 2, 3), "owner61"), (direct, (7, 2, 5), 21847), (direct, (7, 2, 6, 2), 21899),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21869),
            (queued, (7, 1, 3, 1), "pause62"), (queued, (7, 1, 3, 2), 21901),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause64"], 21900), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause64"], 21900))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_same_width_step_and_pause_replies_are_not_interchangeable(self):
        # Step, Pause and the helper outcome all return 33 fields at
        # head 29. The Step also shares the entire private prefix.
        for previous, client in product(self.examples62()[1:], (A, B)):
            helper = self.helper63(previous, client)[0]
            outcome = self.view(helper, ["RouteResult63"], self.observed)
            for done in self.delivery63(helper)[2:]:
                local, rested = self.finish63(done)
                step = self.view(local, ["RouteAsk64"], self.observed)
                closed = self.view(rested, ["RoutePause64"], self.observed)
                self.assertEqual((len(step), len(closed), len(outcome)), (33, 33, 33))
                self.assertEqual(step[:29], closed[4:])
                for wrong in (outcome, step, step[:4] + closed[4:], closed[:4] + step[4:]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RoutePause64"])
                        reply["details"][1] = wrong

                    reads = Reads(rested, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        pause.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RoutePause64"]])

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.examples64()
        lost = [(3,), (32, 2, 1), (32, 2, 2), (32, 3)]
        for offset in range(4, 32, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        overlaps = [i for offset in range(0, 32, 4) for i in (offset + 1, offset + 4) if i < 32]
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause54"), (direct, (0, 1, 0), 21899),
            (direct, (0, 1, 2), 30), (direct, (0, 1, 4, 0, 1), "s53"),
            *((direct, (i, 1, 0), 21899) for i in overlaps),
            *((direct, (i, 1, 2), 29 - i // 4 - 1) for i in overlaps),
            (direct, (32, 0, 1, 2), 22), (direct, (32, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in range(1, 30, 4)),
            *((direct, (i, 1, 3, 6), 21220) for i in range(1, 30, 4)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in range(1, 30, 4)),
            (direct, (2, 0, 1), 62), (direct, (2, 0, 1), 64.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21847), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21899), (direct, (2, 2, 1, 2), 21901), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause64"), (direct, (3, 1, 1, 2), 21801),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner61"),
            (queued, (2, 2, 2, 1), "input65"), (queued, (2, 2, 2, 1), "input63"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), w) for w in (
                "owner63", "held63", "send63", "note63", "s63", "ask63", "resume63", "pause62", "local62",
                "send61", "pause60", "send59", "pause58", "send57", "pause56", "send55", "pause54", "send53", "pause52", "send51",
                "pause50", "owner49", "pause48", "send47", "send45", "peek-21900", "peek-21921", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause64"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_missing_and_reused_journal_writers_stop_before_paging(self):
        _, direct, queued = self.examples64()
        for state, path in ((direct, (2, 2, 0, 1)), (direct, (3, 1, 4, 1)), (queued, (2, 2, 2, 1))):
            for writer in (None, [], {}, False, "", "send63", "pause64", "input63"):
                def edit(command, reply):
                    self.assertEqual(command, ["RoutePause64"])
                    replace(reply["details"][1], path, writer)

                reads = Reads(state, self.observed, edit)
                with self.subTest(path=path, writer=writer), self.assertRaisesRegex(ValueError, "writer"):
                    pause.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RoutePause64"]])

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause64"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause64(", (
                ("index.nth(0) == 29", "true"), ('["Number", 65]', '["Number", 63]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart63!(", "routeStart61!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 29)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal56", "journal54", "journal52", "journal50", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def wide_pauses64(self):
        for width, resumed, done, ref in self.wide_deliveries63():
            if done[2] and (done[2][0] == "Held" or done[2][2]):
                continue
            step = self.apply(done, "agent", ["Step"], "12".zfill(width), 21900, "Ask")
            command = ["Answer", ["Number", 64], ["Rests"]]
            state = self.apply(step, "helper", command, "13".zfill(width), 21900, "Pause")
            yield width, resumed, state, ref

    def test_wide_pause_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, state, ref in self.wide_pauses64():
            counts[width, resumed, bool(state[2])] += 1
            self.check_request_capacity(state, ref, "outcome63")
            _, proof = self.walk(state)
            rest = proof["rest64"]
            self.assertEqual(rest["pause"], "13".zfill(width))
            self.assertEqual(rest["step"], "12".zfill(width) if resumed or state[2] else None)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), (False, True), (False, True)), 2))

    def test_delayed_peek_distinguishes_observation_from_retained_local_heights(self):
        cases = []
        for helper, submissions, logs in self.submissions63():
            for done in self.delivery63(helper)[2:]:
                step = self.apply(done, "agent", ["Step"], "local64", 21899, "Ask")
                command = ["Answer", ["Number", 64], ["Rests"]]
                state = self.apply(step, "helper", command, "laterPause", 21901, "Pause")
                reads, proof = self.walk(state, at=21920)
                rest = proof["rest64"]
                self.assertEqual((rest["pause"], rest["observed"]), ("laterPause", 21920))
                args = submissions, bool(done[2]), "local64", 21870, reads.views[0], proof, logs
                submitted = dict(pause_writer="laterPause", step_at=21899, pause_at=21901)
                original = evidence(*args, **submitted)
                cases.append(original)
                for field in ("step_at", "pause_at"):
                    wrong = evidence(*args, **dict(submitted, **{field: 21920}))
                    if submissions[1] or done[2]:
                        self.assertNotEqual(original[0], wrong[0])
                        cases.append((wrong[0], None))
                    else:
                        # Direct input without Buffer loses both heights.
                        self.assertEqual(rest["events"], [])
                        self.assertEqual(original, wrong)
        self.assertEqual(len(cases), 40)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=24))

    def test_first_read_at_input65_needs_the_tenth_seal(self):
        # After Hear the job is gone. Compare a private reconstruction
        # from that same input snapshot with the earlier, direct peek.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21922)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause64"], 21922)

        checked = restored = caught = 0
        for client, state in self.pauses64():
            expected = self.view(state, ["RoutePause64"], 21922)
            self.assertEqual(len(expected), 33)
            for opened, live in enumerate(self.after_pause64(state, client)[:2]):
                self.assertEqual(self.view(live, ["RoutePause64"], 21922), [])
                short = self.view(live, ["RouteOpening"], 21922)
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
                    self.assertEqual(self.view(wrong, ["RouteOpening"], 21922), short)
                    self.assertEqual(project(wrong), [])
                    caught += 1
            if not state[2]:
                rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21900, "Restored")
                event = ["Event", ["Number", 65], "roll", "query-send"]
                heard = self.apply(rolled, "agent", event, "event65", 21922, "Hear")
                self.assertEqual(self.view(heard, ["RouteInput"], 21922)[-1], ["Restored", rolled[1]])
                self.assertEqual(project(heard), expected)
                asked = self.apply(heard, "agent", ["Step"], "ask65", 21922, "Ask")
                self.assertEqual(asked[2], ["Question", "event65", "ask65"])
                self.assertEqual(self.view(asked, ["RouteInput"], 21922), [])
                restored += 1
        self.assertEqual((checked, restored, caught), (4096, 1024, 4))
