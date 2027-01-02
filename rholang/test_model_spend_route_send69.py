"""Recover delivery 69 with twelve seals even when Buffer 71 arrived first."""
from collections import Counter
from copy import deepcopy
from itertools import product

from experiments.gslt.check_route_actions import check_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_send69 as send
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
from .test_model_spend_route_result69 import (DESTINATIONS, OUTCOMES, Reads as Original, Result69Fixture,
                                             evidence as outcome_evidence)
from .test_model_spend_route_send67 import requests as earlier_requests


class Reads(Original):
    model = send.MODEL


def requests(commands, ref):
    """All eleven requests since the first five archived at 47."""
    return (*earlier_requests(commands[0], commands[2]), ref)


def evidence(commands, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, job, view, proof, logs,
             *, atom=None, confirmed_at=22170, at_step=False):
    """Check the submitted delivery separately from the eleventh destination log."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, verdict = outcome_evidence(commands, resumed, ref, handlers, answer, status, snapshot, proof,
                                     logs[:10], arrival, atom=atom, displaced=buffered)
    phase = [status, "send69", "held69", *(["owner69"] if confirmed else [])]
    expected = [["Buffered", "input71", 22170]] if buffered else [["Held", "held69", 22170]]
    if confirmed:
        expected.append(["Recorded", "owner69", confirmed_at])
    submitted = ["held69", "input71", "query-send"] if buffered else []
    expected_job = [] if confirmed else ["Held", target[2], "send69", "held69"]
    if buffered:
        sources = [r.full[2][1] for r in requests(commands, ref)]
        rows.append(("Buffer71", *sources, atom(submitted)))
        expected_job = ["Buffered", submitted, expected_job]
    _, note, delivery, _ = head[2][1]
    item = proof["outcome69"]
    rows.extend([
        ("HelperStart69", atom(target[2]), atom(["helper", "send69", 22148]), atom([target])),
        ("Decision69", atom([target]), status, atom(phase), atom(submitted), atom(expected), atom(expected_job)),
        # Only a public delivery read supplies a live job. Step has its own peek.
        *([] if at_step else [("Job69", str(head[0]), atom(model_flat.pack(job)))]),
        ("Receipt69", str(head[0]), atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("RecoveredAt70" if "local" in proof else "Recovered69", str(item["observed"]), atom(item["delivery_status"]),
         atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt70" if at_step else "DestinationSend69", atom([target]), atom(logs[10])),
    ])
    # Keep the preceding ten destinations, the whole Pause 68 history
    # and the input writer. Replace just the live outcome marker.
    *history, _, _, route, step, start_id = verdict[10:]
    return rows, ("Delivered" if logs[10] else "NoArrival", *verdict[:10], status, *history, route, step, start_id)


class Send69Fixture(Result69Fixture):
    model = send.MODEL
    pages = Reads
    recovery = staticmethod(send.recover)
    observed, later_at = 22170, 22200

    def helper69(self, pause, client, encoding=0):
        asked = self.after_pause68(pause, client)[1]
        _, ref, phases = self.outcomes69(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send69"]
        return helper, ref, model_body.reports("s69")[encoding], target

    def finish69(self, state, writer="local70"):
        local = self.apply(state, "agent", ["Step"], writer, 22200, "Ask")
        pause = ["Answer", ["Number", 70], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause70", 22200, "Pause")

    def wide_deliveries69(self):
        for width, inputs, resumed, ref, phases in self.wide_outcomes69():
            sender, hold, source, owner = (str(n).zfill(width) for n in range(44, 48))
            helper = phases[-1]
            offer = model_flat.pack(helper[2][1])
            held = self.apply(helper, "owner", ["Unknown", offer, sender], hold, 22170, "Held")
            pending = self.apply(held, "agent", ["Buffer", hold, "query-send"], source, 22170, "Buffered")
            confirm = ["Confirm", hold, [["Accepted", RUN, offer, sender]]]
            for before in (held, pending):
                yield width, (inputs, resumed), before, ref
                yield width, (inputs, resumed), self.apply(before, "owner", confirm, owner, 22170, "Recorded"), ref

    def observations(self):
        previous, commands, earlier = next(self.submissions67())
        for done, client in product(self.delivery67(previous)[2:], (A, B)):
            pause = self.finish67(done)[1]
            helper, ref, answer, target = self.helper69(pause, client, int(client == B))
            handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            prefix = commands, bool(pause[2]), ref, handlers, answer, row, target
            yield helper, prefix, (*earlier, delivered)


class Send69Tests(Send69Fixture):
    def test_held_through_buffer_confirmation_step_and_pause(self):
        self.check_gaps(0, 7)

    def test_pending_through_confirmation_step_and_pause(self):
        self.check_gaps(1, 3)

    def test_confirmed_through_step_and_pause(self):
        self.check_gaps(2, 2)

    def test_recorded_with_pending_input_through_step_and_pause(self):
        self.check_gaps(3, 2)

    def check_gaps(self, index, count):
        # Keep one example per surviving journal. Vary the final
        # client and response independently of the earlier winners.
        races = replays = 0
        layouts = {}
        for _, pause in self.pauses68():
            layouts.setdefault((bool(pause[2]), pause[7][0][1]), pause)
        self.assertEqual(len(layouts), 13)
        for pause, client, encoding in product(layouts.values(), (A, B), (0, 1)):
            asked = self.after_pause68(pause, client)[1]
            _, _, phases = self.outcomes69(asked, client, encoding)
            helper = phases[-1]
            target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send69"]
            initial = self.delivery69(helper)[index]
            changes = []
            if index < 2:
                holds = [initial]
                if index == 0:
                    queued = self.apply(initial, "agent", ["Buffer", "held69", "query-send"],
                                        "input71", self.later_at, "Buffered")
                    changes.append(queued)
                    holds.append(queued)
                for hold in holds:
                    confirmed = self.apply(hold, "owner", ["Confirm", "held69", [target]],
                                           "owner69", self.later_at, "Recorded")
                    changes.extend([confirmed, *self.finish69(confirmed)])
            else:
                changes.extend(self.finish69(initial))
            schedules, runs = self.replay_gaps(initial, changes, heads=(32,))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (count * 1092, 1092))

    def test_guard_the_peek_private_replay_and_all_twelve_trails(self):
        journals = ("local", "rest", "past", "journal62", "journal60", "journal58",
                    "journal56", "journal54", "journal52", "journal50", "prior")
        self.check_delivery_guards(69, 32, 41, journals)

    def test_timeouts_heads_and_sixteenth_request_capacity(self):
        for pause in self.examples68()[1:]:
            helper, ref, *_ = self.helper69(pause, B)
            states = self.delivery69(helper)
            self.check_timeouts(states[-1])
            for state in states:
                self.check_request_capacity(state, ref, "outcome69")
                self.check_heads(state, state, head=31)

    def test_rendered_receipt_replays_only_the_surviving_journal(self):
        # Evaluate the emitted selectors and replay arguments against the
        # real pre-delivery snapshot. Supply model outputs for nested reads.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(69)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 22170])

        intact = displaced = 0
        for client, pause in self.pauses68():
            asked = self.after_pause68(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes69(asked, client, encoding)
                original = self.view(won, ["RouteStart69"], 22170)
                for state in self.delivery69(phases[-1]):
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
                    result = self.view(replay, ["RouteStart69"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend69"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 32
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        trails = [*expected[3:40:4], expected[40][3], expected[43][0]]
                        self.assertEqual(trails, [["Unknown"]] * 12)
                    else:
                        self.assertEqual(expected[:41], original[:41])
        self.assertEqual((intact, displaced), (768, 768))

    def test_runner_only_and_no_model_or_helper_repeat(self):
        for pause in self.examples68()[1:]:
            asked = self.after_pause68(pause, B)[1]
            won, _, phases = self.outcomes69(asked, B)
            states = self.delivery69(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish69(states[2]), *self.finish69(states[3])):
                self.assertEqual(self.view(state, ["RouteSend69"], 22200), [])
            for state in states:
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend69"], "read", 22170),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 22171, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 22171, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend69"], 22169), [])
                self.assertEqual(self.view(state, ["RouteResult69"], 22170), [])
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteSend69", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_buffer71_preserves_pending_input_but_erases_resume69(self):
        _, _, pause = self.examples68()
        for client in (A, B):
            histories = []
            for writer in ("resume69", "alternate69"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 22122, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask69", 22122, "Ask")
                histories.append(self.delivery69(self.outcomes69(asked, client)[2][-1]))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1], self.walk(right)[1]
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(a[key]["request_body"], b[key]["request_body"])
                if index in (0, 2):
                    writers = [p["outcome69"]["buffer"][1][4][1] for p in (a, b)]
                    self.assertEqual(writers, ["resume69", "alternate69"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["outcome69"]["pending_input"], ["held69", "input71", "query-send"])
                    self.assertEqual(a["outcome69"]["buffer"], ["Unknown"])

    def test_first_hold_survives_four_consecutive_writes_and_reused_reply_storage(self):
        for pause, client, encoding in product(self.examples68()[1:], (A, B), (0, 1)):
            helper, _, _, target = self.helper69(pause, client, encoding)
            held = self.delivery69(helper)[0]
            queued = self.apply(held, "agent", ["Buffer", "held69", "query-send"], "input71", 22200, "Buffered")
            confirmed = self.apply(queued, "owner", ["Confirm", "held69", [target]], "owner69", 22200, "Recorded")
            local, paused = self.finish69(confirmed)
            original, expected = self.walk(held, at=22173)
            for gap in (1, 2, 3, 18):
                reads = Reads(held, 22173)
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
                self.assertEqual(proof["outcome69"], expected["outcome69"])
                self.assertEqual(proof["rest68"], expected["rest68"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_incomplete_buffered_job_cannot_supply_delivery_evidence(self):
        _, _, pause = self.examples68()
        queued = self.delivery69(self.helper69(pause, B)[0])[1]
        _, pending, held = queued[2]
        # The Rholang readDelivery pattern requires both inner lists
        # in full before the receipt can use their shared hold ID.
        for n in range(len(pending)):
            broken = [*queued[:2], ["Buffered", pending[:n], held], *queued[3:]]
            with self.subTest(pending_length=n):
                self.assertEqual(self.view(broken, ["RouteSend69"], self.observed), [])
        for n in range(len(held)):
            broken = [*queued[:2], ["Buffered", pending, held[:n]], *queued[3:]]
            with self.subTest(held_length=n):
                self.assertEqual(self.view(broken, ["RouteSend69"], self.observed), [])

    def test_same_grant_and_note_do_not_prove_a_hold_or_confirmation(self):
        # All reads use the same height. Even when an intact prefix
        # agrees, the private grant and helper have no decision yet.
        for pause, client in product(self.examples68()[1:], (A, B)):
            asked = self.after_pause68(pause, client)[1]
            won, _, phases = self.outcomes69(asked, client)
            grant = self.view(won, ["RouteStart69"], self.observed)
            helper = self.view(phases[-1], ["RouteResult69"], self.observed)
            for state in self.delivery69(phases[-1]):
                view = self.view(state, ["RouteSend69"], self.observed)
                self.assertEqual(view[-3], helper[-3])
                self.assertEqual(view[-2][:4], helper[-2][:4])
                if not view[-1][1]:
                    self.assertEqual(view[:-3], helper[:-4])
                for alternate in (grant, helper, [*view[:-2], helper[-2], view[-1]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteSend69"])
                        reply["details"][1] = alternate

                    reads = Reads(state, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        send.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteSend69"]])

    def test_wide_delivery_writers_at_exact_request_capacity(self):
        for width, resumed, state, ref in self.wide_deliveries69():
            with self.subTest(width=width, resumed=resumed, job=state[2][:1]):
                self.check_request_capacity(state, ref, "outcome69")

    def test_eleventh_log_is_independent_of_owner_and_ten_earlier_destinations(self):
        cases = []
        names = [*DESTINATIONS, "DestinationSend69"]
        for path, (helper, prefix, full) in enumerate(self.observations()):
            for index, state in enumerate(self.delivery69(helper)):
                reads, proof = self.walk(state)
                args = (*prefix, index >= 2, bool(index % 2), state[2], reads.views[0])

                def make(logs):
                    return evidence(*args, proof, logs)

                blank = ([],) * 11
                cuts = self.destination_logs(make, make(full), full, blank, names, challenge=False)
                for mask, (facts, verdict) in enumerate(cuts):
                    # Distribute all 2,048 masks without consulting bit 0 (send69).
                    if (((mask >> 1) ^ (mask >> 5) ^ (mask >> 9)) & 15) == path * 4 + index:
                        cases.append((facts, verdict))
                rows, _ = make(blank)
                for name in names:
                    cases.append(([r for r in rows if r[0] != name], None))
                cases.append((make((*full[:-1], full[-2]))[0], None))
                cases.append((make((*full[:-1], full[-1] * 2))[0], None))
                for field in ("command", "offer", "relay"):
                    changed = dict(proof, outcome69={**proof["outcome69"], field: []})
                    cases.append((evidence(*args, changed, blank)[0], None))
                earlier = dict(proof["outcome67"], pending_input=[])
                for changed in (dict(proof, grant={}), dict(proof, outcome67=earlier)):
                    cases.append((evidence(*args, changed, blank)[0], None))

        self.assertEqual(len({v[:11] for _, v in cases if v}), 2048)
        self.check_sample(cases, dict(Delivered=1024, NoArrival=1024, withheld=16 * 18))

    def test_missing_records_and_inconsistent_live_delivery(self):
        _, _, pause = self.examples68()
        held, queued, done, recorded = states = self.delivery69(self.helper69(pause, B)[0])
        extra = [(8, (f"note{n}", f"send{n}")) for n in range(59, 69, 2)]
        for n in range(27, 33):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        self.check_missing_records(["RouteSend69"], *states, extra=extra)
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note69", "send69"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteSend69"], "read", 22170))
        for state in states:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 31), ((4, 0), 33), ((4, 1, 0), "ask67"),
                ((4, 2, "s69"), ["Released"]), ((4, 2, "Send"), ["helper", "send67", 22048]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s67"),
                ((5, 32, 1, 0), "ask51"), ((5, "routes", 32, 6), 22126),
                *(((5, "sends", p, 1), []) for p in range(20, 32)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend69"], 22170), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 22147), (held, (7, 1, 4, 2), 22123),
            (queued, (2, 1, 1), "other"), (queued, (2, 2, 2), "send67"), (queued, (2, 2, 3), "held67"),
            (queued, (2, 2), []), (recorded, (2, 2), held[2]), (recorded, (2, 1, 1), "other"),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 22147), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 22169), (done, (7, 1, 5, 1), "ask67"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 22169), (recorded, (7,), queued[7]),
            *((s, (8, ("note69", "send69")), s[8]["note67", "send67"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend69"], 22170), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, _, pause = self.examples68()
        held, queued, done, recorded = self.delivery69(self.helper69(pause, B)[0])
        lost = [(43, 0)]
        for offset in range(0, 40, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        lost.extend([(40, 2, 1), (40, 2, 2), (40, 3)])
        for state, path, value in (
            (held, (41, 4, 2), "East1"), (held, (42, 4, 1), "other"), (held, (42, 4, 2), "other"),
            (held, (42, 4), ["Started", "send69"]), (held, (42, 1), 31), (held, (42, 0), 22169),
            (held, (43, 0), []), (held, (43, 0, 1, 4, 1), "held69"), (held, (43, 2, 0, 2), 22147),
            (held, (43, 2, 0, 2), True), (done, (43, 0, 1, 4, 1), "owner69"), (done, (42, 4, 3), "other"),
            (done, (0, 1, 2), 32), (done, (1, 1, 2), 30), (done, (2, 2, 2, 1), "owner69"),
            (done, (43, 2, 1, 2), 22169), (done, (43, 2, 1, 2), 22171), (done, (43, 2, 1, 1), "other"),
            (queued, (43, 0), held[7]), (queued, (43, 1), []), (queued, (43, 1, 1), "other"),
            (queued, (43, 2, 0, 1), "other"), (queued, (43, 1, 0), "other"),
            (recorded, (42, 2, 1, 2, 2), 22147), (recorded, (43, 2, 1, 2), 22169),
            (recorded, (43, 2, 0, 2), 22171), (recorded, (43, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
            *((queued, (i, 0), ["Number", 46]) for i in range(2, 40, 4)),
            (queued, (40, 2, 0), ["Number", 50]),
        ):
            def edit(command, reply):
                if command == ["RouteSend69"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note55", "ask57", "note59", "ask59", "pause60",
                       "note61", "ask61", "pause62", "note63", "ask63", "pause64", "note65", "ask65", "pause66",
                       "note67", "ask67", "pause68", "ask69",
                       "note69", "send69", "held69", "owner69", "peek-22171", "peek-22191"):
            def collide(command, reply):
                if command == ["RouteSend69"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_first_read_after_step70_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses68():
            helper = self.helper69(pause, client)[0]
            for state in self.delivery69(helper)[2:]:
                delivery = self.view(state, ["RouteSend69"], 22200)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local70", "alternate70"):
                    local, paused = self.finish69(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend69"], 22200), [])
                    self.assertEqual(self.view(local, ["RouteAsk68"], 22200), [])
                    short = self.view(local, ["RouteLocal"], 22200)
                    self.assertEqual(short[:2], delivery[41:43])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 70], job, [*events, ["Ask", writer, 22200]]], source])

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
                                            ["AskModel", ["Number", 70], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 22200, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend69"], 22200), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 22200), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend69"], 22200), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (768, 16, 96))

    def test_each_journal_east_then_east(self):
        self.check_journals(A, A)

    def test_each_journal_west_then_west(self):
        self.check_journals(B, B)

    def test_each_journal_east_then_west(self):
        self.check_journals(A, B)

    def test_each_journal_west_then_east(self):
        self.check_journals(B, A)

    def check_journals(self, first, second):
        seen, counts = set(), Counter()
        edits = 0

        def cases():
            nonlocal edits
            for pause, commands, logs, encoding in self.journal_examples(first, second):
                for client in (A, B):
                    for rows, action, challenge in self.delivery_cases(pause, commands, logs, client, encoding, seen):
                        if challenge:
                            edits += sum(map(len, rows))
                        counts[action[0] if action else "withheld"] += 1
                        yield rows, action

        check_actions(cases())
        # Thirteen old journals and one new Buffer, both winners and phases.
        self.assertEqual(len(seen), 14 * 2 * 2)
        complete = 13 * 2 * 2 * 4 * 2048
        self.assertEqual(counts, dict(Delivered=complete // 2, NoArrival=complete // 2,
                                      withheld=edits + 66 * len(seen) + 52 * 10))

    def delivery_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper69(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult69"], 22170)
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2),
                                                 self.delivery69(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend69"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 32, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 22170)
            self.assertEqual(view[41:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [22170, 31, 32, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[-3], original[-2][:4]))
            rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60",
                     "rest62", "rest64", "rest66", "rest68")
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                if key != "outcome69":
                    self.assertNotIn("pending_input", item)
            item = proof["outcome69"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 32, 32, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held69", "input71", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", *OUTCOMES):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for n, key in enumerate(rests):
                    number = 48 + 2 * n
                    self.assertEqual(proof[key], dict(observed=22170, number=number, pause=f"pause{number}",
                                                      job=["Unknown"], events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:41], original[:41])
                self.assertEqual(item["buffer"], original[-1])

            reference = (commands, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered,
                         state[2], view, proof)
            complete = evidence(*reference, full)
            rows, action = complete
            self.assertEqual((len(action), action[12][0], len(action[12])), (24, "History66", 52))
            layout = tuple(r[0] for r in rows), client, confirmed
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=22170)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(lambda logs: evidence(*reference, logs), complete, full, blank,
                                         [*DESTINATIONS, "DestinationSend69"], challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            for destination in handlers:
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler69", destination) else r for r in rows], None, False
            if buffered:
                mixed = [*original[:41], saved, head, [original[-1], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None, False

    def test_one_worker_amid_old_and_new_delivery_evidence(self):
        # The helper and prior requests agree. Even the pending input
        # can remain identical across confirmation. Use one atom table.
        cases = []
        for helper, prefix, full in self.observations():
            states = self.delivery69(helper)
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
                        joined = rows + [r for r in stale if r[0] not in ("OutcomeOnly69", "Recovered69")]
                        cases.append((joined, verdict))
                        for name in ("OutcomeOnly69", "Recovered69"):
                            cases.append(([r for r in joined if r[0] != name], None))
                        # Neither the live job nor the worker's delivery
                        # evidence can come from the other observation.
                        for name in ("Job69", "Recovered69"):
                            wrong = [r for r in rows if r[0] != name] + [r for r in stale if r[0] == name]
                            cases.append((wrong, None))
        self.check_sample(cases, dict(Delivered=32, NoArrival=32, withheld=256))

    def test_original_submissions_expose_substitutions_hidden_by_sixteen_requests(self):
        cases = []
        for helper, prefix, full in self.observations():
            offer = prefix[-1][2]
            for i, state in enumerate(self.delivery69(helper)):
                confirmed, buffered = i >= 2, bool(i % 2)
                args = *prefix, confirmed, buffered
                reads, proof = self.walk(state)
                view = reads.views[0]
                cases.append(evidence(*args, state[2], view, proof, full))
                # Substitute one writer or height consistently throughout
                # the state while retaining the original signed inputs.
                originals = {"held69": "alternate"}
                if confirmed:
                    originals["owner69"] = "alternate"
                if buffered:
                    originals["input71"] = "local68"  # the old writer was displaced
                for field, value in [*originals.items(), ("time", 22169)]:
                    hold = value if field == "held69" else "held69"
                    owner = value if field == "owner69" else "owner69"
                    source = value if field == "input71" else "input71"
                    at = value if field == "time" else 22170
                    altered = self.apply(helper, "owner", ["Unknown", offer, "send69"], hold, at, "Held")
                    if buffered:
                        altered = self.apply(altered, "agent", ["Buffer", hold, "query-send"], source, at, "Buffered")
                    if confirmed:
                        altered = self.apply(altered, "owner", ["Confirm", hold, [prefix[-1]]], owner, at, "Recorded")
                    moved, other = self.walk(altered)
                    self.assertNotEqual(other["outcome69"], proof["outcome69"])
                    for name in (*KEYS, *OUTCOMES):
                        self.assertEqual(other[name]["request_body"], proof[name]["request_body"])
                    cases.append((evidence(*args, altered[2], moved.views[0], other, full)[0], None))

                if buffered:
                    # Restore the whole earlier history to both reads. The
                    # current pending input should force displacement anyway.
                    old_reads, old = self.walk(self.delivery69(helper)[i - 1])
                    prior = old_reads.views[0]
                    mixed = [*prior[:-3], *view[-3:-1], [prior[-1][0], *view[-1][1:]]]
                    invented = dict(old, outcome69=dict(proof["outcome69"], buffer=prior[-1][0]))
                    cases.append((evidence(*args, state[2], mixed, invented, full)[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=56))

    def test_two_read_heights_with_identical_writers_and_jobs(self):
        # Even all six later rows together must not explain the
        # earlier Pause. There is just one joint observation.
        cases = []
        names = ("Head69", "Rebuilt69", "OutcomeOnly69", "Receipt69", "Job69", "Recovered69")
        for helper, prefix, logs in self.observations():
            for i, state in enumerate(self.delivery69(helper)):
                atom = atoms()

                def observe(at):
                    reads, proof = self.walk(state, at=at)
                    return evidence(*prefix, i >= 2, bool(i % 2), state[2], reads.views[0], proof, logs, atom=atom)

                rows, action = observe(22170)
                later, same = observe(22171)
                self.assertEqual(action, same)
                cases.extend(((rows, action), (later, action)))
                fresh = {r[0]: r for r in later if r[0] in names}
                self.assertEqual(set(fresh), set(names))
                for row in rows:
                    if row[0] in names:
                        self.assertEqual(fresh[row[0]], (row[0], "22171", *row[2:]))
                for mask in range(1, 1 << len(names)):
                    changed = {name for bit, name in enumerate(names) if mask & (1 << bit)}
                    cases.append(([fresh[r[0]] if r[0] in changed else r for r in rows], None))
        self.check_sample(cases, dict(Delivered=32, withheld=16 * 63))

    def test_same_phase_and_pending_input_do_not_identify_the_confirmation_height(self):
        # The status, job, submitted writers and request bodies all
        # agree. Change only the height of the confirmation.
        cases = []
        for helper, prefix, logs in self.observations():
            for buffered, before in enumerate(self.delivery69(helper)[:2]):
                atom = atoms()
                early = self.delivery69(helper)[2 + buffered]
                late = self.apply(before, "owner", ["Confirm", "held69", [prefix[-1]]], "owner69", 22171, "Recorded")
                self.assertEqual(early[2], late[2])
                for log in ([], logs[-1]):
                    def observe(state, when):
                        reads, proof = self.walk(state, at=22172)
                        return evidence(*prefix, True, bool(buffered), state[2], reads.views[0], proof,
                                        (*logs[:-1], log), atom=atom, confirmed_at=when)

                    first, action = observe(early, 22170)
                    second, same = observe(late, 22171)
                    self.assertEqual(action, same)
                    differences = {a[0] for a, b in zip(first, second, strict=True) if a != b}
                    self.assertEqual(differences, {"Decision69", "Receipt69", "Recovered69"})
                    for rows, stale in ((first, second), (second, first)):
                        cases.append((rows, action))
                        for name in sorted(differences):
                            mixed = [b if a[0] == name else a for a, b in zip(rows, stale, strict=True)]
                            cases.append((mixed, None))
        self.check_sample(cases, dict(Delivered=16, NoArrival=16, withheld=96))
