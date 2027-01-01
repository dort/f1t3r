"""First observation after Pause 54, including rollback and a displaced input journal."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause54 as pause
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
from .test_model_spend_route_ask54 import Ask54Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result53 import evidence as outcome_evidence


class Reads(Original):
    model = pause.MODEL


def evidence(args, queued, writer, when, view, proof, log49, log51, log53, *, atom=None, displaced=False):
    """The submitted commands and three arrival logs stay outside recovery."""
    atom = atom or atoms()

    def copy(seal):
        page, (at, pos, count, saved, slot) = seal
        return str(at), str(pos), str(count), atom([page, saved, slot])

    prefix, resumed, exchange51, ref, handlers, answer, arrival, target = args
    (page, (at, pos, count, saved, slot)), repeated, ((_, number), job, events), trail, *prior = view
    _, accepted, hold, owner = page[1][1][2]
    phase = ["OwnerConfirmed", accepted[3], hold, owner]
    snapshot = [*prior, "Sealed", saved, [at, count, slot, [], phase], trail]
    rows, (_, second, first, *writers) = outcome_evidence(
        prefix, resumed, exchange51, ref, handlers, answer, "Archived", snapshot, proof,
        log49, log51, arrival, atom=atom, displaced=queued or displaced)
    item, rest = proof["outcome53"], proof["rest54"]
    if "heard" in proof or "grant" in proof or "outcome55" in proof:
        # The new input consumed any pending job. Only the private
        # projection of Rest can identify that job now.
        pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
        destination = "DestinationAfter55"
    else:
        pending = item["pending_input"]
        destination = "DestinationAfter54"
    _, position, size, _ = prefix[2]
    cursor = ["Checkpoint", position + 1, size + 4, "pause54"]
    rows.extend([
        ("Copies54", *copy(repeated), *copy(prior[0])),
        ("Confirmed53", atom(["helper", "send53", 21348]), atom([target]),
         atom(["OwnerConfirmed", "send53", "held53", "owner53"]), atom(cursor), "pause54"),
        ("Sealed53", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read53", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter54", str(at), str(number), atom(job), atom(events)),
        ("Rest54", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(log53)),
    ])
    suffix = [["Ask", writer, 21400], ["Pause", "pause54", 21400]]
    if displaced:
        writer = "Unknown"
    elif queued:
        _, first_ref, *_, second_ref, _ = prefix[0]
        pending = ["held53", "input55", "query-send"]
        expected = [["Buffered", "input55", 21370], ["Recorded", "owner53", when], *suffix]
        rows.extend([
            ("Buffer55", first_ref.full[2][1], second_ref.full[2][1], ref.full[2][1], atom(pending)),
            ("Queued55", atom(job[1] if job else [])),
            ("BufferedAt55", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt53", "resume53", atom(suffix), writer))
    else:
        writer = "Unknown"
    return rows, ("Delivered" if log53 else "NoArrival", second, first, *writers, writer)


class Pause54Fixture(Ask54Fixture):
    model = pause.MODEL
    pages = Reads

    def walk(self, state, *, at=21400, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21427
            return reads(commands)

        return reads, pause.recover(RUN, batch, [], capacity=capacity)


class Pause54Tests(Pause54Fixture):
    def test_east_pauses_and_three_independent_logs(self):
        self.compare_histories(A)

    def test_west_pauses_and_three_independent_logs(self):
        self.compare_histories(B)

    def compare_histories(self, client):
        cases, controls = [], []
        for history in self.histories51():
            for args in self.histories53(*history):
                self.compare_pauses(*args, client, 1 - history[-1], cases, controls)
        arrivals = product(("Delivered", "NoArrival"), repeat=3)
        self.assertEqual(Counter(v[:3] for _, v in cases), dict.fromkeys(arrivals, 1536))
        self.assertEqual(len(controls), 10_368)
        seen = set()
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows)
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            controls.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler53", verdict[-3]) else r for r in rows], None))
        self.assertEqual((len(seen), len(controls)), (6, 25_993))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(24):
                group = cases[part::24] + controls[part::24]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Delivered=6144, NoArrival=6144, withheld=len(controls)))

    def compare_pauses(self, resumed, previous, prefix, logs49, exchange51, logs51, client, encoding, cases, controls):
        script, prior, *_, earlier, _ = prefix[0]
        helper, ref, answer, target = self.helper53(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        args = prefix, resumed, exchange51, ref, handlers, answer, row, target
        confirm = ["Confirm", "held53", [target]]
        for queued, held in zip((False, True), self.delivery53(helper)[:2], strict=True):
            when = 21370 + encoding
            done = self.apply(held, "owner", confirm, "owner53", when, "Recorded")
            twins = []
            for writer in ("local54", "alternate54"):
                local, state = self.finish53(done, writer)
                if not queued and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21400, "Restored")
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=pause.recover, height=21400)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause54"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 24, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21400))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk54"], 21400)[:9])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54",
                                              "outcome", "outcome51", "outcome53"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", prior), ("outcome51", earlier), ("outcome53", ref)):
                    self.assertEqual(proof[key]["request_body"], request.request["payload"].hex())
                    self.assertEqual((proof[key]["provider"], proof[key]["destination"]), (None, "Unknown"))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof[key]))
                item = proof["outcome53"]
                self.assertEqual((item["status"], item["position"], item["spent"], item["cap"]), ("Archived", 24, 1, 2))
                self.assertEqual(item["context"], ref.full)
                self.assertEqual(item["client_response"],
                                 dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send53", "held53", "owner53"])
                pending = ["held53", "input55", "query-send"] if queued else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if queued else []
                events = [["Buffered", "input55", 21370], ["Recorded", "owner53", when]] if queued else []
                if queued or resumed:
                    events.extend([["Ask", writer, 21400], ["Pause", "pause54", 21400]])
                self.assertEqual(proof["rest54"], dict(observed=21400, number=54, job=job, events=events,
                    pause="pause54", step=writer if events else None, confirmed=when if queued else None))
                if queued:
                    for key in ("result", "outcome", "outcome51", "outcome53"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest", "rest52"):
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))
                expected = args, queued, writer, when
                for logs in product(logs49, logs51, (empty, delivered)):
                    cases.append(evidence(*expected, view, proof, *logs))
                old, middle = logs49[1], logs51[1]
                for logs in ((old * 2, middle, delivered), (old, middle * 2, delivered), (old, middle, delivered * 2),
                             (middle, old, delivered), (old, delivered, middle), (delivered, middle, old)):
                    controls.append((evidence(*expected, view, proof, *logs)[0], None))
                twins.append((expected, state, view, proof))
            if not queued and not resumed:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (expected, _, _, original), (_, _, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(original["rest54"], changed["rest54"])
                    self.assertEqual(dict(original, rest54=changed["rest54"]), changed)
                    rows, _ = evidence(*expected, view, changed, old, middle, delivered)
                    controls.append((rows, None))

    def test_the_first_seal_survives_all_gaps_through_rollback_or_outcome_25(self):
        races = 0
        for client, previous in self.pauses():
            helper = self.helper53(previous, client)[0]
            for done in self.delivery53(helper)[2:]:
                _, state = self.finish53(done)
                reads, expected = self.walk(state)
                # Last preceding read at 21420. Rollback or Hear follows it.
                changes = self.after_pause54(state, client)
                if not state[2]:
                    rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21421, "Restored")
                    changes = (*changes, rollback)
                for stage, later in enumerate(changes):
                    self.assertEqual(later[4][0], 25 if stage in (3, 4) else 24)
                    if stage < 5:
                        self.assertEqual(self.view(later, ["RoutePause54"], 21427), [])
                    for gap in range(1, 22):
                        with self.subTest(client=client, buffered=bool(done[2]), stage=stage, gap=gap):
                            moved, proof = self.walk(state, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = later[4][0]
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("rest54", "outcome53", "outcome51", "outcome", "result",
                                        "rest52", "rest", "prior_rest"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                            races += 1
        self.assertEqual(races, 7392)

    def samples(self):
        _, previous = self.examples()
        helper, ref, *_ = self.helper53(previous, B)
        direct, queued = (self.finish53(done)[1] for done in self.delivery53(helper)[2:])
        return ref, direct, queued

    def test_runner_only_at_rest_and_rollback_does_not_reopen_delivery(self):
        for client, previous in zip((A, B), self.examples(), strict=True):
            earlier = self.after_pause52(previous, client)
            helper, _, _, target = self.helper53(previous, client)
            held, queued, done, recorded = self.delivery53(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause54"], 21400), [])
            for pending in (done, recorded):
                local, state = self.finish53(pending)
                self.assertEqual(self.view(local, ["RoutePause54"], 21400), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause54"], "read", 21400),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 21400, "Ignored")
                else:
                    restored = self.apply(state, "owner", rollback, "roll", 21400, "Restored")
                    self.assertNotEqual(restored[1], state[1])
                    other, rebuilt = self.walk(restored)
                    self.assertEqual(other.views, reads.views)
                    self.assertEqual(rebuilt, proof)
                    state = restored
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 21400, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21400, "Ignored")

    def test_rendered_pause_and_the_only_surviving_confirmation_height(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for client, previous in self.pauses():
            helper, _, _, target = self.helper53(previous, client)
            confirm = ["Confirm", "held53", [target]]
            for held in self.delivery53(helper)[:2]:
                twins = []
                for when in (21370, 21371):
                    done = self.apply(held, "owner", confirm, "owner53", when, "Recorded")
                    local, state = self.finish53(done)
                    facts = model_flat.pack(local[0])
                    command = ["Answer", ["Number", 54], ["Rests"]]
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "helper", facts, command)))
                    tracked = tracker.run("trackFollowing", model_flat.pack(local[7]), "Pause", "pause54",
                                          21400, [], rule[1])
                    self.assertEqual(tracked, model_flat.pack(state[7]))
                    reads, proof = self.walk(state)
                    self.assertEqual(rule[1][3], ["Past", reads.views[0][0][0][1]])
                    self.assertEqual(proof["rest54"]["confirmed"], when if state[2] else None)
                    twins.append((state, proof))
                    step = self.apply(done, "agent", ["Step"], "local54", when, "Ask")
                    same = self.apply(step, "helper", command, "pause54", when, "Pause")
                    self.assertEqual(self.walk(same, at=when)[1]["rest54"]["pause"], "pause54")
                self.assertEqual(twins[0] == twins[1], held[2][0] != "Buffered")

    def test_fifth_seal_checks_the_helper_at_47_even_after_rollback(self):
        caught = 0
        for client, previous in self.pauses():
            helper, _, _, _ = self.helper53(previous, client)
            _, state = self.finish53(self.delivery53(helper)[2])
            if not state[7] or state[7][2][1] != "send47":
                continue
            restored = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21400, "Restored")
            for original in (state, restored):
                wrong = deepcopy(original)
                wrong[7][2][1] = "send45"
                short = self.view(original, ["RouteArchive"], 21400)
                self.assertTrue(short)
                self.assertEqual(self.view(wrong, ["RouteArchive"], 21400), short)
                self.assertTrue(self.view(original, ["RoutePause54"], 21400))
                self.assertEqual(self.view(wrong, ["RoutePause54"], 21400), [])
                with self.assertRaises(ValueError):
                    self.walk(wrong)
                caught += 1
        self.assertEqual(caught, 4)

    def test_missing_records_can_suspend_and_inconsistent_records_return_empty(self):
        _, direct, queued = self.samples()
        paths = [(5, p) for p in range(20, 25)] + [(5, "routes", p) for p in range(20, 25)]
        paths += [(5, "sends", p) for p in range(20, 24)] + [(9, p) for p in range(17, 22)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53)]
        for state, path in product((direct, queued), paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RoutePause54"], "read", 21400))
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2),
            (direct, (4, 2, "Send"), ["helper", "send51", 21279]), (direct, (4, 2, "s53"), ["Released"]),
            (direct, (8, ("note53", "send53")), direct[8]["note51", "send51"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 25)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 25)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 24)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send51"), (direct, (7, 2, 2), "held51"),
            (direct, (7, 2, 3), "owner51"), (direct, (7, 2, 5), 21347), (direct, (7, 2, 6, 2), 21399),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21369),
            (queued, (7, 1, 3, 1), "pause52"), (queued, (7, 1, 3, 2), 21401),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RoutePause54"], 21400), [])
        # The oldest link needs the immutable slot loaded by a later read.
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause54"], 21400))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_worker_checks_every_overlap_and_surviving_journal(self):
        _, direct, queued = self.samples()
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause50"), (direct, (0, 1, 0), 21399),
            (direct, (0, 1, 2), 25), (direct, (0, 1, 4, 0, 1), "s49"),
            *((direct, (i, 1, 0), 21399) for i in (1, 4, 5, 8, 9)),
            *((direct, (i, 1, 2), head) for i, head in ((1, 23), (4, 24), (5, 22), (8, 23), (9, 21))),
            (direct, (12, 0, 1, 2), 22), (direct, (12, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in (1, 5, 9)),
            *((direct, (i, 1, 3, 6), 21220) for i in (1, 5, 9)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in (1, 5, 9)),
            (direct, (2, 0, 1), 52), (direct, (2, 0, 1), 54.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21347), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21399), (direct, (2, 2, 1, 2), 21401), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause54"), (direct, (3, 1, 1, 2), 21281),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner51"),
            (queued, (2, 2, 2, 1), "input55"), (queued, (2, 2, 2, 1), "input53"),
            *((queued, path, []) for path in ((3,), (6, 1), (6, 2), (7,), (10, 1), (10, 2), (11,),
                                              (12, 2, 1), (12, 2, 2), (12, 3))),
            *((direct, (2, 2, 0, 1), x) for x in ("s53", "note53", "send53", "owner53", "pause54", "input53",
                "resume53", "local52", "pause52", "owner51", "send49", "pause48", "send47", "send45",
                "peek-21400", "peek-21421", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause54"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_every_read_required_and_eighth_request_must_fit(self):
        ref, direct, queued = self.samples()
        for stop in range(22):
            reads = Reads(queued, 21400)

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
            self.assertEqual(proof["outcome53"]["request_body"], ref.request["payload"].hex())

    def test_no_regression_or_jump_beyond_outcome_25(self):
        _, state, _ = self.samples()
        later = self.after_pause54(state, B)[-1]
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (23 if name == "RouteHistory" else 24, 26):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def test_guard_the_joint_peek_sealed_store_and_three_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause54"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause54(", (
                ("index.nth(0) == 24", "true"), ('["Number", 55]', '["Number", 53]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart53!(", "routeReservation!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 9)", "result"), ('["Unknown"]', "[]"),
                ('[local.nth(0), ["Unknown"], ["Unknown"]]', "local"),
                ('[rest.nth(0), ["Unknown"], ["Unknown"]]', "rest"),
                ('[journal48.nth(0), ["Unknown"], ["Unknown"]]', "journal48"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_same_requests_with_a_different_pause_or_confirmation_height(self):
        cases = []
        for resumed, previous, prefix, logs49, exchange51, logs51 in self.histories53(*next(self.histories51())):
            for client in (A, B):
                helper, ref, answer, target = self.helper53(previous, client)
                handlers, row, _, log53 = self.logs49(routed.ROUTES[client], ref, answer, target)
                args = prefix, resumed, exchange51, ref, handlers, answer, row, target
                logs = logs49[1], logs51[1], log53
                for queued, held in zip((False, True), self.delivery53(helper)[:2], strict=True):
                    def finish(when, writer):
                        done = self.apply(held, "owner", ["Confirm", "held53", [target]], "owner53", when, "Recorded")
                        local = self.apply(done, "agent", ["Step"], "local54", 21400, "Ask")
                        command = ["Answer", ["Number", 54], ["Rests"]]
                        return self.apply(local, "helper", command, writer, 21400, "Pause")

                    state = finish(21370, "pause54")
                    reads, proof = self.walk(state)
                    expected = args, queued, "local54", 21370
                    cases.append(evidence(*expected, reads.views[0], proof, *logs))
                    for when, writer in ((21370, "otherPause"), (21371, "pause54")):
                        other = finish(when, writer)
                        if when == 21371 and not queued:
                            self.assertEqual(state, other)
                            continue
                        moved, changed = self.walk(other)
                        self.assertEqual(changed["rest54"]["confirmed"], when if queued else None)
                        self.assertEqual(changed["rest54"]["pause"], writer)
                        self.assertEqual(changed["outcome53"]["request_body"], ref.request["payload"].hex())
                        rows, _ = evidence(*expected, moved.views[0], changed, *logs)
                        cases.append((rows, None))
        self.assertEqual(len(cases), 20)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=12))

    def test_first_read_at_input55_needs_the_oldest_seal(self):
        # Comparison only. A new input has already consumed the pending
        # job. Reconstruct its predecessor on a private copy of this read.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21422)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause54"], 21422)

        caught = 0
        for client, previous in self.pauses():
            helper = self.helper53(previous, client)[0]
            for done in self.delivery53(helper)[2:]:
                _, state = self.finish53(done)
                expected = self.view(state, ["RoutePause54"], 21422)
                self.assertTrue(expected)
                for opened, live in enumerate(self.after_pause54(state, client)[:2]):
                    self.assertEqual(self.view(live, ["RoutePause54"], 21422), [])
                    short = self.view(live, ["RouteOpening"], 21422)
                    self.assertEqual(short[:4], expected[:4])
                    self.assertEqual(bool(short[5][3]), bool(opened))
                    self.assertEqual(project(live), expected)
                    if state[2]:
                        self.assertEqual(len(short[5][2][1]), 5 + opened)
                    elif state[7] and state[7][2][1] == "send47":
                        wrong = deepcopy(live)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteOpening"], 21422), short)
                        self.assertEqual(project(wrong), [])
                        caught += 1
                if not state[2]:
                    restored = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21400, "Restored")
                    heard = self.apply(restored, "agent", ["Event", ["Number", 55], "roll", "query-send"],
                                       "event55", 21422, "Hear")
                    self.assertEqual(self.view(heard, ["RouteInput"], 21422)[-1], ["Restored", restored[1]])
                    self.assertEqual(project(heard), expected)
                    asked = self.apply(heard, "agent", ["Step"], "ask55", 21422, "Ask")
                    self.assertEqual(asked[2], ["Question", "event55", "ask55"])
                    self.assertEqual(self.view(asked, ["RouteInput"], 21422), [])
        self.assertEqual(caught, 4)

    def test_rendered_result_against_the_original_start_and_later_change(self):
        # Use the actual earlier grant, independent of the private replay.
        # Evaluate only the final Rholang match, including its output lists.
        tracker = Trackers(self.source)
        begin = tracker.tokens.index("routePause54", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)
        tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + 3] == ["match", "result", "{"])
        branch = tracker.action()
        for client, previous in self.pauses():
            asked = self.after_pause52(previous, client)[1]
            won, _ = self.reference_grant(asked, client, 21326, number=53, height=21321)
            helper = self.helper53(previous, client)[0]
            for done in self.delivery53(helper)[2:]:
                _, state = self.finish53(done)
                # Buffer 55 erased the old journal before this first read.
                before = [*won[:7], [], *won[8:]] if state[2] else won
                result = self.view(before, ["RouteStart53"], 21400)
                _, (latest, (number, job, kept)), prior = self.view(state, ["RouteChange"], 21400)
                if not job and previous[2]:
                    kept = [["Ask", "local54", 21400], ["Pause", "pause54", 21400]]
                _, (_, _, _, saved, (_, (_, note, _, _))) = latest
                _, (priority, through, claim, recipe), base, (_, original, question, rows), offer, _, _ = note
                page, (_, position, _, old, slot) = prior
                env = dict(latest=latest, prior=prior, number=number, job=job, kept=kept,
                           saved=saved, page=page, height=21400, position=position, old=old, slot=slot,
                           priority=priority, through=through, claim=claim, recipe=recipe, base=base,
                           offer=offer, original=original, question=question, rows=rows)
                expected = self.view(state, ["RoutePause54"], 21400)
                self.assertTrue(expected)
                self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                for path in ((0, 1, 2), (9, 0, 0), (9, 1, 5, 1)):
                    changed = deepcopy(result)
                    replace(changed, path, "other")
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=changed)), [])
