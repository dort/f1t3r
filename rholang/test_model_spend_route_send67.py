"""Recover delivery 67 with eleven seals even when Buffer 69 arrived first."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send67 as send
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
from .test_model_spend_route_result67 import (DESTINATIONS, OUTCOMES, Reads as Original, Result67Fixture,
                                             evidence as outcome_evidence)
from .test_model_spend_route_send65 import requests as earlier_requests


class Reads(Original):
    model = send.MODEL


def requests(commands, ref):
    """All ten requests since the first five archived at 47."""
    return (*earlier_requests(commands[0], commands[2]), ref)


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, job, view, proof, logs,
             *, atom=None, at_step=False):
    """Check the submitted delivery separately from the tenth destination log."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:9], arrival, atom=atom, displaced=buffered)
    phase = [status, "send67", "held67", *(["owner67"] if confirmed else [])]
    expected = [["Buffered", "input69", 22070]] if buffered else [["Held", "held67", 22070]]
    if confirmed:
        expected.append(["Recorded", "owner67", 22070])
    submitted = ["held67", "input69", "query-send"] if buffered else []
    expected_job = [] if confirmed else ["Held", target[2], "send67", "held67"]
    if buffered:
        sources = [r.full[2][1] for r in requests(commands, ref)]
        rows.append(("Buffer69", *sources, atom(submitted)))
        expected_job = ["Buffered", submitted, expected_job]
    _, note, delivery, _ = head[2][1]
    item = proof["outcome67"]
    rows.extend([
        ("HelperStart67", atom(target[2]), atom(["helper", "send67", 22048]), atom([target])),
        ("Decision67", atom([target]), status, atom(phase), atom(submitted), atom(expected), atom(expected_job)),
        # Only a public delivery read supplies a live job. Step has its own peek.
        *([] if at_step else [("Job67", atom(model_flat.pack(job)))]),
        ("Receipt67", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered67", "RouteAsk68" if "local" in proof else "RouteSend67", atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt68" if at_step else "DestinationSend67", atom([target]), atom(logs[9])),
    ])
    history, writer, _, _, route, step, start_id = verdict[9:]
    return rows, ("Delivered" if logs[9] else "NoArrival", *verdict[:9], status, history, writer, route, step, start_id)


class Send67Fixture(Result67Fixture):
    model = send.MODEL
    pages = Reads
    recovery = staticmethod(send.recover)
    observed, later_at = 22070, 22100

    def helper67(self, pause, client, encoding=0):
        asked = self.after_pause66(pause, client)[1]
        _, ref, phases = self.outcomes67(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send67"]
        return helper, ref, model_body.reports("s67")[encoding], target

    def finish67(self, state, writer="local68"):
        local = self.apply(state, "agent", ["Step"], writer, 22100, "Ask")
        pause = ["Answer", ["Number", 68], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause68", 22100, "Pause")

    def wide_deliveries67(self):
        for width, inputs, resumed, ref, phases in self.wide_outcomes67():
            sender, hold, source, owner = (str(n).zfill(width) for n in range(32, 36))
            helper = phases[-1]
            offer = model_flat.pack(helper[2][1])
            held = self.apply(helper, "owner", ["Unknown", offer, sender], hold, 22070, "Held")
            pending = self.apply(held, "agent", ["Buffer", hold, "query-send"], source, 22070, "Buffered")
            confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
            for before in (held, pending):
                yield width, (inputs, resumed), before, ref
                yield width, (inputs, resumed), self.apply(before, "owner", confirm, owner, 22070, "Recorded"), ref

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 96):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i + 96]))
            self.assertEqual(counts, expected)

    def observations(self):
        previous, commands, earlier = next(self.submissions65())
        for done, client in product(self.delivery65(previous)[2:], (A, B)):
            pause = self.finish65(done)[1]
            helper, ref, answer, target = self.helper67(pause, client, int(client == B))
            handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            prefix = commands, bool(pause[2]), ref, handlers, answer, row, target
            yield helper, prefix, (*earlier, delivered)


