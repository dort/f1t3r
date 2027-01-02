"""First runner read after Pause 62, without a receipt for the local Step."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause62 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask62 import Ask62Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result61 import DESTINATIONS, OUTCOMES, evidence as outcome_evidence
from .test_model_spend_route_send61 import requests


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None,
             destination="DestinationAfter62", displaced=False):
    """Compare the submitted Pause and delivery decision with the two readings and seven logs."""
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
                                     logs[:6], arrival, atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome61"], proof["rest62"]
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, "pause62"]
    rows.extend([
        ("Copies62", *copy(repeated), *copy(prior[0])),
        ("Confirmed61", atom(["helper", "send61", 21748]), atom([target]),
         atom(["OwnerConfirmed", "send61", "held61", "owner61"]), atom(cursor), "pause62"),
        ("Sealed61", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read61", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter62", str(at), str(number), atom(job), atom(events)),
        ("Rest62", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[6])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest62", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, 21800], ["Pause", "pause62", 21800]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        sources = [r.full[2][1] for r in requests(args, ref)]
        pending = ["held61", "input63", "query-send"]
        expected = [["Buffered", "input63", 21770], ["Recorded", "owner61", when], *suffix]
        rows.extend([
            ("Buffer63", *sources, atom(pending)),
            ("Queued63", atom(job[1] if job else [])),
            ("BufferedAt63", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt61", "resume61", atom(suffix), writer))
    else:
        writer = "Unknown"
    *history, _, _, route, step, start_id = verdict
    return rows, ("Delivered" if logs[6] else "NoArrival", *history, route, step, start_id, "Paused", "pause62", writer)


class Pause62Fixture(Ask62Fixture):
    model = pause.MODEL
    pages = Reads
    recovery = staticmethod(pause.recover)

    def examples62(self):
        _, _, previous = self.examples60()
        helper, ref, *_ = self.helper61(previous, B)
        direct, queued = (self.finish61(done)[1] for done in self.delivery61(helper)[2:])
        return ref, direct, queued

    def pauses62(self):
        for client, previous in self.pauses60():
            helper = self.helper61(previous, client)[0]
            for done in self.delivery61(helper)[2:]:
                yield client, self.finish61(done)[1]

    def submissions61(self):
        helper59, commands, earlier = next(self.submissions59())
        for done in self.delivery59(helper59)[2:]:
            pause60 = self.finish59(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                helper, ref, answer, target = self.helper61(pause60, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(pause60[2]), ref, handlers, answer, row, target
                yield helper, submissions, earlier + (delivered,)


class Pause62Tests(Pause62Fixture):
    def test_direct_after_east_through_outcome_29_or_rollback(self):
        self.check_gaps(A, False)

    def test_direct_after_west_through_outcome_29_or_rollback(self):
        self.check_gaps(B, False)

    def test_buffered_after_east_through_outcome_29(self):
        self.check_gaps(A, True)

    def test_buffered_after_west_through_outcome_29(self):
        self.check_gaps(B, True)

    def check_gaps(self, winner, buffered):
        races = replays = 0
        for client, state in self.pauses62():
            if client != winner or bool(state[2]) != buffered:
                continue
            changes = self.after_pause62(state, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RoutePause62"], 21827), [])
            if not buffered:
                rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21821, "Restored")
                changes = (*changes, rollback)
            schedules, runs = self.replay_gaps(state, changes, heads=(28, 29))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (26_880 if buffered else 32_256, 10_752))

    def test_rendered_pause_reconstructs_the_grant_even_after_rollback(self):
        def history():
            for client, previous in self.pauses60():
                asked = self.after_pause60(previous, client)[1]
                won, _, phases = self.outcomes61(asked, client)
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send61"]
                yield won, target, self.delivery61(phases[-1])[:2]

        counts = self.check_rendered_pause(62, 28, 21800, 25, history(), self.finish61, 21770)
        self.assertEqual(counts, (3072, 512, 8))

    def test_timeouts_heads_and_twelfth_request_capacity(self):
        ref, direct, queued = self.examples62()
        for state in (direct, queued):
            self.check_timeouts(state)
            self.check_request_capacity(state, ref, "outcome61")
            self.check_heads(state, self.after_pause62(state, B)[-1], head=28)

    def test_submitted_pause_and_visible_heights_against_the_same_twelve_requests(self):
        cases = []
        for helper, submissions, full in self.submissions61():
            target = submissions[-1]
            for buffered, held in zip((False, True), self.delivery61(helper)[:2], strict=True):
                def finish(when=21770, writer="pause62", at=21800):
                    done = self.apply(held, "owner", ["Confirm", "held61", [target]], "owner61", when, "Recorded")
                    local = self.apply(done, "agent", ["Step"], "local62", 21800, "Ask")
                    command = ["Answer", ["Number", 62], ["Rests"]]
                    return self.apply(local, "helper", command, writer, at, "Pause")

                original = finish()
                reads, proof = self.walk(original, at=21801)
                expected = submissions, buffered, "local62", 21770
                facts, decision = evidence(*expected, reads.views[0], proof, full)
                cases.append((facts, decision))
                cases.append(([r for r in facts if r[0] != "PendingAtRest62"], None))
                for kind in ("DestinationSend61", "DestinationAt62"):
                    cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter62" else r for r in facts], None))
                for other, retained in ((finish(writer="otherPause"), True), (finish(21771), buffered),
                                        (finish(at=21801), buffered or submissions[1])):
                    self.assertEqual(other != original, retained)
                    if retained:
                        moved, changed = self.walk(other, at=21801)
                        self.assertNotEqual(changed["rest62"], proof["rest62"])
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
        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Both encodings share a projection. The two Step writers
            # also coincide on the direct path without a pending job.
            distinct = 64 + 2 * (8 + 72)
            controls = 25_126 + 28 * 20 + 2 * distinct + 160
            self.assertEqual(counts, dict(Delivered=64 * distinct, NoArrival=64 * distinct, withheld=controls))

        outcomes, layouts, withheld = self.compare_at61(
            client53, client55, self.pause_cases, lambda v: (*v[:7], v[-1]), verify)
        # Of 144 histories, 16 resumed at 61. For each writer the
        # journal survives those 16 and all 144 with Buffer 63.
        arrivals = product(("Delivered", "NoArrival"), repeat=7)
        writers = {"local62": 160, "alternate62": 160, "Unknown": 256}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        # For each layout drop every fact, change every argument
        # and swap or double logs. For each walk vary both handlers
        # and exchange the Step writers when they survived Pause.
        self.assertEqual(layouts, 20)
        self.assertEqual(withheld, 25_126 + 28 * layouts + 2 * 576 + 320)

    def pause_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper61(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, held in zip((False, True), self.delivery61(helper)[:2], strict=True):
            when = 21770 + encoding
            done = self.apply(held, "owner", ["Confirm", "held61", [target]], "owner61", when, "Recorded")
            twins = []
            for writer in ("local62", "alternate62"):
                local, state = self.finish61(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21800, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause62"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 28, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21800))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk62"], 21800)[:25])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "rest62"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual("pending_input" in item, key == "outcome61")
                item = proof["outcome61"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 28, 28, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send61", "held61", "owner61"])
                pending = ["held61", "input63", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input63", 21770], ["Recorded", "owner61", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 21800], ["Pause", "pause62", 21800]])
                self.assertEqual(proof["rest62"], dict(observed=21800, number=62, job=job, events=events,
                    pause="pause62", step=writer if events else None, confirmed=when if buffered else None))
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
                                                   recover=pause.recover, height=21800)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAfter62"],
                                                 challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler61", destination) else r for r in rows], None
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest62"], changed["rest62"])
                    self.assertEqual(dict(proof, rest62=changed["rest62"]), changed)
                    yield evidence(submissions, buffered, writer, when, view, changed, full)[0], None

    def test_pending_63_excludes_intact_journals_even_with_the_same_twelve_requests(self):
        cases = []
        for helper, submissions, full in self.submissions61():
            direct, queued = (self.finish61(done)[1] for done in self.delivery61(helper)[2:])
            intact, old = self.walk(direct)
            current, proof = self.walk(queued)
            a, b = intact.views[0], current.views[0]
            self.assertEqual(a[:2], b[:2])
            for key in (*KEYS, *OUTCOMES):
                self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
            expected = submissions, True, "local62", 21770
            cases.append(evidence(*expected, b, proof, full))

            # Keep the live job and events. Substitute the entire
            # history from the schedule without Buffer 63.
            mixed = [*b[:3], *a[3:]]
            invented = dict(old, rest62=proof["rest62"], outcome61=dict(proof["outcome61"], buffer=a[3]))

            def splice(command, reply):
                if command == ["RoutePause62"]:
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
        for client, previous in zip((A, B), self.examples60()[1:], strict=True):
            earlier = self.after_pause60(previous, client)
            helper, _, _, target = self.helper61(previous, client)
            held, queued, done, recorded = self.delivery61(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause62"], 21800), [])
            for pending in (done, recorded):
                local, state = self.finish61(pending)
                self.assertEqual(self.view(local, ["RoutePause62"], 21800), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause62"], "read", 21800),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 21800, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 21800, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 21800, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21800, "Ignored")

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.examples62()
        self.check_missing_records(["RoutePause62"], direct, queued, extra=(
            (5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23), (8, ("note59", "send59")),
            (5, 28), (5, "routes", 28), (5, "sends", 27), (9, 24), (8, ("note61", "send61"))))
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 27),
            (direct, (4, 0), 29), (direct, (4, 2, "Send"), ["helper", "send59", 21648]),
            (direct, (4, 2, "s61"), ["Released"]),
            (direct, (8, ("note61", "send61")), direct[8]["note59", "send59"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 29)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 29)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 28)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send59"), (direct, (7, 2, 2), "held59"),
            (direct, (7, 2, 3), "owner59"), (direct, (7, 2, 5), 21747), (direct, (7, 2, 6, 2), 21799),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21769),
            (queued, (7, 1, 3, 1), "pause60"), (queued, (7, 1, 3, 2), 21801),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause62"], 21800), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause62"], 21800))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_same_width_step_and_pause_replies_are_not_interchangeable(self):
        # Both peeks have 29 fields at head 28. Only the latter
        # has a seal at 28 and the post-Pause journal for input 63.
        for previous in self.examples60()[1:]:
            helper = self.helper61(previous, B)[0]
            for done in self.delivery61(helper)[2:]:
                local, rested = self.finish61(done)
                step = self.view(local, ["RouteAsk62"], 21800)
                closed = self.view(rested, ["RoutePause62"], 21800)
                self.assertEqual((len(step), len(closed)), (29, 29))
                self.assertEqual(step[:25], closed[4:])
                for wrong in (step, step[:4] + closed[4:], closed[:4] + step[4:]):
                    def substitute(command, reply):
                        if command == ["RoutePause62"]:
                            reply["details"][1] = wrong

                    trace = []
                    with self.assertRaises(ValueError):
                        self.walk(rested, trace=trace, edit=substitute)
                    self.assertEqual(len(trace), 1)

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.examples62()
        lost = [(3,), (28, 2, 1), (28, 2, 2), (28, 3)]
        for offset in range(4, 28, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        overlaps = [i for offset in range(0, 28, 4) for i in (offset + 1, offset + 4) if i < 28]
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause54"), (direct, (0, 1, 0), 21799),
            (direct, (0, 1, 2), 29), (direct, (0, 1, 4, 0, 1), "s53"),
            *((direct, (i, 1, 0), 21799) for i in overlaps),
            *((direct, (i, 1, 2), 28 - i // 4 - 1) for i in overlaps),
            (direct, (28, 0, 1, 2), 22), (direct, (28, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in range(1, 26, 4)),
            *((direct, (i, 1, 3, 6), 21220) for i in range(1, 26, 4)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in range(1, 26, 4)),
            (direct, (2, 0, 1), 60), (direct, (2, 0, 1), 62.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21747), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21799), (direct, (2, 2, 1, 2), 21801), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause62"), (direct, (3, 1, 1, 2), 21701),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner59"),
            (queued, (2, 2, 2, 1), "input63"), (queued, (2, 2, 2, 1), "input61"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), w) for w in (
                "owner61", "held61", "send61", "note61", "s61", "ask61", "resume61", "pause60", "local60",
                "send59", "pause58", "send57", "pause56", "send55", "pause54", "send53", "pause52", "send51",
                "pause50", "owner49", "pause48", "send47", "send45", "peek-21800", "peek-21821", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause62"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause62"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause62(", (
                ("index.nth(0) == 28", "true"), ('["Number", 63]', '["Number", 61]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart61!(", "routeStart59!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 25)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal54", "journal52", "journal50", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_read_at_input63_needs_the_ninth_seal(self):
        # After Hear the job is gone. Compare a private reconstruction
        # from that same input snapshot with the earlier, direct peek.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21822)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause62"], 21822)

        checked = restored = caught = 0
        for client, state in self.pauses62():
            expected = self.view(state, ["RoutePause62"], 21822)
            self.assertEqual(len(expected), 29)
            for opened, live in enumerate(self.after_pause62(state, client)[:2]):
                self.assertEqual(self.view(live, ["RoutePause62"], 21822), [])
                short = self.view(live, ["RouteOpening"], 21822)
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
                    self.assertEqual(self.view(wrong, ["RouteOpening"], 21822), short)
                    self.assertEqual(project(wrong), [])
                    caught += 1
            if not state[2]:
                rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21800, "Restored")
                event = ["Event", ["Number", 63], "roll", "query-send"]
                heard = self.apply(rolled, "agent", event, "event63", 21822, "Hear")
                self.assertEqual(self.view(heard, ["RouteInput"], 21822)[-1], ["Restored", rolled[1]])
                self.assertEqual(project(heard), expected)
                asked = self.apply(heard, "agent", ["Step"], "ask63", 21822, "Ask")
                self.assertEqual(asked[2], ["Question", "event63", "ask63"])
                self.assertEqual(self.view(asked, ["RouteInput"], 21822), [])
                restored += 1
        self.assertEqual((checked, restored, caught), (2048, 512, 4))
