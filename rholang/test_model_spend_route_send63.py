"""Recover delivery 63 with nine seals even when Buffer 65 arrived first."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send63 as send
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
from .test_model_spend_route_result63 import (DESTINATIONS, OUTCOMES, Reads as Original, Result63Fixture,
                                             evidence as outcome_evidence)
from .test_model_spend_route_send61 import requests as earlier_requests


class Reads(Original):
    model = send.MODEL


def requests(commands, ref):
    """All eight requests since the first five archived at 47."""
    return (*earlier_requests(commands[0], commands[2]), ref)


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, job, view, proof, logs,
             *, atom=None, at_step=False):
    """Compare the submitted helper and owner commands against an independent eighth log."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:7], arrival, atom=atom, displaced=buffered)
    phase = [status, "send63", "held63", *(["owner63"] if confirmed else [])]
    expected = [["Buffered", "input65", 21870]] if buffered else [["Held", "held63", 21870]]
    if confirmed:
        expected.append(["Recorded", "owner63", 21870])
    submitted = ["held63", "input65", "query-send"] if buffered else []
    expected_job = [] if confirmed else ["Held", target[2], "send63", "held63"]
    if buffered:
        sources = [r.full[2][1] for r in requests(commands, ref)]
        rows.append(("Buffer65", *sources, atom(submitted)))
        expected_job = ["Buffered", submitted, expected_job]
    _, note, delivery, _ = head[2][1]
    item = proof["outcome63"]
    rows.extend([
        ("HelperStart63", atom(target[2]), atom(["helper", "send63", 21848]), atom([target])),
        ("Decision63", atom([target]), status, atom(phase), atom(submitted), atom(expected), atom(expected_job)),
        ("Job63", atom(model_flat.pack(job))),
        ("Receipt63", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered63", "RouteAsk64" if "local" in proof else "RouteSend63", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt64" if at_step else "DestinationSend63", atom([target]), atom(logs[7])),
    ])
    *writers, _, _, route, step, start_id = verdict[7:]
    return rows, ("Delivered" if logs[7] else "NoArrival", *verdict[:7], status, *writers, route, step, start_id)


