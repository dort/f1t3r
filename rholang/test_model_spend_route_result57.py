"""First contact at outcome 26, with six seals and no client or helper state."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_flat, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_result57 as result, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import bind, read
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input57 import input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause56 import evidence as pause_evidence
from .test_model_spend_route_result53 import outcome_rows
from .test_model_spend_route_start57 import Reads as Original, Start57Fixture
from .test_query_start import CHECKOUT


class Reads(Original):
    model = result.MODEL


def evidence(commands, buffered, ref, handlers, answer, label, view, proof, logs, arrival, *,
             atom=None, displaced=False):
    """Compare the observed outcome with the actual submissions and independent logs."""
    atom = atom or atoms()
    prior = view[:-4]
    rows, verdict = pause_evidence(commands, buffered, "local56", 21470, prior, proof, logs,
                                   atom=atom, displaced=displaced)
    if displaced:
        writer = "Unknown"
    else:
        writer, _ = input_rows(rows, atom, buffered, view[-1], ref, [])
    previous, old = commands[2], prior[0][1][3]
    rows.append(("Key55", atom([previous.step, previous.grant[0]]), atom([old[3], old[0]]),
                 atom(proof["outcome55"]["key"])))
    route = outcome_rows(rows, atom, ref, handlers, answer, label, view, proof["outcome57"], arrival,
                         number=57, reported_at=21548, answered_at=21548, started_at=21548)
    return rows, (*verdict, writer, "Outcome", label, route, ref.step, ref.grant[0])


class Result57Fixture(Start57Fixture):
    model = result.MODEL
    pages = Reads

    def walk(self, state, *, at=21548, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21570
            return reads(commands)

        return reads, result.recover(RUN, batch, [], capacity=capacity)

    def delivery57(self, helper):
        offer = model_flat.pack(helper[2][1])
        held = self.apply(helper, "owner", ["Unknown", offer, "send57"], "held57", 21570, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held57", "query-send"], "input59", 21570, "Buffered")
        confirm = ["Confirm", "held57", [["Accepted", RUN, offer, "send57"]]]
        done = self.apply(held, "owner", confirm, "owner57", 21570, "Recorded")
        recorded = self.apply(queued, "owner", confirm, "owner57", 21570, "Recorded")
        return held, queued, done, recorded


class Result57Tests(Result57Fixture):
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
            client53, client55, self.compare_outcomes, lambda v: (*v[:4], v[-6], v[-4]))
        labels = ("NoArrivalYet", "Arrived", "Late", "Offered", "Started")
        combinations = product(*[("Delivered", "NoArrival")] * 4, ("event57", "resume57"), labels)
        self.assertEqual(outcomes, dict.fromkeys(combinations, 1536))
        self.assertEqual(layouts, 70)
        # Per layout, damage each premise or field and ten log combinations.
        # Per history, swap five routes and damage four responses and counts.
        self.assertEqual(withheld, 59_996 + 10 * layouts + 3072 * (5 + 4 * 2))

    def compare_outcomes(self, previous, args, logs, client, encoding, seen):
        for pause, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                yield from self.compare_outcome(pause, commands, cuts, who, encoding, seen)

    def compare_outcome(self, pause, commands, logs, client, encoding, seen):
        script, first, *_, second, _ = commands[0][0][0]
        asked = self.after_pause56(pause, client)[1]
        _, ref, (held, late, offered, helper) = self.outcomes57(asked, client, encoding)
        prior = self.view(pause, ["RoutePause56"], 21548)
        route = routed.ROUTES[client]
        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        answer = model_body.reports("s57")[encoding]
        other = model_body.reports("s57")[1 - encoding]
        full = tuple(pair[1] for pair in logs)
        empty = tuple(pair[0] for pair in logs)

        def observe(state, label):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult57"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 26, [20, "ask45", "s45"]])
            view = reads.views[0]
            phase, (saved, head, seal), trail = self.view(state, ["RouteResult"], 21548)
            self.assertEqual(view, [*prior, phase, ref.grant, head, trail])
            self.assertEqual(saved, ref.grant)
            self.assertEqual(seal, [prior[0][0], [21548, 25, 26, *prior[0][1][3:]]])
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56",
                                          "outcome", "outcome51", "outcome53", "outcome55", "outcome57"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, original in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][3]),
                                  ("outcome55", commands[2]), ("outcome57", ref)):
                item = proof[key]
                self.assertEqual(item["request_body"], original.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                self.assertNotIn("pending_input", item)
            item = proof["outcome57"]
            self.assertEqual((item["context"], item["buffer"], item["model_route"]), (ref.full, trail, route))
            self.assertEqual((item["head"], item["position"], item["number"], item["cap"]), (26, 26, 57, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            if phase == "Held":
                self.assertEqual((item["status"], item["report"]), ("Held", ["report57", 21548, ["NoReply"]]))
                self.assertEqual(item["late"], ["late57", 21548, answer] if label == "Late" else [])
                self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            else:
                self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                self.assertEqual(item["client_response"]["body"], model_body.response_bytes(answer).hex())
                self.assertEqual(item["delivery"], ["helper", "send57", 21548] if label == "Started" else [])
            return view, proof

        def compare(label, state, view, proof, row):
            reference = commands, bool(pause[2]), ref, handlers, answer, label, view, proof

            def make(cuts):
                return evidence(*reference, cuts, row)

            complete = make(full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), client
            challenge = layout not in seen
            if challenge:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=result.recover, height=21548)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            yield from self.four_logs(make, complete, full, empty, destination="DestinationResult57",
                                      challenge=challenge)
            swap = {"East1": "West1", "West1": "East1"}
            yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("57") else r for r in rows], None
            if row:
                wrong = dict(row, response_body=base64.b64encode(model_body.response_bytes(other)).decode())
                yield evidence(*reference, full, wrong)[0], None
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler57", route) else r for r in rows], None

        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            view, proof = observe(held, "NoArrivalYet")
            yield from compare("NoArrivalYet", held, view, proof, None)
            # A POST already in flight can arrive after the report.
            path = Path(root) / route
            body = model_body.response_bytes(answer)
            self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, body), (200, body))
            row, = helpers.read(path)
            self.assertTrue(query_start_worker.matches_bytes([row], ref.request, body, status=200))
            self.assertEqual(self.walk(held)[1], proof)
            yield from compare("Arrived", held, view, proof, row)
            for label, state in (("Late", late), ("Offered", offered), ("Started", helper)):
                yield from compare(label, state, *observe(state, label), row)

    def test_first_outcome_survives_a_write_in_every_gap(self):
        races = 0
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            _, _, (held, late, offered, helper) = self.outcomes57(asked, client)
            returned = ["AnswerModel", *start(asked)[1:], "s57", ["Wants", "open_tasks"], model_body.reports("s57")[1]]
            delayed = self.apply(held, client, returned, "late57", 21570, "LateAnswer")
            older = self.apply(late, B, self.paths["Buffer", B, 1].answer, "late40", 21570, "LateAnswer")
            send = ["Start", model_flat.pack(offered[2][1])]
            started = self.apply(offered, "helper", send, "send57", 21570, "Started")
            for initial, changes in ((held, [delayed]), (late, [older]), (offered, [started]),
                                     (helper, self.delivery57(helper))):
                reads, expected = self.walk(initial)
                for later, gap in product(changes, range(1, 22)):
                    with self.subTest(phase=initial[2][0], later=later[2][:1], gap=gap):
                        moved, proof = self.walk(initial, later=later, gap=gap)
                        self.assertEqual(moved.commands, reads.commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        self.assertEqual(proof.keys(), expected.keys())
                        for key in proof.keys() - set(KEYS):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                        races += 1
        self.assertEqual(races, 18_816)

    def test_rendered_replay_and_public_result_against_the_actual_grant(self):
        # Supply the two independent reader outputs. Evaluate the
        # rendered selectors, private arguments and public reply.
        tracker, select, pattern, guard, arguments, branch = self.result_terms(57)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21548])

        checked = caught = 0
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes57(asked, client, encoding)
                prior = self.view(won, ["RouteStart57"], 21548)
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
                    expected = self.view(state, ["RouteResult57"], height)
                    self.assertEqual(expected, [*prior[:17], *self.view(state, ["RouteObservation"], height)[5:]])
                    self.assertEqual(tracker.evaluate(branch, env), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=prior[:-1])), [])
                    wrong = deepcopy(prior)
                    wrong[0][1][2] = 26
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    self.assertEqual(tracker.evaluate(branch, dict(env, choice=[*choice[:2], []])), [])
                    if state[2][0] == "Reported" and view[1][1][-1]:
                        changed = deepcopy(view)
                        changed[1][1][-1][2] = model_body.reports("s55")[encoding]
                        self.assertEqual(tracker.evaluate(select, dict(env, view=changed)), [])
                    if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteObservation"], height)[5:], expected[17:])
                        self.assertEqual(self.view(changed, ["RouteResult57"], height), [])
                        caught += 1
                    checked += 1
        self.assertEqual((checked, caught), (1024, 16))

    def test_only_runner_can_see_the_outcome_and_it_never_reopens_start(self):
        for client, pause in self.pauses56():
            heard, asked, *_ = self.after_pause56(pause, client)
            won, _, phases = self.outcomes57(asked, client)
            for state in (pause, heard, asked, won, *self.delivery57(phases[-1])):
                self.assertEqual(self.view(state, ["RouteResult57"], 21570), [])
            original = self.view(won, ["RouteStart57"], 21548)
            for state in phases:
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteResult57"], "read", 21548),
                                     ("Ignored", state, ["Quiet"], []))
                self.assertEqual(self.view(state, ["RouteResult57"], 21547), [])
                self.assertEqual(self.view(state, ["RouteStart57"], 21548), [])
                for who in (A, B):
                    self.apply(state, who, tagged(start(asked), routed.ROUTES[who]), "again", 21549, "Ignored")
                view = self.view(state, ["RouteResult57"], 21548)
                self.assertEqual(view[:17], original[:17])
                self.assertEqual((view[18], view[20]), (original[17][0], original[17][2]))
                self.assertEqual(view[17:], self.view(state, ["RouteObservation"], 21548)[5:])
                self.assertEqual(state, before)
                reads, _ = self.walk(state)
                self.assertEqual({cmd[0] for cmd in reads.commands}, {
                    "RouteResult57", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})

    def test_guard_the_peek_and_private_replay(self):
        self.check_result_guards(57, 26, 17)

    def test_bad_live_job_or_debit_and_missing_private_records(self):
        _, pause = self.examples56()
        asked = self.after_pause56(pause, B)[1]
        _, _, phases = self.outcomes57(asked, B)
        paths = [(5, p) for p in range(20, 27)] + [(5, "routes", p) for p in range(20, 27)]
        paths += [(5, "sends", p) for p in range(20, 26)] + [(9, p) for p in range(17, 23)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53, 55)]
        for state in phases:
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 25), ((4, 0), 27), ((4, 1, 0), "ask55"),
                ((4, 2, "s57"), ["Released"]), ((4, 2, "Send"), ["helper", "send55", 21448]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s55"),
                ((5, 26, 1, 0), "ask51"), ((5, "routes", 26, 6), 21526), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause52"), ((7, 1, 4, 2), 21523), ((7, 1, 5, 1), "ask55"),
                *(((5, "sends", p, 1), []) for p in range(20, 26)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertEqual(self.view(changed, ["RouteResult57"], 21548), [])
            for path in paths:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, phase=state[2][0]):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteResult57"], "read", 21548))

    def test_no_later_page_can_change_the_observed_head(self):
        _, pause = self.examples56()
        asked = self.after_pause56(pause, B)[1]
        _, _, phases = self.outcomes57(asked, B)
        for state, count in product(phases, (25, 27)):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, edit=edit)

    def test_each_timeout_stops_the_worker_and_the_tenth_request_must_fit(self):
        _, pause = self.examples56()
        asked = self.after_pause56(pause, B)[1]
        _, ref, phases = self.outcomes57(asked, B)
        for stop in range(22):
            reads = Reads(phases[-1], 21548)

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
            self.assertEqual(proof["outcome57"]["request_body"], ref.request["payload"].hex())

    def test_first_read_during_delivery_can_lose_six_input_journals(self):
        # Model comparison for the next read boundary. When Buffer 59
        # replaces the journal, an empty journal is useful for checking
        # the grant privately but supplies no evidence for an Event.
        intact = displaced = missed = 0
        surviving = []
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            _, ref, phases = self.outcomes57(asked, client)
            expected = self.view(phases[-1], ["RouteResult57"], 21570)
            if pause[7] and pause[7][2] and pause[7][2][1] == "send47":
                self.assertFalse(pause[2])
                surviving.append(client)
            for state in self.delivery57(phases[-1]):
                self.assertEqual(self.view(state, ["RouteResult57"], 21570), [])
                short = self.view(state, ["RouteSend"], 21570)
                saved, head, (trail, pending, _) = short[5:]
                self.assertEqual((saved, head[:4]), (expected[18], expected[19][:4]))
                self.assertEqual(trail, ["Unknown"] if pending else expected[20])
                facts, store, _, decisions, index, slots = state[:6]
                if head[4][0] == "OwnerConfirmed":
                    _, row, tail = facts[3][1]
                    self.assertEqual(row, state[8]["note57", "send57"])
                    facts = [*facts[:3], ["Past", tail], facts[4]]
                job = ["Started", slots[26][2][4], index[2]["Send"][1]]
                copy = [facts, store, job, decisions, index, slots, [], [] if pending else state[7], *state[8:]]
                replay = self.view(copy, ["RouteResult57"], 21570)
                self.assertEqual(replay[17:20], expected[17:20])
                if pending:
                    trails = [replay[20], replay[3], replay[7], replay[11], replay[15], replay[16][3]]
                    self.assertEqual(trails, [[]] * 6)
                    self.assertEqual(self.walk(copy, at=21570)[1]["outcome57"]["request_body"],
                                     ref.request["payload"].hex())
                    displaced += 1
                else:
                    self.assertEqual(replay, expected)
                    intact += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSend"], 21570), short)
                        self.assertEqual(self.view([*copy[:7], changed[7], *copy[8:]], ["RouteResult57"], 21570), [])
                        missed += 1
        # Two histories retain the marker at 47. Only the unbuffered
        # hold and confirmation in each history can still check it.
        self.assertCountEqual(surviving, (A, B))
        self.assertEqual((intact, displaced, missed), (256, 256, 4))

    def test_first_report_needs_page_22_and_position_26(self):
        for pause in self.examples56():
            asked = self.after_pause56(pause, B)[1]
            held = self.outcomes57(asked, B)[2][0]
            view = self.view(held, ["RouteResult57"], 21548)
            _, _, position, previous, entry = view[19][3]
            frozen = entry[1][1][2]
            self.assertEqual((position, frozen[1], frozen[2][3][1][1]), (26, ["Number", 57], 22))
            self.assertEqual(spend.first_report(RUN, "read", 21548, position, previous, entry),
                             [26, "ask57", "s57"])
            for count, page in ((25, 22), (27, 22), (26, 21), (26, 23)):
                wrong = deepcopy(entry)
                wrong[1][1][2][2][3][1][1] = page
                with self.subTest(page=page, head=count), self.assertRaisesRegex(ValueError, "report position"):
                    spend.first_report(RUN, "read", 21548, count, previous, wrong)

            # Both changes together can preserve 57 = page + position + 9.
            # The worker must also compare the read head and last checkpoint.
            def edit(command, reply):
                if command == ["RouteResult57"]:
                    record = reply["details"][1][19][3]
                    record[2] = 25
                    record[4][1][1][2][2][3][1][1] = 23

            with self.assertRaises(ValueError):
                self.walk(held, edit=edit)

    def test_worker_rejects_private_claim_mixed_seals_and_reused_writers(self):
        _, pause = self.examples56()
        asked = self.after_pause56(pause, B)[1]
        won, _, (held, late, offered, helper) = self.outcomes57(asked, B)
        private = self.view(won, ["RouteStart57"], 21548)[17][1]
        for state, path, value in (
            (held, (17,), "Unreported"), (held, (18, 1, 1), 55), (held, (19,), private),
            (held, (19, 3, 2), 25), (held, (19, 3, 3, 0), "ask53"), (held, (19, 3, 4, 3, 1, 1), True),
            (held, (19, 3, 4, 1, 1, 2, 2, 3, 1, 1), 21), (held, (19, 1), "other"),
            (late, (19, 4, 0), "resume57"), (late, (19, 4, 1), 21547), (late, (19, 4, 1), 21549),
            (late, (19, 4, 2), model_body.reports("s55")[0]), (offered, (18, 4, 2), "East1"),
            (offered, (19, 0), 21547), (offered, (19, 1), 25), (offered, (19, 2, 1, 3, 1, 3, 1), "s55"),
            (offered, (19, 4, 1, 6), "other"), (offered, (19, 4), []), (helper, (17,), "Offered"),
            (helper, (19, 4), ["Held", "send57", "hold"]), (helper, (19, 4, 1), "send55"),
            (helper, (19, 2, 1, 2, 2), 21547), (held, (20,), []), (held, (20, 1, 4, 1), "report57"),
            (late, (20, 1, 4, 1), "late57"), (offered, (20, 1, 4, 1), "note57"),
            (helper, (20, 1, 4, 1), "send57"), (helper, (20, 1, 5, 2), 21524),
            (helper, (0, 1, 0), 21547), (held, (1, 1, 2), 23), (late, (2, 2, 3, 1), "pause54"),
            (offered, (3,), []), (helper, (16, 0, 1, 2), 22), (held, (16, 2, 2), []),
            *((helper, (i, 1, 2), 26) for i in (4, 5, 8, 9, 12, 13)),
            *((held, (i,), []) for i in (7, 11, 15)),
            *((helper, (20, 1, 4, 1), name) for name in ("s40", "local56", "peek-21549", "peek-21569")),
        ):
            def edit(command, reply):
                if command == ["RouteResult57"]:
                    before = reply["details"][1]
                    for index in path:
                        before = before[index]
                    self.assertNotEqual((type(before), before), (type(value), value))
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_unchanged_requests_hide_new_writers_but_not_from_mm2(self):
        cases, controls = [], []
        history = next(self.histories51())
        args = list(self.histories55(A, history))[-1]
        for previous, client, encoding in product((A, B), (A, B), (0, 1)):
            for pause, commands, logs in self.histories57(*args, previous, encoding):
                asked = self.after_pause56(pause, client)[1]
                won, ref, (held, late, noted, helper) = self.outcomes57(asked, client, encoding)
                answer = model_body.reports("s57")[encoding]
                claim = [*start(asked)[1:], "s57"]
                report = ["ReportModel", *claim, ["NoReply"]]
                returned = ["AnswerModel", *claim, ["Wants", "open_tasks"], answer]
                send = ["Start", model_flat.pack(noted[2][1])]
                target = ["Accepted", RUN, send[1], "send57"]
                handlers, row, *_ = self.logs49(routed.ROUTES[client], ref, answer, target)
                arrivals = tuple(pair[1] for pair in logs)
                for label, state, other, key in (
                    ("Arrived", held, self.apply(won, client, report, "different", 21548, "ModelReported"), "report"),
                    ("Late", late, self.apply(held, client, returned, "different", 21548, "LateAnswer"), "late"),
                    ("Offered", noted, self.apply(won, client, returned, "different", 21548, "Note"), "note"),
                    ("Started", helper, self.apply(noted, "helper", send, "different", 21548, "Started"), "delivery"),
                ):
                    reads, proof = self.walk(state)
                    changed, rebuilt = self.walk(other)
                    for name in (*KEYS, "outcome", "outcome51", "outcome53", "outcome55", "outcome57"):
                        self.assertEqual(proof[name]["request_body"], rebuilt[name]["request_body"])
                    self.assertNotEqual(proof["outcome57"][key], rebuilt["outcome57"][key])
                    reference = commands, bool(pause[2]), ref, handlers, answer, label
                    view = reads.views[0]
                    rows, verdict = evidence(*reference, view, proof, arrivals, row)
                    cases.append((rows, verdict))
                    controls.append((evidence(*reference, changed.views[0], rebuilt, arrivals, row)[0], None))
                    controls.append(([
                        (*r[:5], "Unreported", *r[6:]) if r[0] == "Head57" else
                        (*r[:2], "Unreported", *r[3:]) if r[0] == "Rebuilt57" else r for r in rows], None))
                    for alias in ("DestinationAfter56", "DestinationAfter57", "DestinationStart57"):
                        controls.append(([(alias, *r[1:]) if r[0] == "DestinationResult57" else r for r in rows], None))
                    if label == "Offered":
                        missing = deepcopy(view)
                        missing[19][4] = []
                        controls.append((evidence(*reference, missing, proof, arrivals, row)[0], None))
                    for name in ("session", "attempt", "path", "request_deploy_id", "has_authorization"):
                        wrong = dict(row, **{name: "different"})
                        controls.append((evidence(*reference, view, proof, arrivals, wrong)[0], None))
        self.assertEqual((len(cases), len(controls)), (64, 656))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases + controls)
            self.assertEqual(counts, dict(Delivered=64, withheld=656))

    def test_buffer59_erases_the_writer_of_resume57(self):
        _, pause = self.examples56()
        for client in (A, B):
            histories = []
            for writer in ("resume57", "alternate57"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21522, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask57", 21522, "Ask")
                helper = self.outcomes57(asked, client)[2][-1]
                self.assertEqual(self.walk(helper)[1]["outcome57"]["buffer"][1][4][1], writer)
                histories.append(self.delivery57(helper))
            for index, (left, right) in enumerate(zip(*histories, strict=True)):
                if index in (0, 2):
                    self.assertNotEqual(left[7], right[7])
                    self.assertEqual(left[:7] + left[8:], right[:7] + right[8:])
                else:
                    self.assertEqual(left, right)
