"""First read at head 30 without a receipt, client journal or delivery log."""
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
               model_spend_route as routed, model_spend_route_result65 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input65 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause64 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_result63 import DESTINATIONS as EARLIER_LOGS, OUTCOMES as EARLIER_OUTCOMES
from .test_model_spend_route_send63 import requests
from .test_model_spend_route_start65 import Reads as Original, Start65Fixture
from .test_query_start import CHECKOUT

OUTCOMES = (*EARLIER_OUTCOMES, "outcome65")
DESTINATIONS = [*EARLIER_LOGS, "DestinationResult65"]


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Keep the actual submissions and handler evidence outside the runner read."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local64", 21870, prior, proof, logs,
                                   atom=atom, destination=DESTINATIONS[-1], displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    rows.append(("Key63", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome63"]["key"])))
    # A historical read has no live grant or dispatch authority.
    pending = sum("pending_input" in proof[key] for key in (*KEYS, *OUTCOMES))
    # A lone Hear and a spent grant each occupy one field. Keep them
    # distinct through the seal even if both sets of evidence are present.
    inputs = sum(key in proof for key in ("heard", "asked"))
    live = str(inputs) if "grant" not in proof else ("Mixed" if inputs else "Grant")
    actions = {"command", "relay", "offer"} & proof["outcome65"].keys()
    rows.append(("OutcomeOnly65", str(pending), live, str(len(actions))))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, proof["outcome65"], arrival,
                         number=65, reported_at=21948, answered_at=21948, started_at=21948)
    return rows, (*verdict, writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result65Fixture(Start65Fixture):
    model = result.MODEL
    pages = Reads
    recovery = staticmethod(result.recover)
    observed, later_at = 21948, 21970

    def delivery65(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send65"], "held65", 21970, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held65", "query-send"], "input67", 21970, "Buffered")
        confirm = ["Confirm", "held65", [["Accepted", RUN, offer, "send65"]]]
        done = self.apply(held, "owner", confirm, "owner65", 21970, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner65", 21970, "Recorded")
        return held, queued, done, recorded

    def compare_at65(self, client53, client55, scenarios, verdict_key, verify):
        # Group only the histories which agree on the last surviving
        # journal, answer encoding and every route since the fixed pair.
        examples = set()

        def compare(previous, args, logs, client, encoding, seen):
            for pause, prior, records in self.histories65(previous, args, logs, client, encoding):
                key = (pause[7][0][1], encoding, args[0][0][2].client, args[0][2].client, args[2].client, client)
                if key in examples:
                    continue
                examples.add(key)
                for current in (A, B):
                    yield from scenarios(pause, prior, records, current, encoding, seen)

        counts = self.compare_at63(client53, client55, compare, verdict_key, verify)
        self.assertEqual(len(examples), 11 * 2 * 16)
        return counts


class Result65Tests(Result65Fixture):
    def test_report_then_late_answer(self):
        self.check_gaps(0)

    def test_late_answer_then_older_answer(self):
        self.check_gaps(1)

    def test_note_then_helper_start(self):
        self.check_gaps(2)

    def test_helper_then_delivery(self):
        self.check_gaps(3)

    def test_first_note_survives_reused_reply_storage_and_four_consecutive_writes(self):
        # The runner loses its reply buffer before the helper starts.
        # The next Buffer erases the live journal while paging continues.
        for pause, client, encoding in product(self.examples64()[1:], (A, B), (0, 1)):
            asked = self.after_pause64(pause, client)[1]
            _, _, (_, _, offered, helper) = self.outcomes65(asked, client, encoding)
            held, queued, _, recorded = self.delivery65(helper)
            original, expected = self.walk(offered)
            self.assertEqual(expected["outcome65"]["status"], "Offered")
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
                self.assertEqual(proof["outcome65"], expected["outcome65"])
                for name in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[name]["request_body"], expected[name]["request_body"])

    def check_gaps(self, phase):
        races = replays = 0
        for client, pause in self.pauses64():
            asked = self.after_pause64(pause, client)[1]
            _, _, states = self.outcomes65(asked, client)
            initial = states[phase]
            if phase == 0:
                answer = ["AnswerModel", *start(asked)[1:], "s65", ["Wants", "open_tasks"], model_body.reports("s65")[1]]
                changes = [self.apply(initial, client, answer, "late65", 21970, "LateAnswer")]
            elif phase == 1:
                older = self.paths["Buffer", B, 1].answer
                changes = [self.apply(initial, B, older, "late40", 21970, "LateAnswer")]
            elif phase == 2:
                send = ["Start", model_flat.pack(initial[2][1])]
                changes = [self.apply(initial, "helper", send, "send65", 21970, "Started")]
            else:
                changes = self.delivery65(initial)
            count, runs = self.replay_gaps(initial, changes, heads=(30,))
            races += count
            replays += runs
        self.assertEqual((races, replays), (172_032 if phase == 3 else 43_008, 43_008))

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        tracker, select, pattern, guard, arguments, branch = self.result_terms(65)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21948])

        checked = caught = 0
        for client, pause in self.pauses64():
            asked = self.after_pause64(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes65(asked, client, encoding)
                prior = self.view(won, ["RouteStart65"], 21948)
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
                    expected = self.view(state, ["RouteResult65"], height)
                    self.assertEqual(expected, [*prior[:33], *self.view(state, ["RouteObservation"], height)[5:]])
                    self.assertEqual(tracker.evaluate(branch, env), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                    wrong = deepcopy(prior)
                    wrong[0][1][2] = 30
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                    if state[2][0] == "Reported" and view[1][1][-1]:
                        changed = deepcopy(view)
                        changed[1][1][-1][2] = model_body.reports("s63")[encoding]
                        self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                    if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[33:])
                        self.assertEqual(self.view(changed, ["RouteResult65"], height), [])
                        caught += 1
                    checked += 1
        self.assertEqual((checked, caught), (16_384, 16))

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(65, 30, 33)

    def test_runner_only_in_the_observed_phase_and_no_second_start(self):
        for pause in self.examples64()[1:]:
            heard, asked, *_ = self.after_pause64(pause, B)
            won, _, phases = self.outcomes65(asked, B)
            for state in (pause, heard, asked, won, *self.delivery65(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult65"], 21970), [])
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult65"], "read", 21948),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult65"], 21947), [])
                self.assertEqual(self.view(state, ["RouteStart65"], 21948), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21949, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult65", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_timeouts_capacity_and_stable_head(self):
        for pause in self.examples64()[1:]:
            asked = self.after_pause64(pause, B)[1]
            won, ref, phases = self.outcomes65(asked, B)
            self.check_timeouts(phases[-1])
            for state in phases:
                self.check_request_capacity(state, ref, "outcome65")
                self.check_heads(state, state, head=29)
                # Serve the actual pre-report archive at a later height.
                # Its immutable page still agrees, but its head is only 29.
                trace = []
                with self.assertRaisesRegex(ValueError, "regressed sealed history"):
                    self.walk(state, later=won, trace=trace)
                self.assertEqual(len(trace), 3)
                self.assertEqual(trace[-1][0], [("runner", ["RouteHistory", 19])])

    def test_capacity_after_wide_grants_reports_notes_and_helper_claims(self):
        for width, resumed, buffered, asked, won, ref in self.wide_grants65():
            start_id, report, late, note, helper = (str(n).zfill(width) for n in range(16, 21))
            claim = [*start(asked)[1:], start_id]
            for response in model_body.reports(start_id):
                answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], response]
                held = self.apply(won, B, ["ReportModel", *claim, ["NoReply"]], report, 21948, "ModelReported")
                delayed = self.apply(held, B, answer, late, 21948, "LateAnswer")
                offered = self.apply(won, B, answer, note, 21948, "Note")
                send = ["Start", model_flat.pack(offered[2][1])]
                claimed = self.apply(offered, "helper", send, helper, 21948, "Started")
                for state in (held, delayed, offered, claimed):
                    with self.subTest(width=width, resumed=resumed, buffered=buffered, phase=state[2][0]):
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
            self.assertEqual(counts, dict(Delivered=225_280, NoArrival=225_280,
                                          withheld=mutations + 36 * 110 + 352 * (5 + 4 * 3)))

        outcomes, layouts, withheld = self.compare_at65(
            client53, client55, scenarios, lambda v: (*v[:8], v[-6], v[-4]), verify)
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        cuts = product(*[("Delivered", "NoArrival")] * 8, ("event65", "resume65"), labels)
        self.assertEqual(outcomes, {cut: 64 if cut[8] == "resume65" else 640 for cut in cuts})
        self.assertEqual(layouts, 11 * 2 * 5)
        # Per layout, omit each premise, edit each argument and swap or double logs.
        # Per grant, swap all five routes and damage four exchanges in three ways.
        self.assertEqual(withheld, mutations + 36 * layouts + 704 * (5 + 4 * 3))

    def compare_outcome(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in EARLIER_OUTCOMES:
            script = script[0]
        asked = self.after_pause64(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes65(asked, client, encoding)
        prior = self.view(pause, ["RoutePause64"], 21948)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s65")[encoding]
        other = model_body.reports("s65")[1 - encoding]
        empty, full = zip(*logs, strict=True)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult65"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 30, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 21948)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [21948, 29, 30, *prior[0][1][3:]]])
            rests = {"prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60", "rest62", "rest64"}
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            originals = (*requests(commands[0], commands[2]), ref)
            for key, original in zip(OUTCOMES, originals, strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
            item = proof["outcome65"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (30, 30, 65, 2))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report65", 21948, ["NoReply"]]))
                self.assertEqual(item["late"], ["late65", 21948, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send65", 21948] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows = complete[0]
            self.assertNotIn("PendingAtRest64", {r[0] for r in rows})
            layout = tuple(r[0] for r in rows), client
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=21948)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            cuts = self.destination_logs(make, complete, full, empty, DESTINATIONS, challenge=challenge)
            for i, (facts, action) in enumerate(cuts):
                yield facts, action, challenge and i == 0
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("65") else r for r in rows], None, False
            if row:
                older = dict(row, body=commands[5]["body"])
                yield evidence(*reference, full, older)[0], None, False
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None, False
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler65", route) else r for r in rows], None, False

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

    def test_fourteen_requests_cannot_identify_the_outcome_writer(self):
        cases = []
        for previous, commands, full in self.submissions63():
            pause = self.finish63(self.delivery63(previous)[-1])[1]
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
        asked = self.after_pause64(pause, client)[1]
        won, ref, (held, late, noted, helper) = self.outcomes65(asked, client, encoding)
        answer = model_body.reports("s65")[encoding]
        claim = [*start(asked)[1:], "s65"]
        report = ["ReportModel", *claim, ["NoReply"]]
        returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
        send = ["Start", model_flat.pack(noted[2][1])]
        target = ["Accepted", RUN, send[1], "send65"]
        handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
        for label, state, other, key in (
            ("Arrived", held, self.apply(won, client, report, "different", 21948, "ModelReported"), "report"),
            ("Late", late, self.apply(held, client, returned, "different", 21948, "LateAnswer"), "late"),
            ("Offered", noted, self.apply(won, client, returned, "different", 21948, "Note"), "note"),
            ("Started", helper, self.apply(noted, "helper", send, "different", 21948, "Started"), "delivery"),
        ):
            reads, proof = self.walk(state)
            changed, rebuilt = self.walk(other)
            for name in (*KEYS, *OUTCOMES):
                self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
            self.assertNotEqual(proof["outcome65"][key], rebuilt["outcome65"][key])
            reference = commands, True, ref, handlers, answer, label
            view = reads.views[0]
            for last in ([], full[-1]):
                cuts = (*full[:-1], last)
                rows, verdict = evidence(*reference, view, proof, cuts, row)
                cases.append((rows, verdict))
                cases.append((evidence(*reference, changed.views[0], rebuilt, cuts, row)[0], None))
                # Relabel both the runner view and the worker's proof as the private grant.
                cases.append(([
                    (*r[:5], "Unreported", *r[6:]) if r[0] == "Head65" else
                    (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt65" else r for r in rows], None))
                for alias in ("DestinationAt64", "DestinationAfter64", "DestinationAfter65", "DestinationStart65"):
                    cases.append(([(alias, *r[1:]) if r[0] == DESTINATIONS[-1] else r for r in rows], None))
                if label == "Offered":
                    missing = deepcopy(view)
                    missing[-2][4] = []
                    cases.append((evidence(*reference, missing, proof, cuts, row)[0], None))
                for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                    wrong = dict(row, **{name: "different"})
                    cases.append((evidence(*reference, view, proof, cuts, wrong)[0], None))

    def test_delayed_outcome_cannot_restore_a_private_job_grant_or_command(self):
        helper, commands, logs = next(self.submissions63())
        cases = []
        for done, client in product(self.delivery63(helper)[2:], (A, B)):
            pause = self.finish63(done)[1]
            asked = self.after_pause64(pause, client)[1]
            won, ref, phases = self.outcomes65(asked, client, 1)
            grant = self.view(won, ["RouteStart65"], 21955)[-1]
            answer = model_body.reports("s65")[1]
            handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
            # Model the empty handlers before the response is available.
            for label, state in zip(("NoArrivalYet", "Late", "Offered", "Started"), phases, strict=True):
                row = None
                if label != "NoArrivalYet":
                    target = ["Accepted", RUN, model_flat.pack(phases[-1][2][1]), "send65"]
                    handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                reads, proof = self.walk(state, at=21955)
                item = proof["outcome65"]
                self.assertEqual((item["observed"], item["started"]), (21955, 21927))

                def compare(worker):
                    return evidence(commands, bool(pause[2]), ref, handlers, answer, label,
                                    reads.views[0], worker, logs, row)

                cases.append(compare(proof))
                for field, value in (("grant", grant), ("asked", {}), ("heard", {})):
                    cases.append((compare({**proof, field: value})[0], None))
                for key in ("outcome61", "outcome63", "outcome65"):
                    changed = {**proof, key: dict(proof[key], pending_input=[])}
                    cases.append((compare(changed)[0], None))
                for field in ("command", "relay", "offer"):
                    changed = dict(proof, outcome65={**item, field: ref.command})
                    cases.append((compare(changed)[0], None))
        self.assertEqual(len(cases), 160)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=16, withheld=144))

    def reject_first(self, state, view):
        """A bad first observation cannot be repaired by a later page."""
        def substitute(command, reply):
            self.assertEqual(command, ["RouteResult65"])
            reply["details"][1] = view

        reads = Reads(state, self.observed, substitute)
        with self.assertRaises(ValueError):
            result.recover(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(reads.commands, [["RouteResult65"]])

    def test_head_30_checkpoint_26_and_predecessor_before_paging(self):
        for pause, client in product(self.examples64()[1:], (A, B)):
            asked = self.after_pause64(pause, client)[1]
            for state in self.outcomes65(asked, client)[2]:
                reads, proof = self.walk(state)
                view = reads.views[0]
                phase, _, head, _ = view[-4:]
                self.assertEqual(proof["outcome65"]["previous"], ["ask63", "s63"])
                self.assertEqual(proof["outcome63"]["checkpoint"], view[0][0][0])
                self.assertEqual(view[0][0][0], ["Checkpoint", 26, 114, "pause64"])
                if phase == "Held":
                    _, _, position, link, _ = head[3]
                    self.assertEqual((position, link), (30, ["ask63", "s63"]))
                    # 65 = position + page + 9 holds at three pairs.
                    for wrong, page in ((28, 28), (29, 27)):
                        altered = deepcopy(view)
                        record = altered[-2][3]
                        record[2] = wrong
                        record[4][1][1][2][2][3][1][1] = page
                        self.assertEqual(spend.first_report(RUN, "read", self.observed, wrong, link, record[4]),
                                         [wrong, "ask65", "s65"])
                        self.reject_first(state, altered)
                        record[2] = 30
                        self.reject_first(state, altered)
                    previous, cursor = (3, 3), (3, 4, 1, 1, 2, 2, 3, 1)
                else:
                    previous, cursor = (2, 0), (2, 1, 1, 3, 3, 1)
                for path, value in ((previous, ["ask61", "s61"]), (cursor + (3,), "pause62"),
                                    (cursor + (1,), 25)):
                    altered = deepcopy(view)
                    replace(altered[-2], path, value)
                    self.reject_first(state, altered)

    def test_private_grant_cannot_stand_in_for_the_live_phase(self):
        for pause, client in product(self.examples64()[1:], (A, B)):
            asked = self.after_pause64(pause, client)[1]
            won, _, phases = self.outcomes65(asked, client)
            grant = self.view(won, ["RouteStart65"], self.observed)
            saved, claim, trail = grant[-1]
            for state in phases:
                outcome = self.view(state, ["RouteResult65"], self.observed)
                self.assertEqual(grant[:-1], outcome[:-4])
                self.assertEqual((saved, trail), (outcome[-3], outcome[-1]))
                self.reject_first(state, grant)
                self.reject_first(state, [*grant[:-1], "Unreported", saved, claim, trail])
                self.reject_first(state, [*outcome[:-2], claim, trail])

    def test_missing_records_and_bad_live_job_or_debit(self):
        extra = [(8, (f"note{n}", f"send{n}")) for n in (59, 61, 63)]
        for n in range(27, 31):
            extra.extend([(5, n), (5, "routes", n), (5, "sends", n - 1), (9, n - 4)])
        for pause in self.examples64()[1:]:
            asked = self.after_pause64(pause, B)[1]
            _, _, phases = self.outcomes65(asked, B)
            self.check_missing_records(["RouteResult65"], *phases, extra=extra)
            for state in phases:
                for path, value in (
                    ((0, 2), ["At", ["Zero"]]), ((4, 0), 29), ((4, 0), 31), ((4, 1, 0), "ask63"),
                    ((4, 2, "s65"), ["Released"]), ((4, 2, "Send"), ["helper", "send63", 21848]),
                    ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s63"),
                    ((5, 30, 1, 0), "ask51"), ((5, "routes", 30, 6), 21926), ((6,), asked[6]),
                    ((7, 1, 3, 1), "pause60"), ((7, 1, 4, 2), 21923), ((7, 1, 5, 1), "ask61"),
                    *(((5, "sends", p, 1), []) for p in range(20, 30)),
                ):
                    changed = deepcopy(state)
                    replace(changed, path, value)
                    with self.subTest(path=path, phase=state[2][0], buffered=bool(pause[2])):
                        self.assertNotEqual(changed, state)
                        self.assertEqual(self.view(changed, ["RouteResult65"], 21948), [])

    def test_spliced_outcomes_overlaps_and_reused_writers_before_paging(self):
        _, _, pause = self.examples64()
        asked = self.after_pause64(pause, B)[1]
        held, late, offered, helper = self.outcomes65(asked, B)[2]
        for state, path, value in (
            (held, (-3, 1, 1), 63), (held, (-2, 3, 2), 29), (held, (-2, 3, 4, 3, 1, 1), True),
            (held, (-2, 1), "other"), (late, (-2, 4, 0), "resume65"), (late, (-2, 4, 1), 21947),
            (late, (-2, 4, 1), 21949), (late, (-2, 4, 2), model_body.reports("s63")[0]),
            (offered, (-3, 4, 2), "East1"), (offered, (-2, 0), 21947), (offered, (-2, 1), 29),
            (offered, (-2, 2, 1, 3, 1, 3, 1), "s63"), (offered, (-2, 4, 1, 6), "other"),
            (offered, (-2, 4), []), (helper, (-4,), "Offered"),
            (helper, (-2, 4), ["Held", "send65", "hold"]), (helper, (-2, 4, 1), "send63"),
            (helper, (-2, 2, 1, 2, 2), 21947), (held, (-1,), []), (held, (-1, 1, 4, 1), "report65"),
            (late, (-1, 1, 4, 1), "late65"), (offered, (-1, 1, 4, 1), "note65"),
            (helper, (-1, 1, 4, 1), "send65"), (helper, (-1, 1, 5, 2), 21924),
            (helper, (0, 1, 0), 21947), (held, (1, 1, 2), 27), (late, (2, 2, 3, 1), "pause62"),
            (offered, (3,), []), (helper, (32, 0, 1, 2), 23), (held, (32, 2, 2), []),
            *((helper, (i, 1, 2), 30) for i in range(4, 32) if i % 4 < 2),
            *((held, (i,), []) for i in range(7, 32, 4)),
            *((helper, (-1, 1, 4, 1), name) for name in ("local64", "s63", "send47", "peek-21948")),
        ):
            with self.subTest(path=path, value=value):
                changed = self.view(state, ["RouteResult65"], self.observed)
                before = changed
                for index in path:
                    before = before[index]
                self.assertNotEqual((type(before), before), (type(value), value))
                replace(changed, path, value)
                self.reject_first(state, changed)

    def test_later_pages_also_check_the_four_outcome_writers(self):
        asked = self.after_pause64(self.examples64()[2], B)[1]
        phases = self.outcomes65(asked, B)[2]
        for state, writer in product(phases, ("s40", *(f"peek-{at}" for at in range(21949, 21970)))):
            def edit(command, reply):
                if command != ["RouteResult65"]:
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

    def test_buffer67_can_erase_ten_trails_before_the_first_delivery_read(self):
        # This private projection can check the bytes. It cannot recover
        # displaced inputs or turn an empty replay into evidence of Event.
        def project(state):
            return model_flat.pack(self.model.route_receipt(
                state, RUN, 21970, "peek", A, winner=self.model.replay_start65, archive=True))

        intact = displaced = caught = 0
        for client, pause in self.pauses64():
            asked = self.after_pause64(pause, client)[1]
            helper = self.outcomes65(asked, client)[2][-1]
            before = self.view(helper, ["RouteResult65"], 21970)
            for state in self.delivery65(helper):
                self.assertEqual(self.view(state, ["RouteResult65"], 21970), [])
                short = self.view(state, ["RouteSend"], 21970)
                full = project(state)
                self.assertEqual(full[-3:], short[-3:])
                saved, head, (trail, pending, _) = full[-3:]
                self.assertEqual((saved, head[:4]), (before[-3], before[-2][:4]))
                if pending:
                    self.assertEqual(pending, ["held65", "input67", "query-send"])
                    self.assertEqual(trail, ["Unknown"])
                    for group in [full[i:i+4] for i in range(0, 32, 4)] + [full[32]]:
                        self.assertEqual(group[2][1:], [["Unknown"], ["Unknown"]])
                        self.assertEqual(group[3], ["Unknown"])
                    displaced += 1
                else:
                    self.assertEqual(full[:33], before[:33])
                    self.assertEqual(trail, before[-1])
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21970), short)
                        self.assertEqual(project(changed), [])
                        caught += 1
        self.assertEqual((intact, displaced, caught), (4096, 4096, 4))

    def test_buffer67_erases_the_writer_of_resume65(self):
        _, _, pause = self.examples64()
        for client in (A, B):
            histories = []
            for writer in ("resume65", "alternate65"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21922, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask65", 21922, "Ask")
                helper = self.outcomes65(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome65"]["buffer"][1][4][1], writer)
                histories.append(self.delivery65(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)
