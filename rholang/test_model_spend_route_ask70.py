"""Recover the local Step before Pause 70 can erase its writer."""
from collections import Counter
from copy import deepcopy
from itertools import product

from experiments.gslt.check_route_actions import check_actions
from . import model_body, model_flat, model_spend_route as routed, model_spend_route_ask70 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send69 import (DESTINATIONS, OUTCOMES, Reads as Original, Send69Fixture,
                                           evidence as delivery_evidence, requests)


class Reads(Original):
    model = ask.MODEL


def evidence(submissions, buffered, writer, view, proof, logs, *, submitted_at=22200, atom=None):
    """Keep the submitted Step separate from both the peek and the reconstructed local Ask."""
    atom = atom or atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    receipt = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, verdict = delivery_evidence(*submissions, True, buffered, job, receipt, proof, logs, atom=atom, at_step=True)
    pending = ["held69", "input71", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step70", atom(pending), atom(expected), writer, str(submitted_at)),
        row("Peek70", head[0], number, job, events),
        row("Local70", local["observed"], local["number"], local["job"], local["events"]),
    ])
    # A Step requires confirmation. Keep the writer and execution height
    # together and leave the eleven independent destination verdicts intact.
    return rows, (*verdict[:11], ("AtStep", writer, str(submitted_at)), *verdict[12:])


