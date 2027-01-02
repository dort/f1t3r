"""First runner observation of input 67 without a receipt for Pause 66."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import model_body, model_clients, model_flat, model_spend_route as routed, model_spend_route_input67 as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause66 import Pause66Fixture, Reads as Original, evidence as pause_evidence
from .test_model_spend_route_result65 import DESTINATIONS, OUTCOMES
from .test_model_spend_route_send65 import requests


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change, *, resume_at=22022):
    """Compare the original input with the surviving journal after Hear or Ask."""
    if buffered:
        writer, event = "resume67", "input67"
        saved = ["held65", event, "query-send"]
        events = [["Buffered", event, 21970], ["Recorded", "owner65", 21970], ["Ask", "local66", 22000],
                  ["Pause", "pause66", 22000], ["Hear", writer, resume_at]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume67", atom(saved), atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed67", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event67"
        rows.append(("Event67", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs, *, resume_at=22022, at=22022):
    """Only MM2 sees the input submission, earlier writers and nine independent logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local66", 21970, prior, proof, logs,
                                   atom=atom, destination="DestinationAfter67")
    # Keep the nine arrivals accessible and compare every prior field
    # inside a single tuple. The flat result would have arity 65.
    verdict = (*verdict[:9], ("History66", *verdict[9:]))
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    pending = sum("pending_input" in proof[key] for key in (*KEYS, *OUTCOMES))
    rows.extend([
        ("Unclaimed67", str(heard["observed"]), str(pending), "1" if "grant" in proof else "0"),
        ("Live67", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard67", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change, resume_at=resume_at)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step67", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open67", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
        return rows, (*verdict, "Ask", writer, question.step)
    rows.append(("HearOnly67", str(at), event, atom(change)))
    return rows, (*verdict, "Hear", writer, "Empty")


class Input67Fixture(Pause66Fixture):
    model = intake.MODEL
    pages = Reads
    recovery = staticmethod(intake.recover)
    observed, later_at = 22022, 22048

    def restored67(self, pause, writer="roll"):
        restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], writer, 22000, "Restored")
        event = ["Event", ["Number", 67], writer, "query-send"]
        return self.apply(restored, "agent", event, "event67", 22022, "Hear"), model_flat.pack(restored[1])

    def wide_inputs67(self):
        for width, inputs, done, ref in self.wide_deliveries65():
            if done[2] and (done[2][0] == "Held" or done[2][2]):
                continue
            local, pause, writer, step = (str(n).zfill(width) for n in range(24, 28))
            before = self.apply(done, "agent", ["Step"], local, 22000, "Ask")
            rested = self.apply(before, "helper", ["Answer", ["Number", 66], ["Rests"]], pause, 22000, "Pause")
            command = (["Resume", rested[2][1]] if rested[2] else
                       ["Event", ["Number", 67], rested[1][1], "query-send"])
            heard = self.apply(rested, "agent", command, writer, 22021, "Hear")
            asked = self.apply(heard, "agent", ["Step"], step, 22022, "Ask")
            yield width, inputs, bool(rested[2]), ref, heard, asked


class Input67Tests(Input67Fixture):
    def test_rendered_hear_ask_and_private_pause_share_a_snapshot(self):
        counts = self.check_rendered_input(67, 22022, 22000, self.pauses66(), self.after_pause66, self.restored67)
        # Only two direct histories still carry send47. Each has
        # Hear, Ask and Hear after rollback as substitution controls.
        self.assertEqual(counts, (10_240, 2 * 3))

    def test_guard_the_joint_peek_and_each_journal_choice(self):
        self.check_intake_guards(67)

    def test_timeouts_heads_and_capacity(self):
        ref, direct, queued = self.examples66()
        for pause in (direct, queued):
            heard, opened, *_, later = self.after_pause66(pause, B)
            for state in (heard, opened):
                self.check_heads(state, later, head=30)
                self.check_timeouts(state)
                self.check_request_capacity(state, ref, "outcome65")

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
            # The two encodings coincide after checking request and answer bytes.
            distinct = 11 * 32 * 5
            self.assertEqual(counts, dict(Delivered=256 * distinct, NoArrival=256 * distinct,
                                          withheld=mutations + 45 * 35 + 3 * distinct))

        # Count the single-field changes and omissions once per journal layout.
        mutations = 0

        def scenarios(*args):
            nonlocal mutations
            for rows, verdict, first in self.input_cases(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        def key(verdict):
            return (*verdict[:9], *verdict[-3:])

        outcomes, layouts, withheld = self.compare_at65(client53, client55, scenarios, key, verify)
        arrivals = product(("Delivered", "NoArrival"), repeat=9)
        paths = {("Hear", "event67", "Empty"): 1408, ("Hear", "resume67", "Empty"): 704,
                 ("Ask", "event67", "ask67"): 704, ("Ask", "resume67", "ask67"): 704}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        # Event, Event after rollback and Ask per surviving journal.
        # Buffer 67 displaces them all with Resume and its Ask.
        self.assertEqual(layouts, 11 * 3 + 2)
        self.assertEqual(withheld, mutations + 45 * layouts + 3 * 3520)

    def input_cases(self, previous, commands, logs, client, encoding, seen):
        script = commands
        for _ in OUTCOMES[:-1]:
            script = script[0]
        helper, ref, answer, target = self.helper65(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        submissions = commands, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        names = [*DESTINATIONS, "DestinationAfter67"]
        for done in self.delivery65(helper)[2:]:
            _, pause = self.finish65(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause66(pause, client)[:2]
            question = self.written(opened, "ask67", 22022, 22022)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored67(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput67"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 30, [20, "ask45", "s45"]])
                self.assertEqual(view[:37], self.view(pause, ["RoutePause66"], 22022))
                self.assertEqual(view[37], self.view(state, ["RouteOpening"], 22022)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in zip(OUTCOMES, requests(commands, ref), strict=True):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
                self.assertEqual(proof["rest66"]["confirmed"], 21970 if buffered else None)
                self.assertEqual(proof["rest66"]["step"], "local66" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if buffered:
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=22022, number=67, source=expected.full[2][1],
                        step="ask67", asked=22022, assignment=expected.fields[:3], recipe=expected.fields[3],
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
                                                   recover=intake.recover, height=22022)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                for i, (facts, action) in enumerate(self.destination_logs(
                        make, complete, full, blank, names, challenge=challenge)):
                    yield facts, action, challenge and i == 0
                for destination in handlers:
                    yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler65", destination) else r for r in rows], None, False

                # A different, internally consistent input or Step needs
                # independent submission evidence to distinguish it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other67", 22022, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other67", 22022, "Hear")
                elif restored:
                    other = self.restored67(pause, "other67")[0]
                else:
                    event = ["Event", ["Number", 67], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other67", 22022, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(submissions, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None, False

    def test_missing_private_records_can_suspend_each_input(self):
        _, direct, queued = self.examples66()
        extra = []
        for n, turn in zip(range(27, 31), range(59, 66, 2), strict=True):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4),
                          (8, (f"note{turn}", f"send{turn}"))])
        self.check_missing_records(["RouteInput67"], *self.after_pause66(direct, A)[:2],
                                   *self.after_pause66(queued, B)[:2], self.restored67(direct)[0], extra=extra)

    def test_submitted_resume_identifies_a_writer_change_even_with_the_same_prompt(self):
        cases = []
        for helper, submissions, full in self.submissions65():
            direct, queued = (self.finish65(done)[1] for done in self.delivery65(helper)[2:])
            event = self.after_pause66(direct, A)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 67], direct[1][1], "query-send"],
                                 "event67", 22021, "Hear")
            self.assertEqual(earlier, event)  # Event leaves no timestamp.
            if submissions[1]:
                self.assertEqual(event[7][1][4][1], "resume65")
                event[2][1] = "resume65"
                with self.assertRaises(ValueError):
                    self.walk(event)

            heard, asked = self.after_pause66(queued, A)[:2]
            question = self.written(asked, "ask67", 22022, 22022)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state)
                self.assertIsNone(proof["rest64"]["step"])
                self.assertEqual(proof["outcome65"]["buffer"], ["Unknown"])
                trials = [(reads, proof)]
                # Change only the recovered Resume. The same source,
                # fourteen requests and any open prompt survive each edit.
                for field, value in ((1, "local64"), (1, "resume65"), (1, "other67"), (2, 22021)):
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
                            self.assertNotIn("PendingAtRest66", {r[0] for r in rows})
                            for kind in ("DestinationAfter66", "DestinationAt66", "DestinationSend65"):
                                cases.append(([(kind, *r[1:]) if r[0] == "DestinationAfter67" else r
                                               for r in rows], None))
        self.check_sample(cases, dict(Delivered=16, NoArrival=16, withheld=224))

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.examples66()[1:]:
            heard, opened, *later = self.after_pause66(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput67"], 22027), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput67"], "read", 22022),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52",
                                              "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "rest66", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput67", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause66"], 22022), [])
                if pause[2]:
                    self.assertEqual(proof["rest66"]["job"], pause[2])
                    self.assertEqual(proof["rest66"]["events"], state[7][1][:4])
                    for key in ("result", *OUTCOMES):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
            if not pause[2]:
                restored, store = self.restored67(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask67", 22022, "Ask")
                self.assertEqual(fallback[2], ["Question", "event67", "ask67"])
                self.assertEqual(self.view(fallback, ["RouteInput67"], 22022), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_splicing_another_input_or_shorter_read_stops_before_paging(self):
        _, direct, queued = self.examples66()
        for event, resume in zip(self.after_pause66(direct, A)[:2], self.after_pause66(queued, B)[:2], strict=True):
            a, b = (self.view(state, ["RouteInput67"], 22022) for state in (event, resume))
            self.assertEqual(a[:2], b[:2])  # The same seals can precede different inputs.
            for state, original, other in ((event, a, b), (resume, b, a)):
                for wrong in (original[:-1], original + [original[-1]], self.view(state, ["RouteOpening"], 22022),
                              [*original[:-1], other[-1]], [*other[:-1], original[-1]]):
                    def splice(command, reply):
                        self.assertEqual(command, ["RouteInput67"])
                        reply["details"][1] = wrong

                    with self.subTest(fields=len(wrong)), self.assertRaises(ValueError):
                        self.walk(state, edit=splice)

    def test_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.examples66()[1:]:
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume67"
            else:
                command, writer = ["Event", ["Number", 67], pause[1][1], "query-send"], "event67"
            heard = self.apply(pause, "agent", command, writer, 22000, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask67", 22000, "Ask")
            self.assertEqual(self.walk(asked, at=22000)[1]["asked"]["asked"], 22000)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 22022))
            self.assertEqual(self.view(early, ["RouteInput67"], 22022), [])

    def test_first_read_after_start67_needs_all_eleven_seals_and_the_prior_debit(self):
        # Restore the old Route and debit on a private copy only. A
        # public input peek can no longer explain a spent grant.
        checked = caught = 0
        for client, pause in self.pauses66():
            _, opened, won, *_ = self.after_pause66(pause, client)
            expected = self.view(opened, ["RouteInput67"], 22027)
            self.assertEqual(self.view(won, ["RouteInput67"], 22027), [])
            short = self.view(won, ["RouteReservation"], 22027)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[37][2])
            self.assertEqual(short[5][0][0], "s67")
            self.assertEqual(short[5][1][4], [expected[37][1][1], 1, 2, ["ask67", "s67"], []])
            projected = self.before_start(won, at=22027)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput67"], 22027), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput67"], 22027), [])
            checked += 1
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 22027), short)
                self.assertEqual(self.view(self.before_start(changed, at=22027), ["RouteInput67"], 22027), [])
                caught += 1
        self.assertEqual((checked, caught), (4096, 2))

    def test_rollback_is_visible_only_in_the_live_input_and_its_submission(self):
        cases = []
        for helper, submissions, full in self.submissions65():
            direct = self.finish65(self.delivery65(helper)[2])[1]
            event, opened = self.after_pause66(direct, A)[:2]
            restored, store = self.restored67(direct)
            question = self.written(opened, "ask67", 22022, 22022)
            original, rolled, asked = (self.walk(state) for state in (event, restored, opened))
            # Event uses the same writer in two alternative histories.
            # The eleven seals, request source and all prior requests agree.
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
        for previous in self.examples64()[1:]:
            old = self.after_pause64(previous, A)[1]
            helper, _, _, target = self.helper65(previous, A)
            for done in self.delivery65(helper)[2:]:
                pause = self.finish65(done)[1]
                states = list(self.after_pause66(pause, B)[:2])
                if not pause[2]:
                    states.append(self.restored67(pause)[0])
                for state in states:
                    _, proof = self.walk(state)
                    self.assertNotIn("pending_input", proof["outcome65"])
                    self.assertNotIn("grant", proof)
                    for peer in (A, B):
                        stale = tagged(start(old), routed.ROUTES[peer])
                        self.apply(state, peer, stale, "again", 22048, "Ignored")
                    self.apply(state, "helper", ["Start", target[2]], "duplicate", 22048, "Ignored")
                    if pause[2]:
                        job = proof["rest66"]["job"]
                        self.assertEqual(job, pause[2])
                        self.apply(state, "agent", ["Resume", job[1]], "repeat", 22048, "Ignored")

    def test_private_job_cannot_supply_pending_input_or_a_grant_at_a_later_peek(self):
        cases = []
        for helper, submissions, logs in self.submissions65():
            queued = self.finish65(self.delivery65(helper)[3])[1]
            heard = self.apply(queued, "agent", ["Resume", queued[2][1]], "resume67", 22021, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask67", 22023, "Ask")
            question = self.written(asked, "ask67", 22023, 22026)
            for state, step in ((heard, None), (asked, question)):
                reads, proof = self.walk(state, at=22026)
                self.assertEqual(proof["heard"]["observed"], 22026)
                self.assertEqual(proof["heard"]["buffer"][1][4], ["Hear", "resume67", 22021])
                if step:
                    self.assertEqual((proof["asked"]["asked"], proof["asked"]["observed"]), (22023, 22026))

                def compare(worker, resume_at=22021):
                    return evidence(submissions, True, step, [], reads.views[0], worker, logs,
                                    resume_at=resume_at, at=22026)

                cases.append(compare(proof))
                # The input was already consumed. Even an explicit empty
                # pending field would claim a live observation at Rest.
                for key, job in (("outcome65", queued[2][1]), ("outcome65", []), ("outcome63", queued[2][1])):
                    changed = {**proof, key: dict(proof[key], pending_input=job)}
                    cases.append((compare(changed)[0], None))
                cases.append((compare(dict(proof, grant=proof["outcome65"]))[0], None))
                cases.append((compare(proof, resume_at=22026)[0], None))
                if step:
                    cases.append((compare(dict(proof, asked=dict(proof["asked"], asked=22026)))[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=88))

    def test_missing_or_repeated_live_writers_stop_before_paging(self):
        _, direct, queued = self.examples66()
        heard, asked = self.after_pause66(direct, A)[:2]
        resume, opened = self.after_pause66(queued, B)[:2]
        restored, _ = self.restored67(direct)
        for state, path in (
            (heard, (1, 1)), (asked, (3, 2, 2, 2, 2)), (resume, (2, 1, 4, 1)),
            (opened, (2, 1, 4, 1)), (restored, (4, 0, 1, 1)),
        ):
            for writer in ("", "pause66", "note65", "send47", "s65", "peek-22022"):
                def edit(command, reply):
                    self.assertEqual(command, ["RouteInput67"])
                    replace(reply["details"][1][-1], path, writer)

                reads = Reads(state, self.observed, edit)
                with self.subTest(path=path, writer=writer), self.assertRaisesRegex(ValueError, "writer"):
                    intake.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RouteInput67"]])

    def test_worker_checks_all_nine_overlaps_and_the_surviving_input(self):
        _, direct, queued = self.examples66()
        event, opened = self.after_pause66(direct, A)[:2]
        resume, asked = self.after_pause66(queued, B)[:2]
        restored, _ = self.restored67(direct)
        lost = [(3,), (36, 2, 1), (36, 2, 2), (36, 3)]
        for offset in range(4, 36, 4):
            lost.extend([(offset + 2, 1), (offset + 2, 2), (offset + 3,)])
        for state, path, value in (
            (event, (0, 1, 0), 22021), (event, (0, 1, 2), 31), (event, (36, 0, 1, 2), 22),
            *((event, (i, 1, 2), 30 - i // 4 - 1) for i in range(1, 36) if i % 4 < 2),
            *((event, (i, 0, 0, 3), "other") for i in range(1, 34, 4)),
            (event, (3,), []), (event, (2, 2, 1, 2), 22023),
            (event, (37, 0, 2, 1, 1), 67.0), (event, (37, 0, 3, 1, 1, 3), "pause64"),
            (opened, (37, 3, 0, 1), 21999 + model_clients.WINDOW), (opened, (37, 3, 0, 2), [A, "s67", 22022]),
            (opened, (37, 3, 2, 1, 1), 65), (opened, (37, 3, 2, 2, 2, 2), "owner65"),
            (resume, (37, 2), []), (resume, (37, 1, 1), "event67"), (resume, (2, 1, 1, 1), "event67"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (37, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (37, 2, 1, 4, 2), 21999), (asked, (37, 2, 1, 4, 2), True),
            (asked, (37, 2, 1, 5, 1), "ask65"), (asked, (37, 2, 1, 5, 2), 22021),
            (asked, (37, 3), []), (asked, (37, 4), [["Restored", asked[1]]]),
            (restored, (37, 4, 0, 1, 1), "pause66"), (restored, (37, 4, 0, 1, 2), []),
            *((asked, (37, 2, 1, 4, 1), writer) for writer in
              (None, [], {}, False, "input67", "ask67", "peek-22043")),
        ):
            def edit(command, reply):
                if command == ["RouteInput67"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_wide_input_and_step_at_exact_request_capacity(self):
        counts = Counter()
        for width, inputs, buffered, ref, heard, asked in self.wide_inputs67():
            counts[width, inputs, buffered] += 1
            for state in (heard, asked):
                self.check_request_capacity(state, ref, "outcome65")
                _, proof = self.walk(state)
                self.assertEqual(proof["heard"]["source"], ("22" if buffered else "26").zfill(width))
                self.assertEqual(proof["rest66"]["pause"], "25".zfill(width))
                self.assertNotIn("pending_input", proof["outcome65"])
                if state is asked:
                    question = self.written(asked, "27".zfill(width), 22022, 22022)
                    self.assertEqual(proof["asked"]["prompt"], question.prompt)
                    self.assertEqual(proof["asked"]["step"], question.step)
        self.assertEqual(counts, dict.fromkeys(product((140, 142), product((False, True), repeat=2), (False, True)), 4))

    def test_event_through_step_start_and_outcome31(self):
        self.check_gaps(buffered=False, opened=False)

    def test_resume_through_step_start_and_outcome31(self):
        self.check_gaps(buffered=True, opened=False)

    def test_step_on_event_through_outcome31(self):
        self.check_gaps(buffered=False, opened=True)

    def test_step_on_resume_through_outcome31(self):
        self.check_gaps(buffered=True, opened=True)

    def pauses_for_gaps(self, buffered):
        # Keep each surviving journal for each previous winner. Vary the
        # winner at 65, the response encoding and both contenders at 67.
        examples = {}
        for client, previous in self.pauses64():
            examples.setdefault((client, previous[7][0][1]), previous)
        self.assertEqual(len(examples), 22)
        for previous, client, encoding in product(examples.values(), (A, B), (0, 1)):
            helper = self.helper65(previous, client, encoding)[0]
            yield self.finish65(self.delivery65(helper)[2 + buffered])[1]

    def check_gaps(self, *, buffered, opened):
        schedules = replays = 0
        for pause in self.pauses_for_gaps(buffered):
            heard, asked = self.after_pause66(pause, A)[:2]
            initial = asked if opened else heard
            changes = []
            if not opened:
                # The last interruption follows the read at 22042.
                asked = self.apply(heard, "agent", ["Step"], "ask67", 22043, "Ask")
                changes.append(asked)
            target = [*start(asked)[1:], "s67"]
            report = ["ReportModel", *target, ["NoReply"]]
            answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s67")[0]]
            for client in (A, B):
                command = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, command, "s67", 22048, "ModelStarted")
                changes.extend([won, self.apply(won, client, report, "report67", 22048, "ModelReported"),
                                self.apply(won, client, answer, "note67", 22048, "Note")])
            count, runs = self.replay_gaps(initial, changes, heads=(30, 31))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (88 * 21 * (6 if opened else 7), 3696))

    def test_restored_hear_survives_each_gap_after_a_plain_step(self):
        schedules = replays = 0
        for pause in self.pauses_for_gaps(False):
            heard, store = self.restored67(pause)
            self.assertEqual(self.walk(heard)[1]["heard"]["restored"], store)
            ordinary = self.apply(heard, "agent", ["Step"], "ask67", 22043, "Ask")
            self.assertEqual(ordinary[2], ["Question", "event67", "ask67"])
            self.assertEqual(self.view(ordinary, ["RouteInput67"], 22048), [])
            count, runs = self.replay_gaps(heard, [ordinary], heads=(30,))
            schedules += count
            replays += runs
        self.assertEqual((schedules, replays), (1848, 1848))

    def test_first_input_survives_reused_reply_and_buffer69(self):
        for helper, _, _ in self.submissions65():
            for done in self.delivery65(helper)[2:]:
                pause = self.finish65(done)[1]
                heard, asked, won, _, noted = self.after_pause66(pause, B)
                offer = model_flat.pack(noted[2][1])
                sent = self.apply(noted, "helper", ["Start", offer], "send67", 22048, "Started")
                held = self.apply(sent, "owner", ["Unknown", offer, "send67"], "held67", 22048, "Held")
                queued = self.apply(held, "agent", ["Buffer", "held67", "query-send"], "input69", 22048, "Buffered")
                self.assertEqual(queued[7][0][1], "input69")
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
                            self.assertEqual(commands[3][:3], ["ReleaseHistory", "Continue", 30])
                            commands[3][2] = 31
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
        for helper, submissions, logs in self.submissions65():
            for done in self.delivery65(helper)[2:]:
                pause = self.finish65(done)[1]
                heard, asked = self.after_pause66(pause, A)[:2]
                question = self.written(asked, "ask67", 22022, 22022)
                stale = self.walk(asked)[1]["asked"]
                paths = [(heard, None, []), (asked, question, [])]
                if not pause[2]:
                    restored, store = self.restored67(pause)
                    paths.append((restored, None, store))
                for state, step, change in paths:
                    reads, proof = self.walk(state)

                    def compare(worker):
                        return evidence(submissions, bool(pause[2]), step, change, reads.views[0], worker, logs)

                    rows, verdict = compare(proof)
                    pending = next(row[-1] for row in rows if row[0] == "Read65")
                    destination = next(row[1:] for row in rows if row[0] == "DestinationAfter67")
                    mixed = [*rows, ("PendingAtRest66", "22022", pending), ("DestinationAfter66", *destination)]
                    cases.append((mixed, verdict))
                    cases.append(([r for r in mixed if r[0] != "Live67"], None))
                    # Keep every other field, including the submitted
                    # question if present. Swap only the two live counts.
                    other = "1" if step else "2"
                    cases.append(([(r[0], "0", other, "0") if r[0] == "OutcomeOnly65" else r for r in rows], None))
                    if not step:
                        changed, _ = compare(dict(proof, asked=stale))
                        self.assertEqual([a[0] for a, b in zip(rows, changed, strict=True) if a != b],
                                         ["OutcomeOnly65"])
                        cases.append((changed, None))
        self.check_sample(cases, dict(Delivered=40, withheld=104))

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 96):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i + 96]))
            self.assertEqual(counts, expected)

    def test_nine_destinations_for_each_live_input_and_nested_history(self):
        cases = []
        counts = Counter()
        for code, (helper, submissions, full) in enumerate(self.submissions65()):
            for done in self.delivery65(helper)[2:]:
                pause = self.finish65(done)[1]
                heard, asked = self.after_pause66(pause, A)[:2]
                paths = [(heard, None, []), (asked, self.written(asked, "ask67", 22022, 22022), [])]
                if not pause[2]:
                    restored, store = self.restored67(pause)
                    paths.append((restored, None, store))
                for state, question, change in paths:
                    reads, proof = self.walk(state)

                    def make(logs):
                        return evidence(submissions, bool(pause[2]), question, change, reads.views[0], proof, logs)

                    complete = make(full)
                    rows, action = complete
                    self.assertEqual((len(action), action[9][0], len(action[9])), (13, "History66", 52))
                    names = [*DESTINATIONS, "DestinationAfter67"]
                    cuts = self.destination_logs(make, complete, full, ([],) * 9, names, challenge=False)
                    for mask, case in enumerate(cuts):
                        # Split the earlier arrival masks across eight histories.
                        # Always exercise both outcomes of the ninth send.
                        if (mask >> 1) % 8 == code:
                            counts[case[1][:9], bool(pause[2]), bool(question), bool(change)] += 1
                            cases.append(case)
                    for name in (*names, "OutcomeOnly65", "Unclaimed67", "Live67", "Heard67"):
                        cases.append(([r for r in rows if r[0] != name], None))
                    for route in submissions[3]:
                        cases.append(([(*r[:2], "2", r[3]) if r[:2] == ("Handler65", route) else r
                                       for r in rows], None))
        self.assertEqual((len(counts), set(counts.values())), (512 * 5, {1}))
        self.check_sample(cases, dict(Delivered=1280, NoArrival=1280, withheld=600))