class Send67Tests(Send67Fixture):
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
        races = replays = 0
        for _, _, _, _, (_, _, phases) in self.samples67():
            helper = phases[-1]
            target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send67"]
            initial = self.delivery67(helper)[index]
            changes = []
            if index < 2:
                holds = [initial]
                if index == 0:
                    queued = self.apply(initial, "agent", ["Buffer", "held67", "query-send"],
                                        "input69", self.later_at, "Buffered")
                    changes.append(queued)
                    holds.append(queued)
                for hold in holds:
                    confirmed = self.apply(hold, "owner", ["Confirm", "held67", [target]],
                                           "owner67", self.later_at, "Recorded")
                    changes.extend([confirmed, *self.finish67(confirmed)])
            else:
                changes.extend(self.finish67(initial))
            schedules, runs = self.replay_gaps(initial, changes, heads=(31,))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (count * 2016, 2016))

    def test_guard_the_peek_private_replay_and_all_eleven_trails(self):
        journals = ("local", "rest", "past", "journal60", "journal58", "journal56", "journal54", "journal52", "journal50", "prior")
        self.check_delivery_guards(67, 31, 37, journals)

    def test_timeouts_heads_and_fifteenth_request_capacity(self):
        for pause in self.examples66()[1:]:
            helper, ref, *_ = self.helper67(pause, B)
            states = self.delivery67(helper)
            self.check_timeouts(states[-1])
            for state in states:
                self.check_request_capacity(state, ref, "outcome67")
                self.check_heads(state, state, head=30)

    def test_rendered_receipt_replays_only_the_surviving_journal(self):
        # Evaluate the emitted selectors and replay arguments against the
        # real pre-delivery snapshot. Supply model outputs for nested reads.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(67)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 22070])

        intact = displaced = 0
        for client, pause in self.pauses66():
            asked = self.after_pause66(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes67(asked, client, encoding)
                original = self.view(won, ["RouteStart67"], 22070)
                for state in self.delivery67(phases[-1]):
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
                    result = self.view(replay, ["RouteStart67"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend67"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 31
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        trails = [*expected[3:36:4], expected[36][3], expected[39][0]]
                        self.assertEqual(trails, [["Unknown"]] * 11)
                    else:
                        self.assertEqual(expected[:37], original[:37])
        self.assertEqual((intact, displaced), (16384, 16384))

    def test_runner_only_and_no_model_or_helper_repeat(self):
        for pause in self.examples66()[1:]:
            asked = self.after_pause66(pause, B)[1]
            won, _, phases = self.outcomes67(asked, B)
            states = self.delivery67(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish67(states[2]), *self.finish67(states[3])):
                self.assertEqual(self.view(state, ["RouteSend67"], 22100), [])
            for state in states:
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend67"], "read", 22070),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 22071, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 22071, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend67"], 22069), [])
                self.assertEqual(self.view(state, ["RouteResult67"], 22070), [])
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteSend67", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_buffer69_preserves_pending_input_but_erases_resume67(self):
        _, _, pause = self.examples66()
        for client in (A, B):
            histories = []
            for writer in ("resume67", "alternate67"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 22022, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask67", 22022, "Ask")
                histories.append(self.delivery67(self.outcomes67(asked, client)[2][-1]))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1], self.walk(right)[1]
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(a[key]["request_body"], b[key]["request_body"])
                if index in (0, 2):
                    writers = [p["outcome67"]["buffer"][1][4][1] for p in (a, b)]
                    self.assertEqual(writers, ["resume67", "alternate67"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["outcome67"]["pending_input"], ["held67", "input69", "query-send"])
                    self.assertEqual(a["outcome67"]["buffer"], ["Unknown"])

    def test_first_hold_survives_four_consecutive_writes_and_reused_reply_storage(self):
        for pause, client, encoding in product(self.examples66()[1:], (A, B), (0, 1)):
            helper, _, _, target = self.helper67(pause, client, encoding)
            held = self.delivery67(helper)[0]
            queued = self.apply(held, "agent", ["Buffer", "held67", "query-send"], "input69", 22100, "Buffered")
            confirmed = self.apply(queued, "owner", ["Confirm", "held67", [target]], "owner67", 22100, "Recorded")
            local, paused = self.finish67(confirmed)
            original, expected = self.walk(held, at=22073)
            for gap in (1, 2, 3, 18):
                reads = Reads(held, 22073)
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
                self.assertEqual(proof["outcome67"], expected["outcome67"])
                self.assertEqual(proof["rest66"], expected["rest66"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_incomplete_buffered_job_cannot_supply_delivery_evidence(self):
        _, _, pause = self.examples66()
        queued = self.delivery67(self.helper67(pause, B)[0])[1]
        _, pending, held = queued[2]
        # The Rholang readDelivery pattern requires both inner lists
        # in full before the receipt can use their shared hold ID.
        for n in range(len(pending)):
            broken = [*queued[:2], ["Buffered", pending[:n], held], *queued[3:]]
            with self.subTest(pending_length=n):
                self.assertEqual(self.view(broken, ["RouteSend67"], self.observed), [])
        for n in range(len(held)):
            broken = [*queued[:2], ["Buffered", pending, held[:n]], *queued[3:]]
            with self.subTest(held_length=n):
                self.assertEqual(self.view(broken, ["RouteSend67"], self.observed), [])

    def test_same_grant_and_note_do_not_prove_a_hold_or_confirmation(self):
        # All reads use the same height. Even when an intact prefix
        # agrees, the private grant and helper have no decision yet.
        for pause, client in product(self.examples66()[1:], (A, B)):
            asked = self.after_pause66(pause, client)[1]
            won, _, phases = self.outcomes67(asked, client)
            grant = self.view(won, ["RouteStart67"], self.observed)
            helper = self.view(phases[-1], ["RouteResult67"], self.observed)
            for state in self.delivery67(phases[-1]):
                view = self.view(state, ["RouteSend67"], self.observed)
                self.assertEqual(view[-3], helper[-3])
                self.assertEqual(view[-2][:4], helper[-2][:4])
                if not view[-1][1]:
                    self.assertEqual(view[:-3], helper[:-4])
                for alternate in (grant, helper, [*view[:-2], helper[-2], view[-1]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteSend67"])
                        reply["details"][1] = alternate

                    reads = Reads(state, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        send.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteSend67"]])

    def test_wide_delivery_writers_at_exact_request_capacity(self):
        for width, resumed, state, ref in self.wide_deliveries67():
            with self.subTest(width=width, resumed=resumed, job=state[2][:1]):
                self.check_request_capacity(state, ref, "outcome67")

    def test_tenth_log_is_independent_of_owner_and_nine_earlier_destinations(self):
        cases = []
        names = [*DESTINATIONS, "DestinationSend67"]
        for path, (helper, prefix, full) in enumerate(self.observations()):
            for index, state in enumerate(self.delivery67(helper)):
                reads, proof = self.walk(state)
                args = (*prefix, index >= 2, bool(index % 2), state[2], reads.views[0])

                def make(logs):
                    return evidence(*args, proof, logs)

                blank = ([],) * 10
                cuts = self.destination_logs(make, make(full), full, blank, names, challenge=False)
                for mask, (facts, verdict) in enumerate(cuts):
                    # Distribute all 1,024 masks without consulting bit 0 (send67).
                    if (((mask >> 1) ^ (mask >> 5) ^ (mask >> 9)) & 15) == path * 4 + index:
                        cases.append((facts, verdict))
                rows, _ = make(blank)
                for name in names:
                    cases.append(([r for r in rows if r[0] != name], None))
                cases.append((make((*full[:-1], full[-2]))[0], None))
                cases.append((make((*full[:-1], full[-1] * 2))[0], None))
                for field in ("command", "offer", "relay"):
                    changed = dict(proof, outcome67={**proof["outcome67"], field: []})
                    cases.append((evidence(*args, changed, blank)[0], None))
                earlier = dict(proof["outcome65"], pending_input=[])
                for changed in (dict(proof, grant={}), dict(proof, outcome65=earlier)):
                    cases.append((evidence(*args, changed, blank)[0], None))

        self.assertEqual(len({v[:10] for _, v in cases if v}), 1024)
        self.check_sample(cases, dict(Delivered=512, NoArrival=512, withheld=16 * 17))

    def test_missing_records_and_inconsistent_live_delivery(self):
        _, _, pause = self.examples66()
        held, queued, done, recorded = states = self.delivery67(self.helper67(pause, B)[0])
        extra = [(8, (f"note{n}", f"send{n}")) for n in (59, 61, 63, 65)]
        for n in range(27, 32):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        self.check_missing_records(["RouteSend67"], *states, extra=extra)
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note67", "send67"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteSend67"], "read", 22070))
        for state in states:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 30), ((4, 0), 32), ((4, 1, 0), "ask65"),
                ((4, 2, "s67"), ["Released"]), ((4, 2, "Send"), ["helper", "send65", 21948]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s65"),
                ((5, 31, 1, 0), "ask51"), ((5, "routes", 31, 6), 22026),
                *(((5, "sends", p, 1), []) for p in range(20, 31)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend67"], 22070), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 22047), (held, (7, 1, 4, 2), 22023),
            (queued, (2, 1, 1), "other"), (queued, (2, 2, 2), "send65"), (queued, (2, 2, 3), "held65"),
            (queued, (2, 2), []), (recorded, (2, 2), held[2]), (recorded, (2, 1, 1), "other"),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 22047), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 22069), (done, (7, 1, 5, 1), "ask65"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 22069), (recorded, (7,), queued[7]),
            *((s, (8, ("note67", "send67")), s[8]["note65", "send65"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend67"], 22070), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, _, pause = self.examples66()
        held, queued, done, recorded = self.delivery67(self.helper67(pause, B)[0])
        lost = [(39, 0)]
        for offset in range(0, 36, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        lost.extend([(36, 2, 1), (36, 2, 2), (36, 3)])
        for state, path, value in (
            (held, (37, 4, 2), "East1"), (held, (38, 4, 1), "other"), (held, (38, 4, 2), "other"),
            (held, (38, 4), ["Started", "send67"]), (held, (38, 1), 30), (held, (38, 0), 22069),
            (held, (39, 0), []), (held, (39, 0, 1, 4, 1), "held67"), (held, (39, 2, 0, 2), 22047),
            (held, (39, 2, 0, 2), True), (done, (39, 0, 1, 4, 1), "owner67"), (done, (38, 4, 3), "other"),
            (done, (0, 1, 2), 31), (done, (1, 1, 2), 29), (done, (2, 2, 2, 1), "owner67"),
            (done, (39, 2, 1, 2), 22069), (done, (39, 2, 1, 2), 22071), (done, (39, 2, 1, 1), "other"),
            (queued, (39, 0), held[7]), (queued, (39, 1), []), (queued, (39, 1, 1), "other"),
            (queued, (39, 2, 0, 1), "other"), (queued, (39, 1, 0), "other"),
            (recorded, (38, 2, 1, 2, 2), 22047), (recorded, (39, 2, 1, 2), 22069),
            (recorded, (39, 2, 0, 2), 22071), (recorded, (39, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
            *((queued, (i, 0), ["Number", 46]) for i in range(2, 36, 4)),
            (queued, (36, 2, 0), ["Number", 50]),
        ):
            def edit(command, reply):
                if command == ["RouteSend67"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note55", "ask57", "note59", "ask59", "pause60",
                       "note61", "ask61", "pause62", "note63", "ask63", "pause64", "note65", "ask65", "pause66", "ask67",
                       "note67", "send67", "held67", "owner67", "peek-22071", "peek-22091"):
            def collide(command, reply):
                if command == ["RouteSend67"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_first_read_after_step68_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses66():
            helper = self.helper67(pause, client)[0]
            for state in self.delivery67(helper)[2:]:
                delivery = self.view(state, ["RouteSend67"], 22100)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local68", "alternate68"):
                    local, paused = self.finish67(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend67"], 22100), [])
                    self.assertEqual(self.view(local, ["RouteAsk66"], 22100), [])
                    short = self.view(local, ["RouteLocal"], 22100)
                    self.assertEqual(short[:2], delivery[37:39])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 68], job, [*events, ["Ask", writer, 22100]]], source])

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
                                            ["AskModel", ["Number", 68], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 22100, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend67"], 22100), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 22100), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend67"], 22100), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (16384, 4, 2048))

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

        def scenarios(previous, args, logs, client, encoding, seen):
            nonlocal mutations
            # As in the outcome comparison, rotate the winners at 57 to
            # 63 while varying the last two grants independently.
            if (args[0][0][0][2].client, args[0][0][2].client, args[0][2].client, args[2].client) != (
                    client, client53, client55, B if client == A else A):
                return
            for pause, prior, records in self.histories67(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.delivery_cases(pause, prior, records, current, encoding, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Each pair of encodings projects to one fact list after comparing bytes.
            self.assertEqual(counts, dict(Delivered=180_224, NoArrival=180_224,
                                          withheld=mutations + 55 * 52 + 352 * 2 + 176))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: v[:11], verify)
        cuts = product(*[("Delivered", "NoArrival")] * 10, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(cuts, 352))
        # Twelve earlier journals or Buffer 69, two winners and two phases.
        self.assertEqual(layouts, 52)
        self.assertEqual(withheld, mutations + 55 * layouts + 704 * 2 + 352)

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper67(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult67"], 22070)
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery67(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend67"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 31, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 22070)
            self.assertEqual(view[37:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [22070, 30, 31, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[-3], original[-2][:4]))
            rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "rest66")
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome67":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome67"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 31, 31, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held67", "input69", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for n, key in enumerate(rests):
                    number = 48 + 2 * n
                    self.assertEqual(proof[key], dict(observed=22070, number=number, pause=f"pause{number}",
                                                      job=["Unknown"], events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:37], original[:37])
                self.assertEqual(item["buffer"], original[-1])

            reference = (commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered,
                         state[2], view, proof)
            complete = evidence(*reference, full)
            rows, action = complete
            self.assertEqual((len(action), action[11][0], len(action[11])), (16, "History66", 52))
            layout = tuple(r[0] for r in rows), client, confirmed
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=22070)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(lambda logs: evidence(*reference, logs), complete, full, blank,
                                         [*DESTINATIONS, "DestinationSend67"], challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler67", destination) else r for r in rows], None, False
            if buffered:
                mixed = [*original[:37], saved, head, [original[-1], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None, False

    def test_one_worker_amid_old_and_new_delivery_evidence(self):
        # The helper and prior requests agree. Even the pending input
        # can remain identical across confirmation. Use one atom table.
        cases = []
        for helper, prefix, full in self.observations():
            states = self.delivery67(helper)
            observations = [self.walk(state) for state in states]
            atom = atoms()
            for last in ([], full[-1]):
                logs = (*full[:-1], last)

                def snapshot(i):
                    reads, proof = observations[i]
                    return evidence(*prefix, i >= 2, bool(i % 2), states[i][2], reads.views[0], proof, logs, atom=atom)

                views = [snapshot(i) for i in range(4)]
                for i, (rows, verdict) in enumerate(views):
                    for other in (i ^ 2, i ^ 1):
                        stale = views[other][0]
                        joined = rows + [r for r in stale if r[0] not in ("OutcomeOnly67", "Recovered67")]
                        cases.append((joined, verdict))
                        for name in ("OutcomeOnly67", "Recovered67"):
                            cases.append(([r for r in joined if r[0] != name], None))
                        # The live job must be the one the submission explains.
                        wrong = [r for r in rows if r[0] != "Job67"] + [r for r in stale if r[0] == "Job67"]
                        cases.append((wrong, None))
        self.check_sample(cases, dict(Delivered=32, NoArrival=32, withheld=192))

    def test_original_submissions_expose_substitutions_hidden_by_fifteen_requests(self):
        cases = []
        for helper, prefix, full in self.observations():
            offer = prefix[-1][2]
            for i, state in enumerate(self.delivery67(helper)):
                confirmed, buffered = i >= 2, bool(i % 2)
                args = *prefix, confirmed, buffered
                reads, proof = self.walk(state)
                view = reads.views[0]
                cases.append(evidence(*args, state[2], view, proof, full))
                # Substitute one writer or height consistently throughout
                # the state while retaining the original signed inputs.
                originals = {"held67": "alternate"}
                if confirmed:
                    originals["owner67"] = "alternate"
                if buffered:
                    originals["input69"] = "local66"  # the old writer was displaced
                for field, value in [*originals.items(), ("time", 22069)]:
                    hold = value if field == "held67" else "held67"
                    owner = value if field == "owner67" else "owner67"
                    source = value if field == "input69" else "input69"
                    at = value if field == "time" else 22070
                    altered = self.apply(helper, "owner", ["Unknown", offer, "send67"], hold, at, "Held")
                    if buffered:
                        altered = self.apply(altered, "agent", ["Buffer", hold, "query-send"], source, at, "Buffered")
                    if confirmed:
                        altered = self.apply(altered, "owner", ["Confirm", hold, [prefix[-1]]], owner, at, "Recorded")
                    moved, other = self.walk(altered)
                    self.assertNotEqual(other["outcome67"], proof["outcome67"])
                    for name in (*KEYS, *OUTCOMES):
                        self.assertEqual(other[name]["request_body"], proof[name]["request_body"])
                    cases.append((evidence(*args, altered[2], moved.views[0], other, full)[0], None))

                if buffered:
                    # Restore the whole earlier history to both reads. The
                    # current pending input should force displacement anyway.
                    old_reads, old = self.walk(self.delivery67(helper)[i - 1])
                    prior = old_reads.views[0]
                    mixed = [*prior[:-3], *view[-3:-1], [prior[-1][0], *view[-1][1:]]]
                    invented = dict(old, outcome67=dict(proof["outcome67"], buffer=prior[-1][0]))
                    cases.append((evidence(*args, state[2], mixed, invented, full)[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=56))
