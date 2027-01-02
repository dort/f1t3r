"""Recover delivery 65 with ten seals even when Buffer 67 arrived first."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send65 as send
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
from .test_model_spend_route_result65 import (DESTINATIONS, OUTCOMES, Reads as Original, Result65Fixture,
                                             evidence as outcome_evidence)
from .test_model_spend_route_send63 import requests as earlier_requests


class Reads(Original):
    model = send.MODEL


def requests(commands, ref):
    """All nine requests since the first five archived at 47."""
    return (*earlier_requests(commands[0], commands[2]), ref)


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, job, view, proof, logs,
             *, atom=None, at_step=False):
    """Compare the submitted helper and owner commands against an independent ninth log."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:8], arrival, atom=atom, displaced=buffered)
    phase = [status, "send65", "held65", *(["owner65"] if confirmed else [])]
    expected = [["Buffered", "input67", 21970]] if buffered else [["Held", "held65", 21970]]
    if confirmed:
        expected.append(["Recorded", "owner65", 21970])
    submitted = ["held65", "input67", "query-send"] if buffered else []
    expected_job = [] if confirmed else ["Held", target[2], "send65", "held65"]
    if buffered:
        sources = [r.full[2][1] for r in requests(commands, ref)]
        rows.append(("Buffer67", *sources, atom(submitted)))
        expected_job = ["Buffered", submitted, expected_job]
    _, note, delivery, _ = head[2][1]
    item = proof["outcome65"]
    rows.extend([
        ("HelperStart65", atom(target[2]), atom(["helper", "send65", 21948]), atom([target])),
        ("Decision65", atom([target]), status, atom(phase), atom(submitted), atom(expected), atom(expected_job)),
        # At Step the only live job is in Peek66. The reconstructed
        # receipt must never stand in for a public delivery read.
        *([] if at_step else [("Job65", atom(model_flat.pack(job)))]),
        ("Receipt65", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered65", "RouteAsk66" if "local" in proof else "RouteSend65", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt66" if at_step else "DestinationSend65", atom([target]), atom(logs[8])),
    ])
    *writers, _, _, route, step, start_id = verdict[8:]
    return rows, ("Delivered" if logs[8] else "NoArrival", *verdict[:8], status, *writers, route, step, start_id)