class Send63Fixture(Result63Fixture):
    model = send.MODEL
    pages = Reads
    recovery = staticmethod(send.recover)
    observed, later_at = 21870, 21900

    def helper63(self, pause, client, encoding=0):
        asked = self.after_pause62(pause, client)[1]
        _, ref, phases = self.outcomes63(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send63"]
        return helper, ref, model_body.reports("s63")[encoding], target

    def finish63(self, state, writer="local64"):
        local = self.apply(state, "agent", ["Step"], writer, 21900, "Ask")
        pause = ["Answer", ["Number", 64], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause64", 21900, "Pause")

    def wide_deliveries63(self):
        for width, resumed, asked, won, ref in self.wide_grants63():
            start_id, note, sender, hold, source, owner = (str(n).zfill(width) for n in range(6, 12))
            for response in model_body.reports(start_id):
                answer = ["AnswerModel", *start(asked)[1:], start_id, ["Wants", "open_tasks"], response]
                offered = self.apply(won, B, answer, note, 21848, "Note")
                offer = model_flat.pack(offered[2][1])
                helper = self.apply(offered, "helper", ["Start", offer], sender, 21848, "Started")
                held = self.apply(helper, "owner", ["Unknown", offer, sender], hold, 21870, "Held")
                pending = self.apply(held, "agent", ["Buffer", hold, "query-send"], source, 21870, "Buffered")
                confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
                for before in (held, pending):
                    yield width, resumed, before, ref
                    yield width, resumed, self.apply(before, "owner", confirm, owner, 21870, "Recorded"), ref


class Send63Tests(Send63Fixture):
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
        for client, pause in self.pauses62():
            helper, _, _, target = self.helper63(pause, client)
            states = self.delivery63(helper)
            initial = states[index]
            if index < 2:
                confirm = ["Confirm", "held63", [target]]

                def record(state):
                    return self.apply(state, "owner", confirm, "owner63", 21900, "Recorded")

                if index == 0:
                    queued = self.apply(initial, "agent", ["Buffer", "held63", "query-send"],
                                        "input65", 21900, "Buffered")
                    changes = [queued, record(initial), record(queued)]
                else:
                    changes = [record(initial)]
                changes.extend(self.finish63(changes[-1]))
            else:
                changes = self.finish63(initial)
            schedules, runs = self.replay_gaps(initial, changes, heads=(29,))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (count * 21_504, 21_504))

    def test_guard_the_peek_private_replay_and_all_nine_trails(self):
        journals = ("local", "rest", "past", "journal56", "journal54", "journal52", "journal50", "prior")
        self.check_delivery_guards(63, 29, 29, journals)

    def test_timeouts_heads_and_thirteenth_request_capacity(self):
        for pause in self.examples62()[1:]:
            helper, ref, *_ = self.helper63(pause, B)
            states = self.delivery63(helper)
            self.check_timeouts(states[-1])
            for state in states:
                self.check_request_capacity(state, ref, "outcome63")
                self.check_heads(state, state, head=28)

    def test_rendered_receipt_replays_only_the_surviving_journal(self):
        # Evaluate the emitted selectors and replay arguments against the
        # real pre-delivery snapshot. Supply model outputs for nested reads.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(63)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21870])

        intact = displaced = 0
        for client, pause in self.pauses62():
            asked = self.after_pause62(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes63(asked, client, encoding)
                original = self.view(won, ["RouteStart63"], 21870)
                for state in self.delivery63(phases[-1]):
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
                    result = self.view(replay, ["RouteStart63"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend63"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 29
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        trails = [*expected[3:28:4], expected[28][3], expected[31][0]]
                        self.assertEqual(trails, [["Unknown"]] * 9)
                    else:
                        self.assertEqual(expected[:29], original[:29])
        self.assertEqual((intact, displaced), (4096, 4096))

    def test_runner_only_and_no_model_or_helper_repeat(self):
        for pause in self.examples62()[1:]:
            asked = self.after_pause62(pause, B)[1]
            won, _, phases = self.outcomes63(asked, B)
            states = self.delivery63(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish63(states[2]), *self.finish63(states[3])):
                self.assertEqual(self.view(state, ["RouteSend63"], 21900), [])
            for state in states:
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend63"], "read", 21870),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21871, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 21871, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend63"], 21869), [])
                self.assertEqual(self.view(state, ["RouteResult63"], 21870), [])
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteSend63", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_buffer65_preserves_pending_input_but_erases_resume63(self):
        _, _, pause = self.examples62()
        for client in (A, B):
            histories = []
            for writer in ("resume63", "alternate63"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21822, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask63", 21822, "Ask")
                histories.append(self.delivery63(self.outcomes63(asked, client)[2][-1]))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1], self.walk(right)[1]
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(a[key]["request_body"], b[key]["request_body"])
                if index in (0, 2):
                    writers = [p["outcome63"]["buffer"][1][4][1] for p in (a, b)]
                    self.assertEqual(writers, ["resume63", "alternate63"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["outcome63"]["pending_input"], ["held63", "input65", "query-send"])
                    self.assertEqual(a["outcome63"]["buffer"], ["Unknown"])

    def test_east55_after_east53(self):
        self.compare_histories(A, A)

    def test_east55_after_west53(self):
        self.compare_histories(B, A)

    def test_west55_after_east53(self):
        self.compare_histories(A, B)

    def test_west55_after_west53(self):
        self.compare_histories(B, B)

    def compare_histories(self, client53, client55):
        mutations = 0

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.delivery_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Both encodings collapse to one list of symbols after the
            # byte comparisons, including the pre-Buffer splices.
            self.assertEqual(counts, dict(Delivered=81_920, NoArrival=81_920,
                                          withheld=mutations + 36 * 44 + 640 * 2 + 320))

        outcomes, layouts, withheld = self.compare_at63(
            client53, client55, scenarios, lambda v: v[:9], verify)
        combinations = product(*[("Delivered", "NoArrival")] * 8, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(combinations, 640))
        # Ten intact journal shapes or Buffer 65, two clients and two phases.
        self.assertEqual(layouts, 44)
        # Per layout, omit each premise, edit each argument and swap or
        # double logs. Per recovery, change each handler count. After
        # Buffer, also splice the intact journal into the observation.
        self.assertEqual(withheld, mutations + 36 * layouts + 1280 * 2 + 640)

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper63(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult63"], 21870)
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery63(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend63"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 29, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21870)
            self.assertEqual(view[29:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21870, 28, 29, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[30], original[31][:4]))
            rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62")
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome63":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome63"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 29, 29, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held63", "input65", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for n, key in enumerate(rests):
                    number = 48 + 2 * n
                    self.assertEqual(proof[key], dict(observed=21870, number=number, pause=f"pause{number}",
                                                      job=["Unknown"], events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:29], original[:29])
                self.assertEqual(item["buffer"], original[32])

            reference = (commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered,
                         state[2], view, proof)
            complete = evidence(*reference, full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), client, confirmed
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=21870)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(lambda logs: evidence(*reference, logs), complete, full, blank,
                                         [*DESTINATIONS, "DestinationSend63"], challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler63", destination) else r for r in rows], None, False
            if buffered:
                mixed = [*original[:29], saved, head, [original[32], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None, False

    def test_missing_records_and_inconsistent_live_delivery(self):
        _, _, pause = self.examples62()
        held, queued, done, recorded = states = self.delivery63(self.helper63(pause, B)[0])
        extra = [(8, ("note59", "send59")), (8, ("note61", "send61"))]
        for n in (27, 28, 29):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        self.check_missing_records(["RouteSend63"], *states, extra=extra)
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note63", "send63"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteSend63"], "read", 21870))
        for state in states:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 28), ((4, 0), 30), ((4, 1, 0), "ask61"),
                ((4, 2, "s63"), ["Released"]), ((4, 2, "Send"), ["helper", "send61", 21748]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s61"),
                ((5, 29, 1, 0), "ask51"), ((5, "routes", 29, 6), 21826),
                *(((5, "sends", p, 1), []) for p in range(20, 29)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend63"], 21870), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21847), (held, (7, 1, 4, 2), 21823),
            (queued, (2, 1, 1), "other"), (queued, (2, 2, 2), "send61"), (queued, (2, 2, 3), "held61"),
            (queued, (2, 2), []), (recorded, (2, 2), held[2]), (recorded, (2, 1, 1), "other"),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21847), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21869), (done, (7, 1, 5, 1), "ask61"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21869), (recorded, (7,), queued[7]),
            *((s, (8, ("note63", "send63")), s[8]["note61", "send61"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend63"], 21870), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, _, pause = self.examples62()
        held, queued, done, recorded = self.delivery63(self.helper63(pause, B)[0])
        lost = [(31, 0)]
        for offset in range(0, 28, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        lost.extend([(28, 2, 1), (28, 2, 2), (28, 3)])
        for state, path, value in (
            (held, (29, 4, 2), "East1"), (held, (30, 4, 1), "other"), (held, (30, 4, 2), "other"),
            (held, (30, 4), ["Started", "send63"]), (held, (30, 1), 28), (held, (30, 0), 21869),
            (held, (31, 0), []), (held, (31, 0, 1, 4, 1), "held63"), (held, (31, 2, 0, 2), 21847),
            (held, (31, 2, 0, 2), True), (done, (31, 0, 1, 4, 1), "owner63"), (done, (30, 4, 3), "other"),
            (done, (0, 1, 2), 29), (done, (1, 1, 2), 27), (done, (2, 2, 2, 1), "owner63"),
            (done, (31, 2, 1, 2), 21869), (done, (31, 2, 1, 2), 21871), (done, (31, 2, 1, 1), "other"),
            (queued, (31, 0), held[7]), (queued, (31, 1), []), (queued, (31, 1, 1), "other"),
            (queued, (31, 2, 0, 1), "other"), (queued, (31, 1, 0), "other"),
            (recorded, (30, 2, 1, 2, 2), 21847), (recorded, (31, 2, 1, 2), 21869),
            (recorded, (31, 2, 0, 2), 21871), (recorded, (31, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
            *((queued, (i, 0), ["Number", 46]) for i in range(2, 28, 4)),
            (queued, (28, 2, 0), ["Number", 50]),
        ):
            def edit(command, reply):
                if command == ["RouteSend63"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note55", "ask57", "note59", "ask59", "pause60",
                       "note61", "ask61", "pause62", "ask63",
                       "note63", "send63", "held63", "owner63", "peek-21871", "peek-21891"):
            def collide(command, reply):
                if command == ["RouteSend63"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_submissions_identify_writers_hidden_by_all_thirteen_bodies(self):
        cases = []
        previous, commands, earlier = next(self.submissions61())
        for done in self.delivery61(previous)[2:]:
            pause = self.finish61(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                asked = self.after_pause62(pause, client)[1]
                _, ref, (_, _, offered, helper) = self.outcomes63(asked, client, encoding)
                offer = model_flat.pack(offered[2][1])
                target = ["Accepted", RUN, offer, "send63"]
                answer = model_body.reports("s63")[encoding]
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                full = earlier + (delivered,)
                states = self.delivery63(helper)
                for index, state in enumerate(states):
                    confirmed, buffered = index >= 2, bool(index % 2)
                    reference = commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered
                    reads, proof = self.walk(state)
                    view = reads.views[0]
                    rows, verdict = evidence(*reference, state[2], view, proof, full)
                    cases.append((rows, verdict))
                    # The other phase has exactly the same pending input.
                    # Compare its job against the submitted sequence even
                    # if the entire runner receipt and proof still agree.
                    other_job = states[index ^ 2][2]
                    cases.append((evidence(*reference, other_job, view, proof, full)[0], None))
                    for name, alias in (("DestinationSend63", "DestinationResult63"),
                                        ("DestinationResult63", "DestinationStart63")):
                        cases.append(([(alias, *r[1:]) if r[0] == name else r for r in rows], None))
                    cases.append(([(r[0], "RouteResult63", *r[2:]) if r[0] == "Recovered63" else r
                                   for r in rows], None))

                    # Change one writer everywhere in the replay while
                    # keeping the submissions and all logs fixed.
                    writers = [("send63", "different"), ("held63", "different")]
                    if confirmed:
                        writers.append(("owner63", "different"))
                    if buffered:
                        # The worker cannot detect reuse of a displaced
                        # Step writer. The original submission still can.
                        writers.extend([("input65", "different"), ("input65", "local62")])
                    for writer, replacement in writers:
                        def name(original):
                            return replacement if writer == original else original

                        sender, hold = name("send63"), name("held63")
                        changed = self.apply(offered, "helper", ["Start", offer], sender, 21848, "Started")
                        changed = self.apply(changed, "owner", ["Unknown", offer, sender], hold, 21870, "Held")
                        if buffered:
                            changed = self.apply(changed, "agent", ["Buffer", hold, "query-send"],
                                                 name("input65"), 21870, "Buffered")
                        if confirmed:
                            confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
                            changed = self.apply(changed, "owner", confirm, name("owner63"), 21870, "Recorded")
                        moved, rebuilt = self.walk(changed)
                        self.assertNotEqual(proof["outcome63"], rebuilt["outcome63"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                        cases.append((evidence(*reference, changed[2], moved.views[0], rebuilt, full)[0], None))

                    if buffered:
                        # Splice in the genuine history from just before
                        # Buffer, changing the worker proof to agree too.
                        before, previous_proof = self.walk(states[index - 1])
                        old = before.views[0]
                        mixed = [*old[:-3], *view[-3:-1], [old[-1][0], *view[-1][1:]]]
                        invented = dict(previous_proof, outcome63=dict(proof["outcome63"], buffer=old[-1][0]))

                        def splice(command, reply):
                            if command == ["RouteSend63"]:
                                reply["details"][1] = mixed

                        with self.assertRaises(ValueError):
                            self.walk(state, edit=splice)
                        cases.append((evidence(*reference, state[2], mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 288)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=32, withheld=256))

    def test_first_read_after_step64_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses62():
            helper = self.helper63(pause, client)[0]
            for state in self.delivery63(helper)[2:]:
                delivery = self.view(state, ["RouteSend63"], 21900)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local64", "alternate64"):
                    local, paused = self.finish63(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend63"], 21900), [])
                    self.assertEqual(self.view(local, ["RouteAsk62"], 21900), [])
                    short = self.view(local, ["RouteLocal"], 21900)
                    self.assertEqual(short[:2], delivery[29:31])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 64], job, [*events, ["Ask", writer, 21900]]], source])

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
                                            ["AskModel", ["Number", 64], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21900, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend63"], 21900), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 21900), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend63"], 21900), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (4096, 4, 512))

    def test_incomplete_buffered_job_cannot_supply_delivery_evidence(self):
        _, _, pause = self.examples62()
        queued = self.delivery63(self.helper63(pause, B)[0])[1]
        _, pending, held = queued[2]
        # The Rholang readDelivery pattern requires both inner lists
        # in full before the receipt can use their shared hold ID.
        for n in range(len(pending)):
            broken = [*queued[:2], ["Buffered", pending[:n], held], *queued[3:]]
            with self.subTest(pending_length=n):
                self.assertEqual(self.view(broken, ["RouteSend63"], self.observed), [])
        for n in range(len(held)):
            broken = [*queued[:2], ["Buffered", pending, held[:n]], *queued[3:]]
            with self.subTest(held_length=n):
                self.assertEqual(self.view(broken, ["RouteSend63"], self.observed), [])

    def test_same_grant_and_note_do_not_prove_a_hold_or_confirmation(self):
        # All reads use the same height. Even when an intact prefix
        # agrees, the private grant and helper have no decision yet.
        for pause, client in product(self.examples62()[1:], (A, B)):
            asked = self.after_pause62(pause, client)[1]
            won, _, phases = self.outcomes63(asked, client)
            grant = self.view(won, ["RouteStart63"], self.observed)
            helper = self.view(phases[-1], ["RouteResult63"], self.observed)
            for state in self.delivery63(phases[-1]):
                view = self.view(state, ["RouteSend63"], self.observed)
                self.assertEqual(view[-3], helper[-3])
                self.assertEqual(view[-2][:4], helper[-2][:4])
                if not view[-1][1]:
                    self.assertEqual(view[:-3], helper[:-4])
                for alternate in (grant, helper, [*view[:-2], helper[-2], view[-1]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteSend63"])
                        reply["details"][1] = alternate

                    reads = Reads(state, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        send.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteSend63"]])

    def test_wide_delivery_writers_at_exact_request_capacity(self):
        for width, resumed, state, ref in self.wide_deliveries63():
            with self.subTest(width=width, resumed=resumed, job=state[2][:1]):
                self.check_request_capacity(state, ref, "outcome63")
