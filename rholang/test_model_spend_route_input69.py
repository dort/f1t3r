"""First runner observation of input 69 without a receipt for Pause 68."""
from collections import Counter
from copy import deepcopy
from itertools import product

from experiments.gslt.check_route_actions import check_actions
from . import model_body, model_clients, model_flat, model_spend_route as routed, model_spend_route_input69 as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause68 import Pause68Fixture, Reads as Original, evidence as pause_evidence
from .test_model_spend_route_result67 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send67 import requests


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change, *, resume_at=22122):
    """Compare the original input with the surviving journal after Hear or Ask."""
    if buffered:
        writer, event = "resume69", "input69"
        saved = ["held67", event, "query-send"]
        events = [["Buffered", event, 22070], ["Recorded", "owner67", 22070], ["Ask", "local68", 22100],
                  ["Pause", "pause68", 22100], ["Hear", writer, resume_at]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume69", atom(saved), atom(["Buffered", saved, []]), atom(events[:4]),
             event, writer, atom([saved, events, []])),
            ("Resumed69", journal[1][4][1], atom(journal), atom(journal[1][:4])),
        ])
    else:
        writer = event = "event69"
        rows.append(("Event69", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs, *, resume_at=22122, at=22122):
    """Only MM2 sees the input submission, earlier writers and ten independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local68", 22070, prior, proof, logs,
                                   atom=atom, destination="DestinationAfter69")
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    pending = sum("pending_input" in proof[key] for key in (*KEYS, *OUTCOMES))
    rows.extend([
        ("Unclaimed69", str(heard["observed"]), str(pending), "1" if "grant" in proof else "0"),
        ("Live69", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard69", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change, resume_at=resume_at)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step69", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open69", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
        return rows, (*verdict, "Ask", writer, question.step)
    rows.append(("HearOnly69", str(at), event, atom(change)))
    return rows, (*verdict, "Hear", writer, "Empty")


class Input69Fixture(Pause68Fixture):
    model = intake.MODEL
    pages = Reads
    recovery = staticmethod(intake.recover)
    observed, later_at = 22122, 22148

    def restored69(self, pause, writer="roll"):
        restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], writer, 22100, "Restored")
        event = ["Event", ["Number", 69], writer, "query-send"]
        return self.apply(restored, "agent", event, "event69", 22122, "Hear"), model_flat.pack(restored[1])

    def wide_inputs69(self):
        for width, inputs, done, ref in self.wide_deliveries67():
            if done[2] and (done[2][0] == "Held" or done[2][2]):
                continue
            local, pause, writer, step = (str(n).zfill(width) for n in range(36, 40))
            before = self.apply(done, "agent", ["Step"], local, 22100, "Ask")
            rested = self.apply(before, "helper", ["Answer", ["Number", 68], ["Rests"]], pause, 22100, "Pause")
            command = (["Resume", rested[2][1]] if rested[2] else
                       ["Event", ["Number", 69], rested[1][1], "query-send"])
            heard = self.apply(rested, "agent", command, writer, 22121, "Hear")
            asked = self.apply(heard, "agent", ["Step"], step, 22122, "Ask")
            yield width, inputs, bool(rested[2]), ref, heard, asked


class Input69Tests(Input69Fixture):
    def test_rendered_hear_ask_and_private_pause_share_a_snapshot(self):
        counts = self.check_rendered_input(69, 22122, 22100, self.pauses68(), self.after_pause68, self.restored69)
        # Eight direct histories still carry send47. Each has
        # Hear, Ask and Hear after rollback as substitution controls.
        self.assertEqual(counts, (480, 8 * 3))

    def test_guard_the_joint_peek_and_each_journal_choice(self):
        self.check_intake_guards(69)

    def test_timeouts_heads_and_capacity(self):
        ref, direct, queued = self.examples68()
        for pause in (direct, queued):
            heard, opened, *_, later = self.after_pause68(pause, B)
            for state in (heard, opened):
                self.check_heads(state, later, head=31)
                self.check_timeouts(state)
                self.check_request_capacity(state, ref, "outcome67")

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
                    for rows, verdict, first in self.input_cases(pause, prior, records, current, encoding, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Check all request bytes before grouping the two encodings.
            distinct = 88 * 5
            self.assertEqual(counts, dict(Delivered=512 * distinct, NoArrival=512 * distinct,
                                          withheld=mutations + 55 * 38 + 3 * distinct))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:10], *v[-3:]), verify)
        arrivals = product(("Delivered", "NoArrival"), repeat=10)
        paths = {("Hear", "event69", "Empty"): 352, ("Hear", "resume69", "Empty"): 176,
                 ("Ask", "event69", "ask69"): 176, ("Ask", "resume69", "ask69"): 176}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        # Twelve surviving journals each allow Event, rollback then Event,
        # or Event then Step. Buffer 69 leaves Resume and Resume then Step.
        self.assertEqual(layouts, 12 * 3 + 2)
        self.assertEqual(withheld, mutations + 55 * layouts + 3 * 880)

    def input_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper67(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = [*DESTINATIONS, "DestinationAfter69"]
        for done in self.delivery67(helper)[2:]:
            _, pause = self.finish67(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause68(pause, client)[:2]
            question = self.written(opened, "ask69", 22122, 22122)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored69(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput69"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 31, [20, "ask45", "s45"]])
                self.assertEqual(view[:41], self.view(pause, ["RoutePause68"], 22122))
                self.assertEqual(view[41], self.view(state, ["RouteOpening"], 22122)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(proof["rest68"]["confirmed"], 22070 if buffered else None)
                self.assertEqual(proof["rest68"]["step"], "local68" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=22122, number=69, source=expected.full[2][1],
                        step="ask69", asked=22122, assignment=expected.fields[:3], recipe=expected.fields[3],
                        context=expected.full, prompt=expected.prompt))

                def make(cuts):
                    return evidence(submissions, buffered, expected, restored, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows), bool(restored)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=intake.recover, height=22122)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                for i, (facts, action) in enumerate(self.destination_logs(
                        make, complete, full, blank, names, challenge=challenge)):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler67", destination) else r for r in rows], None, False

                # A different, internally consistent input or Step needs
                # independent submission evidence to distinguish it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other69", 22122, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other69", 22122, "Hear")
                elif restored:
                    other = self.restored69(pause, "other69")[0]
                else:
                    event = ["Event", ["Number", 69], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other69", 22122, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(submissions, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None, False

    def test_missing_private_records_can_suspend_each_input(self):
        _, direct, queued = self.examples68()
        extra = []
        for n, turn in zip(range(27, 32), range(59, 68, 2), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteInput69"], *self.after_pause68(direct, A)[:2],
                                   *self.after_pause68(queued, B)[:2], self.restored69(direct)[0], extra=extra)

    def test_submitted_resume_identifies_a_writer_change_even_with_the_same_prompt(self):
        cases = []
        for helper, submissions, full in self.submissions67():
            direct, queued = (self.finish67(done)[1] for done in self.delivery67(helper)[2:])
            event = self.after_pause68(direct, A)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 69], direct[1][1], "query-send"],
                                 "event69", 22121, "Hear")
            self.assertEqual(earlier, event)  # Event leaves no timestamp.
            if submissions[1]:
                self.assertEqual(event[7][1][4][1], "resume67")
                event[2][1] = "resume67"
                with self.assertRaises(ValueError):
                    self.walk(event)

            heard, asked = self.after_pause68(queued, A)[:2]
            question = self.written(asked, "ask69", 22122, 22122)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state)
                self.assertIsNone(proof["rest66"]["step"])
                self.assertEqual(proof["outcome67"]["buffer"], ["Unknown"])
                trials = [(reads, proof)]
                # Change only the recovered Resume. The same source,
                # fifteen requests and any open prompt survive each edit.
                for field, value in ((1, "local66"), (1, "resume67"), (1, "other69"), (2, 22121)):
                    changed = deepcopy(state)
                    changed[7][1][4][field] = value
                    moved, rebuilt = self.walk(changed)
                    self.assertNotEqual(rebuilt["heard"], proof["heard"])
                    self.assertEqual(dict(rebuilt, heard=proof["heard"]), proof)
                    trials.append((moved, rebuilt))
                for arrival in ([], full[-1]):
                    logs = (*full[:-1], arrival)
                    for index, (observed, recovered) in enumerate(trials):
                        rows, verdict = evidence(submissions, True, step, [], observed.views[0], recovered, logs)
                        cases.append((rows, None if index else verdict))
                        if not index:
                            self.assertNotIn("PendingAtRest68", {r[0] for r in rows})
                            for kind in ("DestinationAfter68", "DestinationAt68", "DestinationSend67"):
                                cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter69" else r
                                               for r in rows], None))
        self.check_sample(cases, dict(Delivered=16, NoArrival=16, withheld=224))

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.examples68()[1:]:
            heard, opened, *later = self.after_pause68(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput69"], 22127), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput69"], "read", 22122),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52",
                                              "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "rest66", "rest68", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput69", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause68"], 22122), [])
                if pause[2]:
                    self.assertEqual(proof["rest68"]["job"], pause[2])
                    self.assertEqual(proof["rest68"]["events"], state[7][1][:4])
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
            if not pause[2]:
                restored, store = self.restored69(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask69", 22122, "Ask")
                self.assertEqual(fallback[2], ["Question", "event69", "ask69"])
                self.assertEqual(self.view(fallback, ["RouteInput69"], 22122), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_splicing_another_input_or_shorter_read_stops_before_paging(self):
        _, direct, queued = self.examples68()
        for event, resume in zip(self.after_pause68(direct, A)[:2], self.after_pause68(queued, B)[:2], strict=True):
            a, b = (self.view(state, ["RouteInput69"], 22122) for state in (event, resume))
            self.assertEqual(a[:2], b[:2])  # The same seals can precede different inputs.
            for state, original, other in ((event, a, b), (resume, b, a)):
                for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteOpening"], 22122),
                              [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                    def splice(command, reply):
                        self.assertEqual(command, ["RouteInput69"])
                        reply["details"][1] = wrong

                    with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                        self.walk(state, edit=splice)

    def test_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.examples68()[1:]:
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume69"
            else:
                command, writer = ["Event", ["Number", 69], pause[1][1], "query-send"], "event69"
            heard = self.apply(pause, "agent", command, writer, 22100, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask69", 22100, "Ask")
            self.assertEqual(self.walk(asked, at=22100)[1]["asked"]["asked"], 22100)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 22122))
            self.assertEqual(self.view(early, ["RouteInput69"], 22122), [])

    def test_first_read_after_start69_needs_all_twelve_seals_and_the_prior_debit(self):
        # Restore the old Route and debit on a private copy only. A
        # public input peek can no longer explain a spent grant.
        checked = caught = 0
        for client, pause in self.pauses68():
            _, opened, won, *_ = self.after_pause68(pause, client)
            expected = self.view(opened, ["RouteInput69"], 22127)
            self.assertEqual(self.view(won, ["RouteInput69"], 22127), [])
            short = self.view(won, ["RouteReservation"], 22127)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[41][2])
            self.assertEqual(short[5][0][0], "s69")
            self.assertEqual(short[5][1][4], [expected[41][1][1], 1, 2, ["ask69", "s69"], []])
            projected = self.before_start(won, at=22127)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput69"], 22127), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput69"], 22127), [])
            checked += 1
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 22127), short)
                self.assertEqual(self.view(self.before_start(changed, at=22127), ["RouteInput69"], 22127), [])
                caught += 1
        self.assertEqual((checked, caught), (192, 8))

    def test_rollback_is_visible_only_in_the_live_input_and_its_submission(self):
        cases = []
        for helper, submissions, full in self.submissions67():
            direct = self.finish67(self.delivery67(helper)[2])[1]
            event, opened = self.after_pause68(direct, A)[:2]
            restored, store = self.restored69(direct)
            question = self.written(opened, "ask69", 22122, 22122)
            original, rolled, asked = (self.walk(state) for state in (event, restored, opened))
            # Event uses the same writer in two alternative histories.
            # The twelve seals, request source and all prior requests agree.
            before, after = original[0].views[0], rolled[0].views[0]
            self.assertEqual(before[:-1], after[:-1])
            self.assertEqual(before[-1][:-1], after[-1][:-1])
            self.assertEqual((before[-1][-1], after[-1][-1]), ([], [["Restored", store]]))
            self.assertEqual(dict(original[1]["heard"], restored=store), rolled[1]["heard"])

            for arrival in ([], full[-1]):
                logs = (*full[:-1], arrival)
                for (reads, proof), step, change, valid in (
                    (rolled, None, store, True), (original, None, [], True), (asked, question, [], True),
                    (rolled, None, [], False), (original, None, store, False), (asked, question, store, False),
                ):
                    rows, action = evidence(submissions, False, step, change, reads.views[0], proof, logs)
                    cases.append((rows, action if valid else None))
        self.check_sample(cases, dict(Delivered=24, NoArrival=24, withheld=48))

    def test_consumed_job_and_sealed_grants_cannot_be_reused(self):
        for previous in self.examples66()[1:]:
            old = self.after_pause66(previous, A)[1]
            helper, _, _, target = self.helper67(previous, A)
            for done in self.delivery67(helper)[2:]:
                pause = self.finish67(done)[1]
                states = list(self.after_pause68(pause, B)[:2])
                if not pause[2]:
                    states.append(self.restored69(pause)[0])
                for state in states:
                    _, proof = self.walk(state)
                    self.assertNotIn("pending_input", proof["outcome67"])
                    self.assertNotIn("grant", proof)
                    for peer in (A, B):
                        stale = tagged(start(old), routed.ROUTES[peer])
                        self.apply(state, peer, stale, "again", 22148, "Ignored")
                    self.apply(state, "helper", ["Start", target[2]], "duplicate", 22148, "Ignored")
                    if pause[2]:
                        job = proof["rest68"]["job"]
                        self.assertEqual(job, pause[2])
                        self.apply(state, "agent", ["Resume", job[1]], "repeat", 22148, "Ignored")

    def test_private_job_cannot_supply_pending_input_or_a_grant_at_a_later_peek(self):
        cases = []
        for helper, submissions, logs in self.submissions67():
            queued = self.finish67(self.delivery67(helper)[3])[1]
            heard = self.apply(queued, "agent", ["Resume", queued[2][1]], "resume69", 22121, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask69", 22123, "Ask")
            question = self.written(asked, "ask69", 22123, 22126)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state, at=22126)
                self.assertEqual(proof["heard"]["observed"], 22126)
                self.assertEqual(proof["heard"]["buffer"][1][4], ["Hear", "resume69", 22121])
                if step:
                    self.assertEqual((proof["asked"]["asked"], proof["asked"]["observed"]), (22123, 22126))

                def compare(worker, resume_at=22121):
                    return evidence(submissions, True, step, [], reads.views[0], worker, logs,
                                    resume_at=resume_at, at=22126)

                cases.append(compare(proof))
                # The input was already consumed. Even an explicit empty
                # pending field would claim a live observation at Rest.
                for key, job in (("outcome67", queued[2][1]), ("outcome67", []), ("outcome65", queued[2][1])):
                    changed = {**proof, key: dict(proof[key], pending_input=job)}
                    cases.append((compare(changed)[0], None))
                cases.append((compare(dict(proof, grant=proof["outcome67"]))[0], None))
                cases.append((compare(proof, resume_at=22126)[0], None))
                if step:
                    cases.append((compare(dict(proof, asked=dict(proof["asked"], asked=22126)))[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=88))

    def test_missing_or_repeated_live_writers_stop_before_paging(self):
        _, direct, queued = self.examples68()
        heard, asked = self.after_pause68(direct, A)[:2]
        resume, opened = self.after_pause68(queued, B)[:2]
        restored, _ = self.restored69(direct)
        for state, path in (
            (heard, (1, 1)), (asked, (3, 2, 2, 2, 2)), (resume, (2, 1, 4, 1)),
            (opened, (2, 1, 4, 1)), (restored, (4, 0, 1, 1)),
        ):
            for writer in ("", "pause68", "note67", "send47", "s67", "peek-22122"):
                def edit(command, reply):
                    self.assertEqual(command, ["RouteInput69"])
                    replace(reply["details"][1][-1], path, writer)

                reads = Reads(state, self.observed, edit)
                with self.subTest(path=path, writer=writer), self.assertRaisesRegex(ValueError, "writer"):
                    intake.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RouteInput69"]])

    def test_worker_checks_all_ten_overlaps_and_the_surviving_input(self):
        _, direct, queued = self.examples68()
        event, opened = self.after_pause68(direct, A)[:2]
        resume, asked = self.after_pause68(queued, B)[:2]
        restored, _ = self.restored69(direct)
        lost = [(3,), (40, 2, 1), (40, 2, 2), (40, 3)]
        for offset in range(4, 40, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (event, (0, 1, 0), 22121), (event, (0, 1, 2), 32), (event, (40, 0, 1, 2), 22),
            *((event, (i, 1, 2), 31 - i // 4 - 1) for i in range(1, 40) if i % 4 < 2),
            *((event, (i, 0, 0, 3), "other") for i in range(1, 38, 4)),
            (event, (3,), []), (event, (2, 2, 1, 2), 22123),
            (event, (41, 0, 2, 1, 1), 69.0), (event, (41, 0, 3, 1, 1, 3), "pause66"),
            (opened, (41, 3, 0, 1), 22099 + model_clients.WINDOW), (opened, (41, 3, 0, 2), [A, "s69", 22122]),
            (opened, (41, 3, 2, 1, 1), 67), (opened, (41, 3, 2, 2, 2, 2), "owner67"),
            (resume, (41, 2), []), (resume, (41, 1, 1), "event69"), (resume, (2, 1, 1, 1), "event69"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (41, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (41, 2, 1, 4, 2), 22099), (asked, (41, 2, 1, 4, 2), True),
            (asked, (41, 2, 1, 5, 1), "ask67"), (asked, (41, 2, 1, 5, 2), 22121),
            (asked, (41, 3), []), (asked, (41, 4), [["Restored", asked[1]]]),
            (restored, (41, 4, 0, 1, 1), "pause68"), (restored, (41, 4, 0, 1, 2), []),
            *((asked, (41, 2, 1, 4, 1), writer) for writer in
              (None, [], {}, False, "input69", "ask69", "peek-22143")),
        ):
            def edit(command, reply):
                if command == ["RouteInput69"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_wide_input_and_step_at_exact_request_capacity(self):
        counts = Counter()
        for width, inputs, buffered, ref, heard, asked in self.wide_inputs69():
            counts[width, inputs, buffered] += 1
            for state in (heard, asked):
                self.check_request_capacity(state, ref, "outcome67")
                _, proof = self.walk(state)
                self.assertEqual(proof["heard"]["source"], ("34" if buffered else "38").zfill(width))
                self.assertEqual(proof["rest68"]["pause"], "37".zfill(width))
                self.assertNotIn("pending_input", proof["outcome67"])
                if state is asked:
                    question = self.written(asked, "39".zfill(width), 22122, 22122)
                    self.assertEqual(proof["asked"]["prompt"], question.prompt)
                    self.assertEqual(proof["asked"]["step"], question.step)
        flags = (False, True)
        histories = product(product(flags, repeat=2), flags)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), histories, flags), 8))

    def test_event_through_step_start_and_outcome32(self):
        self.check_gaps(buffered=False, opened=False)

    def test_resume_through_step_start_and_outcome32(self):
        self.check_gaps(buffered=True, opened=False)

    def test_step_on_event_through_outcome32(self):
        self.check_gaps(buffered=False, opened=True)

    def test_step_on_resume_through_outcome32(self):
        self.check_gaps(buffered=True, opened=True)

    def pauses_for_gaps(self, buffered):
        # Keep each surviving journal for each previous winner. Vary the
        # winner at 67, the response encoding and both contenders at 69.
        examples = {}
        for client, previous in self.pauses66():
            examples.setdefault((client, previous[7][0][1]), previous)
        self.assertEqual(len(examples), 24)
        for previous, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper = self.helper67(previous, client, encoding)[0]
            yield self.finish67(self.delivery67(helper)[2 + buffered])[1]

    def check_gaps(self, *, buffered, opened):
        schedules = replays = 0
        for pause in self.pauses_for_gaps(buffered):
            heard, asked = self.after_pause68(pause, A)[:2]
            initial = asked if opened else heard
            changes = []
            if not opened:
                # The last interruption follows the read at 22142.
                asked = self.apply(heard, "agent", ["Step"], "ask69", 22143, "Ask")
                changes.append(asked)
            target = [*start(asked)[1:], "s69"]
            report = ["ReportModel", *target, ["NoReply"]]
            answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s69")[0]]
            for client in (A, B):
                command = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, command, "s69", 22148, "ModelStarted")
                changes.extend([won, self.apply(won, client, report, "report69", 22148, "ModelReported"),
                                self.apply(won, client, answer, "note69", 22148, "Note")])
            count, runs = self.replay_gaps(initial, changes, heads=(31, 32))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (96 * 21 * (6 if opened else 7), 4032))

    def test_restored_hear_survives_each_gap_after_a_plain_step(self):
        schedules = replays = 0
        for pause in self.pauses_for_gaps(False):
            heard, store = self.restored69(pause)
            self.assertEqual(self.walk(heard)[1]["heard"]["restored"], store)
            ordinary = self.apply(heard, "agent", ["Step"], "ask69", 22143, "Ask")
            self.assertEqual(ordinary[2], ["Question", "event69", "ask69"])
            self.assertEqual(self.view(ordinary, ["RouteInput69"], 22148), [])
            count, runs = self.replay_gaps(heard, [ordinary], heads=(31,))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (2016, 2016))

    def test_first_input_survives_reused_reply_and_buffer71(self):
        for helper, _, _ in self.submissions67():
            for done in self.delivery67(helper)[2:]:
                pause = self.finish67(done)[1]
                heard, asked, won, _, noted = self.after_pause68(pause, B)
                offer = model_flat.pack(noted[2][1])
                sent = self.apply(noted, "helper", ["Start", offer], "send69", 22148, "Started")
                held = self.apply(sent, "owner", ["Unknown", offer, "send69"], "held69", 22148, "Held")
                queued = self.apply(held, "agent", ["Buffer", "held69", "query-send"], "input71", 22148, "Buffered")
                self.assertEqual(queued[7][0][1], "input71")
                for state in (heard, asked):
                    original, expected = self.walk(state)
                    changes = [won, noted, sent, held, queued]
                    if state is heard:
                        changes.insert(0, asked)
                    for gap in (1, 2, 3, 22 - len(changes)):
                        reads = Reads(state, self.observed)
                        writes = dict(enumerate(changes, gap))

                        def batch(commands):
                            index = len(reads.commands)
                            if index == 1:
                                reads.views[0].clear()
                            if index in writes:
                                reads.state, reads.height = writes[index], self.later_at
                            return reads(commands)

                        proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                        self.assertIs(reads.state, queued)
                        # Read three pins the minimum head for read four.
                        # Only a first peek at Ask and an immediate Start
                        # can put the Note before that third read.
                        commands = deepcopy(original.commands)
                        if state is asked and gap == 1:
                            self.assertEqual(commands[3][:3], ["ReleaseHistory", "Continue", 31])
                            commands[3][2] = 32
                        self.assertEqual(reads.commands, commands)
                        self.assertEqual(proof.keys(), expected.keys())
                        for key in proof.keys() - set(KEYS):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_private_pause_never_supplies_a_second_verdict(self):
        # Add both missing Rest premises to an input read. A replacement
        # still has no independent observation of a live pending field.
        cases = []
        for helper, submissions, logs in self.submissions67():
            for done in self.delivery67(helper)[2:]:
                pause = self.finish67(done)[1]
                heard, asked = self.after_pause68(pause, A)[:2]
                question = self.written(asked, "ask69", 22122, 22122)
                stale = self.walk(asked)[1]["asked"]
                paths = [(heard, None, []), (asked, question, [])]
                if not pause[2]:
                    restored, store = self.restored69(pause)
                    paths.append((restored, None, store))
                for state, step, change in paths:
                    reads, proof = self.walk(state)

                    def compare(worker):
                        return evidence(submissions, bool(pause[2]), step, change, reads.views[0], worker, logs)

                    rows, verdict = compare(proof)
                    pending = next(row[-1] for row in rows if row[0] == "Read67")
                    destination = next(row[1:] for row in rows if row[0] == "DestinationAfter69")
                    mixed = [*rows, ("PendingAtRest68", "22122", pending), ("DestinationAfter68", *destination)]
                    cases.append((mixed, verdict))
                    cases.append(([r for r in mixed if r[0] != "Live69"], None))
                    # Keep every other field, including the submitted
                    # question if present. Swap only the two live counts.
                    other = "1" if step else "2"
                    cases.append(([(*r[:2], other, *r[3:]) if r[0] == "OutcomeOnly67" else r for r in rows], None))
                    if not step:
                        changed, _ = compare(dict(proof, asked=stale))
                        self.assertEqual([a[0] for a, b in zip(rows, changed, strict=True) if a != b],
                                         ["OutcomeOnly65", "OutcomeOnly67"])
                        cases.append((changed, None))
        self.check_sample(cases, dict(Delivered=40, withheld=104))

    def test_two_pause_trails_for_one_job_cannot_change_the_step_under_resume(self):
        cases = []
        for helper, submissions, logs in self.submissions67():
            queued = self.finish67(self.delivery67(helper)[3])[1]
            heard, asked = self.after_pause68(queued, A)[:2]
            for state, question in ((heard, None), (asked, self.written(asked, "ask69", 22122, 22122))):
                reads, proof = self.walk(state)
                rows, verdict = evidence(submissions, True, question, [], reads.views[0], proof, logs)
                # A second, internally consistent four-event trail names
                # the same consumed job at the same height. Only one can
                # be the prefix of the submitted Resume and the live read.
                alt = []
                for row in rows:
                    if row[0] in ("BufferedAt69", "PeekAfter68", "Rest68"):
                        changed = list(row)
                        changed[3 if row[0] == "BufferedAt69" else 4] = "another-trail"
                        if row[0] != "PeekAfter68":
                            self.assertEqual(changed[-2], "local68")
                            changed[-2] = "another-step"
                        alt.append(tuple(changed))
                self.assertEqual(len(alt), 3)
                for mixed in (rows + alt, alt + rows):
                    cases.append((mixed, verdict))
                    # Both historical counts refer to this one worker.
                    # A stale empty count at either position must stop it.
                    for name in ("OutcomeOnly65", "OutcomeOnly67"):
                        cases.append(([(*r[:2], "0", *r[3:]) if r[0] == name else r for r in mixed], None))
                    # Even with the other writer available, only the
                    # observed prefix can be used to interpret Resume.
                    cases.append(([r for r in mixed if r[0] != "Resumed69"], None))
        self.check_sample(cases, dict(Delivered=32, withheld=96))

    def test_ten_destinations_for_each_live_input_and_nested_history(self):
        cases = []
        counts = Counter()
        for code, (helper, submissions, full) in enumerate(self.submissions67()):
            for done in self.delivery67(helper)[2:]:
                pause = self.finish67(done)[1]
                heard, asked = self.after_pause68(pause, A)[:2]
                paths = [(heard, None, []), (asked, self.written(asked, "ask69", 22122, 22122), [])]
                if not pause[2]:
                    restored, store = self.restored69(pause)
                    paths.append((restored, None, store))
                for state, question, change in paths:
                    reads, proof = self.walk(state)

                    def make(logs):
                        return evidence(submissions, bool(pause[2]), question, change, reads.views[0], proof, logs)

                    complete = make(full)
                    rows, action = complete
                    self.assertEqual((len(action), action[10][0], len(action[10])), (21, "History66", 52))
                    names = [*DESTINATIONS, "DestinationAfter69"]
                    cuts = self.destination_logs(make, complete, full, ([],) * 10, names, challenge=False)
                    for mask, case in enumerate(cuts):
                        # Split the earlier arrival masks across eight histories.
                        # Always exercise both outcomes of the tenth send.
                        if (mask >> 1) % 8 == code:
                            counts[case[1][:10], bool(pause[2]), bool(question), bool(change)] += 1
                            cases.append(case)
                    for name in (*names, "OutcomeOnly67", "Unclaimed69", "Live69", "Heard69"):
                        cases.append(([r for r in rows if r[0] != name], None))
                    for route in submissions[3]:
                        cases.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler67", route) else r
                                       for r in rows], None))
        self.assertEqual((len(counts), set(counts.values())), (1024 * 5, {1}))
        self.check_sample(cases, dict(Delivered=2560, NoArrival=2560, withheld=640))
