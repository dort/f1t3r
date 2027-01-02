"""Recover delivery 61 with eight seals even when Buffer 63 arrived first."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send61 as send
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
from .test_model_spend_route_result61 import (DESTINATIONS, OUTCOMES, Reads as Original, Result61Fixture,
                                             evidence as outcome_evidence)
from .test_model_spend_route_send59 import requests as earlier_requests


class Reads(Original):
    model = send.MODEL


def requests(commands, ref):
    """All seven requests since the first five archived at 47."""
    return (*earlier_requests(commands[0], commands[2]), ref)


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, view, proof, logs,
             *, atom=None, at_step=False):
    """Compare the submitted helper and owner commands against an independent seventh log."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:6], arrival, atom=atom, displaced=buffered)
    phase = [status, "send61", "held61", *(["owner61"] if confirmed else [])]
    expected = [["Buffered", "input63", 21770]] if buffered else [["Held", "held61", 21770]]
    if confirmed:
        expected.append(["Recorded", "owner61", 21770])
    job = ["held61", "input63", "query-send"] if buffered else []
    if buffered:
        sources = [r.full[2][1] for r in requests(commands, ref)]
        rows.append(("Buffer63", *sources, atom(job)))
    _, note, delivery, _ = head[2][1]
    item = proof["outcome61"]
    rows.extend([
        ("HelperStart61", atom(target[2]), atom(["helper", "send61", 21748]), atom([target])),
        ("Decision61", atom([target]), status, atom(phase), atom(job), atom(expected)),
        ("Receipt61", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered61", "RouteAsk62" if "local" in proof else "RouteSend61", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt62" if at_step else "DestinationSend61", atom([target]), atom(logs[6])),
    ])
    *writers, _, _, route, step, start_id = verdict[6:]
    return rows, ("Delivered" if logs[6] else "NoArrival", *verdict[:6], status, *writers, route, step, start_id)


