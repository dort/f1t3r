"""First runner read after Pause 60, without a receipt for the local Step."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause60 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask60 import Ask60Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result59 import DESTINATIONS, OUTCOMES, evidence as outcome_evidence
from .test_model_spend_route_send59 import requests


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None,
             destination="DestinationAfter60", displaced=False):
    """Compare the submitted Pause and delivery decision with the two readings and six logs."""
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
                                     logs[:5], arrival, atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome59"], proof["rest60"]
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, "pause60"]
    rows.extend([
        ("Copies60", *copy(repeated), *copy(prior[0])),
        ("Confirmed59", atom(["helper", "send59", 21648]), atom([target]),
         atom(["OwnerConfirmed", "send59", "held59", "owner59"]), atom(cursor), "pause60"),
        ("Sealed59", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read59", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter60", str(at), str(number), atom(job), atom(events)),
        ("Rest60", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[5])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest60", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, 21700], ["Pause", "pause60", 21700]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        sources = [r.full[2][1] for r in requests(args, ref)]
        pending = ["held59", "input61", "query-send"]
        expected = [["Buffered", "input61", 21670], ["Recorded", "owner59", when], *suffix]
        rows.extend([
            ("Buffer61", *sources, atom(pending)),
            ("Queued61", atom(job[1] if job else [])),
            ("BufferedAt61", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt59", "resume59", atom(suffix), writer))
    else:
        writer = "Unknown"
    *history, _, _, route, step, start_id = verdict
    return rows, ("Delivered" if logs[5] else "NoArrival", *history, route, step, start_id, "Paused", "pause60", writer)


class Pause60Fixture(Ask60Fixture):
    model = pause.MODEL
    pages = Reads
    recovery = staticmethod(pause.recover)

    def examples60(self):
        _, _, previous = self.samples()
        helper, ref, *_ = self.helper59(previous, B)
        direct, queued = (self.finish59(done)[1] for done in self.delivery59(helper)[2:])
        return ref, direct, queued

    def pauses60(self):
        for client, previous in self.pauses58():
            helper = self.helper59(previous, client)[0]
            for done in self.delivery59(helper)[2:]:
                yield client, self.finish59(done)[1]

    def submissions59(self):
        prefix = next(self.histories55(A, next(self.histories51())))
        earlier = next(self.histories57(*prefix, B, 0))
        for client, encoding in product((A, B), (0, 1)):
            for previous, commands, logs in self.histories59(*earlier, B, encoding):
                helper, ref, answer, target = self.helper59(previous, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
                full = tuple(pair[1] for pair in logs) + (delivered,)
                yield helper, submissions, full


class Pause60Tests(Pause60Fixture):
    def test_first_observation_survives_every_gap_through_outcome_28_or_rollback(self):
        races = replays = 0
        for client, state in self.pauses60():
            changes = self.after_pause60(state, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RoutePause60"], 21727), [])
            if not state[2]:
                rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21721, "Restored")
                changes = (*changes, rollback)
            schedules, runs = self.replay_gaps(state, changes, heads=(27, 28))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (59_136, 21_504))

    def test_rendered_pause_reconstructs_the_grant_even_after_rollback(self):
        def history():
            for client, previous in self.pauses58():
                asked = self.after_pause58(previous, client)[1]
                won, _, phases = self.outcomes59(asked, client)
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send59"]
                yield won, target, self.delivery59(phases[-1])[:2]

        counts = self.check_rendered_pause(60, 27, 21700, 21, history(), self.finish59, 21670)
        self.assertEqual(counts, (1536, 256, 8))

    def test_timeouts_heads_and_eleventh_request_capacity(self):
        ref, direct, queued = self.examples60()
        for state in (direct, queued):
            self.check_timeouts(state)
            self.check_request_capacity(state, ref, "outcome59")
            self.check_heads(state, self.after_pause60(state, B)[-1], head=27)

    def test_submitted_pause_and_visible_heights_against_the_same_eleven_requests(self):
        cases = []
        for helper, submissions, full in self.submissions59():
            target = submissions[-1]
            for buffered, held in zip((False, True), self.delivery59(helper)[:2], strict=True):
                def finish(when=21670, writer="pause60", at=21700):
                    done = self.apply(held, "owner", ["Confirm", "held59", [target]], "owner59", when, "Recorded")
                    local = self.apply(done, "agent", ["Step"], "local60", 21700, "Ask")
                    command = ["Answer", ["Number", 60], ["Rests"]]
                    return self.apply(local, "helper", command, writer, at, "Pause")

                original = finish()
                reads, proof = self.walk(original, at=21701)
                expected = submissions, buffered, "local60", 21670
                facts, decision = evidence(*expected, reads.views[0], proof, full)
                cases.append((facts, decision))
                cases.append(([r for r in facts if r[0] != "PendingAtRest60"], None))
                for kind in ("DestinationSend59", "DestinationAt60"):
                    cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter60" else r for r in facts], None))
                for other, retained in ((finish(writer="otherPause"), True), (finish(21671), buffered),
                                        (finish(at=21701), buffered or submissions[1])):
                    self.assertEqual(other != original, retained)
                    if retained:
                        moved, changed = self.walk(other, at=21701)
                        self.assertNotEqual(changed["rest60"], proof["rest60"])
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
            self.assertEqual(counts, dict(Delivered=28_672, NoArrival=28_672, withheld=22_400))

        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_pauses, lambda v: (*v[:6], v[-1]),
            histories=self.prior_examples(), verify=verify)
        arrivals = product(("Delivered", "NoArrival"), repeat=6)
        writers = {"local60": 768, "alternate60": 768, "Unknown": 512}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        self.assertEqual(layouts, 18)
        # Per layout, omit each premise, change each field, swap or
        # double logs. Per walk, change each handler count and exchange
        # the Step writers only when the Step survived Pause.
        self.assertEqual(withheld, 19_462 + 21 * layouts + 2 * 2048 + 1536)

    def compare_pauses(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                for history in self.histories59(rested, commands, cuts, who, encoding):
                    for winner in (A, B):
                        yield from self.pause_cases(*history, winner, encoding, seen)

    def pause_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands[0][0][0][0][0]
        helper, ref, answer, target = self.helper59(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, held in zip((False, True), self.delivery59(helper)[:2], strict=True):
            when = 21670 + encoding
            done = self.apply(held, "owner", ["Confirm", "held59", [target]], "owner59", when, "Recorded")
            twins = []
            for writer in ("local60", "alternate60"):
                local, state = self.finish59(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21700, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause60"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 27, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21700))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk60"], 21700)[:21])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "rest60"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual("pending_input" in item, key == "outcome59")
                item = proof["outcome59"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 27, 27, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send59", "held59", "owner59"])
                pending = ["held59", "input61", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input61", 21670], ["Recorded", "owner59", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 21700], ["Pause", "pause60", 21700]])
                self.assertEqual(proof["rest60"], dict(observed=21700, number=60, job=job, events=events,
                    pause="pause60", step=writer if events else None, confirmed=when if buffered else None))
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in rests:
                        self.assertIsNone(proof[key]["step"])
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
                                                   recover=pause.recover, height=21700)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAfter60"],
                                                 challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler59", destination) else r for r in rows], None
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest60"], changed["rest60"])
                    self.assertEqual(dict(proof, rest60=changed["rest60"]), changed)
                    yield evidence(submissions, buffered, writer, when, view, changed, full)[0], None

    def test_runner_only_at_rest_and_no_repeat_after_rollback(self):
        for client, previous in zip((A, B), self.samples()[1:], strict=True):
            earlier = self.after_pause58(previous, client)
            helper, _, _, target = self.helper59(previous, client)
            held, queued, done, recorded = self.delivery59(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause60"], 21700), [])
            for pending in (done, recorded):
                local, state = self.finish59(pending)
                self.assertEqual(self.view(local, ["RoutePause60"], 21700), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause60"], "read", 21700),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 21700, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 21700, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 21700, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21700, "Ignored")

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.examples60()
        self.check_missing_records(["RoutePause60"], direct, queued, extra=(
            (5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23), (8, ("note59", "send59"))))
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 26),
            (direct, (4, 0), 28), (direct, (4, 2, "Send"), ["helper", "send57", 21548]),
            (direct, (4, 2, "s59"), ["Released"]),
            (direct, (8, ("note59", "send59")), direct[8]["note57", "send57"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 28)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 28)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 27)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send57"), (direct, (7, 2, 2), "held57"),
            (direct, (7, 2, 3), "owner57"), (direct, (7, 2, 5), 21647), (direct, (7, 2, 6, 2), 21699),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21669),
            (queued, (7, 1, 3, 1), "pause58"), (queued, (7, 1, 3, 2), 21701),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause60"], 21700), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause60"], 21700))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.examples60()
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (22,), (24, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause54"), (direct, (0, 1, 0), 21699),
            (direct, (0, 1, 2), 28), (direct, (0, 1, 4, 0, 1), "s53"),
            *((direct, (i, 1, 0), 21699) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17, 20, 21)),
            *((direct, (i, 1, 2), 27 - i // 4 - 1) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17, 20, 21)),
            (direct, (24, 0, 1, 2), 22), (direct, (24, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in range(1, 22, 4)),
            *((direct, (i, 1, 3, 6), 21220) for i in range(1, 22, 4)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in range(1, 22, 4)),
            (direct, (2, 0, 1), 58), (direct, (2, 0, 1), 60.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21647), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21699), (direct, (2, 2, 1, 2), 21701), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause60"), (direct, (3, 1, 1, 2), 21601),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner57"),
            (queued, (2, 2, 2, 1), "input61"), (queued, (2, 2, 2, 1), "input59"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), w) for w in (
                "owner59", "held59", "send59", "note59", "s59", "ask59", "resume59", "pause58", "local58",
                "send57", "pause56", "send55", "pause54", "send53", "pause52", "send51", "pause50",
                "owner49", "pause48", "send47", "send45", "peek-21700", "peek-21721", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause60"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause60"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause60(", (
                ("index.nth(0) == 27", "true"), ('["Number", 61]', '["Number", 59]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart59!(", "routeStart57!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 21)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal52", "journal50", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_read_at_input61_needs_the_eighth_seal(self):
        # After Hear the job is gone. Compare a private reconstruction
        # from that same input snapshot with the earlier, direct peek.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21722)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause60"], 21722)

        checked = restored = caught = 0
        for client, state in self.pauses60():
            expected = self.view(state, ["RoutePause60"], 21722)
            self.assertEqual(len(expected), 25)
            for opened, live in enumerate(self.after_pause60(state, client)[:2]):
                self.assertEqual(self.view(live, ["RoutePause60"], 21722), [])
                short = self.view(live, ["RouteOpening"], 21722)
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
                    self.assertEqual(self.view(wrong, ["RouteOpening"], 21722), short)
                    self.assertEqual(project(wrong), [])
                    caught += 1
            if not state[2]:
                rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21700, "Restored")
                event = ["Event", ["Number", 61], "roll", "query-send"]
                heard = self.apply(rolled, "agent", event, "event61", 21722, "Hear")
                self.assertEqual(self.view(heard, ["RouteInput"], 21722)[-1], ["Restored", rolled[1]])
                self.assertEqual(project(heard), expected)
                asked = self.apply(heard, "agent", ["Step"], "ask61", 21722, "Ask")
                self.assertEqual(asked[2], ["Question", "event61", "ask61"])
                self.assertEqual(self.view(asked, ["RouteInput"], 21722), [])
                restored += 1
        self.assertEqual((checked, restored, caught), (1024, 256, 4))

    def test_pending_61_excludes_intact_journals_even_with_the_same_eleven_requests(self):
        cases = []
        for helper, submissions, full in self.submissions59():
            direct, queued = (self.finish59(done)[1] for done in self.delivery59(helper)[2:])
            intact, old = self.walk(direct)
            current, proof = self.walk(queued)
            a, b = intact.views[0], current.views[0]
            self.assertEqual(a[:2], b[:2])
            for key in (*KEYS, *OUTCOMES):
                self.assertEqual(old[key]["request_body"], proof[key]["request_body"])
            expected = submissions, True, "local60", 21670
            cases.append(evidence(*expected, b, proof, full))

            # Keep the live job and events. Substitute the entire
            # history from the schedule without Buffer 61.
            mixed = [*b[:3], *a[3:]]
            invented = dict(old, rest60=proof["rest60"], outcome59=dict(proof["outcome59"], buffer=a[3]))

            def splice(command, reply):
                if command == ["RoutePause60"]:
                    reply["details"][1] = mixed

            with self.assertRaises(ValueError):
                self.walk(queued, edit=splice)
            cases.append((evidence(*expected, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 16)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=8))
