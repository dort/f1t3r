"""A runner arriving after Pause 50 must recover three seals with no saved receipts."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_archive as archive
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_local import LocalFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_model_spend_route_snapshot import evidence as outcome_evidence


class Reads(Original):
    model = archive.MODEL


class ArchiveFixture(LocalFixture):
    model = archive.MODEL
    pages = Reads

    def walk(self, state, *, at=21233, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21258
            return reads(commands)

        return reads, archive.recover(RUN, batch, [], capacity=capacity)


def evidence(script, ref, body, accepted, buffered, writer, cursor, view, proof, handlers, arrival, log, *,
             atom=None, displaced=False):
    """Keep independent commands, prepared bytes and both logs out of the worker."""
    atom = atom or atoms()

    def copy(seal):
        page, (at, pos, count, saved, slot) = seal
        return str(at), str(pos), str(count), atom([page, saved, slot])

    ((page, (at, pos, count, saved, slot)), repeated, ((_, number), job, events), trail, prior) = view
    _, seen, hold, owner = page[1][1][2]
    decision = ["OwnerConfirmed", seen[3], hold, owner]
    snapshot = ["Sealed", saved, [at, count, slot, [], decision], trail, prior]
    rows, (_, old, heard, route, step) = outcome_evidence(
        script, ref, body, "Archived", snapshot, proof, handlers, arrival, atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome"], proof["rest"]
    if "heard" in proof or "grant" in proof or "outcome51" in proof:
        # The new input has consumed this job. Only the private Rest
        # can attest what was pending at the preceding Pause.
        pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
        destination = "Destination51"
    else:
        pending = item["pending_input"]
        destination = "Destination"
    rows.extend([
        ("Copies", *copy(repeated), *copy(prior[0])),
        ("Confirmed49", atom(["helper", "send49", 21207]), atom([accepted]),
         atom(["OwnerConfirmed", "send49", "held49", "owner49"]), atom(cursor), "pause50"),
        ("Sealed49", str(at), str(pos), str(count), atom([seen]), atom(decision), atom(page[0]), page[0][3]),
        ("Read49", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("Peek50", str(at), str(number), atom(job), atom(events)),
        ("Rest50", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([accepted]), atom(log)),
    ])
    suffix = [["Ask", writer, 21232], ["Pause", "pause50", 21233]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        queued = ["held49", "input51", "query-send"]
        expected = [["Buffered", "input51", 21209], ["Recorded", "owner49", 21210], *suffix]
        rows.extend([
            ("Buffer51", ref.full[2][1], atom(queued)), ("Queued", atom(job[1] if job else [])),
            ("BufferedAt51", atom(queued), atom(["Buffered", queued, []]), atom(expected), writer, atom(21210)),
        ])
    elif script.job:
        rows.append(("ResumedAt49", "resume49", atom(suffix), writer))
    else:
        rows.append(("EventAt49", "event49", "query-send"))
        writer = "Unknown"
    return rows, ("Delivered" if log else "NoArrival", old, heard, route, step, writer)


class ArchiveTests(ArchiveFixture):
    def test_three_seals_against_the_original_commands_and_separate_logs(self):
        cases, controls = [], []
        prefix = self.first_three()
        for peer, encoding, writer in product((A, B), (0, 1), ("event47", "resume47", "alternate47")):
            for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                for client in (A, B):
                    self.compare_archive(script, opened, client, 1 - encoding, cases, controls)
        self.assertEqual((len(cases), len(controls)), (384, 608))
        swap = {"East1": "West1", "West1": "East1"}
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
            controls.append(([tuple(swap.get(x, x) for x in row) for row in rows], None))
        self.assertEqual(len(controls), 84_224)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(8):
                group = cases[part::8] + controls[part::8]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(NoArrival=192, Delivered=192, withheld=len(controls)))

    def compare_archive(self, script, opened, client, encoding, cases, controls):
        _, ref, body, (_, _, _, helper) = self.results49(opened, client, encoding)
        accepted, choices = self.deliveries49(helper)
        handlers, arrival, empty, delivered = self.logs49(routed.ROUTES[client], ref, body, accepted)
        for buffered, done in zip((False, True), choices[1::2], strict=True):
            twins = []
            for writer in ("local50", "alternate50"):
                asked = self.apply(done, "agent", ["Step"], writer, 21232, "Ask")
                command = ["Answer", ["Number", 50], ["Rests"]]
                kind, state, effect, page = issue(self.model, asked, "helper", command, "pause50", 21233)
                self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
                cursor = model_flat.pack(page)[0]
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=archive.recover, height=21233)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteArchive"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 22, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21233))
                self.assertEqual(view[4], self.view(asked, ["RouteLocal"], 21233)[2])
                self.assertEqual(set(proof), {*KEYS, "outcome", "prior_rest", "rest"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                item = proof["outcome"]
                self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(body).hex()))
                self.assertEqual((item["status"], item["spent"], item["cap"]), ("Archived", 1, 2))
                self.assertEqual((item["destination"], item["provider"]), ("Unknown", None))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send49", "held49", "owner49"])
                self.assertEqual(item["checkpoint"], cursor)
                self.assertEqual(proof["prior_rest"]["events"], ["Unknown"] if buffered else script.events)
                self.assertEqual(proof["result"]["buffer"], ["Unknown"] if buffered or script.job else script.trail)
                self.assertEqual(item["buffer"], ["Unknown"] if buffered else view[3])
                queued = ["held49", "input51", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], queued)
                job = ["Buffered", queued, []] if buffered else []
                events = [["Buffered", "input51", 21209], ["Recorded", "owner49", 21210]] if buffered else []
                known = buffered or script.job
                if known:
                    events.extend([["Ask", writer, 21232], ["Pause", "pause50", 21233]])
                self.assertEqual(proof["rest"], dict(observed=21233, number=50, events=events, job=job, pause="pause50",
                                                    step=writer if known else None, confirmed=21210 if buffered else None))
                args = script, ref, body, accepted, buffered, writer, cursor
                for log in (empty, delivered):
                    cases.append(evidence(*args, view, proof, handlers, arrival, log))
                for wrong in (delivered * 2, [[*accepted[:-1], "send47"]]):
                    controls.append((evidence(*args, view, proof, handlers, arrival, wrong)[0], None))
                if not buffered and (script.job or script.trail):
                    changed = deepcopy(state)
                    changed[7][1][4][1] = "otherResume"
                    moved, rebuilt = self.walk(changed)
                    for key in (*KEYS, "outcome"):
                        self.assertEqual(rebuilt[key]["request_body"], proof[key]["request_body"])
                    rows, _ = evidence(*args, moved.views[0], rebuilt, handlers, arrival, delivered)
                    controls.append((rows, None))
                twins.append((args, state, view, proof))
            # Event alone loses the Step witness. Neither recovery
            # nor the surviving state can distinguish those commands.
            if not known:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (args, _, _, first), (_, _, view, other) in (twins, twins[::-1]):
                    self.assertNotEqual(first["rest"], other["rest"])
                    self.assertEqual({**first, "rest": other["rest"]}, other)
                    rows, _ = evidence(*args, view, other, handlers, arrival, delivered)
                    controls.append((rows, None))

    def test_first_observation_survives_another_outcome_in_every_gap(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, state = self.finish49(done)
                reads, expected = self.walk(state)
                for stage, later in enumerate(self.after_pause50(state, client)):
                    self.assertEqual(self.view(later, ["RouteArchive"], 21258), [])
                    self.assertEqual(later[4][0], 23 if stage >= 3 else 22)
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=queued, buffered=bool(state[2]), stage=stage, gap=gap):
                            moved, proof = self.walk(state, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = later[4][0]
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for name in ("rest", "outcome", "prior_rest", "result"):
                                self.assertEqual(proof[name], expected[name])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_rollback_uses_the_sealed_store_without_reopening_a_grant(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            opened = self.opening(resumed, queued)
            _, _, _, (_, _, _, helper) = self.results49(opened, client)
            accepted, states = self.deliveries49(helper)
            for pending in states[1::2]:
                asked, state = self.finish49(pending)
                before = deepcopy(state)
                for earlier in (helper, pending, asked):
                    self.assertEqual(self.view(earlier, ["RouteArchive"], 21233), [])
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteArchive"], "read", 21233),
                                     ("Ignored", state, ["Quiet"], []))
                for peer in (A, B):
                    self.apply(state, peer, tagged(start(opened), routed.ROUTES[peer]), "again", 21233, "Ignored")
                self.apply(state, "helper", ["Start", accepted[2]], "repeat", 21233, "Ignored")
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "rollback", 21233, "Ignored")
                else:
                    restored = self.apply(state, "owner", rollback, "rollback", 21233, "Restored")
                    self.assertNotEqual(restored[1], state[1])
                    other, rebuilt = self.walk(restored)
                    self.assertEqual(other.views, reads.views)
                    self.assertEqual(rebuilt, proof)

    def test_rendered_pause_and_the_only_surviving_confirmation_height(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for resumed, queued in product((False, True), repeat=2):
            _, _, _, (_, _, _, helper) = self.results49(self.opening(resumed, queued), A)
            accepted, states = self.deliveries49(helper)
            for pending in states[::2]:
                twins = []
                for at in (21210, 21211):
                    done = self.apply(pending, "owner", ["Confirm", "held49", [accepted]], "owner49", at, "Recorded")
                    asked, state = self.finish49(done)
                    facts = model_flat.pack(asked[0])
                    command = ["Answer", ["Number", 50], ["Rests"]]
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "helper", facts, command)))
                    tracked = tracker.run("trackFollowing", model_flat.pack(asked[7]), "Pause", "pause50", 21233, [], rule[1])
                    self.assertEqual(tracked, model_flat.pack(state[7]))
                    reads, proof = self.walk(state)
                    self.assertEqual(rule[1][3], ["Past", reads.views[0][0][0][1]])
                    self.assertEqual(proof["rest"]["confirmed"], at if pending[2][0] == "Buffered" else None)
                    twins.append((state, proof))
                    # Confirmation, Step, Pause and the read can share one height.
                    same = self.apply(done, "agent", ["Step"], "local50", at, "Ask")
                    rested = self.apply(same, "helper", command, "pause50", at, "Pause")
                    self.assertEqual(self.walk(rested, at=at)[1]["rest"]["pause"], "pause50")
                self.assertEqual(twins[0] == twins[1], pending[2][0] != "Buffered")

    def test_older_helper_and_missing_records(self):
        old = self.finish49(self.confirmed49(True, False)[0])[1]
        changed = deepcopy(old)
        changed[7][2][1] = "send45"
        self.assertEqual(self.view(changed, ["RouteClosed"], 21233), self.view(old, ["RouteClosed"], 21233))
        self.assertEqual(self.view(changed, ["RouteArchive"], 21233), [])
        direct, queued = (self.finish49(s)[1] for s in self.confirmed49())
        for state in (old, direct, queued):
            for path in ((5, 20), (5, 21), (5, 22), (5, "routes", 20), (5, "routes", 21), (5, "routes", 22),
                         (5, "sends", 20), (5, "sends", 21), (8, ("note45", "send45")), (8, ("note47", "send47")),
                         (8, ("note49", "send49")), (9, 17), (9, 18), (9, 19)):
                broken = deepcopy(state)
                data = broken
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, broken, "runner", ["RouteArchive"], "read", 21233))
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 2, "Send", 1), "send47"),
            (direct, (4, 2, "s49"), ["Released"]), (direct, (4, 3, 1), 2),
            (direct, (4, 2, "Route", 6), 21204), (direct, (5, "routes", 22, 6), 21204),
            (direct, (5, "sends", 20, 1), []), (direct, (5, "sends", 21, 1), []),
            (direct, (5, 22, 1, 0), "ask45"), (old, (5, 21, 1, 0), "ask43"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send47"), (direct, (7, 2, 2), "held47"),
            (direct, (7, 2, 3), "owner47"), (direct, (7, 2, 5), 21206), (direct, (7, 2, 6, 2), 21231),
            (old, (7, 2, 6, 1), "pause50"), (old, (7, 2, 6, 2), 21201),
            (queued, (7, 1, 2, 2), 21209), (queued, (7, 1, 3, 1), "pause48"), (queued, (7, 1, 3, 2), 21234),
        ):
            broken = deepcopy(state)
            replace(broken, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(broken, ["RouteArchive"], 21233), [])

    def test_worker_checks_the_repeated_seal_link_and_surviving_journals(self):
        direct, queued = (self.finish49(s)[1] for s in self.confirmed49())
        event = self.finish49(self.confirmed49(True, False)[0])[1]
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause46"), (direct, (0, 1, 0), 21232), (direct, (0, 1, 2), 23),
            (direct, (0, 1, 4, 0, 0), "ask45"), (direct, (0, 1, 4, 0, 1), "s45"),
            (direct, (1, 1, 0), 21232), (direct, (1, 1, 2), 21), (direct, (1, 0, 0, 3), "other"),
            (direct, (1, 1, 3, 6), 21191), (direct, (1, 1, 4, 1, 2, 1), "send45"),
            (direct, (4, 0, 1, 2), 22), (direct, (4, 1, 1, 2), 22), (direct, (4, 2, 2, 1, 1), "other"),
            (direct, (2, 0, 1), 48), (direct, (2, 0, 1), 50.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21206), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21231), (direct, (2, 2, 1, 2), 21234), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause50"), (event, (4, 3, 1, 4, 1), "owner49"),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner47"),
            (queued, (2, 2, 2, 1), "input51"), (queued, (2, 2, 2, 1), "input49"),
            (queued, (3,), []), (queued, (4, 3), []), (queued, (4, 2, 1), []), (queued, (4, 2, 2), []),
            *((direct, (2, 2, 0, 1), x) for x in ("s49", "note49", "send49", "owner49", "pause50", "input49",
                                                "resume49", "local48", "pause46", "peek-21233", "peek-21254", "")),
        ):
            def edit(command, reply):
                if command == ["RouteArchive"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_stop_at_each_timeout_capacity_or_head_mismatch(self):
        _, ref, _, (_, _, _, helper) = self.results49(self.opening(), B)
        _, state = self.finish49(self.deliveries49(helper)[1][-1])
        for stop in range(22):
            reads = Reads(state, 21233)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                archive.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(state, capacity=limit)
        self.assertEqual(self.walk(state, capacity=size)[1]["outcome"]["request_body"], ref.request["payload"].hex())
        later = self.after_pause50(state, B)[-1]
        for name, path, value in (
            ("RouteHistory", (2,), 21), ("RouteHistory", (2,), 24),
            ("ReleaseHistory", (2, 2), 22), ("ReleaseHistory", (2, 2), 24),
            ("RoutePair", (1, 2), 22), ("RoutePair", (2, 0, 2), 22), ("RoutePair", (2, 1, 2), 22),
            ("SpendPrior", (0, 2), 22), ("SpendPrior", (1, 2), 22), ("SpendPrior", (1, 2), 24),
        ):
            def edit(command, reply):
                if command[0] == name:
                    replace(reply["details"][1], path, value)

            with self.subTest(name=name, path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, later=later, edit=edit)

    def test_guard_the_single_peek_and_private_winner(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteArchive"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeArchive(", (
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeWinner!(", "routeGrant!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.nth(3)", "[]"), ('["Unknown"]', "[]"),
                ('[rest.nth(0), ["Unknown"], ["Unknown"]]', "rest"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_look_at_51_must_replay_the_older_helper_too(self):
        # A projection for comparison only. After Hear the runner cannot
        # make another public read of the preceding Rest.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21253)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RouteArchive"], 21253)

        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, state = self.finish49(done)
                expected = self.view(state, ["RouteArchive"], 21253)
                for opened, live in enumerate(self.after_pause50(state, client)[:2]):
                    self.assertEqual(self.view(live, ["RouteArchive"], 21253), [])
                    short = self.view(live, ["RouteIntake"], 21253)
                    self.assertEqual(short[0], expected[:4])
                    self.assertEqual(bool(short[1][3]), bool(opened))
                    self.assertEqual(project(live), expected)
                    if state[2]:
                        self.assertEqual(len(short[1][2][1]), 5 + opened)
                    elif resumed and not queued:
                        broken = deepcopy(live)
                        broken[7][2][1] = "send45"
                        self.assertEqual(self.view(broken, ["RouteIntake"], 21253), short)
                        self.assertEqual(project(broken), [])
                if not state[2]:
                    restored = self.apply(state, "owner", ["Rollback", state[1][1]], "rollback", 21233, "Restored")
                    heard = self.apply(restored, "agent", ["Event", ["Number", 51], "rollback", "query-send"],
                                       "event51", 21253, "Hear")
                    self.assertEqual(self.view(heard, ["RouteInput"], 21253)[-1], ["Restored", restored[1]])
                    self.assertEqual(project(heard), expected)
                    asked = self.apply(heard, "agent", ["Step"], "ask51", 21253, "Ask")
                    self.assertEqual(asked[2], ["Question", "event51", "ask51"])
                    self.assertEqual(self.view(asked, ["RouteInput"], 21253), [])
