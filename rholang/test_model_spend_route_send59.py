"""Recover delivery 59 with seven seals even when Buffer 61 arrived first."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send59 as send
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result59 import (DESTINATIONS, OUTCOMES, Reads as Original, Result59Fixture,
                                             evidence as outcome_evidence)


class Reads(Original):
    model = send.MODEL


def requests(commands, ref):
    """The six requests following the initial five archived at 47."""
    _, at49, *_, at51, _ = commands[0][0][0][0]
    return at49, at51, commands[0][0][3], commands[0][2], commands[2], ref


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, view, proof, logs,
             *, atom=None, at_step=False):
    """Compare the submitted helper and owner commands against an independent sixth log."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:5], arrival, atom=atom, displaced=buffered)
    phase = [status, "send59", "held59", *(["owner59"] if confirmed else [])]
    expected = [["Buffered", "input61", 21670]] if buffered else [["Held", "held59", 21670]]
    if confirmed:
        expected.append(["Recorded", "owner59", 21670])
    job = ["held59", "input61", "query-send"] if buffered else []
    if buffered:
        sources = [r.full[2][1] for r in requests(commands, ref)]
        rows.append(("Buffer61", *sources, atom(job)))
    _, note, delivery, _ = head[2][1]
    item = proof["outcome59"]
    rows.extend([
        ("HelperStart59", atom(target[2]), atom(["helper", "send59", 21648]), atom([target])),
        ("Decision59", atom([target]), status, atom(phase), atom(job), atom(expected)),
        ("Receipt59", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered59", "RouteAsk60" if "local" in proof else "RouteSend59", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt60" if at_step else "DestinationSend59", atom([target]), atom(logs[5])),
    ])
    *writers, _, _, route, step, start_id = verdict[5:]
    return rows, ("Delivered" if logs[5] else "NoArrival", *verdict[:5], status, *writers, route, step, start_id)