class Ask70Fixture(Send69Fixture):
    model = ask.MODEL
    pages = Reads
    recovery = staticmethod(ask.recover)
    observed, later_at = 22200, 22227

    def steps70(self):
        _, _, pause = self.examples68()
        helper, ref, *_ = self.helper69(pause, B)
        direct, queued = (self.finish69(done)[0] for done in self.delivery69(helper)[2:])
        return ref, direct, queued

    def after_pause70(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume71"
        else:
            command, writer = ["Event", ["Number", 71], rested[1][1], "query-send"], "event71"
        heard = self.apply(rested, "agent", command, writer, 22222, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask71", 22222, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s71", 22227, "ModelStarted")
        target = [*start(asked)[1:], "s71"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s71")[0]]
        held = self.apply(won, client, report, "report71", 22227, "ModelReported")
        noted = self.apply(won, client, answer, "note71", 22227, "Note")
        return heard, asked, won, held, noted


class Ask70Tests(Ask70Fixture):
    def test_direct_through_the_next_outcome(self):
        self.check_gaps(False)

    def test_buffered_through_the_next_outcome(self):
        self.check_gaps(True)

    def check_gaps(self, buffered):
        # Cover each last surviving journal, both winners and both encodings.
        layouts = {}
        for _, pause in self.pauses68():
            layouts.setdefault((bool(pause[2]), pause[7][0][1]), pause)
        self.assertEqual(len(layouts), 13)
        races = replays = 0
        for pause, client, encoding in product(layouts.values(), (A, B), (0, 1)):
            helper = self.helper69(pause, client, encoding)[0]
            step, rested = self.finish69(self.delivery69(helper)[2 + buffered])
            changes = (rested, *self.after_pause70(rested, client))
            for later in changes:
                self.assertEqual(self.view(later, ["RouteAsk70"], self.later_at), [])
            schedules, runs = self.replay_gaps(step, changes, heads=(32, 33))
            races += schedules
            replays += runs
        self.assertEqual((races, replays), (6552, 2184))

    def test_pinned_step_survives_reused_reply_storage_and_five_writes(self):
        # Lose the caller's copy immediately after the first read. Advance
        # from Pause through the next Note in consecutive gaps between pages.
        for previous, client, buffered in product(self.examples68()[1:], (A, B), (False, True)):
            helper = self.helper69(previous, client)[0]
            confirmed = self.delivery69(helper)[2 + buffered]
            step, paused = self.finish69(confirmed)
            heard, asked, won, _, noted = self.after_pause70(paused, client)
            original, expected = self.walk(step)
            for gap in (1, 2, 3, 17):
                reads = Reads(step, self.observed)
                changes = dict(enumerate((paused, heard, asked, won, noted), gap))

                def batch(commands):
                    index = len(reads.commands)
                    if index == 1:
                        reads.views[0].clear()
                    if index in changes:
                        reads.state, reads.height = changes[index], self.later_at
                    return reads(commands)

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIs(reads.state, noted)
                self.assertEqual(reads.commands, original.commands)
                self.assertEqual(proof["local"], expected["local"])
                self.assertEqual(proof["outcome69"], expected["outcome69"])
                self.assertEqual(proof["rest68"], expected["rest68"])
                for key in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery69(self.helper69(pause, client)[0])[2:]) for client, pause in self.pauses68())
        self.assertEqual(self.check_rendered_steps(cases, self.finish69, 70, 22200), (768, 16, 96))

    def test_guard_the_joint_peek_private_step_and_twelve_seals(self):
        journals = [(f"journal{n}, input{n}", f"[], input{n}") for n in range(62, 48, -2)]
        self.check_step_guards(
            70, 32, *journals, ("input50, prior, grant, head", "evidence, prior, grant, head"),
            ('"Ask", writer, when, []', '"Ask", writer, height, []'),
            ("index, height, *checked", "index, when, *checked"),
            ('["Ask", writer, when]', '["Ask", writer, height]'))

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples68()[1:], strict=True):
            earlier = self.after_pause68(pause, client)
            helper, _, _, target = self.helper69(pause, client)
            held, queued, done, recorded = self.delivery69(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk70"], 22200), [])
            for blocked in (held, queued):
                self.assertEqual(issue(self.model, blocked, "agent", ["Step"], "early", 22170),
                                 ("Ignored", blocked, ["Quiet"], []))
            for pending in (done, recorded):
                for at in (22169, 22170):
                    trial = self.apply(pending, "agent", ["Step"], "local70", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk70"], 22170)), at == 22170)
                state, paused = self.finish69(pending)
                original = deepcopy(state)
                self.assertEqual(issue(self.model, state, "agent", ["Step"], "twice", 22200),
                                 ("Ignored", original, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteAsk70"], 22199), [])
                self.assertEqual(self.view(state, ["RouteSend69"], 22200), [])
                self.assertEqual(self.view(paused, ["RouteAsk70"], 22200), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk70"], "read", 22200),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 70], old[2], "local70", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 22200, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 22200, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteAsk70", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, original)

    def test_timeouts_heads_and_sixteenth_request_capacity(self):
        ref, direct, queued = self.steps70()
        self.check_timeouts(queued)
        for state in (direct, queued):
            self.check_request_capacity(state, ref, "outcome69")
            pause = self.apply(state, "helper", ["Answer", ["Number", 70], ["Rests"]], "pause70", 22221, "Pause")
            later = self.after_pause70(pause, B)[-1]
            self.check_heads(state, later, head=32)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.steps70()
        extra = []
        for n, turn in zip(range(27, 33), (59, 61, 63, 65, 67, 69), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteAsk70"], direct, queued, extra=extra)
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 31),
            (direct, (4, 0), 33), (queued, (4, 2, "Send"), ["helper", "send67", 22048]),
            (queued, (5, 32, 1, 0), "ask51"), (queued, (8, ("note69", "send69")), queued[8]["note67", "send67"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 22169), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send67"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 22199), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 22169), (queued, (7, 0, 1), "other"), (queued, (6,), [["held69", 22170]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk70"], 22200), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.steps70()
        lost = [(44,), (40, 2, 1), (40, 2, 2), (40, 3)]
        for offset in range(0, 40, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (direct, (43, 0), ["Number", 68]), (direct, (43, 2, 1, 1), "other"),
            (direct, (43, 2, 2, 0), "Pause"), (direct, (43, 2, 2, 2), True),
            (direct, (43, 2, 2, 2), 22169), (direct, (43, 2, 2, 2), 22201),
            (direct, (42, 0), 22199), (direct, (42, 1), 33), (direct, (42, 4, 1), "other"),
            (direct, (42, 4), ["Held", "send69", "held69"]), (direct, (41, 4, 2), "East1"),
            (direct, (1, 1, 2), 30), (direct, (40, 0, 1, 2), 22),
            *((direct, (offset, 1, 2), 32 - offset // 4) for offset in range(0, 40, 4)),
            (direct, (2, 2, 2, 1), "local70"), (direct, (44, 1, 4, 1), "local70"),
            (queued, (43, 1, 1, 1), "other"), (queued, (43, 2, 0, 1), "other"),
            (queued, (43, 2, 2, 1), "input71"), (queued, (43, 2, 2, 1), "input69"),
            *((queued, path, []) for path in lost),
            *((direct, (43, 2, 2, 1), w) for w in (
                "owner69", "held69", "send69", "note69", "s69", "ask69", "resume69", "pause68", "local68",
                "send67", "pause66", "send65", "pause64", "send63", "pause62", "send61", "pause60", "send59", "pause58",
                "send57", "pause56",
                "send55", "pause54", "send53", "pause52", "send51", "pause50", "owner49", "pause48",
                "send47", "send45",
                "peek-22200", "peek-22221", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk70"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_same_length_outcome_or_private_delivery_cannot_replace_the_ask(self):
        # The helper outcome is also 45 fields. A private delivery
        # reconstruction shares even the head and confirmation.
        for pause, client in product(self.examples68()[1:], (A, B)):
            helper = self.helper69(pause, client)[0]
            outcome = self.view(helper, ["RouteResult69"], 22200)
            for done in self.delivery69(helper)[2:]:
                step, _ = self.finish69(done)
                view = self.view(step, ["RouteAsk70"], 22200)
                delivery = self.view(done, ["RouteSend69"], 22200)
                self.assertEqual(len(view), len(outcome))
                self.assertEqual(len(view), 45)
                self.assertEqual(view[:43], delivery[:43])
                self.assertEqual(view[41], outcome[42])
                self.assertEqual(view[42][:4], outcome[43][:4])
                for other in (outcome, delivery, [*view[:42], outcome[43], *view[43:]],
                              [*delivery[:43], delivery[43], view[44]]):
                    def substitute(command, reply):
                        self.assertEqual(command, ["RouteAsk70"])
                        reply["details"][1] = other

                    reads = Reads(step, self.observed, substitute)
                    with self.assertRaises(ValueError):
                        ask.recover(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteAsk70"]])

    def wide_steps70(self):
        for width, resumed, state, ref in self.wide_deliveries69():
            # A held delivery is still waiting for confirmation.
            job = state[2]
            if job and (job[0] == "Held" or job[2]):
                continue
            writer = "48".zfill(width)
            step = self.apply(state, "agent", ["Step"], writer, self.observed, "Ask")
            yield width, resumed, step, ref

    def test_wide_step_writers_at_exact_request_capacity(self):
        counts = Counter()
        for width, resumed, step, ref in self.wide_steps70():
            counts[width, resumed, bool(step[2])] += 1
            self.check_request_capacity(step, ref, "outcome69")
            _, proof = self.walk(step)
            self.assertEqual(proof["local"]["events"][-1], ["Ask", "48".zfill(width), self.observed])
        flags = (False, True)
        histories = product(product(product(flags, repeat=2), flags), flags)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), histories, flags), 16))

    def test_delayed_peek_keeps_the_step_height_through_rollback(self):
        # Step can coincide with confirmation or precede the peek by
        # one height. After direct input, Pause erases the difference.
        # Check the earlier observation against the submitted height.
        cases = []
        previous, commands, earlier = next(self.submissions67())
        for done in self.delivery67(previous)[2:]:
            pause = self.finish67(done)[1]
            for client in (A, B):
                helper, ref, answer, target = self.helper69(pause, client)
                handlers, row, _, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
                inputs = commands, bool(pause[2]), ref, handlers, answer, row, target
                confirmed = self.delivery69(helper)[2]
                twins = []
                for when in (22170, 22199):
                    step = self.apply(confirmed, "agent", ["Step"], "local70", when, "Ask")
                    rested = self.apply(step, "helper", ["Answer", ["Number", 70], ["Rests"]],
                                        "pause70", 22221, "Pause")
                    restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", 22221, "Restored")
                    self.assertNotEqual(restored[1], step[1])
                    self.assertEqual(self.replay_gaps(step, [restored], heads=(32,)), (21, 21))
                    reads, proof = self.walk(step, later=restored)
                    local = proof["local"]
                    self.assertEqual((local["observed"], local["events"][-1]), (22200, ["Ask", "local70", when]))
                    self.assertEqual(proof["outcome69"]["request_body"], ref.request["payload"].hex())
                    args = inputs, False, "local70", reads.views[0], proof, earlier + (delivered,)
                    cases.append(evidence(*args, submitted_at=when))
                    cases.append((evidence(*args, submitted_at=22200)[0], None))
                    twins.append(restored)
                self.assertEqual(twins[0] == twins[1], not pause[2])
        self.check_sample(cases, dict(Delivered=8, withheld=8))

    def test_delayed_buffered_step_survives_pause_and_refused_rollback(self):
        # Buffer has displaced all twelve journals. Only the pending
        # input remains. A rollback cannot clear it before Resume.
        for helper, _, _ in self.observations():
            confirmed = self.delivery69(helper)[3]
            for writer, when in (("local70", 22170), ("alternate70", 22199)):
                step = self.apply(confirmed, "agent", ["Step"], writer, when, "Ask")
                pause = self.apply(step, "helper", ["Answer", ["Number", 70], ["Rests"]],
                                   "pause70", 22221, "Pause")
                same = self.apply(pause, "owner", ["Rollback", pause[1][1]], "roll", 22221, "Ignored")
                self.assertEqual(same, pause)
                heard = self.after_pause70(same, B)[0]
                self.assertEqual(self.replay_gaps(step, [pause, heard], heads=(32,)), (42, 21))
                _, proof = self.walk(step, later=heard)
                local = proof["local"]
                self.assertEqual((local["observed"], local["events"][-1]), (22200, ["Ask", writer, when]))
                self.assertEqual(proof["outcome69"]["pending_input"], ["held69", "input71", "query-send"])
                self.assertEqual(local["job"], ["Buffered", proof["outcome69"]["pending_input"], []])
                self.assertEqual([proof[k]["buffer"] for k in ("result", *OUTCOMES)], [["Unknown"]] * 12)

    def test_first_read_after_pause70_loses_the_live_confirmation(self):
        # With no earlier Ask receipt, use the store from the sealed
        # Note for a private replay, even if the live tool was rolled back.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 22200, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 22200, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start69)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses68():
            helper, _, _, target = self.helper69(previous, client)
            confirm = ["Confirm", "held69", [target]]
            for buffered, pending in zip((False, True), self.delivery69(helper)[:2], strict=True):
                twins = []
                for when in (22170, 22171):
                    done = self.apply(pending, "owner", confirm, "owner69", when, "Recorded")
                    step, pause = self.finish69(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk70"], 22200)
                    self.assertEqual(view[43][2][1], ["Recorded", "owner69", when])
                    self.assertEqual(self.view(pause, ["RouteAsk70"], 22200), [])
                    self.assertEqual(self.view(pause, ["RoutePause68"], 22200), [])
                    short = self.view(pause, ["RouteArchive"], 22200)
                    events = [*view[43][2], ["Pause", "pause70", 22200]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[43][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[41], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 22200, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:40:4], projected[4][40][3]], [[]] * 12)
                        self.assertEqual([view[44], *view[3:40:4], view[40][3]], [["Unknown"]] * 12)
                    else:
                        self.assertEqual(projected[3:], [view[44], view[:41]])
                        restored = self.apply(pause, "owner", rollback, "roll", 22200, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 22200), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (32, 192))

    def test_step_with_each_of_the_eleven_destination_verdicts(self):
        cases = []
        names = [*DESTINATIONS, "DestinationAt70"]
        for path, (helper, submitted, full) in enumerate(self.observations()):
            for buffered, done in enumerate(self.delivery69(helper)[2:]):
                for writer in ("local70", "alternate70"):
                    state = self.finish69(done, writer)[0]
                    reads, proof = self.walk(state)

                    def make(logs):
                        return evidence(submitted, buffered, writer, reads.views[0], proof, logs)

                    blank = ([],) * 11
                    cuts = self.destination_logs(make, make(full), full, blank, names, challenge=False)
                    for mask, case in enumerate(cuts):
                        # Vary the eleventh log independently of the two input paths and client.
                        if ((mask >> 7) ^ (mask >> 2)) & 7 == 2 * path + buffered:
                            cases.append(case)
                    rows, _ = make(blank)
                    for name in ("Step70", "Peek70", "Local70", "Receipt69", "RecoveredAt70", *names):
                        cases.append(([r for r in rows if r[0] != name], None))
                    cases.append((make((*full[:-1], full[-2]))[0], None))
                    cases.append((make((*full[:-1], full[-1] * 2))[0], None))
        self.assertEqual(len({v[:12] for _, v in cases if v}), 4096)
        self.check_sample(cases, dict(Delivered=2048, NoArrival=2048, withheld=16 * 18))

    def test_public_delivery_and_private_replay_at_the_same_height(self):
        cases = []
        for helper, submitted, full in self.observations():
            for buffered, done in enumerate(self.delivery69(helper)[2:]):
                state = self.finish69(done)[0]
                reads, proof = self.walk(state)
                public, prior = self.public_read(done)
                self.assertEqual(dict(prior, local=proof["local"]), proof)
                for arrived in (False, True):
                    # Even a genuine delivery log cannot replace the log
                    # supplied for this Step in a different observation.
                    atom = atoms()
                    empty = (*full[:-1], [])
                    rows, action = evidence(submitted, buffered, "local70", reads.views[0], proof,
                                            full if arrived else empty, atom=atom)
                    old, verdict = delivery_evidence(*submitted, True, buffered, done[2], public.views[0],
                                                     prior, empty if arrived else full, atom=atom)
                    self.assertFalse(any(r[0] == "Job69" for r in rows))
                    self.assertEqual({r[0] for r in set(rows) - set(old)},
                                     {"Step70", "Peek70", "Local70", "RecoveredAt70", "DestinationAt70"})
                    self.assertEqual({r[0] for r in set(old) - set(rows)},
                                     {"Job69", "Recovered69", "DestinationSend69"})
                    for current, stale, worker, other, log, expected in (
                        (rows, old, "RecoveredAt70", "Recovered69", "DestinationAt70", action),
                        (old, rows, "Recovered69", "RecoveredAt70", "DestinationSend69", verdict),
                    ):
                        mixed = current + [r for r in stale if r[0] != other]
                        cases.append((mixed, expected))
                        for name in (worker, log):
                            cases.append(([r for r in mixed if r[0] != name], None))
                    cases.append(([r for r in rows if r[0] != "Local70"] +
                                  [r for r in old if r[0] == "Job69"], None))
        self.check_sample(cases, dict(Delivered=16, NoArrival=16, withheld=80))

    def public_read(self, state):
        reads = Original(state, self.observed)
        return reads, Send69Fixture.recovery(RUN, reads, [], capacity=CAPACITY)

    def test_one_worker_among_two_writers_heights_and_buffer_states(self):
        cases = []
        workers = {"Local70", "RecoveredAt70", "OutcomeOnly69"}
        for helper, submitted, full in self.observations():
            atom = atoms()
            states = {}
            for buffered, done in enumerate(self.delivery69(helper)[2:]):
                for writer, when in product(("local70", "alternate70"), (22170, 22199)):
                    state = self.apply(done, "agent", ["Step"], writer, when, "Ask")
                    reads, proof = self.walk(state)
                    states[buffered, writer, when] = reads.views[0], proof

            for last in ([], full[-1]):
                logs = (*full[:-1], last)
                views = {key: evidence(submitted, key[0], key[1], view, proof, logs, submitted_at=key[2], atom=atom)
                         for key, (view, proof) in states.items()}
                for (buffered, writer, when), (rows, action) in views.items():
                    other = "alternate70" if writer == "local70" else "local70"
                    later = 22199 if when == 22170 else 22170
                    for key in ((buffered, other, when), (buffered, writer, later), (1 - buffered, writer, when)):
                        stale = views[key][0]
                        # Add every competing submission and peek. There is
                        # still exactly one worker, including its local Step.
                        mixed = rows + [r for r in stale if r[0] not in workers]
                        cases.append((mixed, action))
                        for name in sorted(workers):
                            cases.append(([r for r in mixed if r[0] != name], None))
                        changed = [r for r in rows if r[0] != "Local70"] + [r for r in stale if r[0] == "Local70"]
                        cases.append((changed, None))
        self.check_sample(cases, dict(Delivered=96, NoArrival=96, withheld=768))

    def test_two_observation_heights_with_the_same_step(self):
        # Splice every subset of the seven height-bearing rows into
        # the earlier history. No read at either height can explain it.
        cases = []
        names = ("Head69", "Rebuilt69", "OutcomeOnly69", "Receipt69", "RecoveredAt70", "Peek70", "Local70")
        for helper, submitted, logs in self.observations():
            for buffered, done in enumerate(self.delivery69(helper)[2:]):
                atom = atoms()
                state = self.finish69(done)[0]

                def observe(at):
                    reads, proof = self.walk(state, at=at)
                    return evidence(submitted, buffered, "local70", reads.views[0], proof, logs, atom=atom)

                rows, action = observe(22200)
                later, same = observe(22201)
                self.assertEqual(action, same)
                cases.extend(((rows, action), (later, action)))
                fresh = {r[0]: r for r in later if r[0] in names}
                self.assertEqual(set(fresh), set(names))
                for row in rows:
                    if row[0] in names:
                        self.assertEqual(fresh[row[0]], (row[0], "22201", *row[2:]))
                for mask in range(1, 1 << len(names)):
                    changed = {name for bit, name in enumerate(names) if mask & (1 << bit)}
                    cases.append(([fresh[r[0]] if r[0] in changed else r for r in rows], None))
        self.check_sample(cases, dict(Delivered=16, withheld=8 * 127))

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
                    for rows, action, challenge in self.step_cases(pause, commands, logs, client, encoding, seen):
                        if challenge:
                            edits += sum(map(len, rows))
                        counts[action[0] if action else "withheld"] += 1
                        yield rows, action

        check_actions(cases())
        # Thirteen surviving layouts or a new Buffer, for either client.
        # Check both handler counts and the competing writer per recovery.
        self.assertEqual(len(seen), 14 * 2)
        recoveries = 13 * 2 * 2 * 2 * 2
        self.assertEqual(counts, dict(Delivered=recoveries * 1024, NoArrival=recoveries * 1024,
                                      withheld=edits + 66 * len(seen) + recoveries * 3))

    def step_cases(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper69(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        submissions = commands, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery69(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend69"], 22200)
            twins = []
            for writer in ("local70", "alternate70"):
                state, paused = self.finish69(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk70"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 32, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 22200]]
                self.assertEqual(view, [*prior, [["Number", 70], job, path], trail])
                rests = ("prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62",
                         "rest64", "rest66", "rest68")
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests, "local"})
                self.assertEqual(proof["local"], dict(observed=22200, number=70, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome69"]
                self.assertEqual(item["context"], ref.full)
                response = model_body.response_bytes(answer).hex()
                self.assertEqual(item["client_response"], dict(status=200, body=response))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 32, 32, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]),
                                 (pending, events, trail))
                self.assertEqual((item["status"], item["delivery_status"]), ("OwnerConfirmed", prior[-1][4]))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in rests:
                        self.assertIsNone(proof[key]["step"])
                        self.assertIsNone(proof[key]["confirmed"])
                        self.assertEqual((proof[key]["job"], proof[key]["events"]), (["Unknown"], ["Unknown"]))

                def make(cuts):
                    return evidence(submissions, buffered, writer, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                self.assertEqual((len(complete[1]), complete[1][12][0], len(complete[1][12])), (24, "History66", 52))
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=ask.recover, height=22200)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                cuts = self.destination_logs(make, complete, full, blank, [*DESTINATIONS, "DestinationAt70"],
                                             challenge=challenge)
                for i, (facts, action) in enumerate(cuts):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler69", destination) else r for r in rows], None, False
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(submissions, buffered, writer, view, other, full)[0], None, False

    def test_first_read_after_pause_cannot_supply_a_missing_step(self):
        # A later reader can identify only the surviving journal.
        # Two writers can leave the very same state after Pause.
        for helper, submitted, _ in self.observations():
            resumed = submitted[1]
            for buffered, done in enumerate(self.delivery69(helper)[2:]):
                states = []
                for writer in ("local70", "alternate70"):
                    step, pause = self.finish69(done, writer)
                    states.append(pause)
                    self.assertEqual(self.walk(step, later=pause)[1]["local"]["events"][-1],
                                     ["Ask", writer, 22200])
                    reads = Reads(pause, 22201)
                    with self.assertRaisesRegex(ValueError, "missing RouteAsk70 evidence"):
                        self.recovery(RUN, reads, [], capacity=CAPACITY)
                    self.assertEqual(reads.commands, [["RouteAsk70"]])
                    events = self.view(pause, ["RouteArchive"], 22201)[2][2]
                    if resumed or buffered:
                        self.assertEqual(events[-2:], [["Ask", writer, 22200], ["Pause", "pause70", 22200]])
                    else:
                        self.assertEqual(events, [])
                self.assertEqual(states[0] == states[1], not resumed and not buffered)

    def test_buffer71_cannot_restore_the_prior_journal_even_when_every_request_matches(self):
        cases = []
        for helper, submitted, logs in self.observations():
            plain, queued = (self.finish69(done)[0] for done in self.delivery69(helper)[2:])
            first, old = self.walk(plain)
            second, new = self.walk(queued)
            for key in (*KEYS, *OUTCOMES):
                self.assertEqual(old[key]["request_body"], new[key]["request_body"])
            intact, current = first.views[0], second.views[0]
            self.assertEqual(intact[41:43], current[41:43])
            # Keep the real live job and Step. Give the peek and the
            # worker the entire pre-Buffer journal, including input 69.
            mixed = [*intact[:41], *current[41:44], intact[44]]
            invented = dict(old, local=new["local"], outcome69=dict(new["outcome69"], buffer=intact[44]))

            def splice(command, reply):
                self.assertEqual(command, ["RouteAsk70"])
                reply["details"][1] = mixed

            with self.assertRaises(ValueError):
                self.walk(queued, edit=splice)
            cases.append(evidence(submitted, True, "local70", current, new, logs))
            cases.append((evidence(submitted, True, "local70", mixed, invented, logs)[0], None))
            for field in ("command", "offer", "relay"):
                wrong = dict(new, outcome69={**new["outcome69"], field: []})
                cases.append((evidence(submitted, True, "local70", current, wrong, logs)[0], None))
        self.check_sample(cases, dict(Delivered=4, withheld=16))
