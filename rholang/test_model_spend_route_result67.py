"""First read at head 31 without a receipt, client journal or delivery log."""
import base64
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import (helpers, model_body, model_flat, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_result67 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input67 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause66 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_result65 import DESTINATIONS as EARLIER_LOGS, OUTCOMES as EARLIER_OUTCOMES
from .test_model_spend_route_send65 import requests
from .test_model_spend_route_start67 import Reads as Original, Start67Fixture
from .test_query_start import CHECKOUT

OUTCOMES = (*EARLIER_OUTCOMES, "outcome67")
DESTINATIONS = [*EARLIER_LOGS, "DestinationResult67"]


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Keep the actual submissions and handler evidence outside the runner read."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local66", 21970, prior, proof, logs,
                                   atom=atom, destination=DESTINATIONS[-1], displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    rows.append(("Key65", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome65"]["key"])))
    # A historical read has no live grant or dispatch authority.
    pending = sum("pending_input" in proof[key] for key in (*KEYS, *OUTCOMES))
    inputs = sum(key in proof for key in ("heard", "asked"))
    live = str(inputs) if "grant" not in proof else ("Mixed" if inputs else "Grant")
    item = proof["outcome67"]
    actions = {"command", "relay", "offer"} & item.keys()
    rows.append(("OutcomeOnly67", str(pending), live, str(len(actions)),
                 item["status"], atom(item.get("late", []))))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, item, arrival,
                         number=67, reported_at=22048, answered_at=22048, started_at=22048)
    return rows, (*verdict[:9], ("History66", *verdict[9:]), writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result67Fixture(Start67Fixture):
    model = result.MODEL
    pages = Reads
    recovery = staticmethod(result.recover)
    observed, later_at = 22048, 22070

    def delivery67(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send67"], "held67", 22070, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held67", "query-send"], "input69", 22070, "Buffered")
        confirm = ["Confirm", "held67", [["Accepted", RUN, offer, "send67"]]]
        done = self.apply(held, "owner", confirm, "owner67", 22070, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner67", 22070, "Recorded")
        return held, queued, done, recorded

    def samples67(self):
        # Keep every surviving journal, including the oldest one in
        # which substituting send45 for send47 fools RouteObservation.
        examples = {}
        for client, pause in self.pauses66():
            examples.setdefault((client, pause[7][0][1]), pause)
        self.assertEqual(len(examples), 24)
        for pause, client, encoding in product(examples.values(), (A, B), (0, 1)):
            asked = self.after_pause66(pause, client)[1]
            yield pause, client, encoding, asked, self.outcomes67(asked, client, encoding)

    def wide_outcomes67(self):
        for width, inputs, buffered, asked, won, ref in self.wide_grants67():
            start_id, report, late, note, helper = (str(n).zfill(width) for n in range(28, 33))
            claim = [*start(asked)[1:], start_id]
            for response in model_body.reports(start_id):
                answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], response]
                held = self.apply(won, B, ["ReportModel", *claim, ["NoReply"]], report, 22048, "ModelReported")
                delayed = self.apply(held, B, answer, late, 22048, "LateAnswer")
                offered = self.apply(won, B, answer, note, 22048, "Note")
                send = ["Start", model_flat.pack(offered[2][1])]
                claimed = self.apply(offered, "helper", send, helper, 22048, "Started")
                yield width, inputs, buffered, ref, (held, delayed, offered, claimed)


class Result67Tests(Result67Fixture):
    def test_capacity_after_wide_grants_reports_notes_and_helper_claims(self):
        counts = Counter()
        for width, inputs, buffered, ref, states in self.wide_outcomes67():
            for state in states:
                self.check_request_capacity(state, ref, "outcome67")
                counts[width, inputs, buffered] += 1
        paths = product((140, 142), product((False, True), repeat=2), (False, True))
        self.assertEqual(counts, dict.fromkeys(paths, 32))

    def test_each_write_in_each_paging_gap(self):
        schedules = replays = 0
        for _, _, _, _, (_, _, phases) in self.samples67():
            held, late, offered, helper = phases
            older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 22070, "LateAnswer")
            for state, changes in ((held, [late]), (late, [older]), (offered, [helper]),
                                   (helper, self.delivery67(helper))):
                count, runs = self.replay_gaps(state, changes, heads=(31,))
                schedules += count
                replays += runs
        self.assertEqual((schedules, replays), (96 * 7 * 21, 96 * 4 * 21))

    def test_first_note_survives_reused_reply_storage_and_four_consecutive_writes(self):
        # The runner loses its reply buffer before the helper starts.
        # The next Buffer erases the live journal while paging continues.
        for pause, client, encoding in product(self.examples66()[1:], (A, B), (0, 1)):
            asked = self.after_pause66(pause, client)[1]
            _, _, (_, _, offered, helper) = self.outcomes67(asked, client, encoding)
            held, queued, _, recorded = self.delivery67(helper)
            original, expected = self.walk(offered)
            self.assertEqual(expected["outcome67"]["status"], "Offered")
            for gap in (1, 2, 3, 18):
                reads = Reads(offered, self.observed)
                changes = dict(enumerate((helper, held, queued, recorded), gap))

                def batch(commands):
                    index = len(reads.commands)
                    if index == 1:
                        reads.views[0].clear()
                    if index in changes:
                        reads.state, reads.height = changes[index], self.later_at
                    return reads(commands)

                proof = self.recovery(RUN, batch, [], capacity=CAPACITY)
                self.assertIs(reads.state, recorded)
                self.assertEqual(reads.commands, original.commands)
                self.assertEqual(proof["outcome67"], expected["outcome67"])
                for name in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[name]["request_body"], expected[name]["request_body"])

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        tracker, select, pattern, guard, arguments, branch = self.result_terms(67)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 22048])

        checked, caught = 0, Counter()
        for pause, client, encoding, _, (won, _, phases) in self.samples67():
            prior = self.view(won, ["RouteStart67"], 22048)
            for state in phases:
                facts, store, _, journal, index, height = snapshot(state)
                view = self.view(state, ["RouteChange"], height)
                env = dict(view=view, facts=facts, store=store, journal=journal, index=index, height=height)
                choice = tracker.evaluate(select, env)
                self.assertTrue(bind(pattern, [choice, view], env))
                env.update(choice=choice, result=prior)
                self.assertTrue(read(guard, env))
                self.assertEqual([read(arg, env) for arg in arguments], snapshot(won))
                self.assertEqual(index, snapshot(state)[4])
                expected = self.view(state, ["RouteResult67"], height)
                self.assertEqual(expected, [*prior[:37], *self.view(state, ["RouteObservation"], height)[5:]])
                self.assertEqual(tracker.evaluate(branch, env), expected)
                self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                wrong = deepcopy(prior)
                wrong[0][1][2] = 31
                self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                if state[2][0] == "Reported" and view[1][1][-1]:
                    changed = deepcopy(view)
                    changed[1][1][-1][2] = model_body.reports("s65")[encoding]
                    self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[37:])
                    self.assertEqual(self.view(changed, ["RouteResult67"], height), [])
                    caught[client, encoding, pause[4][2]["Route"][5]] += 1
                checked += 1
        self.assertEqual(checked, 384)
        self.assertEqual(caught, dict.fromkeys(product((A, B), (0, 1), (A, B)), 4))

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(67, 31, 37)

    def test_runner_only_in_the_observed_phase_and_no_second_start(self):
        for pause in self.examples66()[1:]:
            heard, asked, *_ = self.after_pause66(pause, B)
            won, _, phases = self.outcomes67(asked, B)
            for state in (pause, heard, asked, won, *self.delivery67(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult67"], 22070), [])
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult67"], "read", 22048),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult67"], 22047), [])
                self.assertEqual(self.view(state, ["RouteStart67"], 22048), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 22049, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult67", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_timeouts_capacity_and_stable_head(self):
        for pause in self.examples66()[1:]:
            asked = self.after_pause66(pause, B)[1]
            won, ref, phases = self.outcomes67(asked, B)
            self.check_timeouts(phases[-1])
            for state in phases:
                self.check_request_capacity(state, ref, "outcome67")
                self.check_heads(state, state, head=30)
                # Serve the actual pre-report archive at a later height.
                # Its immutable page still agrees, but its head is only 30.
                trace = []
                with self.assertRaisesRegex(ValueError, "regressed sealed history"):
                    self.walk(state, later=won, trace=trace)
                self.assertEqual(len(trace), 3)
                self.assertEqual(trace[-1][0], [("runner", ["RouteHistory", 19])])

    def reject_first(self, state, view):
        """A bad first observation cannot be repaired by a later page."""
        def substitute(command, reply):
            self.assertEqual(command, ["RouteResult67"])
            reply["details"][1] = view

        reads = Reads(state, self.observed, substitute)
        with self.assertRaises(ValueError):
            result.recover(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(reads.commands, [["RouteResult67"]])

    def test_head_31_checkpoint_27_and_predecessor_before_paging(self):
        for pause, client in product(self.examples66()[1:], (A, B)):
            asked = self.after_pause66(pause, client)[1]
            for state in self.outcomes67(asked, client)[2]:
                reads, proof = self.walk(state)
                view = reads.views[0]
                phase, _, head, _ = view[-4:]
                self.assertEqual(proof["outcome67"]["previous"], ["ask65", "s65"])
                self.assertEqual(proof["outcome65"]["checkpoint"], view[0][0][0])
                self.assertEqual(view[0][0][0], ["Checkpoint", 27, 118, "pause66"])
                if phase == "Held":
                    _, _, position, link, _ = head[3]
                    self.assertEqual((position, link), (31, ["ask65", "s65"]))
                    # 67 = position + page + 9 holds at three pairs.
                    for wrong, page in ((29, 29), (30, 28)):
                        altered = deepcopy(view)
                        record = altered[-2][3]
                        record[2] = wrong
                        record[4][1][1][2][2][3][1][1] = page
                        self.assertEqual(spend.first_report(RUN, "read", self.observed, wrong, link, record[4]),
                                         [wrong, "ask67", "s67"])
                        self.reject_first(state, altered)
                        record[2] = 31
                        self.reject_first(state, altered)
                    previous, cursor = (3, 3), (3, 4, 1, 1, 2, 2, 3, 1)
                else:
                    previous, cursor = (2, 0), (2, 1, 1, 3, 3, 1)
                for path, value in ((previous, ["ask63", "s63"]), (cursor + (3,), "pause64"),
                                    (cursor + (1,), 26)):
                    altered = deepcopy(view)
                    replace(altered[-2], path, value)
                    self.reject_first(state, altered)

    def test_private_grant_cannot_stand_in_for_the_live_phase(self):
        for pause, client in product(self.examples66()[1:], (A, B)):
            asked = self.after_pause66(pause, client)[1]
            won, _, phases = self.outcomes67(asked, client)
            grant = self.view(won, ["RouteStart67"], self.observed)
            saved, claim, trail = grant[-1]
            for state in phases:
                outcome = self.view(state, ["RouteResult67"], self.observed)
                self.assertEqual(grant[:-1], outcome[:-4])
                self.assertEqual((saved, trail), (outcome[-3], outcome[-1]))
                self.reject_first(state, grant)
                self.reject_first(state, [*grant[:-1], "Unreported", saved, claim, trail])
                self.reject_first(state, [*outcome[:-2], claim, trail])

    def test_missing_records_and_bad_live_job_or_debit(self):
        extra = [(8, (f"note{n}", f"send{n}")) for n in (59, 61, 63, 65)]
        for n in range(27, 32):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        for pause in self.examples66()[1:]:
            asked = self.after_pause66(pause, B)[1]
            _, _, phases = self.outcomes67(asked, B)
            self.check_missing_records(["RouteResult67"], *phases, extra=extra)
            for state in phases:
                for path, value in (
                    ((0, 2), ["At", ["Zero"]]), ((4, 0), 30), ((4, 0), 32), ((4, 1, 0), "ask65"),
                    ((4, 2, "s67"), ["Released"]), ((4, 2, "Send"), ["helper", "send65", 21948]),
                    ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s65"),
                    ((5, 31, 1, 0), "ask51"), ((5, "routes", 31, 6), 22026), ((6,), asked[6]),
                    ((7, 1, 3, 1), "pause60"), ((7, 1, 4, 2), 22023), ((7, 1, 5, 1), "ask63"),
                    *(((5, "sends", p, 1), []) for p in range(20, 31)),
                ):
                    changed = deepcopy(state)
                    replace(changed, path, value)
                    with self.subTest(path=path, phase=state[2][0], buffered=bool(pause[2])):
                        self.assertNotEqual(changed, state)
                        self.assertEqual(self.view(changed, ["RouteResult67"], 22048), [])

    def test_spliced_outcomes_overlaps_and_reused_writers_before_paging(self):
        _, _, pause = self.examples66()
        asked = self.after_pause66(pause, B)[1]
        held, late, offered, helper = self.outcomes67(asked, B)[2]
        for state, path, value in (
            (held, (-3, 1, 1), 65), (held, (-2, 3, 2), 30), (held, (-2, 3, 4, 3, 1, 1), True),
            (held, (-2, 1), "other"), (late, (-2, 4, 0), "resume67"), (late, (-2, 4, 1), 22047),
            (late, (-2, 4, 1), 22049), (late, (-2, 4, 2), model_body.reports("s65")[0]),
            (offered, (-3, 4, 2), "East1"), (offered, (-2, 0), 22047), (offered, (-2, 1), 30),
            (offered, (-2, 2, 1, 3, 1, 3, 1), "s65"), (offered, (-2, 4, 1, 6), "other"),
            (offered, (-2, 4), []), (helper, (-4,), "Offered"),
            (helper, (-2, 4), ["Held", "send67", "hold"]), (helper, (-2, 4, 1), "send65"),
            (helper, (-2, 2, 1, 2, 2), 22047), (held, (-1,), []), (held, (-1, 1, 4, 1), "report67"),
            (late, (-1, 1, 4, 1), "late67"), (offered, (-1, 1, 4, 1), "note67"),
            (helper, (-1, 1, 4, 1), "send67"), (helper, (-1, 1, 5, 2), 22024),
            (helper, (0, 1, 0), 22047), (held, (1, 1, 2), 27), (late, (2, 2, 3, 1), "pause64"),
            (offered, (3,), []), (helper, (36, 0, 1, 2), 23), (held, (36, 2, 2), []),
            *((helper, (i, 1, 2), 31) for i in range(4, 36) if i % 4 < 2),
            *((held, (i,), []) for i in range(7, 36, 4)),
            *((helper, (-1, 1, 4, 1), name) for name in ("local66", "s65", "send47", "peek-22048")),
        ):
            with self.subTest(path=path, value=value):
                changed = self.view(state, ["RouteResult67"], self.observed)
                before = changed
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                replace(changed, path, value)
                self.reject_first(state, changed)

    def test_later_pages_also_check_the_four_outcome_writers(self):
        asked = self.after_pause66(self.examples66()[2], B)[1]
        phases = self.outcomes67(asked, B)[2]
        for state, writer in product(phases, ("s40", *(f"peek-{at}" for at in range(22049, 22070)))):
            def edit(command, reply):
                if command != ["RouteResult67"]:
                    return
                phase, _, head, _ = reply["details"][1][-4:]
                if phase == "Held":
                    if head[4]:
                        head[4][0] = writer
                    else:
                        head[1] = head[3][4][1][2] = writer
                elif phase == "Helper":
                    head[4][1] = head[2][1][2][1] = writer
                else:
                    head[4][1][6] = head[2][1][1][4][6] = writer

            reads = Reads(state, self.observed, edit)
            with self.subTest(phase=state[2][0], writer=writer):
                with self.assertRaises(ValueError):
                    self.recovery(RUN, reads, [], capacity=CAPACITY)
                self.assertGreater(len(reads.commands), 1)

    def test_buffer69_can_erase_eleven_trails_before_the_first_delivery_read(self):
        # This private projection can check the bytes. It cannot recover
        # displaced inputs or turn an empty replay into evidence of Event.
        def project(state):
            return model_flat.pack(self.model.route_receipt(
                state, RUN, 22070, "peek", A, winner=self.model.replay_start67, archive=True))

        intact = displaced = caught = 0
        for client, pause in self.pauses66():
            asked = self.after_pause66(pause, client)[1]
            helper = self.outcomes67(asked, client)[2][-1]
            before = self.view(helper, ["RouteResult67"], 22070)
            for state in self.delivery67(helper):
                self.assertEqual(self.view(state, ["RouteResult67"], 22070), [])
                short = self.view(state, ["RouteSend"], 22070)
                full = project(state)
                self.assertEqual(full[-3:], short[-3:])
                saved, head, (trail, pending, _) = full[-3:]
                self.assertEqual((saved, head[:4]), (before[-3], before[-2][:4]))
                if pending:
                    self.assertEqual(pending, ["held67", "input69", "query-send"])
                    self.assertEqual(trail, ["Unknown"])
                    for group in [full[i:i+4] for i in range(0, 36, 4)] + [full[36]]:
                        self.assertEqual(group[2][1:], [["Unknown"], ["Unknown"]])
                        self.assertEqual(group[3], ["Unknown"])
                    displaced += 1
                else:
                    self.assertEqual(full[:37], before[:37])
                    self.assertEqual(trail, before[-1])
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 22070), short)
                        self.assertEqual(project(changed), [])
                        caught += 1
        self.assertEqual((intact, displaced, caught), (8192, 8192, 4))

    def test_buffer69_erases_the_writer_of_resume67(self):
        _, _, pause = self.examples66()
        for client in (A, B):
            histories = []
            for writer in ("resume67", "alternate67"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 22022, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask67", 22022, "Ask")
                helper = self.outcomes67(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome67"]["buffer"][1][4][1], writer)
                histories.append(self.delivery67(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)

    def check_sample(self, cases, expected):
        self.assertEqual(Counter(v[0] if v else "withheld" for _, v in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 96):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i + 96]))
            self.assertEqual(counts, expected)

    def test_one_outcome_with_a_stale_observation_of_the_same_request(self):
        # All four outcomes have the same POST, arrival, previous key,
        # observation height and destination logs. Share an atom table
        # across observations so different values stay different.
        cases = []
        for helper, commands, logs in self.submissions65():
            for done, client in product(self.delivery65(helper)[2:], (A, B)):
                pause = self.finish65(done)[1]
                asked = self.after_pause66(pause, client)[1]
                _, ref, phases = self.outcomes67(asked, client)
                answer = model_body.reports("s67")[0]
                target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send67"]
                handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                atom = atoms()
                snapshots = []
                for label, state in zip(("Arrived", "Late", "Offered", "Started"), phases, strict=True):
                    reads, proof = self.walk(state)
                    snapshots.append(evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                              reads.views[0], proof, logs, row, atom=atom))
                for a, b in ((0, 1), (1, 0), (2, 3), (3, 2), (0, 2), (2, 0)):
                    rows, verdict = snapshots[a]
                    other, _ = snapshots[b]
                    mixed = rows + [r for r in other if r not in rows and r[0] != "OutcomeOnly67"]
                    cases.append((mixed, verdict))
                    cases.append(([r for r in mixed if r[0] != "OutcomeOnly67"], None))
        self.check_sample(cases, dict(Delivered=192, withheld=192))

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
            # Exercise all eleven earlier journals. Rotate the winners
            # at 57 through 63 as in the Start 67 comparison.
            if (args[0][0][0][2].client, args[0][0][2].client, args[0][2].client, args[2].client) != (
                    client, client53, client55, B if client == A else A):
                return
            for pause, prior, records in self.histories67(previous, args, logs, client, encoding):
                for current in (A, B):
                    for rows, verdict, first in self.compare_outcome(pause, prior, records, current, encoding, seen):
                        if first:
                            mutations += sum(map(len, rows))
                        yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            # Group only identical fact lists after comparing the bytes.
            self.assertEqual(counts, dict(Delivered=112_640, NoArrival=112_640,
                                          withheld=mutations + 45 * 120 + 88 * (5 + 4 * 3)))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:9], v[-6], v[-4]), verify)
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        cuts = product(*[("Delivered", "NoArrival")] * 9, ("event67", "resume67"), labels)
        self.assertEqual(outcomes, dict.fromkeys(cuts, 88))
        # Eleven earlier journals or Buffer 67, two winners, five outcomes.
        self.assertEqual(layouts, 12 * 2 * 5)
        self.assertEqual(withheld, mutations + 45 * layouts + 176 * (5 + 4 * 3))

    def compare_outcome(self, pause, commands, logs, client, encoding, seen=None):
        script = commands
        for _ in EARLIER_OUTCOMES:
            script = script[0]
        asked = self.after_pause66(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes67(asked, client, encoding)
        prior = self.view(pause, ["RoutePause66"], 22048)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s67")[encoding]
        other = model_body.reports("s67")[1 - encoding]
        empty, full = zip(*logs, strict=True)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult67"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 31, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 22048)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [22048, 30, 31, *prior[0][1][3:]]])
            rests = {"prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64", "rest66"}
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            originals = (*requests(commands[0], commands[2]), ref)
            for key, original in zip(OUTCOMES, originals, strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
            item = proof["outcome67"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (31, 31, 67, 2))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report67", 22048, ["NoReply"]]))
                self.assertEqual(item["late"], ["late67", 22048, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send67", 22048] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows, action = complete
            self.assertEqual((len(action), action[9][0], len(action[9])), (16, "History66", 52))
            self.assertNotIn("PendingAtRest66", {r[0] for r in rows})
            layout = tuple(r[0] for r in rows), client
            challenge = seen is not None and layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=22048)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(make, complete, full, empty, DESTINATIONS, challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("67") else r for r in rows], None, False
            if row:
                older = dict(row, body=commands[5]["body"])
                yield evidence(*reference, full, older)[0], None, False
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None, False
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler67", route) else r for r in rows], None, False

        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            view, proof = observe(held, "NoArrivalYet")
            yield from compare("NoArrivalYet", held, view, proof, None)
            path = Path(root) / route
            body = model_body.response_bytes(answer)
            self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, body), (200, body))
            row, = helpers.read(path)
            self.assertTrue(query_start_worker.matches_bytes([row], ref.request, body, status=200))
            self.assertEqual(self.walk(held)[1], proof)
            yield from compare("Arrived", held, view, proof, row)
            for label, state in (("Late", late), ("Offered", offered), ("Started", helper)):
                yield from compare(label, state, *observe(state, label), row)

    def test_fifteen_requests_cannot_identify_the_outcome_writer(self):
        cases = []
        for previous, commands, full in self.submissions65():
            pause = self.finish65(self.delivery65(previous)[-1])[1]
            for client, encoding in product((A, B), (0, 1)):
                self.compare_writers(cases, pause, commands, full, client, encoding)
        self.check_sample(cases, dict(Delivered=128, NoArrival=128, withheld=2880))

    def compare_writers(self, cases, pause, commands, full, client, encoding):
        asked = self.after_pause66(pause, client)[1]
        won, ref, (held, late, noted, helper) = self.outcomes67(asked, client, encoding)
        answer = model_body.reports("s67")[encoding]
        claim = [*start(asked)[1:], "s67"]
        report = ["ReportModel", *claim, ["NoReply"]]
        returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
        send = ["Start", model_flat.pack(noted[2][1])]
        target = ["Accepted", RUN, send[1], "send67"]
        handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
        for label, state, other, key in (
            ("Arrived", held, self.apply(won, client, report, "different", 22048, "ModelReported"), "report"),
            ("Late", late, self.apply(held, client, returned, "different", 22048, "LateAnswer"), "late"),
            ("Offered", noted, self.apply(won, client, returned, "different", 22048, "Note"), "note"),
            ("Started", helper, self.apply(noted, "helper", send, "different", 22048, "Started"), "delivery"),
        ):
            reads, proof = self.walk(state)
            changed, rebuilt = self.walk(other)
            for name in (*KEYS, *OUTCOMES):
                self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
            self.assertNotEqual(proof["outcome67"][key], rebuilt["outcome67"][key])
            reference = commands, True, ref, handlers, answer, label
            view = reads.views[0]
            for last in ([], full[-1]):
                cuts = (*full[:-1], last)
                rows, verdict = evidence(*reference, view, proof, cuts, row)
                cases.append((rows, verdict))
                cases.append((evidence(*reference, changed.views[0], rebuilt, cuts, row)[0], None))
                # Relabel both the runner view and the worker's proof as the private grant.
                cases.append(([
                    (*r[:5], "Unreported", *r[6:]) if r[0] == "Head67" else
                    (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt67" else r for r in rows], None))
                for alias in ("DestinationAt66", "DestinationAfter66", "DestinationAfter67", "DestinationStart67"):
                    cases.append(([(alias, *r[1:]) if r[0] == DESTINATIONS[-1] else r for r in rows], None))
                if label == "Offered":
                    missing = deepcopy(view)
                    missing[-2][4] = []
                    cases.append((evidence(*reference, missing, proof, cuts, row)[0], None))
                for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                    wrong = dict(row, **{name: "different"})
                    cases.append((evidence(*reference, view, proof, cuts, wrong)[0], None))

    def test_delayed_outcome_cannot_restore_a_private_job_grant_or_command(self):
        helper, commands, logs = next(self.submissions65())
        cases = []
        for done, client in product(self.delivery65(helper)[2:], (A, B)):
            pause = self.finish65(done)[1]
            asked = self.after_pause66(pause, client)[1]
            won, ref, phases = self.outcomes67(asked, client, 1)
            grant = self.view(won, ["RouteStart67"], 22055)[-1]
            answer = model_body.reports("s67")[1]
            handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
            # Model the empty handlers before the response is available.
            for label, state in zip(("NoArrivalYet", "Late", "Offered", "Started"), phases, strict=True):
                row = None
                if label != "NoArrivalYet":
                    target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send67"]
                    handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                reads, proof = self.walk(state, at=22055)
                item = proof["outcome67"]
                self.assertEqual((item["observed"], item["started"]), (22055, 22027))

                def compare(worker):
                    return evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                    reads.views[0], worker, logs, row)

                cases.append(compare(proof))
                for field, value in (("grant", grant), ("asked", {}), ("heard", {})):
                    cases.append((compare({**proof, field: value})[0], None))
                for key in ("outcome63", "outcome65", "outcome67"):
                    changed = {**proof, key: dict(proof[key], pending_input=[])}
                    cases.append((compare(changed)[0], None))
                for field in ("command", "relay", "offer"):
                    changed = dict(proof, outcome67={**item, field: ref.command})
                    cases.append((compare(changed)[0], None))
        self.check_sample(cases, dict(Delivered=16, withheld=144))

    def test_nine_logs_and_both_handlers(self):
        # Split the engine sample across two input paths, both winners
        # and five outcomes. The larger offline comparison crosses them.
        helper, commands, full = next(self.submissions65())
        cases, covered = [], Counter()
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        logs = [([], log) for log in full]
        for path, (done, client) in enumerate(product(self.delivery65(helper)[2:], (A, B))):
            pause = self.finish65(done)[1]
            for rows, verdict, _ in self.compare_outcome(pause, commands, logs, client, int(client == B)):
                if verdict is None:
                    cases.append((rows, None))
                    continue
                mask = sum(1 << i for i, value in enumerate(verdict[:9]) if value == "Delivered")
                if (mask >> 1) % 20 == 5 * path + labels.index(verdict[-4]):
                    covered[mask] += 1
                    cases.append((rows, verdict))
                if not mask:
                    for name in (*DESTINATIONS, "Key65", "Head67", "OutcomeOnly65", "OutcomeOnly67"):
                        cases.append(([r for r in rows if r[0] != name], None))
        self.assertEqual(covered, dict.fromkeys(range(512), 1))
        self.check_sample(cases, dict(Delivered=256, NoArrival=256, withheld=20 * 13 + 4 * 17))
