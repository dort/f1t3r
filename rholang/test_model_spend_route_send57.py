"""Recover delivery at 57 before any other peek, with and without Buffer 59."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send57 as send
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result57 import Reads as Original, Result57Fixture, evidence as outcome_evidence


class Reads(Original):
    model = send.MODEL


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, view, proof, logs,
             *, atom=None, at_step=False):
    """Compare the submission and five separate logs with what the runner actually recovered."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:4], arrival, atom=atom, displaced=buffered)
    phase = [status, "send57", "held57", *(["owner57"] if confirmed else [])]
    expected = [["Buffered", "input59", 21570]] if buffered else [["Held", "held57", 21570]]
    if confirmed:
        expected.append(["Recorded", "owner57", 21570])
    job = ["held57", "input59", "query-send"] if buffered else []
    if buffered:
        args = commands[0]
        _, first, *_, second, _ = args[0][0]
        sources = [r.full[2][1] for r in (first, second, args[3], commands[2], ref)]
        rows.append(("Buffer59", *sources, atom(job)))
    _, note, delivery, _ = head[2][1]
    item = proof["outcome57"]
    rows.extend([
        ("HelperStart57", atom(target[2]), atom(["helper", "send57", 21548]), atom([target])),
        ("Decision57", atom([target]), status, atom(phase), atom(job), atom(expected)),
        ("Receipt57", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered57", "RouteAsk58" if "local" in proof else "RouteSend57", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt58" if at_step else "DestinationSend57", atom([target]), atom(logs[4])),
    ])
    fourth, third, second, first, *writers, _, _, route, step, start_id = verdict
    return rows, ("Delivered" if logs[4] else "NoArrival", fourth, third, second, first, status,
                  *writers, route, step, start_id)


