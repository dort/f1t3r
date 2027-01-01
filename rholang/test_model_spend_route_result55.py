"""Recover outcome 25 on first contact and compare with independent evidence."""
import base64
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_result55 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input55 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause54 import evidence as pause_evidence
from .test_model_spend_route_start55 import Reads as Original, Start55Fixture
from .test_model_spend_route_result53 import outcome_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = result.MODEL


def evidence(args, queued, ref, handlers, answer, label, view, proof, logs, arrival, *, atom=None, displaced=False):
    """Only the comparison sees the original commands, prepared POST and four independent logs."""
    atom = atom or atoms()
    prior = view[:13]
    rows, verdict = pause_evidence(args, queued, "local54", 21370, prior, proof, *logs,
                                    atom=atom, displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, queued, view[-1], ref, [])
    previous, old = args[3], prior[0][1][3]
    rows.append(("Key53", atom([previous.step, previous.grant[0]]), atom([old[3], old[0]]),
                 atom(proof["outcome53"]["key"])))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, proof["outcome55"], arrival,
                         number=55, reported_at=21448, answered_at=21448, started_at=21448)
    return rows, (label, *verdict, writer, route, ref.step, ref.grant[0])


class Result55Fixture(Start55Fixture):
    model = result.MODEL
    pages = Reads

    def walk(self, state, *, at=21448, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21470
            return reads(commands)

        return reads, result.recover(RUN, batch, [], capacity=capacity)

    def delivery55(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send55"], "held55", 21470, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held55", "query-send"], "input57", 21470, "Buffered")
        confirm = ["Confirm", "held55", [["Accepted", RUN, offer, "send55"]]]
        done = self.apply(held, "owner", confirm, "owner55", 21470, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner55", 21470, "Recorded")
        return held, queued, done, recorded

    def result_terms(self, number):
        """Locate the live outcome selector, private arguments and public reply in the rendered reader."""
        tracker = Trackers(self.source)
        begin = tracker.tokens.index(f"routeResult{number}", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)

        def locate(*tokens):
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        locate("match", "view", "{")
        select = tracker.action("selected")
        locate("match", "[", "choice", ",", "view", "]", "{")
        tracker.pos += 7
        pattern = tracker.expression("=>")
        tracker.take("=>")
        tracker.take("{")
        tracker.take("if")
        guard = tracker.expression("{")
        locate(f"routeStart{number}", "!", "(")
        tracker.pos += 3
        arguments = []
        for _ in range(6):
            arguments.append(tracker.expression(","))
            tracker.take(",")
        self.assertEqual(tracker.until((")",)), "*replay")
        locate("match", "result", "{")
        branch = tracker.action()
        return tracker, select, pattern, guard, arguments, branch

    def check_result_guards(self, number, head, width):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            (f'["RouteResult{number}"]]', (
                ('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            (f"contract routeResult{number}(", (
                (f"index.nth(0) == {head}", "index.nth(0) > 1"), ("journal.nth(2) == []", "true"),
                ("routeChange!(", "routeResult!("), ("at < lost", "false"), ("at > height", "false"),
                ("count == index.nth(0)", "true"), ("debit == index.nth(3)", "true"),
                ("index.nth(1) == debit.nth(3)", "true"), (f"routeStart{number}!(", f"routeStart{number - 2}!("),
                ("position, previous, index", "count, previous, index"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("slot.nth(1).nth(2)), debit", "slot.nth(1).nth(2)), []"),
                ("grant == saved", "true"), ("attempt == choice.nth(2)", "true"),
                ("position, position", "position, count"), ("seal, _, _, _, _,", "_, seal, _, _, _,"),
                (f"result.slice(0, {width})", "result"), ("view.nth(1).nth(1), trail", f"result.nth({width}), []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)


class Result55Tests(Result55Fixture):
    def test_first_outcome_survives_a_write_in_every_gap(self):
        races = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            _, _, (held, late, offered, helper) = self.outcomes55(asked, client)
            returned = ["AnswerModel", *start(asked)[1:], "s55", ["Wants", "open_tasks"], model_body.reports("s55")[1]]
            delayed = self.apply(held, client, returned, "late55", 21470, "LateAnswer")
            older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 21470, "LateAnswer")
            send = ["Start", model_flat.pack(offered[2][1])]
            started = self.apply(offered, "helper", send, "send55", 21470, "Started")
            for initial, changes in ((held, [delayed]), (late, [older]), (offered, [started]),
                                     (helper, self.delivery55(helper))):
                reads, expected = self.walk(initial)
                for later, gap in product(changes, range(1, 22)):
                    with self.subTest(phase=initial[2][0], later=later[2][:1], gap=gap):
                        moved, proof = self.walk(initial, later=later, gap=gap)
                        self.assertEqual(moved.commands, reads.commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        for key in ("outcome55", "rest54", "outcome53", "rest52", "outcome51",
                                    "rest", "outcome", "prior_rest", "result"):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                        races += 1
        self.assertEqual(races, 9408)

    def test_east_after_east(self):
        self.compare_histories(A, A)

    def test_east_after_west(self):
        self.compare_histories(B, A)

    def test_west_after_east(self):
        self.compare_histories(A, B)

    def test_west_after_west(self):
        self.compare_histories(B, B)

    def compare_histories(self, previous, client):
        counts, outcomes, seen = Counter(), Counter(), set()
        mork = os.getenv("MORK_BIN")
        # Keep the MM2 export bounded as the number of independent logs grows.
        pending = []
        withheld = 0
        for history in self.histories51():
            for pause, args, logs in self.histories55(previous, history):
                for rows, verdict in self.compare_outcomes(pause, args, logs, client, history[-1], seen):
                    if verdict:
                        outcomes[verdict[:4]] += 1
                    else:
                        withheld += 1
                    if mork:
                        pending.append((rows, verdict))
                        if len(pending) == 1024:
                            counts.update(compare_actions(Path(mork), "model_spend_route_winner.mm2", pending))
                            pending.clear()
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        choices = product(labels, *[("Delivered", "NoArrival")] * 3)
        self.assertEqual(outcomes, dict.fromkeys(choices, 768))
        # Every layout loses each premise or field once. Each history
        # also has two controls per label and two per logged response.
        self.assertEqual((len(seen), withheld), (30, 20_509 + 768 * (5 * 2 + 4 * 2)))
        if mork:
            if pending:
                counts.update(compare_actions(Path(mork), "model_spend_route_winner.mm2", pending))
            self.assertEqual(counts, {**dict.fromkeys(labels, 6144), "withheld": withheld})

    def compare_outcomes(self, pause, args, logs, client, encoding, seen):
        script, first, *_, second, _ = args[0][0]
        asked = self.after_pause54(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes55(asked, client, encoding)
        prior = self.view(pause, ["RoutePause54"], 21448)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s55")[encoding]
        other = model_body.reports("s55")[1 - encoding]
        a, b, c = (pair[1] for pair in logs)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult55"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 25, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 21448)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [21448, 24, 25, *prior[0][1][3:]]])
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54",
                                          "outcome", "outcome51", "outcome53", "outcome55"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, original in (("outcome", first), ("outcome51", second), ("outcome53", args[3]), ("outcome55", ref)):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertNotIn("pending_input", item)
            item = proof["outcome55"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["cap"]), (25, 25, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report55", 21448, ["NoReply"]]))
                self.assertEqual(item["late"], ["late55", 21448, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send55", 21448] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = args, bool(pause[2]), ref, handlers, answer, label, view, proof
            for destinations in product(*logs):
                rows, verdict = evidence(*reference, destinations, row)
                yield rows, verdict
            layout = tuple(r[0] for r in rows)
            if layout not in seen:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=21448)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from broken_relay_evidence(rows)
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("55") else r for r in rows], None
            yield evidence(*reference, (a, c, b), row)[0], None
            if row:
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, (a, b, c), wrong)[0], None
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler55", route) else r for r in rows], None

        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            view, proof = observe(held, "NoArrivalYet")
            yield from compare("NoArrivalYet", held, view, proof, None)
            # Only the prepared POST runs. Its arrival changes no runner reply.
            path = Path(root) / route
            body = model_body.response_bytes(answer)
            self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, body), (200, body))
            row, = helpers.read(path)
            self.assertTrue(query_start_worker.matches_bytes([row], ref.request, body, status=200))
            self.assertEqual(self.walk(held)[1], proof)
            yield from compare("Arrived", held, view, proof, row)
            for label, state in (("Late", late), ("Offered", offered), ("Started", helper)):
                yield from compare(label, state, *observe(state, label), row)

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        # Supply the two independent reader outputs. Evaluate the
        # rendered selectors, private arguments and public reply.
        tracker, select, pattern, guard, arguments, branch = self.result_terms(55)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21448])

        checked = caught = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes55(asked, client, encoding)
                prior = self.view(won, ["RouteStart55"], 21448)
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
                    expected = self.view(state, ["RouteResult55"], height)
                    self.assertEqual(expected, [*prior[:13], *self.view(state, ["RouteObservation"], height)[5:]])
                    self.assertEqual(tracker.evaluate(branch, env), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                    wrong = deepcopy(prior)
                    wrong[0][1][2] = 25
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                    if state[2][0] == "Reported" and view[1][1][-1]:
                        changed = deepcopy(view)
                        changed[1][1][-1][2] = model_body.reports("s53")[encoding]
                        self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                    if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[13:])
                        self.assertEqual(self.view(changed, ["RouteResult55"], height), [])
                        caught += 1
                    checked += 1
        self.assertEqual((checked, caught), (512, 16))

    def test_only_runner_can_see_the_outcome_and_it_never_reopens_start(self):
        for client, pause in self.pauses54():
            heard, asked, *_ = self.after_pause54(pause, client)
            won, _, phases = self.outcomes55(asked, client)
            for state in (pause, heard, asked, won, *self.delivery55(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult55"], 21470), [])
            original = self.view(won, ["RouteStart55"], 21448)
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult55"], "read", 21448),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult55"], 21445), [])
                self.assertEqual(self.view(state, ["RouteStart55"], 21448), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21449, "Ignored")
                view = self.view(state, ["RouteResult55"], 21448)
                self.assertEqual(view[:13], original[:13])
                self.assertEqual((view[14], view[16]), (original[13][0], original[13][2]))
                self.assertEqual(view[13:], self.view(state, ["RouteObservation"], 21448)[5:])
                self.assertEqual(state, before)
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult55", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})

    def test_bad_live_job_or_debit_and_missing_private_records(self):
        _, pause = self.examples54()
        asked = self.after_pause54(pause, B)[1]
        _, _, phases = self.outcomes55(asked, B)
        paths = [(5, p) for p in range(20, 26)] + [(5, "routes", p) for p in range(20, 26)]
        paths += [(5, "sends", p) for p in range(20, 25)] + [(9, p) for p in range(17, 22)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53)]
        for state in phases:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 24), ((4, 0), 26), ((4, 1, 0), "ask53"),
                ((4, 2, "s55"), ["Released"]), ((4, 2, "Send"), ["helper", "send53", 21348]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s53"),
                ((5, 25, 1, 0), "ask51"), ((5, "routes", 25, 6), 21426), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause52"), ((7, 1, 4, 2), 21423), ((7, 1, 5, 1), "ask53"),
                *(((5, "sends", p, 1), []) for p in range(20, 25)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteResult55"], 21448), [])
            for path in paths:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteResult55"], "read", 21448))

    def test_worker_rejects_a_private_grant_or_a_mixed_history(self):
        _, pause = self.examples54()
        asked = self.after_pause54(pause, B)[1]
        won, _, (held, late, offered, helper) = self.outcomes55(asked, B)
        private = self.view(won, ["RouteStart55"], 21448)[13][1]
        for state, path, value in (
            (held, (13,), "Unreported"), (held, (14, 1, 1), 53), (held, (15,), private),
            (held, (15, 3, 2), 24), (held, (15, 3, 3, 0), "ask51"), (held, (15, 3, 4, 3, 1, 1), True),
            (held, (15, 3, 4, 1, 1, 2, 2, 3, 1, 1), 19), (held, (15, 1), "other"),
            (late, (15, 4, 0), "resume55"), (late, (15, 4, 1), 21447), (late, (15, 4, 1), 21449),
            (late, (15, 4, 2), model_body.reports("s53")[0]), (offered, (14, 4, 2), "East1"),
            (offered, (15, 0), 21447), (offered, (15, 1), 24), (offered, (15, 2, 1, 3, 1, 3, 1), "s53"),
            (offered, (15, 4, 1, 6), "other"), (offered, (15, 4), []), (helper, (13,), "Offered"),
            (helper, (15, 4), ["Held", "send55", "hold"]), (helper, (15, 4, 1), "send53"),
            (helper, (15, 2, 1, 2, 2), 21447), (held, (16,), []), (held, (16, 1, 4, 1), "report55"),
            (late, (16, 1, 4, 1), "late55"), (offered, (16, 1, 4, 1), "note55"),
            (helper, (16, 1, 4, 1), "send55"), (helper, (16, 1, 5, 2), 21424),
            (helper, (0, 1, 0), 21447), (held, (1, 1, 2), 22), (late, (2, 2, 3, 1), "pause52"),
            (offered, (3,), []), (helper, (4, 1, 2), 24), (helper, (5, 1, 2), 21),
            (helper, (6, 1), []), (late, (7,), []), (helper, (8, 1, 2), 24), (held, (9, 1, 2), 21),
            (held, (10, 2), []), (late, (11,), []), (helper, (12, 0, 1, 2), 22), (held, (12, 2, 2), []),
            *((helper, (16, 1, 4, 1), writer) for writer in ("s40", "local54", "peek-21449", "peek-21469")),
        ):
            def edit(command, reply):
                if command == ["RouteResult55"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_no_later_page_can_change_the_observed_head(self):
        _, pause = self.examples54()
        asked = self.after_pause54(pause, B)[1]
        _, _, phases = self.outcomes55(asked, B)
        for state, count in product(phases, (24, 26)):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, edit=edit)

    def test_each_timeout_stops_the_worker_and_the_ninth_request_must_fit(self):
        _, pause = self.examples54()
        asked = self.after_pause54(pause, B)[1]
        _, ref, phases = self.outcomes55(asked, B)
        for stop in range(22):
            reads = Reads(phases[-1], 21448)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                result.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in phases:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome55"]["request_body"], ref.request["payload"].hex())

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(55, 25, 13)

    def test_same_request_different_outcome_writers_and_wrong_headers(self):
        cases, controls = [], []
        history = next(self.histories51())
        for previous, client, encoding in product((A, B), (A, B), (0, 1)):
            # Cover Event and Resume after a previous Resume.
            for pause, args, logs in list(self.histories55(previous, history))[-2:]:
                asked = self.after_pause54(pause, client)[1]
                won, ref, (held, late, noted, helper) = self.outcomes55(asked, client, encoding)
                answer = model_body.reports("s55")[encoding]
                claim = [*start(asked)[1:], "s55"]
                report = ["ReportModel", *claim, ["NoReply"]]
                returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
                send = ["Start", model_flat.pack(noted[2][1])]
                target = ["Accepted", RUN, send[1], "send55"]
                handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                arrivals = tuple(pair[1] for pair in logs)
                for label, state, other, key in (
                    ("Arrived", held, self.apply(won, client, report, "different", 21448, "ModelReported"), "report"),
                    ("Late", late, self.apply(held, client, returned, "different", 21448, "LateAnswer"), "late"),
                    ("Offered", noted, self.apply(won, client, returned, "different", 21448, "Note"), "note"),
                    ("Started", helper, self.apply(noted, "helper", send, "different", 21448, "Started"), "delivery"),
                ):
                    reads, proof = self.walk(state)
                    changed, rebuilt = self.walk(other)
                    self.assertEqual(rebuilt["outcome55"]["request_body"], ref.request["payload"].hex())
                    self.assertNotEqual(proof["outcome55"][key], rebuilt["outcome55"][key])
                    reference = args, bool(pause[2]), ref, handlers, answer, label
                    view = reads.views[0]
                    cases.append(evidence(*reference, view, proof, arrivals, row))
                    controls.append((evidence(*reference, changed.views[0], rebuilt, arrivals, row)[0], None))
                    # Even simultaneous changes of phase and status cannot
                    # present the private replay as an unreported grant.
                    controls.append(([
                        (*r[:5], "Unreported", *r[6:]) if r[0] == "Head55" else
                        (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt55" else r for r in cases[-1][0]], None))
                    if label == "Offered":
                        missing = deepcopy(view)
                        missing[15][4] = []
                        controls.append((evidence(*reference, missing, proof, arrivals, row)[0], None))
                    for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                        wrong = dict(row, **{name: "different"})
                        controls.append((evidence(*reference, view, proof, arrivals, wrong)[0], None))
        self.assertEqual((len(cases), len(controls)), (64, 464))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases + controls)
            self.assertEqual(counts, dict(Arrived=16, Late=16, Offered=16, Started=16, withheld=464))

    def test_first_read_during_delivery_can_lose_five_input_journals(self):
        # Model comparison for the next read boundary. When Buffer 57
        # replaces the journal, an empty journal is useful for checking
        # the grant privately but supplies no evidence for an Event.
        intact = displaced = missed = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            _, ref, phases = self.outcomes55(asked, client)
            expected = self.view(phases[-1], ["RouteResult55"], 21470)
            for state in self.delivery55(phases[-1]):
                self.assertEqual(self.view(state, ["RouteResult55"], 21470), [])
                short = self.view(state, ["RouteSend"], 21470)
                saved, head, (trail, pending, _) = short[5:]
                self.assertEqual((saved, head[:4]), (expected[14], expected[15][:4]))
                self.assertEqual(trail, ["Unknown"] if pending else expected[16])
                facts, store, _, decisions, index, slots = state[:6]
                if head[4][0] == "OwnerConfirmed":
                    _, row, tail = facts[3][1]
                    self.assertEqual(row, state[8]["note55", "send55"])
                    facts = [*facts[:3], ["Past", tail], facts[4]]
                job = ["Started", slots[25][2][4], index[2]["Send"][1]]
                copy = [facts, store, job, decisions, index, slots, [], [] if pending else state[7], *state[8:]]
                replay = self.view(copy, ["RouteResult55"], 21470)
                self.assertEqual(replay[13:16], expected[13:16])
                if pending:
                    self.assertEqual([replay[16], replay[3], replay[7], replay[11], replay[12][3]], [[]] * 5)
                    self.assertEqual(self.walk(copy, at=21470)[1]["outcome55"]["request_body"],
                                     ref.request["payload"].hex())
                    displaced += 1
                else:
                    self.assertEqual(replay, expected)
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21470), short)
                        self.assertEqual(self.view([*copy[:7], changed[7], *copy[8:]], ["RouteResult55"], 21470), [])
                        missed += 1
        self.assertEqual((intact, displaced, missed), (128, 128, 4))

    def test_buffer57_erases_the_resume_writer_even_after_the_result_was_recorded(self):
        _, pause = self.examples54()
        for client in (A, B):
            histories = []
            for writer in ("resume55", "alternate55"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21422, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask55", 21422, "Ask")
                helper = self.outcomes55(asked, client)[2][-1]
                item = self.walk(helper)[1]["outcome55"]
                self.assertEqual(item["buffer"][1][4][1], writer)
                histories.append(self.delivery55(helper))
            for i, (left, right) in enumerate(zip(*histories, strict=True)):
                if i in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)
