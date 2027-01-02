"""First read at head 28 without a receipt, client journal or delivery log."""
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
               model_spend_route as routed, model_spend_route_result61 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input61 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause60 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_result59 import DESTINATIONS as EARLIER_LOGS, OUTCOMES as EARLIER_OUTCOMES
from .test_model_spend_route_send59 import requests
from .test_model_spend_route_start61 import Reads as Original, Start61Fixture
from .test_query_start import CHECKOUT

OUTCOMES = (*EARLIER_OUTCOMES, "outcome61")
DESTINATIONS = [*EARLIER_LOGS, "DestinationResult61"]


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Keep the actual submissions and handler evidence outside the runner read."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local60", 21670, prior, proof, logs,
                                   atom=atom, destination=DESTINATIONS[-1], displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    key = [previous.step, previous.grant[0]]
    rows.append(("Key59", *key, atom(key), atom([old[3], old[0]]), atom(proof["outcome59"]["key"])))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, proof["outcome61"], arrival,
                         number=61, reported_at=21748, answered_at=21748, started_at=21748)
    return rows, (*verdict, writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result61Fixture(Start61Fixture):
    model = result.MODEL
    pages = Reads
    recovery = staticmethod(result.recover)
    observed, later_at = 21748, 21770

    def delivery61(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send61"], "held61", 21770, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held61", "query-send"], "input63", 21770, "Buffered")
        confirm = ["Confirm", "held61", [["Accepted", RUN, offer, "send61"]]]
        done = self.apply(held, "owner", confirm, "owner61", 21770, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner61", 21770, "Recorded")
        return held, queued, done, recorded

    def compare_at61(self, client53, client55, scenarios, verdict_key, verify):
        # A new Buffer erases earlier journals. Exercise each surviving
        # journal in both encodings, with both clients at 57, 59 and 61.
        prefixes, examples = set(), set()

        def compare(previous, args, logs, client, encoding, seen):
            source = previous[7][0][1]
            if (source, encoding) in prefixes:
                return
            prefixes.add((source, encoding))
            before57 = self.histories57(previous, args, logs, client, encoding)

            def extend(histories, advance):
                for history in histories:
                    for who in (A, B):
                        yield from advance(*history, who, encoding)

            before59 = extend(before57, self.histories59)
            for pause, prior, records in extend(before59, self.histories61):
                # The journal may still refer to input 43 when all
                # later inputs were direct. Group by the last Buffer.
                key = pause[7][0][1], encoding, prior[0][2].client, prior[2].client
                if key in examples:
                    continue
                examples.add(key)
                for current in (A, B):
                    yield from scenarios(pause, prior, records, current, encoding, seen)

        result = self.compare_projections(client53, client55, compare, verdict_key,
                                          histories=self.prior_examples(), verify=verify)
        self.assertEqual(len(examples), 9 * 2 * 2 * 2)
        return result


class Result61Tests(Result61Fixture):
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
        for client, pause in self.pauses60():
            asked = self.after_pause60(pause, client)[1]
            _, _, states = self.outcomes61(asked, client)
            initial = states[phase]
            if phase == 0:
                answer = ["AnswerModel", *start(asked)[1:], "s61", ["Wants", "open_tasks"], model_body.reports("s61")[1]]
                changes = [self.apply(initial, client, answer, "late61", 21770, "LateAnswer")]
            elif phase == 1:
                older = self.paths["Buffer", B, 1].answer
                changes = [self.apply(initial, B, older, "late40", 21770, "LateAnswer")]
            elif phase == 2:
                send = ["Start", model_flat.pack(initial[2][1])]
                changes = [self.apply(initial, "helper", send, "send61", 21770, "Started")]
            else:
                changes = self.delivery61(initial)
            count, runs = self.replay_gaps(initial, changes, heads=(28,))
            races += count
            replays += runs
        self.assertEqual((races, replays), (43_008 if phase == 3 else 10_752, 10_752))

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        tracker, select, pattern, guard, arguments, branch = self.result_terms(61)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21748])

        checked = caught = 0
        for client, pause in self.pauses60():
            asked = self.after_pause60(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes61(asked, client, encoding)
                prior = self.view(won, ["RouteStart61"], 21748)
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
                    expected = self.view(state, ["RouteResult61"], height)
                    self.assertEqual(expected, [*prior[:25], *self.view(state, ["RouteObservation"], height)[5:]])
                    self.assertEqual(tracker.evaluate(branch, env), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                    wrong = deepcopy(prior)
                    wrong[0][1][2] = 28
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                    if state[2][0] == "Reported" and view[1][1][-1]:
                        changed = deepcopy(view)
                        changed[1][1][-1][2] = model_body.reports("s59")[encoding]
                        self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                    if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[25:])
                        self.assertEqual(self.view(changed, ["RouteResult61"], height), [])
                        caught += 1
                    checked += 1
        self.assertEqual((checked, caught), (4096, 16))

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(61, 28, 25)

    def test_runner_only_in_the_observed_phase_and_no_second_start(self):
        for pause in self.examples60()[1:]:
            heard, asked, *_ = self.after_pause60(pause, B)
            won, _, phases = self.outcomes61(asked, B)
            for state in (pause, heard, asked, won, *self.delivery61(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult61"], 21770), [])
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult61"], "read", 21748),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult61"], 21747), [])
                self.assertEqual(self.view(state, ["RouteStart61"], 21748), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21749, "Ignored")
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult61", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(state, before)

    def test_timeouts_capacity_and_stable_head(self):
        for pause in self.examples60()[1:]:
            asked = self.after_pause60(pause, B)[1]
            _, ref, phases = self.outcomes61(asked, B)
            self.check_timeouts(phases[-1])
            for state in phases:
                self.check_request_capacity(state, ref, "outcome61")
                self.check_heads(state, state, head=27)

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
            self.assertEqual(counts, dict(Delivered=11_520, NoArrival=11_520, withheld=111_796))

        outcomes, layouts, withheld = self.compare_at61(
            client53, client55, self.compare_outcome, lambda v: (*v[:6], v[-6], v[-4]), verify)
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        cuts = product(*[("Delivered", "NoArrival")] * 6, ("event61", "resume61"), labels)
        self.assertEqual(outcomes, {cut: 16 if cut[6] == "resume61" else 128 for cut in cuts})
        self.assertEqual(layouts, 9 * 2 * 5)
        # Per layout, omit each premise, edit each argument and swap or double logs.
        # Per grant, swap all five routes and damage four exchanges in three ways.
        self.assertEqual(withheld, 108_682 + 21 * layouts + 144 * (5 + 4 * 3))

    def compare_outcome(self, pause, commands, logs, client, encoding, seen):
        script = commands
        for _ in EARLIER_OUTCOMES:
            script = script[0]
        asked = self.after_pause60(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes61(asked, client, encoding)
        prior = self.view(pause, ["RoutePause60"], 21748)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s61")[encoding]
        other = model_body.reports("s61")[1 - encoding]
        empty, full = zip(*logs, strict=True)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult61"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 28, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 21748)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [21748, 27, 28, *prior[0][1][3:]]])
            rests = {"prior_rest", "rest", "rest52", "rest54", "rest56", "rest58", "rest60"}
            self.assertEqual(set(proof), {*KEYS, *OUTCOMES, *rests})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            originals = (*requests(commands[0], commands[2]), ref)
            for key, original in zip(OUTCOMES, originals, strict=True):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertTrue({"pending_input", "command", "relay", "offer"}.isdisjoint(item))
            item = proof["outcome61"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (28, 28, 61, 2))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report61", 21748, ["NoReply"]]))
                self.assertEqual(item["late"], ["late61", 21748, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send61", 21748] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows = complete[0]
            self.assertNotIn("PendingAtRest60", {r[0] for r in rows})
            layout = tuple(r[0] for r in rows), client
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=21748)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            yield from self.destination_logs(make, complete, full, empty, DESTINATIONS, challenge=challenge)
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("61") else r for r in rows], None
            if row:
                older = dict(row, body=commands[5]["body"])
                yield evidence(*reference, full, older)[0], None
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler61", route) else r for r in rows], None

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

    def test_missing_records_and_bad_live_job_or_debit(self):
        _, _, pause = self.examples60()
        asked = self.after_pause60(pause, B)[1]
        _, _, phases = self.outcomes61(asked, B)
        self.check_missing_records(["RouteResult61"], *phases,
                                   extra=((5, 27), (5, "routes", 27), (5, "sends", 26),
                                          (9, 23), (8, ("note59", "send59"))))
        for state in phases:
            for path in ((5, 28), (5, "routes", 28), (5, "sends", 27), (9, 24)):
                missing = deepcopy(state)
                data = missing
                for k in path[:-1]:
                    data = data[k]
                del data[path[-1]]
                with self.subTest(phase=state[2][0], path=path):
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteResult61"], "read", 21748))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 27), ((4, 0), 29), ((4, 1, 0), "ask59"),
                ((4, 2, "s61"), ["Released"]), ((4, 2, "Send"), ["helper", "send59", 21648]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s59"),
                ((5, 28, 1, 0), "ask51"), ((5, "routes", 28, 6), 21726), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause58"), ((7, 1, 4, 2), 21723), ((7, 1, 5, 1), "ask59"),
                *(((5, "sends", p, 1), []) for p in range(20, 28)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteResult61"], 21748), [])

    def test_first_report_needs_checkpoint_24_and_head_28(self):
        for pause in self.examples60()[1:]:
            asked = self.after_pause60(pause, B)[1]
            held = self.outcomes61(asked, B)[2][0]
            view = self.view(held, ["RouteResult61"], 21748)
            _, _, position, previous, entry = view[27][3]
            frozen = entry[1][1][2]
            self.assertEqual((position, frozen[1], frozen[2][3][1][1]), (28, ["Number", 61], 24))
            self.assertEqual(previous, ["ask59", "s59"])
            self.assertEqual(spend.first_report(RUN, "read", 21748, position, previous, entry),
                             [28, "ask61", "s61"])
            for count, page in ((27, 24), (29, 24), (28, 23), (28, 25)):
                wrong = deepcopy(entry)
                wrong[1][1][2][2][3][1][1] = page
                with self.subTest(page=page, head=count), self.assertRaisesRegex(ValueError, "report position"):
                    spend.first_report(RUN, "read", 21748, count, previous, wrong)

            # The arithmetic alone also accepts 61 = 27 + 25 + 9.
            def edit(command, reply):
                self.assertEqual(command, ["RouteResult61"])
                record = reply["details"][1][27][3]
                record[2] = 27
                record[4][1][1][2][2][3][1][1] = 25

            with self.assertRaises(ValueError):
                self.walk(held, edit=edit)

    def test_worker_refuses_private_claim_splices_and_reused_writers(self):
        _, _, pause = self.examples60()
        asked = self.after_pause60(pause, B)[1]
        won, _, (held, late, offered, helper) = self.outcomes61(asked, B)
        private = self.view(won, ["RouteStart61"], 21748)[25][1]
        for state, path, value in (
            (held, (25,), "Unreported"), (held, (26, 1, 1), 59), (held, (27,), private),
            (held, (27, 3, 2), 27), (held, (27, 3, 3, 0), "ask57"), (held, (27, 3, 4, 3, 1, 1), True),
            (held, (27, 3, 4, 1, 1, 2, 2, 3, 1, 1), 23), (held, (27, 1), "other"),
            (late, (27, 4, 0), "resume61"), (late, (27, 4, 1), 21747), (late, (27, 4, 1), 21749),
            (late, (27, 4, 2), model_body.reports("s59")[0]), (offered, (26, 4, 2), "East1"),
            (offered, (27, 0), 21747), (offered, (27, 1), 27), (offered, (27, 2, 1, 3, 1, 3, 1), "s59"),
            (offered, (27, 4, 1, 6), "other"), (offered, (27, 4), []), (helper, (25,), "Offered"),
            (helper, (27, 4), ["Held", "send61", "hold"]), (helper, (27, 4, 1), "send59"),
            (helper, (27, 2, 1, 2, 2), 21747), (held, (28,), []), (held, (28, 1, 4, 1), "report61"),
            (late, (28, 1, 4, 1), "late61"), (offered, (28, 1, 4, 1), "note61"),
            (helper, (28, 1, 4, 1), "send61"), (helper, (28, 1, 5, 2), 21724),
            (helper, (0, 1, 0), 21747), (held, (1, 1, 2), 25), (late, (2, 2, 3, 1), "pause58"),
            (offered, (3,), []), (helper, (24, 0, 1, 2), 23), (held, (24, 2, 2), []),
            *((helper, (i, 1, 2), 28) for i in (4, 5, 8, 9, 12, 13, 16, 17, 20, 21)),
            *((held, (i,), []) for i in (7, 11, 15, 19, 23)),
            *((helper, (28, 1, 4, 1), name) for name in ("s40", "local60", "peek-21749", "peek-21769")),
        ):
            def edit(command, reply):
                if command == ["RouteResult61"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_buffer63_can_erase_eight_trails_before_the_first_delivery_read(self):
        # This private projection can check the bytes. It cannot recover
        # displaced inputs or turn an empty replay into evidence of Event.
        def project(state):
            return model_flat.pack(self.model.route_receipt(
                state, RUN, 21770, "peek", A, winner=self.model.replay_start61, archive=True))

        intact = displaced = caught = 0
        for client, pause in self.pauses60():
            asked = self.after_pause60(pause, client)[1]
            helper = self.outcomes61(asked, client)[2][-1]
            before = self.view(helper, ["RouteResult61"], 21770)
            for state in self.delivery61(helper):
                self.assertEqual(self.view(state, ["RouteResult61"], 21770), [])
                short = self.view(state, ["RouteSend"], 21770)
                full = project(state)
                self.assertEqual(full[-3:], short[-3:])
                saved, head, (trail, pending, _) = full[-3:]
                self.assertEqual((saved, head[:4]), (before[26], before[27][:4]))
                if pending:
                    self.assertEqual(pending, ["held61", "input63", "query-send"])
                    self.assertEqual(trail, ["Unknown"])
                    for group in [full[i:i+4] for i in range(0, 24, 4)] + [full[24]]:
                        self.assertEqual(group[2][1:], [["Unknown"], ["Unknown"]])
                        self.assertEqual(group[3], ["Unknown"])
                    displaced += 1
                else:
                    self.assertEqual(full[:25], before[:25])
                    self.assertEqual(trail, before[28])
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21770), short)
                        self.assertEqual(project(changed), [])
                        caught += 1
        self.assertEqual((intact, displaced, caught), (1024, 1024, 4))

    def test_buffer63_erases_the_writer_of_resume61(self):
        _, _, pause = self.examples60()
        for client in (A, B):
            histories = []
            for writer in ("resume61", "alternate61"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21722, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask61", 21722, "Ask")
                helper = self.outcomes61(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome61"]["buffer"][1][4][1], writer)
                histories.append(self.delivery61(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)

    def test_twelve_requests_cannot_identify_the_outcome_writer(self):
        cases = []
        for previous, commands, full in self.submissions59():
            pause = self.finish59(self.delivery59(previous)[-1])[1]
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
        asked = self.after_pause60(pause, client)[1]
        won, ref, (held, late, noted, helper) = self.outcomes61(asked, client, encoding)
        answer = model_body.reports("s61")[encoding]
        claim = [*start(asked)[1:], "s61"]
        report = ["ReportModel", *claim, ["NoReply"]]
        returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
        send = ["Start", model_flat.pack(noted[2][1])]
        target = ["Accepted", RUN, send[1], "send61"]
        handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
        for label, state, other, key in (
            ("Arrived", held, self.apply(won, client, report, "different", 21748, "ModelReported"), "report"),
            ("Late", late, self.apply(held, client, returned, "different", 21748, "LateAnswer"), "late"),
            ("Offered", noted, self.apply(won, client, returned, "different", 21748, "Note"), "note"),
            ("Started", helper, self.apply(noted, "helper", send, "different", 21748, "Started"), "delivery"),
        ):
            reads, proof = self.walk(state)
            changed, rebuilt = self.walk(other)
            for name in (*KEYS, *OUTCOMES):
                self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
            self.assertNotEqual(proof["outcome61"][key], rebuilt["outcome61"][key])
            reference = commands, True, ref, handlers, answer, label
            view = reads.views[0]
            for last in ([], full[-1]):
                cuts = (*full[:-1], last)
                rows, verdict = evidence(*reference, view, proof, cuts, row)
                cases.append((rows, verdict))
                cases.append((evidence(*reference, changed.views[0], rebuilt, cuts, row)[0], None))
                # Relabel both the runner view and the worker's proof as the private grant.
                cases.append(([
                    (*r[:5], "Unreported", *r[6:]) if r[0] == "Head61" else
                    (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt61" else r for r in rows], None))
                for alias in ("DestinationAt60", "DestinationAfter60", "DestinationAfter61", "DestinationStart61"):
                    cases.append(([(alias, *r[1:]) if r[0] == DESTINATIONS[-1] else r for r in rows], None))
                if label == "Offered":
                    missing = deepcopy(view)
                    missing[27][4] = []
                    cases.append((evidence(*reference, missing, proof, cuts, row)[0], None))
                for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                    wrong = dict(row, **{name: "different"})
                    cases.append((evidence(*reference, view, proof, cuts, wrong)[0], None))