class Send57Fixture(Result57Fixture):
    model = send.MODEL
    pages = Reads

    def walk(self, state, *, later=None, trace=None, edit=None, capacity=CAPACITY):
        reads = Reads(state, 21570, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == 1:
                reads.state, reads.height = later, 21600
            replies = reads(commands)
            if trace is not None:
                trace.append((commands, replies))
            return replies

        return reads, send.recover(RUN, batch, [], capacity=capacity)

    def helper57(self, pause, client, encoding=0):
        asked = self.after_pause56(pause, client)[1]
        _, ref, phases = self.outcomes57(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send57"]
        return helper, ref, model_body.reports("s57")[encoding], target

    def finish57(self, state, writer="local58"):
        local = self.apply(state, "agent", ["Step"], writer, 21600, "Ask")
        pause = ["Answer", ["Number", 58], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause58", 21600, "Pause")

    def prior_examples(self):
        # The result tests cover all earlier combinations. For the new
        # delivery compare each surviving input shape in both encodings.
        seen = set()
        for history in self.histories51():
            script, _, _, _, _, rested, _, _, encoding = history
            source = "resume51" if rested[2] else "resume49" if script.job else script.writer
            if (source, encoding) in seen or source == "alternate47":
                continue
            seen.add((source, encoding))
            yield history
            if len(seen) == 8:
                break
        self.assertEqual(seen, set(product(("event47", "resume47", "resume49", "resume51"), (0, 1))))


class Send57Tests(Send57Fixture):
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
            client53, client55, self.compare_delivery, lambda v: v[:6], histories=self.prior_examples())
        cuts = product(*[("Delivered", "NoArrival")] * 5, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 256))
        # A hold and a confirmation per surviving journal shape.
        self.assertEqual(layouts, 16)
        # Omit each premise and change each field, swap ten pairs
        # and double five logs per layout. Damage both handler counts
        # per read and splice old journals into each new Buffer.
        self.assertEqual(withheld, 14_072 + 15 * layouts + 2 * 512 + 256)

    def compare_delivery(self, previous, args, logs, client, encoding, seen):
        for pause, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for winner in (A, B):
                yield from self.delivery_cases(pause, commands, cuts, winner, encoding, seen)

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script, first, *_, second, _ = commands[0][0][0]
        helper, ref, answer, target = self.helper57(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult57"], 21570)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery57(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend57"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 26, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21570)
            self.assertEqual(view[17:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21570, 25, 26, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[18], original[19][:4]))
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56",
                                          "outcome", "outcome51", "outcome53", "outcome55", "outcome57"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][3]),
                                 ("outcome55", commands[2]), ("outcome57", ref)):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome57":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome57"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 26, 26, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held57", "input59", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for key, n in (("prior_rest", 48), ("rest", 50), ("rest52", 52), ("rest54", 54), ("rest56", 56)):
                    self.assertEqual(proof[key], dict(observed=21570, number=n, pause=f"pause{n}", job=["Unknown"],
                                                      events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:17], original[:17])
                self.assertEqual(item["buffer"], original[20])

            reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered, view, proof
            full = tuple(pair[1] for pair in logs) + (delivered,)
            complete = evidence(*reference, full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), confirmed
            first_layout = layout not in seen
            if first_layout:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=21570)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            names = ["Destination51", "DestinationAfter53", "DestinationAfter55",
                     "DestinationResult57", "DestinationSend57"]
            yield from self.destination_logs(lambda cuts: evidence(*reference, cuts), complete, full,
                                             tuple(pair[0] for pair in logs) + (empty,), names, challenge=first_layout)
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler57", destination) else r for r in rows], None
            if buffered:
                mixed = [*original[:17], saved, head, [original[20], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None

    def test_delivery_survives_each_gap_through_pause58(self):
        writes = replays = 0
        for client, pause in self.pauses56():
            helper, _, _, target = self.helper57(pause, client)
            held, pending, done, recorded = self.delivery57(helper)
            buffer = self.apply(held, "agent", ["Buffer", "held57", "query-send"], "input59", 21600, "Buffered")
            confirm = ["Confirm", "held57", [target]]
            direct, later, updated = (self.apply(state, "owner", confirm, "owner57", 21600, "Recorded")
                                      for state in (held, buffer, pending))
            for initial, changes in ((held, [buffer, direct, later, *self.finish57(later)]),
                                     (pending, [updated, *self.finish57(updated)]),
                                     (done, self.finish57(done)), (recorded, self.finish57(recorded))):
                # A read is pure. For a fixed command its reply depends
                # only on the snapshot and the read height. Record both
                # schedules once, then run a fresh worker at each cut.
                before = []
                _, expected = self.walk(initial, trace=before)
                self.assertEqual(len(before), 22)
                after = []
                self.walk(initial, later=changes[0], trace=after)
                self.assertEqual(after[0], before[0])
                self.assertEqual([cmd for cmd, _ in after], [cmd for cmd, _ in before])
                # Every competing write here leaves the head at 26.
                # Require identical commands, heights, IDs and replies
                # before sharing the later transcript across writes.
                for final in changes[1:]:
                    other = []
                    self.walk(initial, later=final, trace=other)
                    self.assertEqual(other, after)
                writes += len(changes)
                for gap in range(1, len(before)):
                    schedule = iter(before[:gap] + after[gap:])

                    def batch(commands):
                        original, replies = next(schedule)
                        self.assertEqual(commands, original)
                        return replies

                    proof = send.recover(RUN, batch, [], capacity=CAPACITY)
                    self.assertIsNone(next(schedule, None))
                    self.assertEqual(proof.keys(), expected.keys())
                    for key in expected.keys() - set(KEYS):
                        self.assertEqual(proof[key], expected[key])
                    for key in KEYS:
                        self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                    replays += 1
        self.assertEqual((writes, replays), (1536, 10_752))

    def test_rendered_replay_uses_only_the_surviving_journal(self):
        # Execute the selectors and guards from the installation, supplying
        # the live helper result and the result of the private grant check.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(57)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21570])

        intact = displaced = 0
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes57(asked, client, encoding)
                original = self.view(won, ["RouteStart57"], 21570)
                for state in self.delivery57(phases[-1]):
                    facts, store, job, journal, index, height = snapshot(state)
                    view = self.view(state, ["RouteHelper"], height)
                    env = dict(view=view, facts=facts, store=store, job=job, journal=journal,
                               index=index, height=height)
                    self.assertTrue(bind(outer, view, env))
                    env["proof"] = tracker.evaluate(select, env)
                    decision = tracker.evaluate(check, env)
                    self.assertTrue(bind(pattern, [decision, env["offer"][4]], env))
                    self.assertTrue(read(guard, env))
                    self.assertFalse(read(guard, dict(env, at=env["sent"] - 1)))
                    replay = won
                    if env["queued"]:
                        replay = [*won[:7], [], *won[8:]]
                        self.assertFalse(read(guard, dict(env, writer=env["hold"])))
                        displaced += 1
                    else:
                        intact += 1
                    self.assertEqual([read(arg, env) for arg in arguments], snapshot(replay))
                    result = self.view(replay, ["RouteStart57"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend57"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 26
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        self.assertEqual([expected[i] for i in (3, 7, 11, 15)] + [expected[16][3], expected[19][0]],
                                         [["Unknown"]] * 6)
                    else:
                        self.assertEqual(expected[:17], original[:17])
        self.assertEqual((intact, displaced), (512, 512))

    def test_runner_only_and_no_repeat_while_held_or_confirmed(self):
        missed = 0
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            won, _, phases = self.outcomes57(asked, client)
            held, queued, done, recorded = self.delivery57(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish57(done), *self.finish57(recorded)):
                self.assertEqual(self.view(state, ["RouteSend57"], 21600), [])
            for state in (held, queued, done, recorded):
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend57"], "read", 21570),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21571, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 21571, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend57"], 21569), [])
                self.assertTrue(self.view(state, ["RouteSend57"], 21570))
                self.assertEqual(state, before)
                if state[7] and state[7][2] and state[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    short = self.view(state, ["RouteSend"], 21570)
                    self.assertTrue(short)
                    self.assertEqual(self.view(changed, ["RouteSend"], 21570), short)
                    self.assertEqual(self.view(changed, ["RouteSend57"], 21570), [])
                    missed += 1
        self.assertEqual(missed, 4)

    def test_missing_private_records_and_inconsistent_live_delivery(self):
        _, pause = self.examples56()
        helper = self.helper57(pause, B)[0]
        held, queued, done, recorded = self.delivery57(helper)
        paths = [(5, p) for p in range(20, 27)] + [(5, "routes", p) for p in range(20, 27)]
        paths += [(5, "sends", p) for p in range(20, 26)] + [(9, p) for p in range(17, 23)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53, 55)]
        for state in (held, queued, done, recorded):
            missing = paths + ([(8, ("note57", "send57"))] if state in (done, recorded) else [])
            for path in missing:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteSend57"], "read", 21570))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 25), ((4, 0), 27), ((4, 1, 0), "ask55"),
                ((4, 2, "s57"), ["Released"]), ((4, 2, "Send"), ["helper", "send55", 21448]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s55"),
                ((5, 26, 1, 0), "ask51"), ((5, "routes", 26, 6), 21526),
                *(((5, "sends", p, 1), []) for p in range(20, 26)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend57"], 21570), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21547), (held, (7, 1, 4, 2), 21523),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21547), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21569), (done, (7, 1, 5, 1), "ask55"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21569), (recorded, (7,), queued[7]),
            *((s, (8, ("note57", "send57")), s[8]["note55", "send55"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend57"], 21570), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, pause = self.examples56()
        held, queued, done, recorded = self.delivery57(self.helper57(pause, B)[0])
        # Every private Rest contributes three displaced fields, including
        # the nested pair at 48. The delivery journal supplies the last one.
        lost = [(19, 0)]
        for prefix, offset in (((), 0), ((), 4), ((), 8), ((), 12), ((16,), 0)):
            lost.extend([(*prefix, offset + 2, 1), (*prefix, offset + 2, 2), (*prefix, offset + 3)])
        for state, path, value in (
            (held, (17, 4, 2), "East1"), (held, (18, 4, 1), "other"), (held, (18, 4, 2), "other"),
            (held, (18, 4), ["Started", "send57"]), (held, (18, 1), 25), (held, (18, 0), 21569),
            (held, (19, 0), []), (held, (19, 0, 1, 4, 1), "held57"), (held, (19, 2, 0, 2), 21547),
            (held, (19, 2, 0, 2), True), (done, (19, 0, 1, 4, 1), "owner57"), (done, (18, 4, 3), "other"),
            (done, (0, 1, 2), 26), (done, (1, 1, 2), 24), (done, (2, 2, 2, 1), "owner57"),
            (done, (19, 2, 1, 2), 21569), (done, (19, 2, 1, 2), 21571), (done, (19, 2, 1, 1), "other"),
            (queued, (19, 0), held[7]), (queued, (19, 1), []), (queued, (19, 1, 1), "other"),
            (queued, (19, 2, 0, 1), "other"), (queued, (19, 1, 0), "other"),
            (queued, (2, 0), ["Number", 52]), (queued, (6, 0), ["Number", 50]),
            (queued, (10, 0), ["Number", 48]), (queued, (14, 0), ["Number", 48]), (queued, (16, 2, 0), ["Number", 50]),
            (recorded, (18, 2, 1, 2, 2), 21547), (recorded, (19, 2, 1, 2), 21569),
            (recorded, (19, 2, 0, 2), 21571), (recorded, (19, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
        ):
            def edit(command, reply):
                if command == ["RouteSend57"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note53", "ask55", "note55", "note57",
                       "ask57", "peek-21571", "peek-21591"):
            def collide(command, reply):
                if command == ["RouteSend57"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_timeouts_history_heads_and_tenth_request_capacity(self):
        _, pause = self.examples56()
        helper, ref, *_ = self.helper57(pause, B)
        states = self.delivery57(helper)
        for stop in range(22):
            reads = Reads(states[-1], 21570)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                send.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in states:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome57"]["request_body"], ref.request["payload"].hex())
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                for count in (25, 27):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(state, edit=edit)

    def test_guard_the_peek_private_replay_and_all_six_trails(self):
        self.check_delivery_guards(57, 26, 17, ("local", "rest", "past", "journal50", "prior"))

    def test_buffer59_erases_resume57_but_preserves_its_own_writer(self):
        # Two reachable histories have identical bytes and different Resume
        # writers. Only the earlier read can distinguish them after Buffer.
        _, pause = self.examples56()
        for client in (A, B):
            histories = []
            for writer in ("resume57", "alternate57"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21522, "Hear")
                ask = self.apply(heard, "agent", ["Step"], "ask57", 21522, "Ask")
                histories.append(self.delivery57(self.outcomes57(ask, client)[2][-1]))
            for i, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1]["outcome57"], self.walk(right)[1]["outcome57"]
                self.assertEqual(a["request_body"], b["request_body"])
                if i in (0, 2):
                    self.assertEqual([item["buffer"][1][4][1] for item in (a, b)], ["resume57", "alternate57"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["pending_input"], ["held57", "input59", "query-send"])
                    self.assertEqual(a["buffer"], ["Unknown"])

    def test_submissions_detect_changed_helper_owner_or_buffer_with_identical_requests(self):
        history = next(self.histories51())
        prefix = next(self.histories55(A, history))
        cases = []
        for client, encoding in product((A, B), (0, 1)):
            for pause, commands, logs in self.histories57(*prefix, B, encoding):
                asked = self.after_pause56(pause, client)[1]
                _, ref, (_, _, offered, helper) = self.outcomes57(asked, client, encoding)
                offer = model_flat.pack(offered[2][1])
                target = ["Accepted", RUN, offer, "send57"]
                answer = model_body.reports("s57")[encoding]
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                full = tuple(pair[1] for pair in logs) + (delivered,)
                states = self.delivery57(helper)
                for i, state in enumerate(states):
                    confirmed, buffered = i >= 2, bool(i % 2)
                    reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered
                    reads, proof = self.walk(state)
                    view = reads.views[0]
                    rows, verdict = evidence(*reference, view, proof, full)
                    cases.append((rows, verdict))
                    for name, alias in (("DestinationSend57", "DestinationResult57"),
                                        ("DestinationResult57", "DestinationStart57")):
                        cases.append(([(alias, *r[1:]) if r[0] == name else r for r in rows], None))

                    # Change one submitted writer and all its subsequent uses.
                    # Each altered chain is coherent. Compare with fixed submissions.
                    writers = [("send57", "other"), ("held57", "other")]
                    if confirmed:
                        writers.append(("owner57", "other"))
                    if buffered:
                        writers.extend([("input59", "other"), ("input59", "local56")])
                    for writer, replacement in writers:
                        def name(original):
                            return replacement if writer == original else original

                        send_id, hold = name("send57"), name("held57")
                        changed = self.apply(offered, "helper", ["Start", offer], send_id, 21548, "Started")
                        changed = self.apply(changed, "owner", ["Unknown", offer, send_id], hold, 21570, "Held")
                        if buffered:
                            changed = self.apply(changed, "agent", ["Buffer", hold, "query-send"],
                                                 name("input59"), 21570, "Buffered")
                        if confirmed:
                            confirm = ["Confirm", hold, [["Accepted", RUN, offer, send_id]]]
                            changed = self.apply(changed, "owner", confirm, name("owner57"), 21570, "Recorded")
                        moved, rebuilt = self.walk(changed)
                        self.assertNotEqual(proof["outcome57"], rebuilt["outcome57"])
                        for key in (*KEYS, "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                            self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                        cases.append((evidence(*reference, moved.views[0], rebuilt, full)[0], None))

                    if buffered:
                        # Even with a matching genuine receipt and proof from
                        # just before Buffer, no old input trail may survive.
                        before, previous = self.walk(states[i - 1])
                        old = before.views[0]
                        mixed = [*old[:17], *view[17:19], [old[19][0], *view[19][1:]]]
                        invented = dict(previous, outcome57=dict(proof["outcome57"], buffer=old[19][0]))

                        def splice(command, reply):
                            if command == ["RouteSend57"]:
                                reply["details"][1] = mixed

                        with self.assertRaises(ValueError):
                            self.walk(state, edit=splice)
                        cases.append((evidence(*reference, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 224)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=32, withheld=192))

    def test_first_read_after_step58_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses56():
            helper = self.helper57(pause, client)[0]
            for state in self.delivery57(helper)[2:]:
                delivery = self.view(state, ["RouteSend57"], 21600)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local58", "alternate58"):
                    local, paused = self.finish57(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend57"], 21600), [])
                    self.assertEqual(self.view(local, ["RouteAsk56"], 21600), [])
                    short = self.view(local, ["RouteLocal"], 21600)
                    self.assertEqual(short[:2], delivery[17:19])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 58], job, [*events, ["Ask", writer, 21600]]], source])

                    facts, marker, trail = local[0], local[6], local[7]
                    before = ["State", ["Turn", ["Think"]], ["At", facts[4][1]], facts[3], ["Ready"]]
                    if pending:
                        trail = [trail[0], trail[1][:2], []]
                    else:
                        marker = marker[:2]
                        if trail and len(trail[2]) == 6:
                            trail = [trail[0], trail[1], []]
                    copy = [before, *local[1:6], marker, trail, *local[8:]]
                    flat = model_flat.pack(before)
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", flat, ["Step"])))
                    self.assertEqual(rule, ["Ask", model_flat.pack(facts),
                                            ["AskModel", ["Number", 58], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21600, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend57"], 21600), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 21600), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend57"], 21600), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (512, 4, 64))
