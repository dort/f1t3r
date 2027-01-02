"""First observation after Pause 56 with no earlier runner receipts."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_pause56 as pause
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_ask56 import Ask56Fixture, Reads as Original
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result55 import evidence as outcome_evidence


class Reads(Original):
    model = pause.MODEL


def evidence(commands, buffered, writer, when, view, proof, logs, *, atom=None, displaced=False):
    """Match the six seals with the original commands and four independent destination logs."""
    atom = atom or atoms()

    def copy(seal):
        page, (at, pos, count, saved, slot) = seal
        return str(at), str(pos), str(count), atom([page, saved, slot])

    args, resumed, ref, handlers, answer, arrival, target = commands
    (page, (at, pos, count, saved, slot)), repeated, ((_, number), job, events), trail, *prior = view
    _, accepted, hold, owner = page[1][1][2]
    phase = ["OwnerConfirmed", accepted[3], hold, owner]
    snapshot = [*prior, "Sealed", saved, [at, count, slot, [], phase], trail]
    rows, (_, third, second, first, *writers) = outcome_evidence(
        args, resumed, ref, handlers, answer, "Archived", snapshot, proof, logs[:3], arrival,
        atom=atom, displaced=buffered or displaced)
    item, rest = proof["outcome55"], proof["rest56"]
    # After Hear only the private Rest projection still has the job.
    pending = ["Unknown"] if displaced else rest["job"][1] if rest["job"] else []
    if "outcome57" in proof:
        destination = "DestinationResult57"
    elif "grant" in proof:
        destination = "DestinationStart57"
    else:
        destination = "DestinationAfter57" if "heard" in proof else "DestinationAfter56"
    _, position, size, _ = ref.cursor
    cursor = ["Checkpoint", position + 1, size + 4, "pause56"]
    rows.extend([
        ("Copies56", *copy(repeated), *copy(prior[0])),
        ("Confirmed55", atom(["helper", "send55", 21448]), atom([target]),
         atom(["OwnerConfirmed", "send55", "held55", "owner55"]), atom(cursor), "pause56"),
        ("Sealed55", str(at), str(pos), str(count), atom([accepted]), atom(phase), atom(page[0]), page[0][3]),
        ("Read55", str(item["observed"]), str(item["position"]), str(item["head"]),
         atom(item["delivery_status"]), atom(item["checkpoint"]), atom(pending)),
        ("PeekAfter56", str(at), str(number), atom(job), atom(events)),
        ("Rest56", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
        (destination, atom([target]), atom(logs[3])),
    ])
    if "pending_input" in item:
        rows.append(("PendingAtRest56", str(item["observed"]), atom(item["pending_input"])))
    suffix = [["Ask", writer, 21500], ["Pause", "pause56", 21500]]
    if displaced:
        writer = "Unknown"
    elif buffered:
        _, earlier, *_, later, _ = args[0][0]
        sources = [r.full[2][1] for r in (earlier, later, args[3], ref)]
        pending = ["held55", "input57", "query-send"]
        expected = [["Buffered", "input57", 21470], ["Recorded", "owner55", when], *suffix]
        rows.extend([
            ("Buffer57", *sources, atom(pending)),
            ("Queued57", atom(job[1] if job else [])),
            ("BufferedAt57", atom(pending), atom(["Buffered", pending, []]), atom(expected), writer, atom(when)),
        ])
    elif resumed:
        rows.append(("ResumedAt55", "resume55", atom(suffix), writer))
    else:
        writer = "Unknown"
    return rows, ("Delivered" if logs[3] else "NoArrival", third, second, first, *writers, writer)


class Pause56Fixture(Ask56Fixture):
    model = pause.MODEL
    pages = Reads

    def walk(self, state, *, at=21500, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21527
            return reads(commands)

        return reads, pause.recover(RUN, batch, [], capacity=capacity)

    def check_rendered_pause(self, number, head, at, offset, history, finish, confirmed):
        # Evaluate the rendered Pause, journal update, selectors, guards,
        # six private arguments and reply using the two nested model reads.
        tracker = Trackers(self.source)
        begin = tracker.tokens.index(f"routePause{number}", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)

        def locate(*tokens):
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        def first_arm(*tokens):
            locate("match", *tokens)
            tracker.take("match")
            tracker.until(("{",))
            tracker.take("{")
            return tracker.expression("=>")

        locate("if", "(", "facts")
        tracker.take("if")
        bound = tracker.expression("{")
        outer = first_arm("view", "{")
        seals = first_arm("[", "latest", ",")
        locate("match", "[", "job", ",")
        select = tracker.action("selected")
        choice = first_arm("choice", "{")
        locate("if", "(", "head")
        tracker.take("if")
        guard = tracker.expression("{")
        locate(f"routeStart{number-1}", "!", "(")
        tracker.pos += 3
        arguments = []
        for _ in range(6):
            arguments.append(tracker.expression(","))
            tracker.take(",")
        self.assertEqual(tracker.until((")",)), "*replay")
        locate("match", "result", "{")
        reply = tracker.action()
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, at])

        checked = erased = missed = 0
        for won, target, waiting in history:
            for held in waiting:
                twins = []
                for when in (confirmed, confirmed + 1):
                    done = self.apply(held, "owner", ["Confirm", f"held{number-1}", [target]],
                                      f"owner{number-1}", when, "Recorded")
                    local, rested = finish(done)
                    cmd = ["Answer", ["Number", number], ["Rests"]]
                    facts = model_flat.pack(local[0])
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "helper", facts, cmd)))
                    tracked = tracker.run("trackFollowing", model_flat.pack(local[7]), "Pause", f"pause{number}",
                                          at, [], rule[1])
                    self.assertEqual(tracked, model_flat.pack(rested[7]))
                    reads, proof = self.walk(rested)
                    expected = reads.views[0]
                    self.assertEqual(rule[1][3], ["Past", expected[0][0][1]])
                    self.assertEqual(proof[f"rest{number}"]["confirmed"], when if rested[2] else None)
                    twins.append((rested, proof))
                    states = [rested]
                    if not rested[2]:
                        states.append(self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", at, "Restored"))
                        self.assertNotEqual(rested[1], states[1][1])
                    for state in states:
                        facts, store, job, journal, index, height = snapshot(state)
                        env = dict(facts=facts, store=store, job=job, journal=journal, index=index, height=height)
                        self.assertTrue(read(bound, env))
                        self.assertFalse(read(bound, dict(env, index=[head - 1, *index[1:]])))
                        self.assertTrue(bind(outer, self.view(state, ["RouteChange"], height), env))
                        self.assertTrue(bind(seals, [env["latest"], env["prior"]], env))
                        self.assertTrue(bind(choice, tracker.evaluate(select, env), env))
                        self.assertTrue(read(guard, env))
                        self.assertFalse(read(guard, dict(env, position=head)))
                        self.assertFalse(read(guard, dict(env, head=head - 1)))
                        replay = [*won[:7], [], *won[8:]] if job else won
                        self.assertEqual([read(arg, env) for arg in arguments], snapshot(replay))
                        result = self.view(replay, [f"RouteStart{number-1}"], height)
                        self.assertEqual(tracker.evaluate(reply, dict(env, result=result)), expected)
                        self.assertEqual(self.view(state, [f"RoutePause{number}"], height), expected)
                        for path in ((0, 1, 2), (offset, 0, 0), (offset, 1, 5, 1)):
                            wrong = deepcopy(result)
                            replace(wrong, path, "other")
                            self.assertEqual(tracker.evaluate(reply, dict(env, result=wrong)), [])
                        checked += 1
                        if state[7] and state[7][2] and state[7][2][1] == "send47":
                            wrong = deepcopy(state)
                            wrong[7][2][1] = "send45"
                            short = self.view(state, ["RouteArchive"], height)
                            self.assertTrue(short)
                            self.assertEqual(self.view(wrong, ["RouteArchive"], height), short)
                            self.assertEqual(self.view(wrong, [f"RoutePause{number}"], height), [])
                            with self.assertRaises(ValueError):
                                self.walk(wrong)
                            missed += 1
                self.assertEqual(twins[0] == twins[1], held[2][0] != "Buffered")
                erased += twins[0] == twins[1]
        return checked, erased, missed


class Pause56Tests(Pause56Fixture):
    def samples(self):
        _, previous = self.examples54()
        helper, ref, *_ = self.helper55(previous, B)
        direct, queued = (self.finish55(done)[1] for done in self.delivery55(helper)[2:])
        return ref, direct, queued

    def test_first_observation_survives_every_gap_through_outcome_26_or_rollback(self):
        races = 0
        for client, previous in self.pauses54():
            helper = self.helper55(previous, client)[0]
            for done in self.delivery55(helper)[2:]:
                _, state = self.finish55(done)
                reads, expected = self.walk(state)
                changes = self.after_pause56(state, client)
                if not state[2]:
                    rollback = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21521, "Restored")
                    changes = (*changes, rollback)
                for stage, later in enumerate(changes):
                    self.assertEqual(later[4][0], 26 if stage in (3, 4) else 25)
                    if stage < 5:
                        self.assertEqual(self.view(later, ["RoutePause56"], 21527), [])
                    for gap in range(1, 22):
                        with self.subTest(client=client, buffered=bool(state[2]), stage=stage, gap=gap):
                            moved, proof = self.walk(state, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = later[4][0]
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("rest56", "outcome55", "rest54", "outcome53", "rest52",
                                        "outcome51", "rest", "outcome", "prior_rest", "result"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                            races += 1
        self.assertEqual(races, 14_784)

    def test_timeouts_and_ninth_request_capacity(self):
        ref, direct, queued = self.samples()
        for stop in range(22):
            reads = Reads(queued, 21500)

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
            self.assertEqual(proof["outcome55"]["request_body"], ref.request["payload"].hex())

    def test_original_commands_distinguish_pause_writer_and_surviving_heights(self):
        cases = []
        for previous, client in product((A, B), repeat=2):
            for rested, args, logs in self.histories55(previous, next(self.histories51())):
                helper, ref, answer, target = self.helper55(rested, client)
                handlers, row, _, log55 = self.logs49(routed.ROUTES[client], ref, answer, target)
                full = tuple(pair[1] for pair in logs) + (log55,)
                commands = args, bool(rested[2]), ref, handlers, answer, row, target
                for buffered, held in zip((False, True), self.delivery55(helper)[:2], strict=True):
                    def finish(when=21470, writer="pause56", at=21500):
                        done = self.apply(held, "owner", ["Confirm", "held55", [target]], "owner55", when, "Recorded")
                        local = self.apply(done, "agent", ["Step"], "local56", 21500, "Ask")
                        command = ["Answer", ["Number", 56], ["Rests"]]
                        return self.apply(local, "helper", command, writer, at, "Pause")

                    original = finish()
                    reads, proof = self.walk(original, at=21501)
                    expected = commands, buffered, "local56", 21470
                    facts, decision = evidence(*expected, reads.views[0], proof, full)
                    cases.append((facts, decision))
                    cases.append(([r for r in facts if r[0] != "PendingAtRest56"], None))
                    cases.append(([("DestinationAfter57", *r[1:]) if r[0] == "DestinationAfter56" else r
                                   for r in facts], None))
                    for other, retained in ((finish(writer="otherPause"), True), (finish(21471), buffered),
                                            (finish(at=21501), buffered or bool(rested[2]))):
                        self.assertEqual(other != original, retained)
                        if retained:
                            moved, changed = self.walk(other, at=21501)
                            self.assertNotEqual(changed["rest56"], proof["rest56"])
                            for key in (*KEYS, "outcome", "outcome51", "outcome53", "outcome55"):
                                self.assertEqual(changed[key]["request_body"], proof[key]["request_body"])
                            cases.append((evidence(*expected, moved.views[0], changed, full)[0], None))
        self.assertEqual(len(cases), 168)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=32, withheld=136))

    def test_east_after_east(self):
        self.compare_histories(A, A)

    def test_east_after_west(self):
        self.compare_histories(B, A)

    def test_west_after_east(self):
        self.compare_histories(A, B)

    def test_west_after_west(self):
        self.compare_histories(B, B)

    def compare_histories(self, previous, client):
        outcomes, layouts, withheld = self.compare_matrix(previous, client, self.compare_pauses,
                                                           lambda verdict: (*verdict[:4], verdict[-1]))
        arrivals = product(("Delivered", "NoArrival"), repeat=4)
        writers = {"local56": 1152, "alternate56": 1152, "Unknown": 768}
        self.assertEqual(outcomes, {(*logs, writer): n for logs in arrivals for writer, n in writers.items()})
        # One drop per fact and one edit per argument, ten log controls per layout,
        # a second model arrival per recovery, and every observable Step substitution.
        self.assertEqual((layouts, withheld), (7, 5129 + 7 * 10 + 3072 + 2304))

    def compare_pauses(self, previous, args, logs, client, encoding, seen):
        script, first, *_, second, _ = args[0][0]
        helper, ref, answer, target = self.helper55(previous, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, held in zip((False, True), self.delivery55(helper)[:2], strict=True):
            when = 21470 + encoding
            done = self.apply(held, "owner", ["Confirm", "held55", [target]], "owner55", when, "Recorded")
            twins = []
            for writer in ("local56", "alternate56"):
                local, state = self.finish55(done, writer)
                if not buffered and encoding:
                    state = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21500, "Restored")
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RoutePause56"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 25, [20, "ask45", "s45"]])
                view = reads.views[0]
                self.assertEqual(view[:4], self.view(state, ["RouteClosed"], 21500))
                self.assertEqual(view[4:], self.view(local, ["RouteAsk56"], 21500)[:13])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56",
                                              "outcome", "outcome51", "outcome53", "outcome55"})
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", first), ("outcome51", second), ("outcome53", args[3]), ("outcome55", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                item = proof["outcome55"]
                self.assertEqual((item["status"], item["position"], item["head"], item["cap"]), ("Archived", 25, 25, 2))
                self.assertEqual((item["context"], item["model_route"]), (ref.full, route))
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual(item["delivery_status"], ["OwnerConfirmed", "send55", "held55", "owner55"])
                pending = ["held55", "input57", "query-send"] if buffered else []
                self.assertEqual(item["pending_input"], pending)
                job = ["Buffered", pending, []] if buffered else []
                events = [["Buffered", "input57", 21470], ["Recorded", "owner55", when]] if buffered else []
                if buffered or previous[2]:
                    events.extend([["Ask", writer, 21500], ["Pause", "pause56", 21500]])
                self.assertEqual(proof["rest56"], dict(observed=21500, number=56, job=job, events=events,
                    pause="pause56", step=writer if events else None, confirmed=when if buffered else None))
                if buffered:
                    for key in ("result", "outcome", "outcome51", "outcome53", "outcome55"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest", "rest52", "rest54"):
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))

                def make(cuts):
                    return evidence(commands, buffered, writer, when, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=pause.recover, height=21500)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.four_logs(make, complete, full, blank, destination="DestinationAfter56",
                                          challenge=challenge)
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler55", route) else r for r in rows], None
                twins.append((writer, view, proof))
            if not buffered and not previous[2]:
                self.assertEqual(twins[0][1:], twins[1][1:])
            else:
                for (writer, _, proof), (_, view, changed) in (twins, twins[::-1]):
                    self.assertNotEqual(proof["rest56"], changed["rest56"])
                    self.assertEqual(dict(proof, rest56=changed["rest56"]), changed)
                    yield evidence(commands, buffered, writer, when, view, changed, full)[0], None

    def test_rendered_pause_replays_the_actual_grant_even_after_rollback(self):
        def history():
            for client, previous in self.pauses54():
                asked = self.after_pause54(previous, client)[1]
                won, _, phases = self.outcomes55(asked, client)
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send55"]
                yield won, target, self.delivery55(phases[-1])[:2]

        counts = self.check_rendered_pause(56, 25, 21500, 13, history(), self.finish55, 21470)
        self.assertEqual(counts, (384, 64, 8))

    def test_runner_only_at_rest_and_no_repeat_after_rollback(self):
        for client, previous in zip((A, B), self.examples54(), strict=True):
            earlier = self.after_pause54(previous, client)
            helper, _, _, target = self.helper55(previous, client)
            held, queued, done, recorded = self.delivery55(helper)
            for before in (previous, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RoutePause56"], 21500), [])
            for pending in (done, recorded):
                local, state = self.finish55(pending)
                self.assertEqual(self.view(local, ["RoutePause56"], 21500), [])
                original = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RoutePause56"], "read", 21500),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "roll", 21500, "Ignored")
                else:
                    state = self.apply(state, "owner", rollback, "roll", 21500, "Restored")
                    other, rebuilt = self.walk(state)
                    self.assertEqual((other.views, rebuilt), (reads.views, proof))
                for peer in (A, B):
                    claim = tagged(start(earlier[1]), routed.ROUTES[peer])
                    self.apply(state, peer, claim, "again", 21500, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21500, "Ignored")

    def test_missing_private_records_and_inconsistent_seals(self):
        _, direct, queued = self.samples()
        paths = [(5, p) for p in range(20, 26)] + [(5, "routes", p) for p in range(20, 26)]
        paths += [(5, "sends", p) for p in range(20, 25)] + [(9, p) for p in range(17, 23)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53, 55)]
        for state, path in product((direct, queued), paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RoutePause56"], "read", 21500))
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 24),
            (direct, (4, 0), 26), (direct, (4, 2, "Send"), ["helper", "send53", 21348]),
            (direct, (4, 2, "s55"), ["Released"]),
            (direct, (8, ("note55", "send55")), direct[8]["note53", "send53"]),
            *((direct, (5, pos, 1, 0), "ask43") for pos in range(21, 26)),
            *((direct, (5, "routes", pos, 6), 21225) for pos in range(20, 26)),
            *((queued, (5, "sends", pos, 1), []) for pos in range(20, 25)),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send53"), (direct, (7, 2, 2), "held53"),
            (direct, (7, 2, 3), "owner53"), (direct, (7, 2, 5), 21447), (direct, (7, 2, 6, 2), 21499),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 2), 21469),
            (queued, (7, 1, 3, 1), "pause54"), (queued, (7, 1, 3, 2), 21501),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RoutePause56"], 21500), [])
        direct[5][20][1][0] = "other"
        self.assertTrue(self.view(direct, ["RoutePause56"], 21500))
        with self.assertRaises(ValueError):
            self.walk(direct)

    def test_worker_rejects_mixed_seals_invented_trails_and_reused_writers(self):
        _, direct, queued = self.samples()
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (16, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (direct, (0, 0, 1, 4, 3), "pause52"), (direct, (0, 1, 0), 21499),
            (direct, (0, 1, 2), 26), (direct, (0, 1, 4, 0, 1), "s51"),
            *((direct, (i, 1, 0), 21499) for i in (1, 4, 5, 8, 9, 12, 13)),
            *((direct, (i, 1, 2), 25 - i // 4 - 1) for i in (1, 4, 5, 8, 9, 12, 13)),
            (direct, (16, 0, 1, 2), 22), (direct, (16, 1, 1, 2), 22),
            *((direct, (i, 0, 0, 3), "other") for i in (1, 5, 9, 13)),
            *((direct, (i, 1, 3, 6), 21220) for i in (1, 5, 9, 13)),
            *((direct, (i, 1, 4, 1, 2, 1), "send45") for i in (1, 5, 9, 13)),
            (direct, (2, 0, 1), 54), (direct, (2, 0, 1), 56.0), (direct, (2, 2), []),
            (direct, (2, 2, 0, 2), True), (direct, (2, 2, 0, 2), 21447), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21499), (direct, (2, 2, 1, 2), 21501), (direct, (3,), []),
            (direct, (3, 1, 4, 1), "pause56"), (direct, (3, 1, 1, 2), 21401),
            (queued, (2, 1, 1, 1), "other"), (queued, (2, 2, 1, 1), "owner53"),
            (queued, (2, 2, 2, 1), "input57"), (queued, (2, 2, 2, 1), "input55"),
            *((queued, path, []) for path in lost),
            *((direct, (2, 2, 0, 1), w) for w in (
                "owner55", "held55", "send55", "note55", "s55", "ask55", "resume55", "pause54", "local54",
                "send53", "pause52", "send51", "pause50", "owner49", "pause48", "send47", "send45",
                "peek-21500", "peek-21521", "")),
        ):
            def edit(command, reply):
                if command == ["RoutePause56"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_no_regression_or_jump_beyond_outcome_26(self):
        _, state, _ = self.samples()
        later = self.after_pause56(state, B)[-1]
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (24 if name == "RouteHistory" else 25, 27):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def test_guard_the_joint_peek_sealed_store_and_all_displaced_journals(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RoutePause56"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routePause56(", (
                ("index.nth(0) == 25", "true"), ('["Number", 57]', '["Number", 55]'),
                ("source == saved.nth(2)", "true"), ("send == sender", "true"), ("writer == pause", "true"),
                ("writer != pause", "true"), ("when > sent", "false"), ("input != hold", "true"),
                ("routeStart55!(", "routeStart53!("), ('original, ["ModelJob"', 'store, ["ModelJob"'),
                ("journal.nth(0), prefix", "journal.nth(0), []"), ("position, link, index", "count, link, index"),
                ("grant == saved", "true"), ("position, position, old", "position, count, old"),
                ("attempt ==", "[] =="), ("result.slice(0, 13)", "result"), ('["Unknown"]', "[]"),
                *((f'[{name}.nth(0), ["Unknown"], ["Unknown"]]', name)
                  for name in ("local", "rest", "past", "journal48")))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_first_read_at_input57_still_needs_the_six_seals(self):
        # Comparison only. Hear consumed the pending job. Recreate it
        # from the first four events on Resume but leave Event alone.
        def project(state):
            facts, store, _, decisions, index, slots, marker, trail = state[:8]
            live = self.view(state, ["RouteInput"], 21522)
            if live[2]:
                job, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
            else:
                job, before = [], trail
            counter = marker[5] if live[3] else facts[2]
            past = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
            copy = [past, store, job, decisions, index, slots, [], before, *state[8:]]
            return self.view(copy, ["RoutePause56"], 21522)

        caught = 0
        for client, previous in self.pauses54():
            helper = self.helper55(previous, client)[0]
            for done in self.delivery55(helper)[2:]:
                _, state = self.finish55(done)
                expected = self.view(state, ["RoutePause56"], 21522)
                self.assertTrue(expected)
                for opened, live in enumerate(self.after_pause56(state, client)[:2]):
                    self.assertEqual(self.view(live, ["RoutePause56"], 21522), [])
                    short = self.view(live, ["RouteOpening"], 21522)
                    self.assertEqual(short[:4], expected[:4])
                    self.assertEqual(bool(short[5][3]), bool(opened))
                    self.assertEqual(project(live), expected)
                    if state[2]:
                        self.assertEqual(len(short[5][2][1]), 5 + opened)
                    elif state[7] and state[7][2][1] == "send47":
                        wrong = deepcopy(live)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteOpening"], 21522), short)
                        self.assertEqual(project(wrong), [])
                        caught += 1
                if not state[2]:
                    restored = self.apply(state, "owner", ["Rollback", state[1][1]], "roll", 21500, "Restored")
                    heard = self.apply(restored, "agent", ["Event", ["Number", 57], "roll", "query-send"],
                                       "event57", 21522, "Hear")
                    self.assertEqual(self.view(heard, ["RouteInput"], 21522)[-1], ["Restored", restored[1]])
                    self.assertEqual(project(heard), expected)
                    asked = self.apply(heard, "agent", ["Step"], "ask57", 21522, "Ask")
                    self.assertEqual(asked[2], ["Question", "event57", "ask57"])
                    self.assertEqual(self.view(asked, ["RouteInput"], 21522), [])
        self.assertEqual(caught, 4)