class Send59Fixture(Result59Fixture):
    model = send.MODEL
    pages = Reads
    recovery = staticmethod(send.recover)
    observed, later_at = 21670, 21700

    def helper59(self, pause, client, encoding=0):
        asked = self.after_pause58(pause, client)[1]
        _, ref, phases = self.outcomes59(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send59"]
        return helper, ref, model_body.reports("s59")[encoding], target

    def finish59(self, state, writer="local60"):
        local = self.apply(state, "agent", ["Step"], writer, 21700, "Ask")
        pause = ["Answer", ["Number", 60], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause60", 21700, "Pause")


class Send59Tests(Send59Fixture):
    def test_delivery_survives_each_gap_through_pause60(self):
        races = replays = 0
        for client, pause in self.pauses58():
            helper, _, _, target = self.helper59(pause, client)
            held, queued, done, recorded = self.delivery59(helper)
            buffer = self.apply(held, "agent", ["Buffer", "held59", "query-send"], "input61", 21700, "Buffered")
            confirm = ["Confirm", "held59", [target]]
            direct, later, updated = (self.apply(state, "owner", confirm, "owner59", 21700, "Recorded")
                                      for state in (held, buffer, queued))
            for initial, changes in ((held, [buffer, direct, later, *self.finish59(later)]),
                                     (queued, [updated, *self.finish59(updated)]),
                                     (done, self.finish59(done)), (recorded, self.finish59(recorded))):
                count, runs = self.replay_gaps(initial, changes, heads=(27,))
                races += count
                replays += runs
        self.assertEqual((races, replays), (64_512, 21_504))

    def test_guard_the_peek_private_replay_and_all_seven_trails(self):
        self.check_delivery_guards(59, 27, 21, ("local", "rest", "past", "journal52", "journal50", "prior"))

    def test_timeouts_heads_and_eleventh_request_capacity(self):
        for pause in self.samples()[1:]:
            helper, ref, *_ = self.helper59(pause, B)
            states = self.delivery59(helper)
            self.check_timeouts(states[-1])
            for state in states:
                self.check_request_capacity(state, ref, "outcome59")
                self.check_heads(state, state)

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
            # Equal atom lists must have identical verdicts even if
            # they come from different histories or response encodings.
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            self.assertEqual(counts, dict(Delivered=32_768, NoArrival=32_768, withheld=41_292))
            check_actions(cases)

        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_delivery, lambda v: v[:7],
            histories=self.prior_examples(), verify=verify)
        combinations = product(*[("Delivered", "NoArrival")] * 6, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(combinations, 1024))
        # Eight surviving trail shapes plus Buffer 61, two winning
        # clients and two delivery phases. Challenge each distinct layout.
        self.assertEqual(layouts, 36)
        # Drop each fact or edit one field, exchange or double each
        # log, damage both handler counts and splice discarded trails.
        self.assertEqual(withheld, 37_976 + 21 * layouts + 2048 * 2 + 1024)

    def compare_delivery(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                for history in self.histories59(rested, commands, cuts, who, encoding):
                    for winner in (A, B):
                        yield from self.delivery_cases(*history, winner, encoding, seen)

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands[0][0][0][0][0]
        helper, ref, answer, target = self.helper59(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult59"], 21670)
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery59(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend59"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 27, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21670)
            self.assertEqual(view[21:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21670, 26, 27, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[22], original[23][:4]))
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52", "rest54", "rest56", "rest58"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome59":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome59"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 27, 27, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held59", "input61", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for n, key in enumerate(("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58")):
                    number = 48 + 2 * n
                    self.assertEqual(proof[key], dict(observed=21670, number=number, pause=f"pause{number}",
                                                      job=["Unknown"], events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:21], original[:21])
                self.assertEqual(item["buffer"], original[24])

            reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered, view, proof
            complete = evidence(*reference, full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), client, confirmed
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=21670)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            yield from self.destination_logs(lambda cuts: evidence(*reference, cuts), complete, full, blank,
                                             [*DESTINATIONS, "DestinationSend59"], challenge=challenge)
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler59", destination) else r for r in rows], None
            if buffered:
                mixed = [*original[:21], saved, head, [original[24], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None

    def test_rendered_receipt_replays_only_the_surviving_journal(self):
        # Evaluate the emitted selectors and replay arguments against the
        # real pre-delivery snapshot. Supply model outputs for nested reads.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(59)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21670])

        intact = displaced = 0
        for client, pause in self.pauses58():
            asked = self.after_pause58(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes59(asked, client, encoding)
                original = self.view(won, ["RouteStart59"], 21670)
                for state in self.delivery59(phases[-1]):
                    facts, store, job, journal, index, height = snapshot(state)
                    view = self.view(state, ["RouteHelper"], height)
                    env = dict(view=view, facts=facts, store=store, job=job, journal=journal,
                               index=index, height=height)
                    self.assertTrue(bind(outer, view, env))
                    env["proof"] = tracker.evaluate(select, env)
                    decision = tracker.evaluate(check, env)
                    self.assertTrue(bind(pattern, [decision, env["offer"][4]], env))
                    self.assertTrue(read(guard, env))
                    for at in (env["sent"] - 1, env["limit"] + 1):
                        self.assertFalse(read(guard, dict(env, at=at)))
                    replay = won
                    if env["queued"]:
                        replay = [*won[:7], [], *won[8:]]
                        self.assertFalse(read(guard, dict(env, writer=env["hold"])))
                        displaced += 1
                    else:
                        intact += 1
                    self.assertEqual([read(arg, env) for arg in arguments], snapshot(replay))
                    result = self.view(replay, ["RouteStart59"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend59"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 27
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        trails = [*expected[3:20:4], expected[20][3], expected[23][0]]
                        self.assertEqual(trails, [["Unknown"]] * 7)
                    else:
                        self.assertEqual(expected[:21], original[:21])
        self.assertEqual((intact, displaced), (1024, 1024))

    def test_runner_only_and_no_model_or_helper_repeat(self):
        for pause in self.samples()[1:]:
            asked = self.after_pause58(pause, B)[1]
            won, _, phases = self.outcomes59(asked, B)
            states = self.delivery59(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish59(states[2]), *self.finish59(states[3])):
                self.assertEqual(self.view(state, ["RouteSend59"], 21700), [])
            for state in states:
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend59"], "read", 21670),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21671, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 21671, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend59"], 21669), [])
                self.assertEqual(self.view(state, ["RouteResult59"], 21670), [])
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteSend59", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_missing_private_records_and_inconsistent_live_delivery(self):
        _, _, pause = self.samples()
        held, queued, done, recorded = states = self.delivery59(self.helper59(pause, B)[0])
        self.check_missing_records(["RouteSend59"], *states)
        for index, state in enumerate(states):
            paths = [(5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23)]
            if index >= 2:
                paths.append((8, ("note59", "send59")))
            for path in paths:
                missing = deepcopy(state)
                data = missing
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, state=index):
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteSend59"], "read", 21670))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 26), ((4, 0), 28), ((4, 1, 0), "ask55"),
                ((4, 2, "s59"), ["Released"]), ((4, 2, "Send"), ["helper", "send57", 21548]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s57"),
                ((5, 27, 1, 0), "ask51"), ((5, "routes", 27, 6), 21626),
                *(((5, "sends", p, 1), []) for p in range(20, 27)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, state=index):
                    self.assertEqual(self.view(changed, ["RouteSend59"], 21670), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21647), (held, (7, 1, 4, 2), 21623),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21647), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21669), (done, (7, 1, 5, 1), "ask57"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21669), (recorded, (7,), queued[7]),
            *((s, (8, ("note59", "send59")), s[8]["note57", "send57"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend59"], 21670), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, _, pause = self.samples()
        held, queued, done, recorded = self.delivery59(self.helper59(pause, B)[0])
        lost = [(23, 0)]
        for prefix, offset in (((), 0), ((), 4), ((), 8), ((), 12), ((), 16), ((20,), 0)):
            lost.extend([(*prefix, offset + 2, 1), (*prefix, offset + 2, 2), (*prefix, offset + 3)])
        for state, path, value in (
            (held, (21, 4, 2), "East1"), (held, (22, 4, 1), "other"), (held, (22, 4, 2), "other"),
            (held, (22, 4), ["Started", "send59"]), (held, (22, 1), 26), (held, (22, 0), 21669),
            (held, (23, 0), []), (held, (23, 0, 1, 4, 1), "held59"), (held, (23, 2, 0, 2), 21647),
            (held, (23, 2, 0, 2), True), (done, (23, 0, 1, 4, 1), "owner59"), (done, (22, 4, 3), "other"),
            (done, (0, 1, 2), 27), (done, (1, 1, 2), 25), (done, (2, 2, 2, 1), "owner59"),
            (done, (23, 2, 1, 2), 21669), (done, (23, 2, 1, 2), 21671), (done, (23, 2, 1, 1), "other"),
            (queued, (23, 0), held[7]), (queued, (23, 1), []), (queued, (23, 1, 1), "other"),
            (queued, (23, 2, 0, 1), "other"), (queued, (23, 1, 0), "other"),
            (recorded, (22, 2, 1, 2, 2), 21647), (recorded, (23, 2, 1, 2), 21669),
            (recorded, (23, 2, 0, 2), 21671), (recorded, (23, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
            *((queued, (i, 0), ["Number", 46]) for i in (2, 6, 10, 14, 18)),
            (queued, (20, 2, 0), ["Number", 50]),
        ):
            def edit(command, reply):
                if command == ["RouteSend59"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note55", "ask57", "pause58", "ask59",
                       "note59", "send59", "held59", "owner59", "peek-21671", "peek-21691"):
            def collide(command, reply):
                if command == ["RouteSend59"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_submissions_identify_writers_hidden_by_all_eleven_bodies(self):
        prefix = next(self.histories55(A, next(self.histories51())))
        previous = next(self.histories57(*prefix, B, 0))
        cases = []
        for client, encoding in product((A, B), (0, 1)):
            for pause, commands, logs in self.histories59(*previous, B, encoding):
                asked = self.after_pause58(pause, client)[1]
                _, ref, (_, _, offered, helper) = self.outcomes59(asked, client, encoding)
                offer = model_flat.pack(offered[2][1])
                target = ["Accepted", RUN, offer, "send59"]
                answer = model_body.reports("s59")[encoding]
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                full = tuple(pair[1] for pair in logs) + (delivered,)
                states = self.delivery59(helper)
                for index, state in enumerate(states):
                    confirmed, buffered = index >= 2, bool(index % 2)
                    reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered
                    reads, proof = self.walk(state)
                    view = reads.views[0]
                    rows, verdict = evidence(*reference, view, proof, full)
                    cases.append((rows, verdict))
                    for name, alias in (("DestinationSend59", "DestinationResult59"),
                                        ("DestinationResult59", "DestinationStart59")):
                        cases.append(([(alias, *r[1:]) if r[0] == name else r for r in rows], None))
                    cases.append(([(r[0], "RouteResult59", *r[2:]) if r[0] == "Recovered59" else r
                                   for r in rows], None))

                    # Change one writer everywhere in the replay while
                    # keeping the submissions and all logs fixed.
                    writers = [("send59", "different"), ("held59", "different")]
                    if confirmed:
                        writers.append(("owner59", "different"))
                    if buffered:
                        # The worker cannot detect reuse of a displaced
                        # Step writer. The original submission still can.
                        writers.extend([("input61", "different"), ("input61", "local58")])
                    for writer, replacement in writers:
                        def name(original):
                            return replacement if writer == original else original

                        sender, hold = name("send59"), name("held59")
                        changed = self.apply(offered, "helper", ["Start", offer], sender, 21648, "Started")
                        changed = self.apply(changed, "owner", ["Unknown", offer, sender], hold, 21670, "Held")
                        if buffered:
                            changed = self.apply(changed, "agent", ["Buffer", hold, "query-send"],
                                                 name("input61"), 21670, "Buffered")
                        if confirmed:
                            confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
                            changed = self.apply(changed, "owner", confirm, name("owner59"), 21670, "Recorded")
                        moved, rebuilt = self.walk(changed)
                        self.assertNotEqual(proof["outcome59"], rebuilt["outcome59"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                        cases.append((evidence(*reference, moved.views[0], rebuilt, full)[0], None))

                    if buffered:
                        # Splice in the genuine history from just before
                        # Buffer, changing the worker proof to agree too.
                        before, previous_proof = self.walk(states[index - 1])
                        old = before.views[0]
                        mixed = [*old[:21], *view[21:23], [old[23][0], *view[23][1:]]]
                        invented = dict(previous_proof, outcome59=dict(proof["outcome59"], buffer=old[23][0]))

                        def splice(command, reply):
                            if command == ["RouteSend59"]:
                                reply["details"][1] = mixed

                        with self.assertRaises(ValueError):
                            self.walk(state, edit=splice)
                        cases.append((evidence(*reference, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 256)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=32, withheld=224))

    def test_buffer61_preserves_pending_input_but_erases_resume59(self):
        _, _, pause = self.samples()
        for client in (A, B):
            histories = []
            for writer in ("resume59", "alternate59"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21622, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask59", 21622, "Ask")
                histories.append(self.delivery59(self.outcomes59(asked, client)[2][-1]))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1], self.walk(right)[1]
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(a[key]["request_body"], b[key]["request_body"])
                if index in (0, 2):
                    writers = [p["outcome59"]["buffer"][1][4][1] for p in (a, b)]
                    self.assertEqual(writers, ["resume59", "alternate59"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["outcome59"]["pending_input"], ["held59", "input61", "query-send"])
                    self.assertEqual(a["outcome59"]["buffer"], ["Unknown"])

    def test_first_read_after_step60_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses58():
            helper = self.helper59(pause, client)[0]
            for state in self.delivery59(helper)[2:]:
                delivery = self.view(state, ["RouteSend59"], 21700)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local60", "alternate60"):
                    local, paused = self.finish59(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend59"], 21700), [])
                    self.assertEqual(self.view(local, ["RouteAsk58"], 21700), [])
                    short = self.view(local, ["RouteLocal"], 21700)
                    self.assertEqual(short[:2], delivery[21:23])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 60], job, [*events, ["Ask", writer, 21700]]], source])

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
                                            ["AskModel", ["Number", 60], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21700, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend59"], 21700), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 21700), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend59"], 21700), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (1024, 4, 128))
