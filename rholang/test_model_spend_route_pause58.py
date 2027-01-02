"""Recover seven sealed turns without an earlier read of Step 58."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause58 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask58 import Ask58Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result57 import evidence as outcome_evidence


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None, destination=None, displaced=False):
    """The submitted commands and five destination logs are independent of the worker."""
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
                                     logs[:4], arrival, atom=atom, displaced=buffered or displaced)
    fourth, third, second, first, *writers, _, _, route, step, start_id = verdict
    item, rest = proof["outcome57"], proof["rest58"]
    if destination is None:
        destination = "DestinationAfter59" if "heard" in proof else "DestinationAfter58"
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, "pause58"]
    rows.extend([
        ("Copies58", *copy(repeated), *copy(prior[0])),
        ("Confirmed57", atom(["helper", "send57", 21548]), atom([target]),
         atom(["OwnerConfirmed", "send57", "held57", "owner57"]), atom(cursor), "pause58"),
        ("Sealed57", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read57", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter58", str(at), str(number), atom(job), atom(events)),
        ("Rest58", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[4])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest58", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, 21600], ["Pause", "pause58", 21600]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        _, at49, *_, at51, _ = args[0][0][0]
        sources = [r.full[2][1] for r in (at49, at51, args[0][3], args[2], ref)]
        pending = ["held57", "input59", "query-send"]
        expected = [["Buffered", "input59", 21570], ["Recorded", "owner57", when], *suffix]
        rows.extend([
            ("Buffer59", *sources, atom(pending)),
            ("Queued59", atom(job[1] if job else [])),
            ("BufferedAt59", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt57", "resume57", atom(suffix), writer))
    else:
        writer = "Unknown"
    return rows, ("Delivered" if logs[4] else "NoArrival", fourth, third, second, first,
                  *writers, route, step, start_id, "Paused", "pause58", writer)


class Pause58Fixture(Ask58Fixture):
    model = pause.MODEL
    pages = Reads
    recovery = staticmethod(pause.recover)

    def samples(self):
        _, previous = self.examples56()
        helper, ref, *_ = self.helper57(previous, B)
        direct, queued = (self.finish57(done)[1] for done in self.delivery57(helper)[2:])
        return ref, direct, queued

    def pauses58(self):
        for client, previous in self.pauses56():
            helper = self.helper57(previous, client)[0]
            for done in self.delivery57(helper)[2:]:
                yield client, self.finish57(done)[1]


class Pause58Tests(Pause58Fixture):
    def test_first_observation_survives_every_gap_through_outcome_27_or_rollback(self):
        races = replays = 0
        for client, state in self.pauses58():
            changes = self.after_pause58(state, client)
            for later in changes:
                self.assertEqual(self.view(later, ["RoutePause58"], 21627), [])
            if not state[2]:
                rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21621, "Restored")
                changes = (*changes, rollback)
            schedules, runs = self.replay_gaps(state, changes)
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (29_568, 10_752))

    def test_rendered_pause_reconstructs_the_grant_even_after_rollback(self):
        def history():
            for client, previous in self.pauses56():
                asked = self.after_pause56(previous, client)[1]
                won, _, phases = self.outcomes57(asked, client)
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send57"]
                yield won, target, self.delivery57(phases[-1])[:2]

        counts = self.check_rendered_pause(58, 26, 21600, 17, history(), self.finish57, 21570)
        self.assertEqual(counts, (768, 128, 8))

    def test_timeouts_and_tenth_request_capacity(self):
        self.check_timeouts_and_capacity()

    def test_no_regression_or_jump_beyond_outcome_27(self):
        _, state, _ = self.samples()
        self.check_heads(state, self.after_pause58(state, B)[-1])

    def test_runner_only_at_rest_and_no_repeat_after_rollback(self):
        for client, previous in zip((A, B), self.examples56(), strict=True):
            earlier = self.after_pause56(previous, client)
            helper, _, _, target = self.helper57(previous, client)
            held, queued, done, recorded = self.delivery57(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause58"], 21600), [])
            for pending in (done, recorded):
                local, state = self.finish57(pending)
                self.assertEqual(self.view(local, ["RoutePause58"], 21600), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause58"], "read", 21600),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 21600, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 21600, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 21600, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21600, "Ignored")

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.samples()
        self.check_missing_records(["RoutePause58"], direct, queued)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 25),
            (direct, (4, 0), 27), (direct, (4, 2, "Send"), ["helper", "send55", 21448]),
            (direct, (4, 2, "s57"), ["Released"]),
            (direct, (8, ("note57", "send57")), direct[8]["note55", "send55"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 27)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 27)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 26)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send55"), (direct, (7, 2, 2), "held55"),
            (direct, (7, 2, 3), "owner55"), (direct, (7, 2, 5), 21547), (direct, (7, 2, 6, 2), 21599),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21569),
            (queued, (7, 1, 3, 1), "pause56"), (queued, (7, 1, 3, 2), 21601),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause58"], 21600), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause58"], 21600))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.samples()
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (18,), (20, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause54"), (direct, (0, 1, 0), 21599),
            (direct, (0, 1, 2), 27), (direct, (0, 1, 4, 0, 1), "s53"),
            *((direct, (i, 1, 0), 21599) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17)),
            *((direct, (i, 1, 2), 26 - i // 4 - 1) for i in (1, 4, 5, 8, 9, 12, 13, 16, 17)),
            (direct, (20, 0, 1, 2), 22), (direct, (20, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in (1, 5, 9, 13, 17)),
            *((direct, (i, 1, 3, 6), 21220) for i in (1, 5, 9, 13, 17)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in (1, 5, 9, 13, 17)),
            (direct, (2, 0, 1), 56), (direct, (2, 0, 1), 58.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21547), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21599), (direct, (2, 2, 1, 2), 21601), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause58"), (direct, (3, 1, 1, 2), 21501),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner55"),
            (queued, (2, 2, 2, 1), "input59"), (queued, (2, 2, 2, 1), "input57"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), w) for w in (
                "owner57", "held57", "send57", "note57", "s57", "ask57", "resume57", "pause56", "local56",
                "send55", "pause54", "send53", "pause52", "send51", "pause50", "owner49", "pause48", "send47", "send45",
                "peek-21600", "peek-21621", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause58"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause58"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause58(", (
                ("index.nth(0) == 26", "true"), ('["Number", 59]', '["Number", 57]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart57!(", "routeStart55!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 17)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal50", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_original_pause_and_surviving_heights_against_the_same_ten_bodies(self):
        prefix = next(self.histories55(A, next(self.histories51())))
        cases = []
        for client, encoding in product((A, B), (0, 1)):
            for previous, commands, logs in self.histories57(*prefix, B, encoding):
                helper, ref, answer, target = self.helper57(previous, client, encoding)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
                full = tuple(pair[1] for pair in logs) + (delivered,)
                for buffered, held in zip((False, True), self.delivery57(helper)[:2], strict=True):
                    def finish(when=21570, writer="pause58", at=21600):
                        done = self.apply(held, "owner", ["Confirm", "held57", [target]], "owner57", when, "Recorded")
                        local = self.apply(done, "agent", ["Step"], "local58", 21600, "Ask")
                        command = ["Answer", ["Number", 58], ["Rests"]]
                        return self.apply(local, "helper", command, writer, at, "Pause")

                    original = finish()
                    reads, proof = self.walk(original, at=21601)
                    expected = submissions, buffered, "local58", 21570
                    facts, decision = evidence(*expected, reads.views[0], proof, full)
                    cases.append((facts, decision))
                    cases.append(([r for r in facts if r[0] != "PendingAtRest58"], None))
                    for kind in ("DestinationSend57", "DestinationAt58"):
                        cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter58" else r for r in facts], None))
                    for other, retained in ((finish(writer="otherPause"), True), (finish(21571), buffered),
                                            (finish(at=21601), buffered or bool(previous[2]))):
                        self.assertEqual(other != original, retained)
                        if retained:
                            moved, changed = self.walk(other, at=21601)
                            self.assertNotEqual(changed["rest58"], proof["rest58"])
                            for key in (*KEYS, "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                                self.assertEqual(changed[key]["request_body"], proof[key]["request_body"])
                            cases.append((evidence(*expected, moved.views[0], changed, full)[0], None))
        self.assertEqual(len(cases), 100)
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
        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_pauses, lambda v: (*v[:5], v[-1]), histories=self.prior_examples())
        arrivals = product(("Delivered", "NoArrival"), repeat=5)
        writers = {"local58": 192, "alternate58": 192, "Unknown": 128}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        # Per layout, omit each premise and change each argument, then
        # swap or duplicate logs. Per recovery, damage each handler count
        # and try to substitute every observable Step.
        self.assertEqual(layouts, 8)
        self.assertEqual(withheld, 7_248 + 15 * layouts + 2 * 512 + 384)

    def compare_pauses(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for winner in (A, B):
                yield from self.pause_cases(rested, commands, cuts, winner, encoding, seen)

    def pause_cases(self, previous, commands, logs, client, encoding, seen):
        script, first, *_, second, _ = commands[0][0][0]
        helper, ref, answer, target = self.helper57(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = ["Destination51", "DestinationAfter53", "DestinationAfter55",
                 "DestinationResult57", "DestinationAfter58"]
        for buffered, held in zip((False, True), self.delivery57(helper)[:2], strict=True):
            when = 21570 + encoding
            done = self.apply(held, "owner", ["Confirm", "held57", [target]], "owner57", when, "Recorded")
            twins = []
            for writer in ("local58", "alternate58"):
                local, state = self.finish57(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21600, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause58"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 26, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21600))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk58"], 21600)[:17])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56", "rest58",
                                              "outcome", "outcome51", "outcome53", "outcome55", "outcome57"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][3]),
                                     ("outcome55", commands[2]), ("outcome57", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual("pending_input" in item, key == "outcome57")
                item = proof["outcome57"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 26, 26, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send57", "held57", "owner57"])
                pending = ["held57", "input59", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input59", 21570], ["Recorded", "owner57", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 21600], ["Pause", "pause58", 21600]])
                self.assertEqual(proof["rest58"], dict(observed=21600, number=58, job=job, events=events,
                    pause="pause58", step=writer if events else None, confirmed=when if buffered else None))
                if buffered:
                    for key in ("result", "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest", "rest52", "rest54", "rest56"):
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))

                def make(cuts):
                    return evidence(submissions, buffered, writer, when, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=pause.recover, height=21600)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.destination_logs(make, complete, full, blank, names, challenge=challenge)
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler57", destination) else r for r in rows], None
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest58"], changed["rest58"])
                    self.assertEqual(dict(proof, rest58=changed["rest58"]), changed)
                    yield evidence(submissions, buffered, writer, when, view, changed, full)[0], None

    def test_first_read_at_input59_needs_the_seventh_seal(self):
        # After Hear the job is gone. Compare a private reconstruction
        # from that same input snapshot with the earlier, direct peek.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21622)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause58"], 21622)

        checked = restored = caught = 0
        for client, state in self.pauses58():
            expected = self.view(state, ["RoutePause58"], 21622)
            self.assertEqual(len(expected), 21)
            for opened, live in enumerate(self.after_pause58(state, client)[:2]):
                self.assertEqual(self.view(live, ["RoutePause58"], 21622), [])
                short = self.view(live, ["RouteOpening"], 21622)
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
                    self.assertEqual(self.view(wrong, ["RouteOpening"], 21622), short)
                    self.assertEqual(project(wrong), [])
                    caught += 1
            if not state[2]:
                rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21600, "Restored")
                event = ["Event", ["Number", 59], "roll", "query-send"]
                heard = self.apply(rolled, "agent", event, "event59", 21622, "Hear")
                self.assertEqual(self.view(heard, ["RouteInput"], 21622)[-1], ["Restored", rolled[1]])
                self.assertEqual(project(heard), expected)
                asked = self.apply(heard, "agent", ["Step"], "ask59", 21622, "Ask")
                self.assertEqual(asked[2], ["Question", "event59", "ask59"])
                self.assertEqual(self.view(asked, ["RouteInput"], 21622), [])
                restored += 1
        self.assertEqual((checked, restored, caught), (512, 128, 4))
