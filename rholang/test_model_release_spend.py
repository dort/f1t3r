"""Use the guarded nine-role copy directly, including with a stale or absent decision."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, model_body, model_clients, model_encoding_worker, model_flat, model_outage,
               model_past, model_past_worker, model_release_refusal, model_release_spend as spend,
               model_repair_race as race, model_window, test_model_past_worker)
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import compact_size, levels
from .test_model_repair_race import Nine
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt

A, B = model_clients.CLIENTS


class Prefix(race.Script):
    def __init__(self, seed, mode):
        super().__init__(RUN, seed, None)
        self.mode = mode
        self.pages = {}

    def issue(self, actor, signal, expected):
        if expected == "Adopted":
            signal = [*signal[:-1], self.mode]
        reply, writer = super().issue(actor, signal, expected)
        if expected == "Pause":
            self.pages[len(self.pages) + 1] = reply["details"]
        return reply, writer


def start(state):
    _, (_, event, step), _, _, _, recipe = state[2]
    return ["StartModel", model_flat.pack(state[0][4][1]), event, step, [state[1][1], recipe]]


def facts(awake, symbols):
    """Compare the immutable NoReply, live reservation, saved closure and wake."""
    _, store, job, records, (count, (ask, first), saved, budget), slots, wake = model_flat.pack(awake[:7])
    (_, grant), _, (_, (_, _, wait), report, _), ((outcome,), _) = slots[count]
    _, (_, n), (_, original, (_, event, old), _) = wait
    _, (decision, _, command), _, _ = saved[first]
    action, (_, number), source, step, base, winner, writer, role = command
    _, actor, _, (prior, trigger, previous, claim, lost, owner), repair, (_, (_, following)) = wake
    _, (_, current, live), *_ = job
    _, active, status, *_ = records[store[2][0]]
    rows = [
        (outcome, str(n), event, old, grant, report, original[1]),
        (action, decision, str(number), source, step, winner, writer, base, role),
        ("Head", ask, first),
        ("Allowance", budget[0], str(budget[1]), str(budget[2]), *budget[3], "Empty" if not budget[4] else "Prior"),
        (prior, trigger, previous, claim, lost, owner, str(following), actor, repair),
        ("Successor", str(n), str(n + 1)),
        (status, active),
        ("Open", current, str(awake_number(awake)), live, store[1]),
    ]
    # The seeded revision writers exceed MORK's 63-byte symbol limit.
    return [tuple(symbols.setdefault(v, f"id{len(symbols)}") if len(v) > 63 else v for v in row)
            for row in rows], ("Matched", live, first, decision)


def awake_number(state):
    return model_flat.pack(state[0][4][1])[1]


class SpendFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prefix = {}
        with patch.object(race, "MODEL", spend.MODEL):
            _, seed = race.fixture(RUN, evidence.KEYS, "ModelRepairTurn")
            for mode in ("Augment", "Replace"):
                script = Prefix(seed, mode)
                script.turns(release=True)
                script.lesson()
                script.turn()
                assert len(script.heights) == 124 and len(script.pages) == 11
                cls.prefix[mode] = script.state, script.pages

    def apply(self, state, role, command, writer, height, expected):
        kind, after, effect, details = issue(spend.MODEL, state, role, command, writer, height)
        self.assertEqual(kind, expected, (role, writer, command[0]))
        if kind == "Ignored":
            self.assertEqual((after, effect, details), (state, ["Quiet"], []))
        return after

    def open(self, state, n, at):
        heard = self.apply(state, "agent", ["Event", ["Number", n], state[1][1], "query-send"],
                           f"e{n}", at, "Hear")
        return self.apply(heard, "agent", ["Step"], f"q{n}", at + 1, "Ask")

    def interrupt(self, state, client, n, at, outcome=None, pages=None):
        opened = self.open(state, n, at - 1)
        command = start(opened)
        first = f"s{n}"
        won = self.grant(opened, client, at + 6, pages) if pages else self.apply(
            opened, client, command, first, at + 6, "ModelStarted")
        report = ["ReportModel", *command[1:], first, outcome or ["NoReply"]]
        return self.apply(won, client, report, f"r{n}", at + 7, "ModelReported")

    def wake(self, state, client, n, at, pages=None):
        return self.release_path(state, client, n, at, pages)[-1]

    def release_path(self, state, client, n, at, pages=None):
        held = self.interrupt(state, client, n, at, pages=pages)
        _, event, ask, first, report, *_ = held[2]
        owner = f"release{n}"
        close = ["SupersedeModel", ["Number", n], event, ask, held[1][1], first, report, "owner"]
        released = self.apply(held, "owner", close, owner, at + 8, "Superseded")
        resume = ["ResumeModel", event, ask, first, report, owner]
        if n == 34:
            # The archived decision for 31 must never settle the hold on 34.
            old = held[4][2]["s31"][1]
            self.apply(held, "owner", model_flat.pack(old[2]), "stale-close", at + 8, "Ignored")
            self.apply(released, "agent", [*resume[:-1], old[0]], "stale-wake", at + 9, "Ignored")
            changed = deepcopy(released)
            del changed[4][2][first]
            self.apply(changed, "agent", resume, "missing", at + 9, "Ignored")
        awake = self.apply(released, "agent", resume, f"wake{n}", at + 9, "Ask")
        pin = [held[4][0], ask, first]
        self.assertEqual(pin[0], {31: 11, 34: 13}[n])
        for current, phase in ((released, "Released"), (awake, "Ask")):
            view = model_release_refusal.read_release(current[:8], RUN, pin, at + 10)
            self.assertEqual((view[1], view[5][0], view[-1][0]), (pin, owner, phase))
            self.assertEqual(model_release_refusal.read_release(current[:8], RUN, phase, at + 10), view)
        self.assertEqual(awake[4], released[4])
        return held, released, awake

    def observe(self, state, client, writer, height):
        kind, same, effect, details = issue(spend.MODEL, state, client, ["QueryAttempt"], writer, height)
        self.assertEqual(same, state)
        receipt = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details))
        return dict(run=RUN, client=client, read=writer, receipt=receipt, records=[])

    def grant(self, awake, client, at, pages):
        return self.warm_grant(awake, client, at, pages)[0]

    def warm_grant(self, awake, client, at, pages):
        """Compare the warm worker with reconstruction from the actual Pause receipts."""
        command = start(awake)
        n = command[1][1]
        writer = f"s{n}"
        before = self.observe(awake, client, f"before{n}", at - 1)
        live = model_past_worker.checked_start(before, race.Script(RUN, awake, None).warm,
                                               clients=(A, B), capacity=race.CAPACITY)
        self.assertEqual(next(live), command)
        kind, won, effect, details = issue(spend.MODEL, awake, client, command, writer, at)
        self.assertEqual(kind, "ModelStarted")
        verdict = model_flat.pack(dict(run=RUN, kind=kind, state=won[:3], effect=effect, details=details))
        confirmed = self.observe(won, client, f"after{n}", at + 1)
        request = live.send((writer, verdict, confirmed))
        live.close()
        fields, _, wait = deepcopy(confirmed["receipt"]["details"][2])
        rows = wait[2][3]
        for cursor, page in reversed(pages.values()):
            self.assertEqual(rows[-1], cursor)
            rows = [*rows[:-1], *page]
        wait[2][3] = rows
        full = model_encoding_worker.reconstruct(RUN, test_model_past_worker.linked(wait), fields[:3], fields[3])
        self.assertEqual(request, full)
        return won, (writer, verdict, confirmed), request

    def complete(self, awake, client, at, pages):
        command = start(awake)
        n = command[1][1]
        second = f"s{n}"
        won = self.grant(awake, client, at, pages)
        self.assertEqual((won[4][3], won[6]), ([command[2], 2, 2, [command[3], second], []], []))
        for rival in (A, B):
            self.apply(won, rival, command, "duplicate", at + 1, "Ignored")
        answer = ["AnswerModel", *command[1:], second, ["Wants", "open_tasks"], model_body.reports(second)[0]]
        state = self.apply(won, client, answer, f"note{n}", at + 2, "Note")
        offer = model_flat.pack(state[2][1])
        send, hold = f"send{n}", f"hold{n}"
        for height, (role, signal, writer, expected) in enumerate((
            ("helper", ["Start", offer], send, "Started"),
            ("owner", ["Unknown", offer, send], hold, "Held"),
            ("owner", ["Confirm", hold, [["Accepted", RUN, offer, send]]], f"owner{n}", "Recorded"),
            ("agent", ["Step"], f"local{n}", "Ask"),
        ), at + 3):
            state = self.apply(state, role, signal, writer, height, expected)
        pause = f"pause{n}"
        kind, state, _, details = issue(spend.MODEL, state, "helper", ["Answer", ["Number", n + 1], ["Rests"]],
                                        pause, at + 7)
        self.assertEqual(kind, "Pause")
        model_past.restore_pause(model_flat.pack(dict(state=state[:3], details=details)), pause, pages)
        self.assertEqual(pages[len(pages)][1][2], ["Did", "open_tasks", offer[-1]])
        return state


class SpendTests(SpendFixture):
    def test_two_distinct_releases_through_two_confirmed_pages(self):
        cases, symbols = [], {}
        for initial, cache in self.prefix.values():
            for one, two, three, four in product((A, B), repeat=4):
                pages = cache.copy()
                first = self.wake(initial, one, 31, 2900, pages)
                resumed = self.complete(first, two, 2920, pages)
                second = self.wake(resumed, three, 34, 3100, pages)
                self.assertEqual((len(pages), awake_number(second)), (12, 35))
                for awake in (first, second):
                    row, result = facts(awake, symbols)
                    cases.append((row, result))
                    cases.extend(broken_relay_evidence(row))
                swapped = deepcopy(second)
                saved = swapped[4][2]
                saved["s34"], saved["s31"] = saved["s31"], saved["s34"]
                self.apply(swapped, four, start(swapped), "substitute", 3120, "Ignored")
                cases.append((facts(swapped, symbols)[0], None))
                finished = self.complete(second, four, 3120, pages)
                later = self.open(finished, 37, 3130)
                self.assertEqual((len(pages), later[4][0], awake_number(later)), (13, 14, 37))
                self.apply(later, one, start(later), "fresh", 3136, "ModelStarted")
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_release_spend.mm2", cases)
            self.assertEqual(counts, dict(Matched=64, withheld=len(cases) - 64))

    def test_a_prepared_start_cannot_turn_the_wrong_decision_into_a_request(self):
        for (initial, pages), client in product(self.prefix.values(), (A, B)):
            first = self.wake(initial, A, 31, 2900)
            state = self.complete(first, B, 2920, pages.copy())
            second = self.wake(state, B, 34, 3100)
            for stale in (False, True):
                before = self.observe(second, client, "read", 3120)
                live = model_past_worker.checked_start(before, race.Script(RUN, second, None).warm,
                                                       clients=(A, B), capacity=race.CAPACITY)
                command = next(live)
                self.assertEqual(command, start(second))
                changed = deepcopy(second)
                saved = changed[4][2]
                if stale:
                    saved["s34"] = saved["s31"]
                else:
                    del saved["s34"]
                kind, same, effect, details = issue(spend.MODEL, changed, client, command, "retry", 3121)
                self.assertEqual((kind, same, effect, details), ("Ignored", changed, ["Quiet"], []))
                verdict = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3], effect=effect, details=details))
                after = self.observe(same, client, "check", 3122)
                with self.assertRaisesRegex(ValueError, "missing confirmation"):
                    live.send(("retry", verdict, after))

    def test_only_the_current_owner_decision_can_back_the_second_unit(self):
        for initial, pages in self.prefix.values():
            first = self.wake(initial, A, 31, 2900)
            state = self.complete(first, B, 2920, pages.copy())
            second = self.wake(state, B, 34, 3100)
            for awake, n in ((first, 31), (second, 34)):
                command = start(awake)
                grant = f"s{n}"
                # Use independent copies of journal, job, index and frozen slots.
                # Some of the fixture's writers otherwise share list objects.
                for path, value in (
                    ((4, 2, grant), None), ((4, 2, grant, 1, 0), "other-owner"),
                    ((4, 2, grant, 1, 1), 3200), ((4, 2, grant, 1, 2, 1), ["Zero"]),
                    ((4, 2, grant, 1, 2, 2), "other-event"), ((4, 2, grant, 1, 2, 3), "other-step"),
                    ((4, 2, grant, 1, 2, 4), "other-repair"), ((4, 2, grant, 1, 2, 5), "other-start"),
                    ((4, 2, grant, 1, 2, 6), "other-report"), ((4, 2, grant, 1, 2, 7), "agent"),
                    ((4, 1), ["stale", grant]), ((4, 3), []), ((4, 3, 1), 0), ((4, 3, 4), ["prior"]),
                    ((6,), []), ((6, 1), "other-wake"), ((6, 2), 1), ((6, 3, 4), "other-report"),
                    ((6, 3, 5), "other-owner"), ((6, 5), ["At", ["Zero"]]), ((3,), {}),
                ):
                    broken = [deepcopy(part) for part in awake]
                    target = broken
                    for field in path[:-1]:
                        target = target[field]
                    if value is None:
                        del target[path[-1]]
                    else:
                        target[path[-1]] = value
                    with self.subTest(n=n, path=path):
                        if value in (None, "other-step"):
                            # Same public state and allowance on the measured copy.
                            control = [*broken[:6], [], *broken[7:]]
                            self.assertEqual(issue(race.MODEL, control, A, command, "unchecked", 3150)[0],
                                             "ModelStarted")
                        for client in (A, B):
                            self.apply(broken, client, command, "refused", 3150, "Ignored")

    def test_late_answer_keeps_the_wake_but_cannot_start_a_third_call(self):
        initial, _ = self.prefix["Replace"]
        for first, other in product((A, B), repeat=2):
            awake = self.wake(initial, first, 31, 2900)
            command = start(awake)
            late = ["AnswerModel", ["Number", 31], "e31", "q31", command[4], "s31",
                    ["Wants", "open_tasks"], model_body.reports("s31")[1]]
            for role in ("agent", "runner", "owner", B):
                self.apply(awake, role, command, "early", 2910, "Ignored")
            self.apply(awake, A, command, "before-wake", 2908, "Ignored")
            self.apply(awake, A, command, "retired", spend.MODEL.cutoff, "Ignored")
            saved = self.apply(awake, first, late, "late", 2912, "LateAnswer")
            self.assertEqual(saved[6], awake[6])
            self.assertNotEqual(saved[4][2]["s31"][2], [])
            # A historical runner can wait on an absent private slot. The
            # direct grant consumes only the live witness and allowance.
            missing = deepcopy(saved)
            del missing[5][11]
            self.assertIsNone(model_release_refusal.read_release(missing[:8], RUN, "Ask", 2913))
            won = self.apply(missing, other, command, "second", 2914, "ModelStarted")
            self.assertEqual(won[4][3], ["e31", 2, 2, ["wake31", "second"], []])
            self.apply(won, first, late, "again", 2915, "Ignored")
            self.apply(won, first, command, "third", 2916, "Ignored")

    def test_402_has_its_own_five_field_wake_and_no_release(self):
        for (initial, _), first, second in product(self.prefix.values(), (A, B), (A, B)):
            refused = self.interrupt(initial, first, 31, 2900, model_outage.REFUSED)
            resume = ["ResumeModel", "e31", "q31", "s31", "r31"]
            self.apply(refused, "agent", resume, "early", 2914, "Ignored")
            self.apply(refused, "agent", [*resume, "release31"], "wrong", 2915, "Ignored")
            awake = self.apply(refused, "agent", resume, "wake31", 2915, "Ask")
            self.assertNotIn("s31", awake[4][2])
            for wrong in ("empty", "stale", "mixed"):
                changed = deepcopy(awake)
                if wrong == "empty":
                    changed[4][3][4] = []
                elif wrong == "stale":
                    changed[4][3][4][2][1] = "old-report"
                else:
                    changed[4][2]["s31"] = ["Superseded", [], [], []]
                self.apply(changed, second, start(changed), "bad", 2920, "Ignored")
            won = self.apply(awake, second, start(awake), "second", 2920, "ModelStarted")
            self.assertEqual(won[4][3], ["e31", 2, 2, ["wake31", "second"], awake[4][3][4]])

    def test_rendered_start_requires_the_check_before_govern(self):
        source = spend.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
        self.assertEqual(source.count("=> role!("), 9)
        guard = source.split("contract checkSpend(", 1)[1].split("contract entry(", 1)[0]
        self.assertEqual(guard.count("<<- archive"), 1)
        self.assertNotIn("lookupNote!", guard)
        self.assertNotIn("readPage!", guard)
        entry = source.split("contract entry(", 1)[1]
        route = entry.split('[_, ["StartModel", _, _, _, _]] =>', 1)[1].split('["agent", ["ResumeModel"', 1)[0]
        self.assertIn("checkSpend!(facts, store, job, decisions, height, *ready)", route)
        self.assertIn("if (valid) { govern!(actor, signal,", route)
        self.assertIn("else { decline!(facts, store, job, *result) }", route)
        self.assertIn('tracked!(["ModelAsk", *actual.toString(), height, job, store.nth(1), facts.nth(2)])', entry)
        for fragment in ("old == ask", "decision == owner", "first == start", "lost == report", "base == repair",
                         "source == input", "index.nth(1) == [ask, start]", "index.nth(2).contains(start)",
                         "not (closed > at)", "number == [\"Number\", (n + 1)]", "[1, last, last]"):
            self.assertIn(fragment, guard)


class SpendReplayTests(unittest.TestCase):
    def test_same_cold_receipt_sizes_can_cover_different_requests(self):
        # Claude's 07:27 UTC table at a53c7a2 supplies sizes and depths.
        # Five-digit heights and the two sets of writer lengths are synthetic.
        sizes = [5200, 6011, 2847, 7469, 1659, 1657, 1659, 1659, 1659, 1659, 2492, 648, 1657]
        depths = [15, 15, 12, 14, 10, 10, 10, 10, 10, 10, 11, 7, 10]
        scenario = "ModelRepairCold"

        def walk(wide):
            longer = wide | {2, 3, 17, 18, 20, 21, 22, 23, 25}

            class Scheduled(Nine):
                def deploy_id(self, number):
                    return str(number).zfill(142 if number in longer else 140)

            host = Scheduled(scenario)
            host.first = 20000
            script = host.run(scenario)
            result = host.replay(script, host.trace)
            cold = [receipt(host.trace, i) for i in range(14, 27)]
            self.assertEqual(list(map(compact_size, cold)), sizes)
            self.assertEqual(list(map(levels, cold)), depths)
            return result["request_bytes"], [receipt(host.trace, i) for i in range(2, 27)]

        with patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)):
            for wide, lengths in (({5}, [17735, 17738]), ({7, 9}, [17731, 17740])):
                original = walk(wide)
                self.assertEqual(original[0], lengths)
                with patch.object(race, "MODEL", spend.MODEL):
                    self.assertEqual(walk(wide), original)
