"""First observation after Pause 52, including rollback and three displaced trails."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause52 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask52 import Ask52Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_observation import evidence as outcome_evidence
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = pause.MODEL


def evidence(args, target, cursor, queued, writer, when, view, proof, log49, current, received, log51, *,
             atom=None, displaced=False):
    """Only the comparison has the original commands, provider exchanges and destination logs."""
    atom = atom or atoms()

    def copy(seal):
        page, (at, pos, count, saved, slot) = seal
        return str(at), str(pos), str(count), atom([page, saved, slot])

    (page, (at, pos, count, saved, slot)), repeated, ((_, number), job, events), trail, *archive = view
    snapshot = [*archive, "Sealed", saved, [at, count, slot, [], []], trail]
    rows, (_, first, *writers) = outcome_evidence(
        *args, "Archived", snapshot, proof, log49, current, received, atom=atom, displaced=queued or displaced)
    item, rest = proof["outcome51"], proof["rest52"]
    if "heard" in proof or "grant" in proof or "outcome53" in proof:
        # The input has consumed the job. Only the private Rest can
        # tell us what was pending before this observation.
        pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
        destination = "DestinationAfter53"
    else:
        pending = item["pending_input"]
        destination = "DestinationAfter52"
    _, accepted, hold, owner = page[1][1][2]
    phase = ["OwnerConfirmed", accepted[3], hold, owner]
    rows.extend([
        ("Copies52", *copy(repeated), *copy(archive[0])),
        ("Confirmed51", atom(["helper", "send51", 21279]), atom([target]),
         atom(["OwnerConfirmed", "send51", "held51", "owner51"]), atom(cursor), "pause52"),
        ("Sealed51", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read51", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter52", str(at), str(number), atom(job), atom(events)),
        ("Rest52", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(log51)),
    ])
    suffix = [["Ask", writer, 21300], ["Pause", "pause52", 21300]]
    _, prior, _, _, resumed, _, _, _, ref, _ = args
    if displaced:
        writer = "Unknown"
    elif queued:
        pending = ["held51", "input53", "query-send"]
        expected = [["Buffered", "input53", 21280], ["Recorded", "owner51", when], *suffix]
        rows.extend([
            ("Buffer53", prior.full[2][1], ref.full[2][1], atom(pending)),
            ("Queued53", atom(job[1] if job else [])),
            ("BufferedAt53", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt51", "resume51", atom(suffix), writer))
    else:
        writer = "Unknown"
    return rows, ("Delivered" if log51 else "NoArrival", first, *writers, writer)


class Pause52Fixture(Ask52Fixture):
    model = pause.MODEL
    pages = Reads

    def walk(self, state, *, at=21300, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21326
            return reads(commands)

        return reads, pause.recover(RUN, batch, [], capacity=capacity)

    def before_pause52(self, resumed, buffered, client):
        for done in self.confirmed49(resumed, buffered, client):
            _, rested = self.finish49(done)
            asked = self.after_pause50(rested, client)[1]
            _, ref, phases = self.outcomes51(asked, client)
            yield rested, asked, ref, phases[-1]


class Pause52Tests(Pause52Fixture):
    def test_seven_requests_both_destinations_and_surviving_writers(self):
        cases, controls = [], []
        for args in self.histories51():
            self.compare_pauses(*args, cases, controls)
        self.assertEqual((len(cases), len(controls)), (3072, 3264))
        seen = set()
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows), verdict
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
        self.assertEqual((len(seen), len(controls)), (64, 27_736))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(12):
                group = cases[part::12] + controls[part::12]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=1536, NoArrival=1536, withheld=len(controls)))

    def compare_pauses(self, script, prior, body, accepted, logs, rested, asked, client, encoding, cases, controls):
        handlers, arrival, empty49, delivered49 = logs
        _, ref, phases = self.outcomes51(asked, client, encoding)
        helper = phases[-1]
        answer = model_body.reports("s51")[encoding]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]
        current, received, empty51, delivered51 = self.logs49(routed.ROUTES[client], ref, answer, target)
        previous = model_flat.pack(rested[0][3][1])[0]
        args = script, prior, body, accepted, bool(rested[2]), previous, handlers, arrival, ref, answer
        confirm = ["Confirm", "held51", [target]]
        for queued, held in zip((False, True), self.delivery51(helper, 21280)[:2], strict=True):
            when = 21280 + encoding
            done = self.apply(held, "owner", confirm, "owner51", when, "Recorded")
            twins = []
            for writer in ("local52", "alternate52"):
                local, state = self.finish51(done, writer)
                cursor = model_flat.pack(state[0][3][1])[0]
                # Observe half the unbuffered histories only after rollback.
                if not queued and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21300, "Restored")
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=pause.recover, height=21300)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause52"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 23, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21300))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk52"], 21300)[:5])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "outcome", "outcome51"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                self.assertEqual(proof["outcome"]["request_body"], prior.request["payload"].hex())
                item = proof["outcome51"]
                self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["status"], item["spent"], item["cap"]), ("Archived", 1, 2))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send51", "held51", "owner51"])
                self.assertEqual(item["checkpoint"], cursor)
                for key in ("outcome", "outcome51"):
                    self.assertEqual((proof[key]["provider"], proof[key]["destination"]), (None, "Unknown"))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof[key]))
                pending = ["held51", "input53", "query-send"] if queued else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if queued else []
                events = [["Buffered", "input53", 21280], ["Recorded", "owner51", when]] if queued else []
                known = queued or bool(rested[2])
                if known:
                    events.extend([["Ask", writer, 21300], ["Pause", "pause52", 21300]])
                self.assertEqual(proof["rest52"], dict(observed=21300, number=52, job=job, events=events,
                    pause="pause52", step=writer if known else None, confirmed=when if queued else None))
                if queued:
                    for key in ("result", "outcome", "outcome51"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest"):
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))
                expected = args, target, cursor, queued, writer, when
                for old, new in product((empty49, delivered49), (empty51, delivered51)):
                    cases.append(evidence(*expected, view, proof, old, current, received, new))
                for old, new in ((delivered49 * 2, delivered51), (delivered49, delivered51 * 2),
                                 (delivered51, delivered49)):
                    controls.append((evidence(*expected, view, proof, old, current, received, new)[0], None))
                if queued:
                    other = self.apply(held, "owner", confirm, "owner51", 21281 - encoding, "Recorded")
                    moved, rebuilt = self.walk(self.finish51(other, writer)[1])
                    self.assertNotEqual(rebuilt["rest52"]["confirmed"], when)
                    rows, _ = evidence(*expected, moved.views[0], rebuilt, delivered49, current, received, delivered51)
                    controls.append((rows, None))
                twins.append((expected, state, view, proof))
            if not known:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (expected, _, _, original), (_, _, view, other) in (twins, twins[::-1]):
                    self.assertNotEqual(original["rest52"], other["rest52"])
                    self.assertEqual(dict(original, rest52=other["rest52"]), other)
                    rows, _ = evidence(*expected, view, other, delivered49, current, received, delivered51)
                    controls.append((rows, None))

    def test_first_seal_survives_every_gap_through_rollback_or_outcome_24(self):
        for resumed, buffered, client in product((False, True), (False, True), (A, B)):
            for _, _, _, helper in self.before_pause52(resumed, buffered, client):
                for pending in self.delivery51(helper, 21280)[2:4]:
                    _, state = self.finish51(pending)
                    reads, expected = self.walk(state)
                    changes = self.after_pause52(state, client)
                    if not state[2]:
                        rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21321, "Restored")
                        changes = (*changes, rollback)
                    for stage, later in enumerate(changes):
                        self.assertEqual(later[4][0], 24 if stage in (3, 4) else 23)
                        if stage < 5:
                            self.assertEqual(self.view(later, ["RoutePause52"], 21326), [])
                        for gap in range(1, 22):
                            with self.subTest(stage=stage, gap=gap, buffered=bool(state[2])):
                                moved, proof = self.walk(state, later=later, gap=gap)
                                commands = deepcopy(reads.commands)
                                if gap < 3:
                                    commands[3][2] = later[4][0]
                                self.assertEqual(moved.commands, commands)
                                self.assertEqual(moved.views[0], reads.views[0])
                                for key in ("rest52", "outcome51", "rest", "outcome", "prior_rest", "result"):
                                    self.assertEqual(proof[key], expected[key])
                                for key in KEYS:
                                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_can_observe_a_pause_and_rollback_does_not_reopen_a_grant(self):
        for resumed, buffered, client in product((False, True), (False, True), (A, B)):
            for earlier, asked, _, helper in self.before_pause52(resumed, buffered, client):
                for pending in self.delivery51(helper, 21280)[2:4]:
                    local, state = self.finish51(pending)
                    original = deepcopy(state)
                    for before in (earlier, asked, helper, pending, local):
                        self.assertEqual(self.view(before, ["RoutePause52"], 21300), [])
                    for role in ("agent", "helper", "owner", A, B):
                        self.assertEqual(issue(self.model, state, role, ["RoutePause52"], "read", 21300),
                                         ("Ignored", state, ["Quiet"], []))
                    reads, proof = self.walk(state)
                    self.assertEqual(state, original)
                    rollback = ["Rollback", state[1][1]]
                    if state[2]:
                        self.apply(state, "owner", rollback, "roll", 21300, "Ignored")
                    else:
                        restored = self.apply(state, "owner", rollback, "roll", 21300, "Restored")
                        self.assertNotEqual(restored[1], state[1])
                        other, rebuilt = self.walk(restored)
                        self.assertEqual(other.views, reads.views)
                        self.assertEqual(rebuilt, proof)
                        state = restored
                    for peer in (A, B):
                        self.apply(state, peer, tagged(start(asked), routed.ROUTES[peer]), "again", 21300, "Ignored")
                    self.apply(state, "helper", ["Start", model_flat.pack(helper[2][1])], "repeat", 21300, "Ignored")

    def test_rendered_pause_and_the_only_surviving_confirmation_height(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for resumed, buffered in product((False, True), repeat=2):
            for _, _, _, helper in self.before_pause52(resumed, buffered, A):
                confirm = ["Confirm", "held51", [["Accepted", RUN, model_flat.pack(helper[2][1]), "send51"]]]
                for held in self.delivery51(helper, 21280)[:2]:
                    twins = []
                    for at in (21280, 21281):
                        done = self.apply(held, "owner", confirm, "owner51", at, "Recorded")
                        asked, state = self.finish51(done)
                        facts = model_flat.pack(asked[0])
                        command = ["Answer", ["Number", 52], ["Rests"]]
                        rule, = (r for arm in arms if (r := emitted(arm.strip(), "helper", facts, command)))
                        tracked = tracker.run("trackFollowing", model_flat.pack(asked[7]), "Pause", "pause52",
                                              21300, [], rule[1])
                        self.assertEqual(tracked, model_flat.pack(state[7]))
                        reads, proof = self.walk(state)
                        self.assertEqual(rule[1][3], ["Past", reads.views[0][0][0][1]])
                        self.assertEqual(proof["rest52"]["confirmed"], at if state[2] else None)
                        twins.append((state, proof))
                        local = self.apply(done, "agent", ["Step"], "local52", at, "Ask")
                        same = self.apply(local, "helper", command, "pause52", at, "Pause")
                        self.assertEqual(self.walk(same, at=at)[1]["rest52"]["pause"], "pause52")
                    self.assertEqual(twins[0] == twins[1], held[2][0] != "Buffered")

    def samples(self):
        (_, _, _, old), (_, _, ref, helper) = self.before_pause52(True, False, B)
        earlier = self.finish51(self.delivery51(old, 21280)[2])[1]
        direct, queued = (self.finish51(s)[1] for s in self.delivery51(helper, 21280)[2:4])
        return ref, earlier, direct, queued

    def test_the_fourth_seal_checks_the_helper_for_47_even_after_rollback(self):
        for client in (A, B):
            _, _, _, helper = next(self.before_pause52(True, False, client))
            _, state = self.finish51(self.delivery51(helper, 21280)[2])
            restored = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21300, "Restored")
            for original in (state, restored):
                changed = deepcopy(original)
                self.assertEqual(changed[7][2][1], "send47")
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteArchive"], 21300),
                                 self.view(original, ["RouteArchive"], 21300))
                self.assertTrue(self.view(original, ["RoutePause52"], 21300))
                self.assertEqual(self.view(changed, ["RoutePause52"], 21300), [])
                with self.assertRaises(ValueError):
                    self.walk(changed)

    def test_missing_records_suspend_and_inconsistent_records_return_empty(self):
        _, earlier, direct, queued = self.samples()
        paths = [(5, p) for p in range(20, 24)] + [(5, "routes", p) for p in range(20, 24)]
        paths += [(5, "sends", p) for p in range(20, 23)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51)]
        for state, path in product((earlier, direct, queued), paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RoutePause52"], "read", 21300))
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2),
            (direct, (4, 2, "Send"), ["helper", "send49", 21207]), (direct, (4, 2, "s51"), ["Released"]),
            (direct, (8, ("note51", "send51")), direct[8]["note49", "send49"]),
            *((earlier, (5, pos, 1, 0), "ask43") for pos in range(21, 24)),
            *((earlier, (5, "routes", pos, 6), 21225) for pos in range(20, 24)),
            *((direct, (5, "sends", pos, 1), []) for pos in range(20, 23)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send49"), (direct, (7, 2, 2), "held49"),
            (direct, (7, 2, 3), "owner49"), (direct, (7, 2, 5), 21278), (direct, (7, 2, 6, 2), 21299),
            (earlier, (7, 2, 6, 1), "pause52"), (earlier, (7, 2, 6, 2), 21201),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21279),
            (queued, (7, 1, 3, 1), "pause50"), (queued, (7, 1, 3, 2), 21301),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RoutePause52"], 21300), [])

    def test_the_link_before_the_four_seals_needs_the_later_history_read(self):
        _, earlier, _, _ = self.samples()
        self.assertEqual(earlier[5][20][1], ["ask43", "s43"])
        earlier[5][20][1][0] = "other"
        self.assertTrue(self.view(earlier, ["RoutePause52"], 21300))
        with self.assertRaises(ValueError):
            self.walk(earlier)

    def test_worker_checks_both_overlaps_and_all_surviving_journals(self):
        _, earlier, direct, queued = self.samples()
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause48"), (direct, (0, 1, 0), 21299),
            (direct, (0, 1, 2), 24), (direct, (0, 1, 4, 0, 1), "s47"),
            *((direct, (i, 1, 0), 21299) for i in (1, 4, 5)),
            (direct, (1, 1, 2), 22), (direct, (4, 1, 2), 23), (direct, (5, 1, 2), 21),
            (direct, (8, 0, 1, 2), 22), (direct, (8, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in (1, 5)),
            *((direct, (i, 1, 3, 6), 21220) for i in (1, 5)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in (1, 5)),
            (direct, (2, 0, 1), 50), (direct, (2, 0, 1), 52.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21278), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21299), (direct, (2, 2, 1, 2), 21301), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause52"), (earlier, (8, 3, 1, 4, 1), "owner51"),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner49"),
            (queued, (2, 2, 2, 1), "input53"), (queued, (2, 2, 2, 1), "input51"),
            *((queued, path, []) for path in ((3,), (6, 1), (6, 2), (7,), (8, 2, 1), (8, 2, 2), (8, 3))),
            *((direct, (2, 2, 0, 1), x) for x in ("s51", "note51", "send51", "owner51", "pause52", "input51",
                "resume51", "local50", "pause48", "owner47", "send45", "peek-21300", "peek-21321", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause52"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_all_reads_required_and_seventh_request_must_fit(self):
        ref, _, direct, queued = self.samples()
        for stop in range(22):
            reads = Reads(queued, 21300)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                pause.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in (direct, queued):
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome51"]["request_body"], ref.request["payload"].hex())

    def test_regression_or_jump_beyond_the_next_outcome_stops_recovery(self):
        _, _, state, _ = self.samples()
        later = self.after_pause52(state, B)[-1]
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (22 if name == "RouteHistory" else 23, 25):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def test_guard_the_joint_peek_private_store_and_both_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause52"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause52(", (
                ("index.nth(0) == 23", "true"), ('["Number", 53]', '["Number", 51]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeReservation!(", "routeWinner!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 5)", "result"), ('["Unknown"]', "[]"),
                ('[local.nth(0), ["Unknown"], ["Unknown"]]', "local"),
                ('[rest.nth(0), ["Unknown"], ["Unknown"]]', "rest"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_read_after_input_53_cannot_use_a_second_live_peek(self):
        # Comparison only. Project the preceding Rest on the same private
        # copy. After Resume, only the first four rows predate input 53.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21321)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause52"], 21321)

        for resumed, buffered, client in product((False, True), (False, True), (A, B)):
            for prior, _, _, helper in self.before_pause52(resumed, buffered, client):
                for pending in self.delivery51(helper, 21280)[2:4]:
                    _, state = self.finish51(pending)
                    expected = self.view(state, ["RoutePause52"], 21321)
                    for opened, live in enumerate(self.after_pause52(state, client)[:2]):
                        self.assertEqual(self.view(live, ["RoutePause52"], 21321), [])
                        short = self.view(live, ["RouteOpening"], 21321)
                        self.assertEqual(short[:4], expected[:4])
                        self.assertEqual(bool(short[5][3]), bool(opened))
                        self.assertEqual(project(live), expected)
                        if state[2]:
                            self.assertEqual(len(short[5][2][1]), 5 + opened)
                        elif resumed and not buffered and not prior[2]:
                            changed = deepcopy(live)
                            changed[7][2][1] = "send45"
                            self.assertEqual(self.view(changed, ["RouteOpening"], 21321), short)
                            self.assertEqual(project(changed), [])
                    if not state[2]:
                        restored = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21300, "Restored")
                        heard = self.apply(restored, "agent", ["Event", ["Number", 53], "roll", "query-send"],
                                           "event53", 21321, "Hear")
                        self.assertEqual(self.view(heard, ["RouteInput"], 21321)[-1], ["Restored", restored[1]])
                        self.assertEqual(project(heard), expected)
                        asked = self.apply(heard, "agent", ["Step"], "ask53", 21321, "Ask")
                        self.assertEqual(asked[2], ["Question", "event53", "ask53"])
                        self.assertEqual(self.view(asked, ["RouteInput"], 21321), [])
