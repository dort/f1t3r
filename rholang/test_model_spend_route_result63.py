"""First read at head 29 without a receipt, client journal or delivery log."""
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
               model_spend_route as routed, model_spend_route_result63 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input63 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause62 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_result61 import DESTINATIONS as EARLIER_LOGS, OUTCOMES as EARLIER_OUTCOMES
from .test_model_spend_route_send61 import requests
from .test_model_spend_route_start63 import Reads as Original, Start63Fixture
from .test_query_start import CHECKOUT

OUTCOMES = (*EARLIER_OUTCOMES, "outcome63")
DESTINATIONS = [*EARLIER_LOGS, "DestinationResult63"]


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Keep the actual submissions and handler evidence outside the runner read."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local62", 21770, prior, proof, logs,
                                   atom=atom, destination=DESTINATIONS[-1], displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    rows.append(("Key61", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome61"]["key"])))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, proof["outcome63"], arrival,
                         number=63, reported_at=21848, answered_at=21848, started_at=21848)
    return rows, (*verdict, writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result63Fixture(Start63Fixture):
    model = result.MODEL
    pages = Reads
    recovery = staticmethod(result.recover)
    observed, later_at = 21848, 21870

    def delivery63(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send63"], "held63", 21870, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held63", "query-send"], "input65", 21870, "Buffered")
        confirm = ["Confirm", "held63", [["Accepted", RUN, offer, "send63"]]]
        done = self.apply(held, "owner", confirm, "owner63", 21870, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner63", 21870, "Recorded")
        return held, queued, done, recorded

    def compare_at63(self, client53, client55, scenarios, verdict_key, verify):
        # After Buffer 63, different earlier journals can give identical
        # histories. Keep every surviving source, route and encoding.
        examples = set()

        def compare(previous, args, logs, client, encoding, seen):
            for pause, prior, records in self.histories63(previous, args, logs, client, encoding):
                key = pause[7][0][1], encoding, args[0][2].client, args[2].client, client
                if key in examples:
                    continue
                examples.add(key)
                for current in (A, B):
                    yield from scenarios(pause, prior, records, current, encoding, seen)

        counts = self.compare_at61(client53, client55, compare, verdict_key, verify)
        self.assertEqual(len(examples), 10 * 2 * 2 * 2 * 2)
        return counts


class Result63Tests(Result63Fixture):
    def test_report_then_late_answer(self):
        self.check_gaps(0)

    def test_late_answer_then_older_answer(self):
        self.check_gaps(1)

    def test_note_then_helper_start(self):
        self.check_gaps(2)

    def test_helper_then_delivery(self):
        self.check_gaps(3)

    def check_gaps(self, phase):
        races = replays = 0
        for client, pause in self.pauses62():
            asked = self.after_pause62(pause, client)[1]
            _, _, states = self.outcomes63(asked, client)
            initial = states[phase]
            if phase == 0:
                answer = ["AnswerModel", *start(asked)[1:], "s63", ["Wants", "open_tasks"], model_body.reports("s63")[1]]
                changes = [self.apply(initial, client, answer, "late63", 21870, "LateAnswer")]
            elif phase == 1:
                older = self.paths["Buffer", B, 1].answer
                changes = [self.apply(initial, B, older, "late40", 21870, "LateAnswer")]
            elif phase == 2:
                send = ["Start", model_flat.pack(initial[2][1])]
                changes = [self.apply(initial, "helper", send, "send63", 21870, "Started")]
            else:
                changes = self.delivery63(initial)
            count, runs = self.replay_gaps(initial, changes, heads=(29,))
            races += count
            replays += runs
        self.assertEqual((races, replays), (86_016 if phase == 3 else 21_504, 21_504))

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        tracker, select, pattern, guard, arguments, branch = self.result_terms(63)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21848])

        checked = caught = 0
        for client, pause in self.pauses62():
            asked = self.after_pause62(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes63(asked, client, encoding)
                prior = self.view(won, ["RouteStart63"], 21848)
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
                    expected = self.view(state, ["RouteResult63"], height)
                    self.assertEqual(expected, [*prior[:29], *self.view(state, ["RouteObservation"], height)[5:]])
                    self.assertEqual(tracker.evaluate(branch, env), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                    wrong = deepcopy(prior)
                    wrong[0][1][2] = 29
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                    if state[2][0] == "Reported" and view[1][1][-1]:
                        changed = deepcopy(view)
                        changed[1][1][-1][2] = model_body.reports("s61")[encoding]
                        self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                    if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[29:])
                        self.assertEqual(self.view(changed, ["RouteResult63"], height), [])
                        caught += 1
                    checked += 1
        self.assertEqual((checked, caught), (8192, 16))

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(63, 29, 29)

    def test_runner_only_in_the_observed_phase_and_no_second_start(self):
        for pause in self.examples62()[1:]:
            heard, asked, *_ = self.after_pause62(pause, B)
            won, _, phases = self.outcomes63(asked, B)
            for state in (pause, heard, asked, won, *self.delivery63(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult63"], 21870), [])
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult63"], "read", 21848),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult63"], 21847), [])
                self.assertEqual(self.view(state, ["RouteStart63"], 21848), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21849, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult63", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_timeouts_capacity_and_stable_head(self):
        for pause in self.examples62()[1:]:
            asked = self.after_pause62(pause, B)[1]
            won, ref, phases = self.outcomes63(asked, B)
            self.check_timeouts(phases[-1])
            for state in phases:
                self.check_request_capacity(state, ref, "outcome63")
                self.check_heads(state, state, head=28)
                # Serve the actual pre-report archive at a later height.
                # Its immutable page still agrees, but its head is only 28.
                trace = []
                with self.assertRaisesRegex(ValueError, "regressed sealed history"):
                    self.walk(state, later=won, trace=trace)
                self.assertEqual(len(trace), 3)
                self.assertEqual(trace[-1][0], [("runner", ["RouteHistory", 19])])

    def test_capacity_after_wide_grants_reports_notes_and_helper_claims(self):
        for width, buffered, asked, won, ref in self.wide_grants63():
            start_id, report, late, note, helper = (str(n).zfill(width) for n in range(6, 11))
            claim = [*start(asked)[1:], start_id]
            for response in model_body.reports(start_id):
                answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], response]
                held = self.apply(won, B, ["ReportModel", *claim, ["NoReply"]], report, 21848, "ModelReported")
                delayed = self.apply(held, B, answer, late, 21848, "LateAnswer")
                offered = self.apply(won, B, answer, note, 21848, "Note")
                send = ["Start", model_flat.pack(offered[2][1])]
                claimed = self.apply(offered, "helper", send, helper, 21848, "Started")
                for state in (held, delayed, offered, claimed):
                    with self.subTest(width=width, buffered=buffered, phase=state[2][0]):
                        self.check_request_capacity(state, ref, "outcome63")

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
            for rows, verdict, first in self.compare_outcome(*args):
                if first:
                    mutations += sum(map(len, rows))
                yield rows, verdict

        def verify(cases):
            counts = Counter(action[0] if action else "withheld" for _, action in cases)
            check_actions(cases)
            self.assertEqual(counts, dict(Delivered=51_200, NoArrival=51_200,
                                          withheld=mutations + 28 * 100 + 160 * (5 + 4 * 3)))

        outcomes, layouts, withheld = self.compare_at63(
            client53, client55, scenarios, lambda v: (*v[:7], v[-6], v[-4]), verify)
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        cuts = product(*[("Delivered", "NoArrival")] * 7, ("event63", "resume63"), labels)
        self.assertEqual(outcomes, {cut: 32 if cut[7] == "resume63" else 288 for cut in cuts})
        self.assertEqual(layouts, 10 * 2 * 5)
        # Per layout, omit each premise, edit each argument and swap or double logs.
        # Per grant, swap all five routes and damage four exchanges in three ways.
        self.assertEqual(withheld, mutations + 28 * layouts + 320 * (5 + 4 * 3))

    def compare_outcome(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in EARLIER_OUTCOMES:
            script = script[0]
        asked = self.after_pause62(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes63(asked, client, encoding)
        prior = self.view(pause, ["RoutePause62"], 21848)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s63")[encoding]
        other = model_body.reports("s63")[1 - encoding]
        empty, full = zip(*logs, strict=True)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult63"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 29, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 21848)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [21848, 28, 29, *prior[0][1][3:]]])
            rests = {"prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62"}
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            originals = (*requests(commands[0], commands[2]), ref)
            for key, original in zip(OUTCOMES, originals, strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
            item = proof["outcome63"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (29, 29, 63, 2))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report63", 21848, ["NoReply"]]))
                self.assertEqual(item["late"], ["late63", 21848, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send63", 21848] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows = complete[0]
            self.assertNotIn("PendingAtRest62", {r[0] for r in rows})
            layout = tuple(r[0] for r in rows), client
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=21848)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(make, complete, full, empty, DESTINATIONS, challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("63") else r for r in rows], None, False
            if row:
                older = dict(row, body=commands[5]["body"])
                yield evidence(*reference, full, older)[0], None, False
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None, False
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler63", route) else r for r in rows], None, False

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

    def test_thirteen_requests_cannot_identify_the_outcome_writer(self):
        cases = []
        for previous, commands, full in self.submissions61():
            pause = self.finish61(self.delivery61(previous)[-1])[1]
            for client, encoding in product((A, B), (0, 1)):
                self.compare_writers(cases, pause, commands, full, client, encoding)
        expected = dict(Delivered=128, NoArrival=128, withheld=2880)
        self.assertEqual(Counter(a[0] if a else "withheld" for _, a in cases), expected)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for i in range(0, len(cases), 128):
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2",
                                              cases[i:i+128]))
            self.assertEqual(counts, expected)

    def compare_writers(self, cases, pause, commands, full, client, encoding):
        asked = self.after_pause62(pause, client)[1]
        won, ref, (held, late, noted, helper) = self.outcomes63(asked, client, encoding)
        answer = model_body.reports("s63")[encoding]
        claim = [*start(asked)[1:], "s63"]
        report = ["ReportModel", *claim, ["NoReply"]]
        returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
        send = ["Start", model_flat.pack(noted[2][1])]
        target = ["Accepted", RUN, send[1], "send63"]
        handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
        for label, state, other, key in (
            ("Arrived", held, self.apply(won, client, report, "different", 21848, "ModelReported"), "report"),
            ("Late", late, self.apply(held, client, returned, "different", 21848, "LateAnswer"), "late"),
            ("Offered", noted, self.apply(won, client, returned, "different", 21848, "Note"), "note"),
            ("Started", helper, self.apply(noted, "helper", send, "different", 21848, "Started"), "delivery"),
        ):
            reads, proof = self.walk(state)
            changed, rebuilt = self.walk(other)
            for name in (*KEYS, *OUTCOMES):
                self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
            self.assertNotEqual(proof["outcome63"][key], rebuilt["outcome63"][key])
            reference = commands, True, ref, handlers, answer, label
            view = reads.views[0]
            for last in ([], full[-1]):
                cuts = (*full[:-1], last)
                rows, verdict = evidence(*reference, view, proof, cuts, row)
                cases.append((rows, verdict))
                cases.append((evidence(*reference, changed.views[0], rebuilt, cuts, row)[0], None))
                # Relabel both the runner view and the worker's proof as the private grant.
                cases.append(([
                    (*r[:5], "Unreported", *r[6:]) if r[0] == "Head63" else
                    (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt63" else r for r in rows], None))
                for alias in ("DestinationAt62", "DestinationAfter62", "DestinationAfter63", "DestinationStart63"):
                    cases.append(([(alias, *r[1:]) if r[0] == DESTINATIONS[-1] else r for r in rows], None))
                if label == "Offered":
                    missing = deepcopy(view)
                    missing[31][4] = []
                    cases.append((evidence(*reference, missing, proof, cuts, row)[0], None))
                for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                    wrong = dict(row, **{name: "different"})
                    cases.append((evidence(*reference, view, proof, cuts, wrong)[0], None))

    def reject_first(self, state, view):
        """A bad first observation cannot be repaired by a later page."""
        def substitute(command, reply):
            self.assertEqual(command, ["RouteResult63"])
            self.assertNotEqual(view, reply["details"][1])
            reply["details"][1] = view

        reads = Reads(state, self.observed, substitute)
        with self.assertRaises(ValueError):
            result.recover(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(reads.commands, [["RouteResult63"]])

    def test_first_report_needs_both_head_29_and_checkpoint_25(self):
        for pause, client in product(self.examples62()[1:], (A, B)):
            asked = self.after_pause62(pause, client)[1]
            for state in self.outcomes63(asked, client)[2][:2]:
                reads, proof = self.walk(state)
                view = reads.views[0]
                _, _, head, link, entry = view[-2][3]
                page = entry[1][1][2][2][3][1][1]
                self.assertEqual((head, page, link), (29, 25, ["ask61", "s61"]))
                self.assertEqual(proof["outcome63"]["previous"], link)
                # Each substitution still satisfies 63 = position + page + 9.
                for position, page in ((27, 27), (28, 26)):
                    altered = deepcopy(view)
                    record = altered[-2][3]
                    record[2] = position
                    record[4][1][1][2][2][3][1][1] = page
                    self.assertEqual(spend.first_report(RUN, "read", self.observed, position, link, record[4]),
                                     [position, "ask63", "s63"])
                    self.reject_first(state, altered)
                    record[2] = 29
                    self.reject_first(state, altered)

    def test_private_grant_cannot_stand_in_for_the_live_phase(self):
        for pause, client in product(self.examples62()[1:], (A, B)):
            asked = self.after_pause62(pause, client)[1]
            won, _, phases = self.outcomes63(asked, client)
            grant = self.view(won, ["RouteStart63"], self.observed)
            saved, claim, trail = grant[-1]
            for state in phases:
                outcome = self.view(state, ["RouteResult63"], self.observed)
                self.assertEqual(grant[:-1], outcome[:-4])
                self.assertEqual((saved, trail), (outcome[-3], outcome[-1]))
                self.reject_first(state, grant)
                self.reject_first(state, [*grant[:-1], "Unreported", saved, claim, trail])
                self.reject_first(state, [*outcome[:-2], claim, trail])

    def test_missing_records_and_bad_live_job_or_debit(self):
        _, _, pause = self.examples62()
        asked = self.after_pause62(pause, B)[1]
        _, _, phases = self.outcomes63(asked, B)
        extra = [(8, ("note59", "send59")), (8, ("note61", "send61"))]
        for n in (27, 28, 29):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        self.check_missing_records(["RouteResult63"], *phases, extra=extra)
        for state in phases:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 28), ((4, 0), 30), ((4, 1, 0), "ask61"),
                ((4, 2, "s63"), ["Released"]), ((4, 2, "Send"), ["helper", "send61", 21748]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s61"),
                ((5, 29, 1, 0), "ask51"), ((5, "routes", 29, 6), 21826), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause60"), ((7, 1, 4, 2), 21823), ((7, 1, 5, 1), "ask61"),
                *(((5, "sends", p, 1), []) for p in range(20, 29)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteResult63"], 21848), [])

    def test_worker_refuses_spliced_outcomes_and_reused_writers(self):
        _, _, pause = self.examples62()
        asked = self.after_pause62(pause, B)[1]
        _, _, (held, late, offered, helper) = self.outcomes63(asked, B)
        for state, path, value in (
            (held, (30, 1, 1), 61),
            (held, (31, 3, 2), 28), (held, (31, 3, 3, 0), "ask59"), (held, (31, 3, 4, 3, 1, 1), True),
            (held, (31, 3, 4, 1, 1, 2, 2, 3, 1, 1), 24), (held, (31, 1), "other"),
            (late, (31, 4, 0), "resume63"), (late, (31, 4, 1), 21847), (late, (31, 4, 1), 21849),
            (late, (31, 4, 2), model_body.reports("s61")[0]), (offered, (30, 4, 2), "East1"),
            (offered, (31, 0), 21847), (offered, (31, 1), 28), (offered, (31, 2, 1, 3, 1, 3, 1), "s61"),
            (offered, (31, 4, 1, 6), "other"), (offered, (31, 4), []), (helper, (29,), "Offered"),
            (helper, (31, 4), ["Held", "send63", "hold"]), (helper, (31, 4, 1), "send61"),
            (helper, (31, 2, 1, 2, 2), 21847), (held, (32,), []), (held, (32, 1, 4, 1), "report63"),
            (late, (32, 1, 4, 1), "late63"), (offered, (32, 1, 4, 1), "note63"),
            (helper, (32, 1, 4, 1), "send63"), (helper, (32, 1, 5, 2), 21824),
            (helper, (0, 1, 0), 21847), (held, (1, 1, 2), 26), (late, (2, 2, 3, 1), "pause60"),
            (offered, (3,), []), (helper, (28, 0, 1, 2), 23), (held, (28, 2, 2), []),
            *((helper, (i, 1, 2), 29) for i in (4, 5, 8, 9, 12, 13, 16, 17, 20, 21, 24, 25)),
            *((held, (i,), []) for i in (7, 11, 15, 19, 23, 27)),
            *((helper, (32, 1, 4, 1), name) for name in ("s40", "local62", "peek-21849", "peek-21869")),
        ):
            def edit(command, reply):
                if command == ["RouteResult63"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_buffer65_can_erase_nine_trails_before_the_first_delivery_read(self):
        # This private projection can check the bytes. It cannot recover
        # displaced inputs or turn an empty replay into evidence of Event.
        def project(state):
            return model_flat.pack(self.model.route_receipt(
                state, RUN, 21870, "peek", A, winner=self.model.replay_start63, archive=True))

        intact = displaced = caught = 0
        for client, pause in self.pauses62():
            asked = self.after_pause62(pause, client)[1]
            helper = self.outcomes63(asked, client)[2][-1]
            before = self.view(helper, ["RouteResult63"], 21870)
            for state in self.delivery63(helper):
                self.assertEqual(self.view(state, ["RouteResult63"], 21870), [])
                short = self.view(state, ["RouteSend"], 21870)
                full = project(state)
                self.assertEqual(full[-3:], short[-3:])
                saved, head, (trail, pending, _) = full[-3:]
                self.assertEqual((saved, head[:4]), (before[-3], before[-2][:4]))
                if pending:
                    self.assertEqual(pending, ["held63", "input65", "query-send"])
                    self.assertEqual(trail, ["Unknown"])
                    for group in [full[i:i+4] for i in range(0, 28, 4)] + [full[28]]:
                        self.assertEqual(group[2][1:], [["Unknown"], ["Unknown"]])
                        self.assertEqual(group[3], ["Unknown"])
                    displaced += 1
                else:
                    self.assertEqual(full[:29], before[:29])
                    self.assertEqual(trail, before[-1])
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21870), short)
                        self.assertEqual(project(changed), [])
                        caught += 1
        self.assertEqual((intact, displaced, caught), (2048, 2048, 4))

    def test_buffer65_erases_the_writer_of_resume63(self):
        _, _, pause = self.examples62()
        for client in (A, B):
            histories = []
            for writer in ("resume63", "alternate63"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21822, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask63", 21822, "Ask")
                helper = self.outcomes63(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome63"]["buffer"][1][4][1], writer)
                histories.append(self.delivery63(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)