class Send61Fixture(Result61Fixture):
    model = send.MODEL
    pages = Reads
    recovery = staticmethod(send.recover)
    observed, later_at = 21770, 21800

    def helper61(self, pause, client, encoding=0):
        asked = self.after_pause60(pause, client)[1]
        _, ref, phases = self.outcomes61(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send61"]
        return helper, ref, model_body.reports("s61")[encoding], target

    def finish61(self, state, writer="local62"):
        local = self.apply(state, "agent", ["Step"], writer, 21800, "Ask")
        pause = ["Answer", ["Number", 62], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause62", 21800, "Pause")


class Send61Tests(Send61Fixture):
    def test_held_through_buffer_confirmation_step_and_pause(self):
        self.check_gaps(0, 5)

    def test_pending_through_confirmation_step_and_pause(self):
        self.check_gaps(1, 3)

    def test_confirmed_through_step_and_pause(self):
        self.check_gaps(2, 2)

    def test_recorded_with_pending_input_through_step_and_pause(self):
        self.check_gaps(3, 2)

    def check_gaps(self, index, count):
        races = replays = 0
        for client, pause in self.pauses60():
            helper, _, _, target = self.helper61(pause, client)
            states = self.delivery61(helper)
            initial = states[index]
            if index < 2:
                confirm = ["Confirm", "held61", [target]]

                def record(state):
                    return self.apply(state, "owner", confirm, "owner61", 21800, "Recorded")

                if index == 0:
                    queued = self.apply(initial, "agent", ["Buffer", "held61", "query-send"],
                                        "input63", 21800, "Buffered")
                    changes = [queued, record(initial), record(queued)]
                else:
                    changes = [record(initial)]
                changes.extend(self.finish61(changes[-1]))
            else:
                changes = self.finish61(initial)
            schedules, runs = self.replay_gaps(initial, changes, heads=(28,))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (count * 10_752, 10_752))

    def test_guard_the_peek_private_replay_and_all_eight_trails(self):
        journals = ("local", "rest", "past", "journal54", "journal52", "journal50", "prior")
        self.check_delivery_guards(61, 28, 25, journals)

    def test_timeouts_heads_and_twelfth_request_capacity(self):
        for pause in self.examples60()[1:]:
            helper, ref, *_ = self.helper61(pause, B)
            states = self.delivery61(helper)
            self.check_timeouts(states[-1])
            for state in states:
                self.check_request_capacity(state, ref, "outcome61")
                self.check_heads(state, state, head=27)

    def test_rendered_receipt_replays_only_the_surviving_journal(self):
        # Evaluate the emitted selectors and replay arguments against the
        # real pre-delivery snapshot. Supply model outputs for nested reads.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(61)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21770])

        intact = displaced = 0
        for client, pause in self.pauses60():
            asked = self.after_pause60(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes61(asked, client, encoding)
                original = self.view(won, ["RouteStart61"], 21770)
                for state in self.delivery61(phases[-1]):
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
                    result = self.view(replay, ["RouteStart61"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend61"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 28
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        trails = [*expected[3:24:4], expected[24][3], expected[27][0]]
                        self.assertEqual(trails, [["Unknown"]] * 8)
                    else:
                        self.assertEqual(expected[:25], original[:25])
        self.assertEqual((intact, displaced), (2048, 2048))

    def test_runner_only_and_no_model_or_helper_repeat(self):
        for pause in self.examples60()[1:]:
            asked = self.after_pause60(pause, B)[1]
            won, _, phases = self.outcomes61(asked, B)
            states = self.delivery61(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish61(states[2]), *self.finish61(states[3])):
                self.assertEqual(self.view(state, ["RouteSend61"], 21800), [])
            for state in states:
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend61"], "read", 21770),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21771, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 21771, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend61"], 21769), [])
                self.assertEqual(self.view(state, ["RouteResult61"], 21770), [])
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteSend61", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_buffer63_preserves_pending_input_but_erases_resume61(self):
        _, _, pause = self.examples60()
        for client in (A, B):
            histories = []
            for writer in ("resume61", "alternate61"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21722, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask61", 21722, "Ask")
                histories.append(self.delivery61(self.outcomes61(asked, client)[2][-1]))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1], self.walk(right)[1]
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(a[key]["request_body"], b[key]["request_body"])
                if index in (0, 2):
                    writers = [p["outcome61"]["buffer"][1][4][1] for p in (a, b)]
                    self.assertEqual(writers, ["resume61", "alternate61"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["outcome61"]["pending_input"], ["held61", "input63", "query-send"])
                    self.assertEqual(a["outcome61"]["buffer"], ["Unknown"])

    def test_first_read_after_step62_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses60():
            helper = self.helper61(pause, client)[0]
            for state in self.delivery61(helper)[2:]:
                delivery = self.view(state, ["RouteSend61"], 21800)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local62", "alternate62"):
                    local, paused = self.finish61(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend61"], 21800), [])
                    self.assertEqual(self.view(local, ["RouteAsk60"], 21800), [])
                    short = self.view(local, ["RouteLocal"], 21800)
                    self.assertEqual(short[:2], delivery[25:27])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 62], job, [*events, ["Ask", writer, 21800]]], source])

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
                                            ["AskModel", ["Number", 62], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21800, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend61"], 21800), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 21800), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend61"], 21800), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (2048, 4, 256))

    def test_missing_records_and_inconsistent_live_delivery(self):
        _, _, pause = self.examples60()
        held, queued, done, recorded = states = self.delivery61(self.helper61(pause, B)[0])
        self.check_missing_records(["RouteSend61"], *states, extra=(
            (5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23), (8, ("note59", "send59")),
            (5, 28), (5, "routes", 28), (5, "sends", 27), (9, 24)))
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note61", "send61"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteSend61"], "read", 21770))
        for state in states:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 27), ((4, 0), 29), ((4, 1, 0), "ask59"),
                ((4, 2, "s61"), ["Released"]), ((4, 2, "Send"), ["helper", "send59", 21648]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s59"),
                ((5, 28, 1, 0), "ask51"), ((5, "routes", 28, 6), 21726),
                *(((5, "sends", p, 1), []) for p in range(20, 28)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend61"], 21770), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21747), (held, (7, 1, 4, 2), 21723),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21747), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21769), (done, (7, 1, 5, 1), "ask59"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21769), (recorded, (7,), queued[7]),
            *((s, (8, ("note61", "send61")), s[8]["note59", "send59"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend61"], 21770), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, _, pause = self.examples60()
        held, queued, done, recorded = self.delivery61(self.helper61(pause, B)[0])
        lost = [(27, 0)]
        for offset in range(0, 24, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        lost.extend([(24, 2, 1), (24, 2, 2), (24, 3)])
        for state, path, value in (
            (held, (25, 4, 2), "East1"), (held, (26, 4, 1), "other"), (held, (26, 4, 2), "other"),
            (held, (26, 4), ["Started", "send61"]), (held, (26, 1), 27), (held, (26, 0), 21769),
            (held, (27, 0), []), (held, (27, 0, 1, 4, 1), "held61"), (held, (27, 2, 0, 2), 21747),
            (held, (27, 2, 0, 2), True), (done, (27, 0, 1, 4, 1), "owner61"), (done, (26, 4, 3), "other"),
            (done, (0, 1, 2), 28), (done, (1, 1, 2), 26), (done, (2, 2, 2, 1), "owner61"),
            (done, (27, 2, 1, 2), 21769), (done, (27, 2, 1, 2), 21771), (done, (27, 2, 1, 1), "other"),
            (queued, (27, 0), held[7]), (queued, (27, 1), []), (queued, (27, 1, 1), "other"),
            (queued, (27, 2, 0, 1), "other"), (queued, (27, 1, 0), "other"),
            (recorded, (26, 2, 1, 2, 2), 21747), (recorded, (27, 2, 1, 2), 21769),
            (recorded, (27, 2, 0, 2), 21771), (recorded, (27, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
            *((queued, (i, 0), ["Number", 46]) for i in range(2, 24, 4)),
            (queued, (24, 2, 0), ["Number", 50]),
        ):
            def edit(command, reply):
                if command == ["RouteSend61"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note55", "ask57", "note59", "ask59", "pause60", "ask61",
                       "note61", "send61", "held61", "owner61", "peek-21771", "peek-21791"):
            def collide(command, reply):
                if command == ["RouteSend61"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_submissions_identify_writers_hidden_by_all_twelve_bodies(self):
        cases = []
        previous, commands, earlier = next(self.submissions59())
        for done in self.delivery59(previous)[2:]:
            pause = self.finish59(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                asked = self.after_pause60(pause, client)[1]
                _, ref, (_, _, offered, helper) = self.outcomes61(asked, client, encoding)
                offer = model_flat.pack(offered[2][1])
                target = ["Accepted", RUN, offer, "send61"]
                answer = model_body.reports("s61")[encoding]
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                full = earlier + (delivered,)
                states = self.delivery61(helper)
                for index, state in enumerate(states):
                    confirmed, buffered = index >= 2, bool(index % 2)
                    reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered
                    reads, proof = self.walk(state)
                    view = reads.views[0]
                    rows, verdict = evidence(*reference, view, proof, full)
                    cases.append((rows, verdict))
                    for name, alias in (("DestinationSend61", "DestinationResult61"),
                                        ("DestinationResult61", "DestinationStart61")):
                        cases.append(([(alias, *r[1:]) if r[0] == name else r for r in rows], None))
                    cases.append(([(r[0], "RouteResult61", *r[2:]) if r[0] == "Recovered61" else r
                                   for r in rows], None))

                    # Change one writer everywhere in the replay while
                    # keeping the submissions and all logs fixed.
                    writers = [("send61", "different"), ("held61", "different")]
                    if confirmed:
                        writers.append(("owner61", "different"))
                    if buffered:
                        # The worker cannot detect reuse of a displaced
                        # Step writer. The original submission still can.
                        writers.extend([("input63", "different"), ("input63", "local60")])
                    for writer, replacement in writers:
                        def name(original):
                            return replacement if writer == original else original

                        sender, hold = name("send61"), name("held61")
                        changed = self.apply(offered, "helper", ["Start", offer], sender, 21748, "Started")
                        changed = self.apply(changed, "owner", ["Unknown", offer, sender], hold, 21770, "Held")
                        if buffered:
                            changed = self.apply(changed, "agent", ["Buffer", hold, "query-send"],
                                                 name("input63"), 21770, "Buffered")
                        if confirmed:
                            confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
                            changed = self.apply(changed, "owner", confirm, name("owner61"), 21770, "Recorded")
                        moved, rebuilt = self.walk(changed)
                        self.assertNotEqual(proof["outcome61"], rebuilt["outcome61"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                        cases.append((evidence(*reference, moved.views[0], rebuilt, full)[0], None))

                    if buffered:
                        # Splice in the genuine history from just before
                        # Buffer, changing the worker proof to agree too.
                        before, previous_proof = self.walk(states[index - 1])
                        old = before.views[0]
                        mixed = [*old[:-3], *view[-3:-1], [old[-1][0], *view[-1][1:]]]
                        invented = dict(previous_proof, outcome61=dict(proof["outcome61"], buffer=old[-1][0]))

                        def splice(command, reply):
                            if command == ["RouteSend61"]:
                                reply["details"][1] = mixed

                        with self.assertRaises(ValueError):
                            self.walk(state, edit=splice)
                        cases.append((evidence(*reference, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 256)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=32, withheld=224))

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
            self.assertEqual(counts, dict(Delivered=18_432, NoArrival=18_432, withheld=51_044))

        outcomes, layouts, withheld = self.compare_at61(
            client53, client55, self.delivery_cases, lambda v: v[:8], verify)
        combinations = product(*[("Delivered", "NoArrival")] * 7, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(combinations, 288))
        # Nine intact trail shapes or Buffer 63, two winning clients and two phases.
        self.assertEqual(layouts, 40)
        # Per layout, omit each fact or change an argument, swap or double
        # destination logs. Per recovery, damage both handler counts and,
        # if the journal was displaced, splice the earlier trails back in.
        self.assertEqual(withheld, 49_204 + 28 * layouts + 576 * 2 + 288)

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper61(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult61"], 21770)
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery61(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend61"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 28, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21770)
            self.assertEqual(view[25:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21770, 27, 28, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[26], original[27][:4]))
            rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60")
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome61":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome61"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 28, 28, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held61", "input63", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for n, key in enumerate(rests):
                    number = 48 + 2 * n
                    self.assertEqual(proof[key], dict(observed=21770, number=number, pause=f"pause{number}",
                                                      job=["Unknown"], events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:25], original[:25])
                self.assertEqual(item["buffer"], original[28])

            reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered, view, proof
            complete = evidence(*reference, full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), client, confirmed
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=21770)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            yield from self.destination_logs(lambda cuts: evidence(*reference, cuts), complete, full, blank,
                                             [*DESTINATIONS, "DestinationSend61"], challenge=challenge)
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler61", destination) else r for r in rows], None
            if buffered:
                mixed = [*original[:25], saved, head, [original[28], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None
