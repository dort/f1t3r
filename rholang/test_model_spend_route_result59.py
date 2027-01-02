"""First read at head 27 without a receipt, client journal or delivery log."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_route_actions import check_actions
from experiments.gslt.check_row_evidence import compare_actions
from . import (helpers, model_body, model_flat, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_result59 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input59 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause58 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_start59 import Reads as Original, Start59Fixture
from .test_query_start import CHECKOUT

OUTCOMES = ("outcome", "outcome51", "outcome53", "outcome55", "outcome57", "outcome59")
DESTINATIONS = ["Destination51", "DestinationAfter53", "DestinationAfter55",
                "DestinationResult57", "DestinationResult59"]


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Keep the actual submissions and handler evidence outside the runner read."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local58", 21570, prior, proof, logs,
                                   atom=atom, destination=DESTINATIONS[-1], displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    rows.append(("Key57", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome57"]["key"])))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, proof["outcome59"], arrival,
                         number=59, reported_at=21648, answered_at=21648, started_at=21648)
    return rows, (*verdict, writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result59Fixture(Start59Fixture):
    model = result.MODEL
    pages = Reads
    recovery = staticmethod(result.recover)
    observed, later_at = 21648, 21670

    def delivery59(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send59"], "held59", 21670, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held59", "query-send"], "input61", 21670, "Buffered")
        confirm = ["Confirm", "held59", [["Accepted", RUN, offer, "send59"]]]
        done = self.apply(held, "owner", confirm, "owner59", 21670, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner59", 21670, "Recorded")
        return held, queued, done, recorded


class Result59Tests(Result59Fixture):
    def test_east55_after_east53(self):
        self.compare_histories(A, A)

    def test_east55_after_west53(self):
        self.compare_histories(B, A)

    def test_west55_after_east53(self):
        self.compare_histories(A, B)

    def test_west55_after_west53(self):
        self.compare_histories(B, B)

    def compare_histories(self, client53, client55):
        outcomes, layouts, withheld = self.compare_projections(
            client53, client55, self.compare_outcomes, lambda v: (*v[:5], v[-6], v[-4]),
            histories=self.prior_examples(), verify=check_actions)
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        combinations = product(*[("Delivered", "NoArrival")] * 5, ("event59", "resume59"), labels)
        self.assertEqual(outcomes, dict.fromkeys(combinations, 256))
        self.assertEqual(layouts, 80)
        # Per layout, damage each premise or field and 15 destination cuts.
        # Per history, swap five routes and damage four responses and counts.
        self.assertEqual(withheld, 82_594 + 15 * layouts + 512 * (5 + 4 * 2))

    def compare_outcomes(self, previous, args, logs, client, encoding, seen):
        for rested, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                for history in self.histories59(rested, commands, cuts, who, encoding):
                    for winner in (A, B):
                        yield from self.compare_outcome(*history, winner, encoding, seen)

    def compare_outcome(self, pause, commands, logs, client, encoding, seen):
        script, first, *_, second, _ = commands[0][0][0][0]
        asked = self.after_pause58(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes59(asked, client, encoding)
        prior = self.view(pause, ["RoutePause58"], 21648)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s59")[encoding]
        other = model_body.reports("s59")[1 - encoding]
        empty, full = zip(*logs, strict=True)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult59"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 27, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 21648)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [21648, 26, 27, *prior[0][1][3:]]])
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, "prior_rest", "rest", "rest52", "rest54", "rest56", "rest58"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            originals = first, second, commands[0][0][3], commands[0][2], commands[2], ref
            for key, original in zip(OUTCOMES, originals, strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
            item = proof["outcome59"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (27, 27, 59, 2))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report59", 21648, ["NoReply"]]))
                self.assertEqual(item["late"], ["late59", 21648, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send59", 21648] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows = complete[0]
            self.assertNotIn("PendingAtRest58", {r[0] for r in rows})
            layout = tuple(r[0] for r in rows), client
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=21648)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            yield from self.destination_logs(make, complete, full, empty, DESTINATIONS, challenge=challenge)
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("59") else r for r in rows], None
            if row:
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler59", route) else r for r in rows], None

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

    def test_first_outcome_survives_each_gap_in_recovery(self):
        races = replays = 0
        for client, pause in self.pauses58():
            asked = self.after_pause58(pause, client)[1]
            _, _, (held, late, offered, helper) = self.outcomes59(asked, client)
            returned = ["AnswerModel", *start(asked)[1:], "s59", ["Wants", "open_tasks"], model_body.reports("s59")[1]]
            delayed = self.apply(held, client, returned, "late59", 21670, "LateAnswer")
            older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 21670, "LateAnswer")
            send = ["Start", model_flat.pack(offered[2][1])]
            started = self.apply(offered, "helper", send, "send59", 21670, "Started")
            for initial, changes in ((held, [delayed]), (late, [older]), (offered, [started]),
                                     (helper, self.delivery59(helper))):
                count, runs = self.replay_gaps(initial, changes, heads=(27,))
                races += count
                replays += runs
        self.assertEqual((races, replays), (37_632, 21_504))

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        tracker, select, pattern, guard, arguments, branch = self.result_terms(59)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21648])

        checked = caught = 0
        for client, pause in self.pauses58():
            asked = self.after_pause58(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes59(asked, client, encoding)
                prior = self.view(won, ["RouteStart59"], 21648)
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
                    expected = self.view(state, ["RouteResult59"], height)
                    self.assertEqual(expected, [*prior[:21], *self.view(state, ["RouteObservation"], height)[5:]])
                    self.assertEqual(tracker.evaluate(branch, env), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                    wrong = deepcopy(prior)
                    wrong[0][1][2] = 27
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                    if state[2][0] == "Reported" and view[1][1][-1]:
                        changed = deepcopy(view)
                        changed[1][1][-1][2] = model_body.reports("s57")[encoding]
                        self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                    if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[21:])
                        self.assertEqual(self.view(changed, ["RouteResult59"], height), [])
                        caught += 1
                    checked += 1
        self.assertEqual((checked, caught), (2048, 16))

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(59, 27, 21)

    def test_runner_only_in_the_observed_phase_and_no_second_start(self):
        for pause in self.samples()[1:]:
            heard, asked, *_ = self.after_pause58(pause, B)
            won, _, phases = self.outcomes59(asked, B)
            for state in (pause, heard, asked, won, *self.delivery59(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult59"], 21670), [])
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult59"], "read", 21648),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult59"], 21647), [])
                self.assertEqual(self.view(state, ["RouteStart59"], 21648), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21649, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult59", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_timeouts_capacity_and_stable_head(self):
        for pause in self.samples()[1:]:
            asked = self.after_pause58(pause, B)[1]
            _, ref, phases = self.outcomes59(asked, B)
            self.check_timeouts(phases[-1])
            for state in phases:
                self.check_request_capacity(state, ref, "outcome59")
                self.check_heads(state, state)

    def test_missing_records_and_bad_live_job_or_debit(self):
        _, _, pause = self.samples()
        asked = self.after_pause58(pause, B)[1]
        _, _, phases = self.outcomes59(asked, B)
        self.check_missing_records(["RouteResult59"], *phases)
        for state in phases:
            for path in ((5, 27), (5, "routes", 27), (5, "sends", 26), (9, 23)):
                missing = deepcopy(state)
                data = missing
                for k in path[:-1]:
                    data = data[k]
                del data[path[-1]]
                with self.subTest(phase=state[2][0], path=path):
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteResult59"], "read", 21648))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 26), ((4, 0), 28), ((4, 1, 0), "ask57"),
                ((4, 2, "s59"), ["Released"]), ((4, 2, "Send"), ["helper", "send57", 21548]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s57"),
                ((5, 27, 1, 0), "ask51"), ((5, "routes", 27, 6), 21626), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause56"), ((7, 1, 4, 2), 21623), ((7, 1, 5, 1), "ask57"),
                *(((5, "sends", p, 1), []) for p in range(20, 27)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteResult59"], 21648), [])

    def test_first_report_needs_checkpoint_23_and_head_27(self):
        for pause in self.samples()[1:]:
            asked = self.after_pause58(pause, B)[1]
            held = self.outcomes59(asked, B)[2][0]
            view = self.view(held, ["RouteResult59"], 21648)
            _, _, position, previous, entry = view[23][3]
            frozen = entry[1][1][2]
            self.assertEqual((position, frozen[1], frozen[2][3][1][1]), (27, ["Number", 59], 23))
            self.assertEqual(previous, ["ask57", "s57"])
            self.assertEqual(spend.first_report(RUN, "read", 21648, position, previous, entry),
                             [27, "ask59", "s59"])
            for count, page in ((26, 23), (28, 23), (27, 22), (27, 24)):
                wrong = deepcopy(entry)
                wrong[1][1][2][2][3][1][1] = page
                with self.subTest(page=page, head=count), self.assertRaisesRegex(ValueError, "report position"):
                    spend.first_report(RUN, "read", 21648, count, previous, wrong)

            # The arithmetic alone also accepts 59 = 26 + 24 + 9.
            def edit(command, reply):
                self.assertEqual(command, ["RouteResult59"])
                record = reply["details"][1][23][3]
                record[2] = 26
                record[4][1][1][2][2][3][1][1] = 24

            with self.assertRaises(ValueError):
                self.walk(held, edit=edit)

    def test_worker_refuses_private_claim_splices_and_reused_writers(self):
        _, _, pause = self.samples()
        asked = self.after_pause58(pause, B)[1]
        won, _, (held, late, offered, helper) = self.outcomes59(asked, B)
        private = self.view(won, ["RouteStart59"], 21648)[21][1]
        for state, path, value in (
            (held, (21,), "Unreported"), (held, (22, 1, 1), 57), (held, (23,), private),
            (held, (23, 3, 2), 26), (held, (23, 3, 3, 0), "ask55"), (held, (23, 3, 4, 3, 1, 1), True),
            (held, (23, 3, 4, 1, 1, 2, 2, 3, 1, 1), 22), (held, (23, 1), "other"),
            (late, (23, 4, 0), "resume59"), (late, (23, 4, 1), 21647), (late, (23, 4, 1), 21649),
            (late, (23, 4, 2), model_body.reports("s57")[0]), (offered, (22, 4, 2), "East1"),
            (offered, (23, 0), 21647), (offered, (23, 1), 26), (offered, (23, 2, 1, 3, 1, 3, 1), "s57"),
            (offered, (23, 4, 1, 6), "other"), (offered, (23, 4), []), (helper, (21,), "Offered"),
            (helper, (23, 4), ["Held", "send59", "hold"]), (helper, (23, 4, 1), "send57"),
            (helper, (23, 2, 1, 2, 2), 21647), (held, (24,), []), (held, (24, 1, 4, 1), "report59"),
            (late, (24, 1, 4, 1), "late59"), (offered, (24, 1, 4, 1), "note59"),
            (helper, (24, 1, 4, 1), "send59"), (helper, (24, 1, 5, 2), 21624),
            (helper, (0, 1, 0), 21647), (held, (1, 1, 2), 24), (late, (2, 2, 3, 1), "pause56"),
            (offered, (3,), []), (helper, (20, 0, 1, 2), 22), (held, (20, 2, 2), []),
            *((helper, (i, 1, 2), 27) for i in (4, 5, 8, 9, 12, 13, 16, 17)),
            *((held, (i,), []) for i in (7, 11, 15, 19)),
            *((helper, (24, 1, 4, 1), name) for name in ("s40", "local58", "peek-21649", "peek-21669")),
        ):
            def edit(command, reply):
                if command == ["RouteResult59"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_eleven_bodies_hide_changed_writers_but_submissions_do_not(self):
        cases = []
        for previous, client, encoding in product((A, B), (A, B), (0, 1)):
            prefix = next(self.histories55(A, next(self.histories51())))
            prior = list(self.histories57(*prefix, B, 1 - encoding))[-1]
            pause, commands, logs = list(self.histories59(*prior, previous, encoding))[-1]
            self.assertTrue(pause[2])
            asked = self.after_pause58(pause, client)[1]
            won, ref, (held, late, noted, helper) = self.outcomes59(asked, client, encoding)
            answer = model_body.reports("s59")[encoding]
            claim = [*start(asked)[1:], "s59"]
            report = ["ReportModel", *claim, ["NoReply"]]
            returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
            send = ["Start", model_flat.pack(noted[2][1])]
            target = ["Accepted", RUN, send[1], "send59"]
            handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
            arrivals = tuple(pair[1] for pair in logs)
            for label, state, other, key in (
                ("Arrived", held, self.apply(won, client, report, "different", 21648, "ModelReported"), "report"),
                ("Late", late, self.apply(held, client, returned, "different", 21648, "LateAnswer"), "late"),
                ("Offered", noted, self.apply(won, client, returned, "different", 21648, "Note"), "note"),
                ("Started", helper, self.apply(noted, "helper", send, "different", 21648, "Started"), "delivery"),
            ):
                reads, proof = self.walk(state)
                changed, rebuilt = self.walk(other)
                for name in (*KEYS, *OUTCOMES):
                    self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
                self.assertNotEqual(proof["outcome59"][key], rebuilt["outcome59"][key])
                reference = commands, True, ref, handlers, answer, label
                view = reads.views[0]
                rows, verdict = evidence(*reference, view, proof, arrivals, row)
                cases.append((rows, verdict))
                cases.append((evidence(*reference, changed.views[0], rebuilt, arrivals, row)[0], None))
                cases.append(([
                    (*r[:5], "Unreported", *r[6:]) if r[0] == "Head59" else
                    (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt59" else r for r in rows], None))
                for alias in ("DestinationAfter58", "DestinationAfter59", "DestinationStart59"):
                    cases.append(([(alias, *r[1:]) if r[0] == "DestinationResult59" else r for r in rows], None))
                if label == "Offered":
                    missing = deepcopy(view)
                    missing[23][4] = []
                    cases.append((evidence(*reference, missing, proof, arrivals, row)[0], None))
                for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                    wrong = dict(row, **{name: "different"})
                    cases.append((evidence(*reference, view, proof, arrivals, wrong)[0], None))
        self.assertEqual(len(cases), 360)
        check_actions(cases)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=32, withheld=328))

    def test_delivery_can_displace_seven_trails_before_the_first_read(self):
        # The private replay can still check the grant, but the empty
        # journal it uses after Buffer cannot establish any earlier Event.
        def project(state):
            return model_flat.pack(self.model.route_receipt(
                state, RUN, 21670, "peek", A, winner=self.model.replay_start59, archive=True))

        intact = displaced = caught = 0
        for client, pause in self.pauses58():
            asked = self.after_pause58(pause, client)[1]
            helper = self.outcomes59(asked, client)[2][-1]
            before = self.view(helper, ["RouteResult59"], 21670)
            for state in self.delivery59(helper):
                self.assertEqual(self.view(state, ["RouteResult59"], 21670), [])
                short = self.view(state, ["RouteSend"], 21670)
                full = project(state)
                self.assertEqual(full[-3:], short[-3:])
                saved, head, (trail, pending, _) = full[-3:]
                self.assertEqual((saved, head[:4]), (before[22], before[23][:4]))
                if pending:
                    self.assertEqual(pending, ["held59", "input61", "query-send"])
                    self.assertEqual(trail, ["Unknown"])
                    for group in [full[i:i+4] for i in range(0, 20, 4)] + [full[20]]:
                        self.assertEqual(group[2][1:], [["Unknown"], ["Unknown"]])
                        self.assertEqual(group[3], ["Unknown"])
                    displaced += 1
                else:
                    self.assertEqual(full[:21], before[:21])
                    self.assertEqual(trail, before[24])
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21670), short)
                        self.assertEqual(project(changed), [])
                        caught += 1
        self.assertEqual((intact, displaced, caught), (512, 512, 4))

    def test_buffer61_erases_the_writer_of_resume59(self):
        _, _, pause = self.samples()
        for client in (A, B):
            histories = []
            for writer in ("resume59", "alternate59"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21622, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask59", 21622, "Ask")
                helper = self.outcomes59(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome59"]["buffer"][1][4][1], writer)
                histories.append(self.delivery59(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)