class Send65Fixture(Result65Fixture):
    model = send.MODEL
    pages = Reads
    recovery = staticmethod(send.recover)
    observed, later_at = 21970, 22000

    def helper65(self, pause, client, encoding=0):
        asked = self.after_pause64(pause, client)[1]
        _, ref, phases = self.outcomes65(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send65"]
        return helper, ref, model_body.reports("s65")[encoding], target

    def finish65(self, state, writer="local66"):
        local = self.apply(state, "agent", ["Step"], writer, 22000, "Ask")
        pause = ["Answer", ["Number", 66], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause66", 22000, "Pause")

    def wide_deliveries65(self):
        for width, resumed, buffered, asked, won, ref in self.wide_grants65():
            start_id, note, sender, hold, source, owner = (str(n).zfill(width) for n in (16, 19, 20, 21, 22, 23))
            for response in model_body.reports(start_id):
                answer = ["AnswerModel", *start(asked)[1:], start_id, ["Wants", "open_tasks"], response]
                offered = self.apply(won, B, answer, note, 21948, "Note")
                offer = model_flat.pack(offered[2][1])
                helper = self.apply(offered, "helper", ["Start", offer], sender, 21948, "Started")
                held = self.apply(helper, "owner", ["Unknown", offer, sender], hold, 21970, "Held")
                pending = self.apply(held, "agent", ["Buffer", hold, "query-send"], source, 21970, "Buffered")
                confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
                for before in (held, pending):
                    yield width, (resumed, buffered), before, ref
                    yield width, (resumed, buffered), self.apply(before, "owner", confirm, owner, 21970, "Recorded"), ref


class Send65Tests(Send65Fixture):
    def test_held_through_buffer_confirmation_step_and_pause(self):
        self.check_gaps(0, 7)

    def test_pending_through_confirmation_step_and_pause(self):
        self.check_gaps(1, 3)

    def test_confirmed_through_step_and_pause(self):
        self.check_gaps(2, 2)

    def test_recorded_with_pending_input_through_step_and_pause(self):
        self.check_gaps(3, 2)

    def check_gaps(self, index, count):
        # The rendered receipt comparison covers every prefix. For interruptions
        # take one of each surviving journal per previous client and vary the
        # final client and response independently.
        examples = {}
        for previous, pause in self.pauses64():
            examples.setdefault((previous, pause[7][0][1]), pause)
        self.assertEqual(len(examples), 22)
        races = replays = 0
        for pause, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper, _, _, target = self.helper65(pause, client, encoding)
            initial = self.delivery65(helper)[index]
            changes = []
            if index < 2:
                holds = [initial]
                if index == 0:
                    queued = self.apply(initial, "agent", ["Buffer", "held65", "query-send"],
                                        "input67", self.later_at, "Buffered")
                    changes.append(queued)
                    holds.append(queued)
                for hold in holds:
                    confirmed = self.apply(hold, "owner", ["Confirm", "held65", [target]],
                                           "owner65", self.later_at, "Recorded")
                    changes.extend([confirmed, *self.finish65(confirmed)])
            else:
                changes.extend(self.finish65(initial))
            schedules, runs = self.replay_gaps(initial, changes, heads=(30,))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (count * 1848, 1848))

    def test_guard_the_peek_private_replay_and_all_ten_trails(self):
        journals = ("local", "rest", "past", "journal58", "journal56", "journal54", "journal52", "journal50", "prior")
        self.check_delivery_guards(65, 30, 33, journals)

    def test_timeouts_heads_and_fourteenth_request_capacity(self):
        for pause in self.examples64()[1:]:
            helper, ref, *_ = self.helper65(pause, B)
            states = self.delivery65(helper)
            self.check_timeouts(states[-1])
            for state in states:
                self.check_request_capacity(state, ref, "outcome65")
                self.check_heads(state, state, head=29)

    def test_rendered_receipt_replays_only_the_surviving_journal(self):
        # Evaluate the emitted selectors and replay arguments against the
        # real pre-delivery snapshot. Supply model outputs for nested reads.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(65)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21970])

        intact = displaced = 0
        for client, pause in self.pauses64():
            asked = self.after_pause64(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes65(asked, client, encoding)
                original = self.view(won, ["RouteStart65"], 21970)
                for state in self.delivery65(phases[-1]):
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
                    result = self.view(replay, ["RouteStart65"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend65"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 30
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        trails = [*expected[3:32:4], expected[32][3], expected[35][0]]
                        self.assertEqual(trails, [["Unknown"]] * 10)
                    else:
                        self.assertEqual(expected[:33], original[:33])
        self.assertEqual((intact, displaced), (8192, 8192))

    def test_runner_only_and_no_model_or_helper_repeat(self):
        for pause in self.examples64()[1:]:
            asked = self.after_pause64(pause, B)[1]
            won, _, phases = self.outcomes65(asked, B)
            states = self.delivery65(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish65(states[2]), *self.finish65(states[3])):
                self.assertEqual(self.view(state, ["RouteSend65"], 22000), [])
            for state in states:
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend65"], "read", 21970),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21971, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 21971, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend65"], 21969), [])
                self.assertEqual(self.view(state, ["RouteResult65"], 21970), [])
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteSend65", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_buffer67_preserves_pending_input_but_erases_resume65(self):
        _, _, pause = self.examples64()
        for client in (A, B):
            histories = []
            for writer in ("resume65", "alternate65"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21922, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask65", 21922, "Ask")
                histories.append(self.delivery65(self.outcomes65(asked, client)[2][-1]))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1], self.walk(right)[1]
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(a[key]["request_body"], b[key]["request_body"])
                if index in (0, 2):
                    writers = [p["outcome65"]["buffer"][1][4][1] for p in (a, b)]
                    self.assertEqual(writers, ["resume65", "alternate65"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["outcome65"]["pending_input"], ["held65", "input67", "query-send"])
                    self.assertEqual(a["outcome65"]["buffer"], ["Unknown"])

    def test_first_hold_survives_four_consecutive_writes_and_reused_reply_storage(self):
        for pause, client, encoding in product(self.examples64()[1:], (A, B), (0, 1)):
            helper, _, _, target = self.helper65(pause, client, encoding)
            held = self.delivery65(helper)[0]
            queued = self.apply(held, "agent", ["Buffer", "held65", "query-send"], "input67", 22000, "Buffered")
            confirmed = self.apply(queued, "owner", ["Confirm", "held65", [target]], "owner65", 22000, "Recorded")
            local, paused = self.finish65(confirmed)
            original, expected = self.walk(held, at=21973)
            for gap in (1, 2, 3, 18):
                reads = Reads(held, 21973)
                changes = dict(enumerate((queued, confirmed, local, paused), gap))

                def batch(commands):
                    index = len(reads.commands)
                    if index == 1:
                        reads.views[0].clear()
                    if index in changes:
                        reads.state, reads.height = changes[index], self.later_at
                    return reads(commands)

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIs(reads.state, paused)
                self.assertEqual(reads.commands, original.commands)
                self.assertEqual(proof["outcome65"], expected["outcome65"])
                self.assertEqual(proof["rest64"], expected["rest64"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_ninth_log_is_independent_of_confirmation_and_all_eight_previous_logs(self):
        # Exercise the real MM2 engine on a bounded sample. Pair every
        # earlier cut with both outcomes at 65 on the same delivery.
        previous, commands, earlier = next(self.submissions63())
        cases = []
        for path, (done, client) in enumerate(product(self.delivery63(previous)[2:], (A, B))):
            pause = self.finish63(done)[1]
            helper, ref, answer, target = self.helper65(pause, client, path % 2)
            handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            full, blank = earlier + (delivered,), (empty,) * 9
            for index, state in enumerate(self.delivery65(helper)):
                reads, proof = self.walk(state)
                prefix = (commands, bool(pause[2]), ref, handlers, answer, row, target,
                          index >= 2, bool(index % 2), state[2], reads.views[0])

                def make(logs):
                    return evidence(*prefix, proof, logs)

                cuts = self.destination_logs(make, make(full), full, blank,
                                             [*DESTINATIONS, "DestinationSend65"], challenge=False)
                for mask, (facts, verdict) in enumerate(cuts):
                    # XOR the two earlier groups of four logs. The low
                    # bit (arrival at 65) cannot influence path selection.
                    if (((mask >> 1) ^ (mask >> 5)) & 15) == path * 4 + index:
                        cases.append((facts, verdict))
                # Even an empty log must be observed. A log for send63
                # cannot stand in for send65, and a read issues no command.
                rows, _ = make(blank)
                cases.append(([r for r in rows if r[0] != "DestinationSend65"], None))
                cases.append((make(earlier + (earlier[-1],))[0], None))
                cases.append((make(earlier + (delivered * 2,))[0], None))
                for field in ("command", "offer", "relay"):
                    changed = dict(proof, outcome65={**proof["outcome65"], field: []})
                    cases.append((evidence(*prefix, changed, blank)[0], None))
                earlier_pending = dict(proof["outcome63"], pending_input=[])
                for changed in (dict(proof, grant={}), dict(proof, outcome63=earlier_pending)):
                    cases.append((evidence(*prefix, changed, blank)[0], None))

        self.assertEqual(len({v[:9] for _, v in cases if v}), 512)
        self.check_sample(cases, dict(Delivered=256, NoArrival=256, withheld=128))

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 128):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                               cases[i:i + 128]))
            self.assertEqual(counts, expected)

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
            self.assertEqual(counts, dict(Delivered=360_448, NoArrival=360_448,
                                          withheld=mutations + 45 * 48 + 1408 * 2 + 704))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: v[:10], verify)
        combinations = product(*[("Delivered", "NoArrival")] * 9, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(combinations, 1408))
        # Eleven intact journal shapes or Buffer 67, two clients and two phases.
        self.assertEqual(layouts, 48)
        # Per layout, omit each premise, edit each argument and swap or
        # double logs. Per recovery, change each handler count. After
        # Buffer, also splice the intact journal into the observation.
        self.assertEqual(withheld, mutations + 45 * layouts + 2816 * 2 + 1408)

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper65(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult65"], 21970)
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery65(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend65"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 30, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21970)
            self.assertEqual(view[33:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21970, 29, 30, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[34], original[35][:4]))
            rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64")
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome65":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome65"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 30, 30, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held65", "input67", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for n, key in enumerate(rests):
                    number = 48 + 2 * n
                    self.assertEqual(proof[key], dict(observed=21970, number=number, pause=f"pause{number}",
                                                      job=["Unknown"], events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:33], original[:33])
                self.assertEqual(item["buffer"], original[36])

            reference = (commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered,
                         state[2], view, proof)
            complete = evidence(*reference, full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), client, confirmed
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=21970)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(lambda logs: evidence(*reference, logs), complete, full, blank,
                                         [*DESTINATIONS, "DestinationSend65"], challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler65", destination) else r for r in rows], None, False
            if buffered:
                mixed = [*original[:33], saved, head, [original[36], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None, False

    def test_missing_records_and_inconsistent_live_delivery(self):
        _, _, pause = self.examples64()
        held, queued, done, recorded = states = self.delivery65(self.helper65(pause, B)[0])
        extra = [(8, (f"note{n}", f"send{n}")) for n in (59, 61, 63)]
        for n in range(27, 31):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        self.check_missing_records(["RouteSend65"], *states, extra=extra)
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note65", "send65"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteSend65"], "read", 21970))
        for state in states:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 29), ((4, 0), 31), ((4, 1, 0), "ask63"),
                ((4, 2, "s65"), ["Released"]), ((4, 2, "Send"), ["helper", "send63", 21848]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s63"),
                ((5, 30, 1, 0), "ask51"), ((5, "routes", 30, 6), 21926),
                *(((5, "sends", p, 1), []) for p in range(20, 30)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend65"], 21970), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21947), (held, (7, 1, 4, 2), 21923),
            (queued, (2, 1, 1), "other"), (queued, (2, 2, 2), "send63"), (queued, (2, 2, 3), "held63"),
            (queued, (2, 2), []), (recorded, (2, 2), held[2]), (recorded, (2, 1, 1), "other"),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21947), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21969), (done, (7, 1, 5, 1), "ask63"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21969), (recorded, (7,), queued[7]),
            *((s, (8, ("note65", "send65")), s[8]["note63", "send63"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend65"], 21970), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, _, pause = self.examples64()
        held, queued, done, recorded = self.delivery65(self.helper65(pause, B)[0])
        lost = [(35, 0)]
        for offset in range(0, 32, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        lost.extend([(32, 2, 1), (32, 2, 2), (32, 3)])
        for state, path, value in (
            (held, (33, 4, 2), "East1"), (held, (34, 4, 1), "other"), (held, (34, 4, 2), "other"),
            (held, (34, 4), ["Started", "send65"]), (held, (34, 1), 29), (held, (34, 0), 21969),
            (held, (35, 0), []), (held, (35, 0, 1, 4, 1), "held65"), (held, (35, 2, 0, 2), 21947),
            (held, (35, 2, 0, 2), True), (done, (35, 0, 1, 4, 1), "owner65"), (done, (34, 4, 3), "other"),
            (done, (0, 1, 2), 30), (done, (1, 1, 2), 28), (done, (2, 2, 2, 1), "owner65"),
            (done, (35, 2, 1, 2), 21969), (done, (35, 2, 1, 2), 21971), (done, (35, 2, 1, 1), "other"),
            (queued, (35, 0), held[7]), (queued, (35, 1), []), (queued, (35, 1, 1), "other"),
            (queued, (35, 2, 0, 1), "other"), (queued, (35, 1, 0), "other"),
            (recorded, (34, 2, 1, 2, 2), 21947), (recorded, (35, 2, 1, 2), 21969),
            (recorded, (35, 2, 0, 2), 21971), (recorded, (35, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
            *((queued, (i, 0), ["Number", 46]) for i in range(2, 32, 4)),
            (queued, (32, 2, 0), ["Number", 50]),
        ):
            def edit(command, reply):
                if command == ["RouteSend65"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note55", "ask57", "note59", "ask59", "pause60",
                       "note61", "ask61", "pause62", "note63", "ask63", "pause64", "ask65",
                       "note65", "send65", "held65", "owner65", "peek-21971", "peek-21991"):
            def collide(command, reply):
                if command == ["RouteSend65"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_submissions_identify_writers_hidden_by_all_fourteen_bodies(self):
        cases = []
        previous, commands, earlier = next(self.submissions63())
        for done in self.delivery63(previous)[2:]:
            pause = self.finish63(done)[1]
            for client, encoding in product((A, B), (0, 1)):
                asked = self.after_pause64(pause, client)[1]
                _, ref, (_, _, offered, helper) = self.outcomes65(asked, client, encoding)
                offer = model_flat.pack(offered[2][1])
                target = ["Accepted", RUN, offer, "send65"]
                answer = model_body.reports("s65")[encoding]
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                full = earlier + (delivered,)
                states = self.delivery65(helper)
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
                    for name, alias in (("DestinationSend65", "DestinationResult65"),
                                        ("DestinationResult65", "DestinationStart65")):
                        cases.append(([(alias, *r[1:]) if r[0] == name else r for r in rows], None))
                    cases.append(([(r[0], "RouteResult65", *r[2:]) if r[0] == "Recovered65" else r
                                   for r in rows], None))

                    # A fabricated phase must not bypass the pending-field
                    # count by entering through the earlier outcome rules.
                    for phase, count in (("Delivery", "0"), ("Helper", "0"), ("Helper", "2")):
                        cases.append(([
                            (*r[:5], phase, *r[6:]) if r[0] == "Head65" else
                            (r[0], count, *r[2:]) if r[0] == "OutcomeOnly65" else r
                            for r in rows], None))

                    # Change one writer everywhere in the replay while
                    # keeping the submissions and all logs fixed.
                    writers = [("send65", "different"), ("held65", "different")]
                    if confirmed:
                        writers.append(("owner65", "different"))
                    if buffered:
                        # The worker cannot detect reuse of a displaced
                        # Step writer. The original submission still can.
                        writers.extend([("input67", "different"), ("input67", "local64")])
                    for writer, replacement in writers:
                        def name(original):
                            return replacement if writer == original else original

                        sender, hold = name("send65"), name("held65")
                        changed = self.apply(offered, "helper", ["Start", offer], sender, 21948, "Started")
                        changed = self.apply(changed, "owner", ["Unknown", offer, sender], hold, 21970, "Held")
                        if buffered:
                            changed = self.apply(changed, "agent", ["Buffer", hold, "query-send"],
                                                 name("input67"), 21970, "Buffered")
                        if confirmed:
                            confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
                            changed = self.apply(changed, "owner", confirm, name("owner65"), 21970, "Recorded")
                        moved, rebuilt = self.walk(changed)
                        self.assertNotEqual(proof["outcome65"], rebuilt["outcome65"])
                        for key in (*KEYS, *OUTCOMES):
                            self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                        cases.append((evidence(*reference, changed[2], moved.views[0], rebuilt, full)[0], None))

                    if buffered:
                        # Splice in the genuine history from just before
                        # Buffer, changing the worker proof to agree too.
                        before, previous_proof = self.walk(states[index - 1])
                        old = before.views[0]
                        mixed = [*old[:-3], *view[-3:-1], [old[-1][0], *view[-1][1:]]]
                        invented = dict(previous_proof, outcome65=dict(proof["outcome65"], buffer=old[-1][0]))

                        def splice(command, reply):
                            if command == ["RouteSend65"]:
                                reply["details"][1] = mixed

                        with self.assertRaises(ValueError):
                            self.walk(state, edit=splice)
                        cases.append((evidence(*reference, state[2], mixed, invented, full)[0], None))
        self.check_sample(cases, dict(Delivered=32, withheld=352))

    def test_first_read_after_step66_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses64():
            helper = self.helper65(pause, client)[0]
            for state in self.delivery65(helper)[2:]:
                delivery = self.view(state, ["RouteSend65"], 22000)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local66", "alternate66"):
                    local, paused = self.finish65(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend65"], 22000), [])
                    self.assertEqual(self.view(local, ["RouteAsk64"], 22000), [])
                    short = self.view(local, ["RouteLocal"], 22000)
                    self.assertEqual(short[:2], delivery[33:35])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 66], job, [*events, ["Ask", writer, 22000]]], source])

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
                                            ["AskModel", ["Number", 66], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 22000, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend65"], 22000), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 22000), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend65"], 22000), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (8192, 4, 1024))

    def test_incomplete_buffered_job_cannot_supply_delivery_evidence(self):
        _, _, pause = self.examples64()
        queued = self.delivery65(self.helper65(pause, B)[0])[1]
        _, pending, held = queued[2]
        # The Rholang readDelivery pattern requires both inner lists
        # in full before the receipt can use their shared hold ID.
        for n in range(len(pending)):
            broken = [*queued[:2], ["Buffered", pending[:n], held], *queued[3:]]
            with self.subTest(pending_length=n):
                self.assertEqual(self.view(broken, ["RouteSend65"], self.observed), [])
        for n in range(len(held)):
            broken = [*queued[:2], ["Buffered", pending, held[:n]], *queued[3:]]
            with self.subTest(held_length=n):
                self.assertEqual(self.view(broken, ["RouteSend65"], self.observed), [])

    def test_same_grant_and_note_do_not_prove_a_hold_or_confirmation(self):
        # All reads use the same height. Even when an intact prefix
        # agrees, the private grant and helper have no decision yet.
        for pause, client in product(self.examples64()[1:], (A, B)):
            asked = self.after_pause64(pause, client)[1]
            won, _, phases = self.outcomes65(asked, client)
            grant = self.view(won, ["RouteStart65"], self.observed)
            helper = self.view(phases[-1], ["RouteResult65"], self.observed)
            for state in self.delivery65(phases[-1]):
                view = self.view(state, ["RouteSend65"], self.observed)
                self.assertEqual(view[-3], helper[-3])
                self.assertEqual(view[-2][:4], helper[-2][:4])
                if not view[-1][1]:
                    self.assertEqual(view[:-3], helper[:-4])
                for alternate in (grant, helper, [*view[:-2], helper[-2], view[-1]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteSend65"])
                        reply["details"][1] = alternate

                    reads = Reads(state, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        send.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteSend65"]])

    def test_wide_delivery_writers_at_exact_request_capacity(self):
        for width, resumed, state, ref in self.wide_deliveries65():
            with self.subTest(width=width, resumed=resumed, job=state[2][:1]):
                self.check_request_capacity(state, ref, "outcome65")
