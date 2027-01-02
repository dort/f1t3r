"""First runner read of Start 57 without earlier receipts or client files."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, mm2, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_start57 as started, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input57 import Input57Fixture, Reads as Original, input_rows
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_pause56 import evidence as pause_evidence
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = started.MODEL


def handler_rows(rows, atom, ref, handlers, arrival, *, number):
    """Bind both independent counts and any POST to the prepared request."""
    route = ref.command[4][2]
    for target, handler in handlers.items():
        status = "Received" if arrival and target == route else "Empty"
        rows.append((f"Handler{number}", target, str(handler.served), status))
    if arrival:
        headers = [arrival[k] for k in ("session", "attempt", "path", "has_authorization")]
        rows.extend([
            (f"Headers{number}", route, ref.request["request_id"],
             atom([ref.request["run"], str(ref.request["attempt"]), "/chat/completions", False])),
            (f"Arrival{number}", route, arrival["request_deploy_id"], atom(headers),
             atom(base64.b64decode(arrival["body"], validate=True).hex()), str(arrival["status"])),
        ])


def evidence(commands, buffered, ref, view, proof, logs, handlers, arrival=None):
    """Compare the original commands and independent logs with one verified recovery."""
    atom = atoms()
    *prior, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, verdict = pause_evidence(commands, buffered, "local56", 21470, prior, proof, logs, atom=atom)
    writer, _ = input_rows(rows, atom, buffered, journal, ref, [])
    previous, old = commands[2], prior[0][1][3]
    item = proof["grant"]
    rows.extend([
        ("Key55", atom([previous.step, previous.grant[0]]), atom([old[3], old[0]]), atom(proof["outcome55"]["key"])),
        ("Claim57", status, str(at), str(count), atom(link), atom(journal), str(item["head"])),
    ])
    rows.extend((name + "57", *values) for name, *values in grant_rows(ref, atom, saved, debit, frozen, item))
    route = ref.command[4][2]
    handler_rows(rows, atom, ref, handlers, arrival, number=57)
    return rows, (*verdict, writer, "Arrival" if arrival else "NoArrivalYet", route, ref.step, ref.grant[0])


class Start57Fixture(Input57Fixture):
    model = started.MODEL
    pages = Reads

    def walk(self, state, *, at=21527, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21548
            return reads(commands)

        return reads, started.recover(RUN, batch, [], capacity=capacity)

    def outcomes57(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21527, number=57, height=21522)
        claim = [*start(asked)[1:], "s57"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s57")[encoding]]
        held = self.apply(won, client, report, "report57", 21548, "ModelReported")
        late = self.apply(held, client, answer, "late57", 21548, "LateAnswer")
        noted = self.apply(won, client, answer, "note57", 21548, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send57", 21548, "Started")
        return won, ref, (held, late, noted, helper)

    def histories57(self, previous, args, logs, client, encoding):
        helper, ref, answer, target = self.helper55(previous, client, encoding)
        handlers, row, *logs55 = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        for done in self.delivery55(helper)[2:]:
            yield self.finish55(done)[1], commands, (*logs, logs55)


    def check_rendered_start(self, number, at, paused_at, pauses, advance):
        # Evaluate the emitted writes and private calls against the three
        # actual snapshots. Supply model results for nested observations.
        tracker = Trackers(self.source)
        current, prior_name, step = f"routeStart{number}", f"routePause{number - 1}", f"ask{number}"

        def locate(contract, *tokens):
            begin, = (i + 1 for i, token in enumerate(tracker.tokens)
                      if token == "contract" and tracker.tokens[i + 1] == contract)
            end = tracker.tokens.index("contract", begin)
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        def arguments(contract, name, target):
            locate(contract, name, "!", "(")
            tracker.pos += 3
            terms = []
            for _ in range(6):
                terms.append(tracker.expression(","))
                tracker.take(",")
            self.assertEqual(tracker.until((")",)), target)
            return terms

        locate("reserveModel", "archive", "!", "(", "[")
        tracker.pos += 3
        debit = tracker.expression(")")
        opening = arguments("routeGrant", "routeInput", "*replay")
        live = arguments(current, "routeGrant", "*live")
        locate(current, "match", "view", "{")
        tracker.pos += 3
        pattern = tracker.expression("=>")
        locate(current, "if", "(", "trail")
        history = tracker.action("history")
        resting = arguments(current, prior_name, "*found")
        locate(current, "match", "prior", "{")
        branch = tracker.action()

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, at])

        checked = caught = 0
        for client, pause in pauses:
            _, asked, won, *_ = advance(pause, client)
            facts, store, job, journal, index, height = snapshot(won)
            view = self.view(won, ["RouteGrant"], height)
            prior = self.view(pause, [f"RoutePause{number - 1}"], height)
            env = dict(view=view, prior=prior, facts=facts, store=store, job=job, journal=journal,
                       index=index, height=height)
            self.assertEqual([read(term, env) for term in live], snapshot(won))
            self.assertTrue(bind(pattern, view, env))

            # The new source has its own allowance. RouteGrant restores
            # the previous debit and Step marker but still sees the live
            # Route. Only the private Pause needs the earlier Route as well.
            original = snapshot(asked)
            source = job[1][1]
            self.assertNotEqual(original[4][3][0], source)
            self.assertEqual(read(debit, dict(index=original[4], details=view[0], input=source, ask=step,
                                              spent=0, summary=[])), index)
            original[4][2]["Route"] = view[0]
            self.assertEqual([read(term, dict(env, step=step, input=source, recipe=job[5]))
                              for term in opening], original)
            env["before"] = tracker.evaluate(history, env)
            self.assertEqual([read(term, env) for term in resting], snapshot(pause))
            self.assertEqual(index, snapshot(won)[4])
            expected = self.view(won, [f"RouteStart{number}"], height)
            self.assertEqual(expected, [*prior, view[:3]])
            self.assertEqual(tracker.evaluate(branch, env), expected)
            self.assertEqual(tracker.evaluate(branch, dict(env, prior=prior[:-1])), [])
            different = deepcopy(prior)
            different[0][0][0][3] = "wrong"
            self.assertEqual(tracker.evaluate(branch, dict(env, prior=different)), [])
            if prior[2][2]:
                through = paused_at + model_clients.WINDOW
                self.assertEqual(tracker.evaluate(branch, dict(env, through=through)), expected)
                self.assertEqual(tracker.evaluate(branch, dict(env, through=through - 1)), [])
            checked += 1

            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                short = self.view(won, ["RouteReservation"], height)
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertTrue(short)
                self.assertEqual(self.view(changed, ["RouteReservation"], height), short)
                self.assertEqual(self.view(changed, [f"RouteStart{number}"], height), [])
                with self.assertRaises(ValueError):
                    self.walk(changed)
                caught += 1
        return checked, caught

    def check_start_guards(self, number):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            (f'["RouteStart{number}"]]', (
                ('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            (f"contract routeStart{number}(", (
                ("routeGrant!(", "routeReservation!("), ("journal, index, height", "journal, index, 0"),
                ("index.nth(2).contains(saved.nth(0))", "false"), ("[], journal.nth(1)", "[], []"),
                ("slice(0, 4)", "slice(0, 5)"), (f"routePause{number - 1}!(", f"routePause{number - 3}!("),
                ("store, before.nth(0)", "[], before.nth(0)"), ("before.nth(0)", "[]"),
                ("[seal, _, [_, _, events], _", "[seal, _, [_, _, events]"), ("before.nth(1)", "[]"),
                ('.set("Route", old)', ""),
                ("old), spent", "old), index.nth(3)"), ("seal != view.nth(3)", "false"),
                ("through - 4", "height"), ("prior ++", "[] ++"), ("view.nth(1), trail", "view.nth(1), []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)


class Start57Tests(Start57Fixture):
    def test_first_grant_survives_every_gap_through_outcome_26(self):
        races = 0
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            won, _, phases = self.outcomes57(asked, client)
            reads, expected = self.walk(won)
            for phase, later in enumerate(phases):
                self.assertEqual(later[4][0], 26)
                self.assertEqual(self.view(later, ["RouteStart57"], 21548), [])
                for gap in range(1, 22):
                    with self.subTest(client=client, queued=bool(pause[2]), phase=phase, gap=gap):
                        moved, proof = self.walk(won, later=later, gap=gap)
                        commands = deepcopy(reads.commands)
                        if gap < 3:
                            commands[3][2] = 26
                        self.assertEqual(moved.commands, commands)
                        self.assertEqual(moved.views[0], reads.views[0])
                        self.assertEqual(proof.keys(), expected.keys())
                        for key in proof.keys() - set(KEYS):
                            self.assertEqual(proof[key], expected[key])
                        for key in KEYS:
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                        races += 1
        self.assertEqual(races, 10_752)

    def test_batched_mm2_rules_keep_each_view_separate(self):
        # compare_projections runs each distinct list of facts once.
        # A rule that joins two views or copies a view ID into the
        # result could make the verdict depend on the batch layout.
        def variables(term):
            if isinstance(term, str):
                return {term} if term.startswith("$") else set()
            return set().union(*(variables(part) for part in term))

        root = Path(__file__).resolve().parents[1] / "experiments" / "gslt"
        for name in ("first_witness.mm2", "model_spend_route_winner.mm2"):
            rules = mm2.expressions((root / name).read_text())
            self.assertTrue(rules)
            for kind, priority, premises, conclusions in rules:
                with self.subTest(file=name, rule=priority):
                    self.assertEqual((kind, premises[0], conclusions[0]), ("exec", ",", ","))
                    self.assertLessEqual(variables(conclusions), variables(premises))
                    for fact in premises[1:] + conclusions[1:]:
                        self.assertEqual(fact[1], "$v")
                        self.assertNotIn("$v", variables(fact[2:]))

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
            client53, client55, self.compare_grants, lambda v: (*v[:4], v[-5], v[-4]))
        combinations = product(*[("Delivered", "NoArrival")] * 4, ("event57", "resume57"), ("Arrival", "NoArrivalYet"))
        self.assertEqual(outcomes, dict.fromkeys(combinations, 1536))
        self.assertEqual(layouts, 28)
        # One omission or field change at a time, ten damaged log sets
        # per layout and four route, count or POST changes per grant.
        self.assertEqual(withheld, 23_304 + 10 * layouts + 4 * 3072)

    def compare_grants(self, previous, args, logs, client, encoding, seen):
        for pause, commands, cuts in self.histories57(previous, args, logs, client, encoding):
            for who in (A, B):
                yield from self.compare_grant(pause, commands, cuts, who, seen)

    def compare_grant(self, pause, commands, logs, client, seen):
        script, first, *_, second, _ = commands[0][0][0]
        buffered = bool(pause[2])
        asked = self.after_pause56(pause, client)[1]
        won, ref = self.reference_grant(asked, client, 21527, number=57, height=21522)
        reads, proof = self.walk(won)
        view = reads.views[0]
        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteStart57"], 22))
        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 25, [20, "ask45", "s45"]])
        self.assertEqual(view[:17], self.view(pause, ["RoutePause56"], 21527))
        self.assertEqual(view[17], self.view(won, ["RouteGrant"], 21527)[:3])
        self.assertEqual((view[17][0], view[17][1][5]), (ref.grant, ref.live))
        self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56",
                                      "outcome", "outcome51", "outcome53", "outcome55", "grant"})
        self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
        for key, original in (("outcome", first), ("outcome51", second), ("outcome53", commands[0][3]),
                              ("outcome55", commands[2]), ("grant", ref)):
            item = proof[key]
            self.assertEqual(item["request_body"], original.request["payload"].hex())
            self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            self.assertNotIn("pending_input", item)
        route = routed.ROUTES[client]
        grant = proof["grant"]
        self.assertEqual((grant["head"], grant["number"], grant["status"], grant["cap"]), (25, 57, "Unreported", 2))
        self.assertEqual((grant["buffer"], grant["model_route"], grant["context"]),
                         (won[7] if buffered else [], route, ref.full))
        self.assertTrue({"command", "relay", "offer", "report", "client_response"}.isdisjoint(grant))

        handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        full = tuple(pair[1] for pair in logs)
        empty = tuple(pair[0] for pair in logs)
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            for arrival in (False, True):
                row = None
                if arrival:
                    path = Path(root) / route
                    response = model_body.response_bytes(model_body.reports("s57")[0])
                    self.assertEqual(helpers.finish_exchange(handlers[route], path, wire, response), (200, response))
                    row, = helpers.read(path)
                    self.assertTrue(query_start_worker.matches_bytes([row], ref.request, response, status=200))
                    self.assertEqual(self.walk(won)[1], proof)

                def make(cuts):
                    return evidence(commands, buffered, ref, view, proof, cuts, handlers, row)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows), client
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=started.recover, height=21527)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                yield from self.four_logs(make, complete, full, empty, destination="DestinationStart57",
                                          challenge=challenge)
                # Swap the entire new route, including handler counts.
                swap = {"East1": "West1", "West1": "East1"}
                yield [tuple(swap.get(x, x) for x in r) if r[0].endswith("57") else r for r in rows], None
            older = dict(row, body=commands[5]["body"])
            yield evidence(commands, buffered, ref, view, proof, full, handlers, older)[0], None
            yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler57", route) else r for r in rows], None

    def test_rendered_debit_open_question_and_private_pause(self):
        counts = self.check_rendered_start(57, 21527, 21500, self.pauses56(), self.after_pause56)
        self.assertEqual(counts, (128, 2))

    def test_first_read_of_outcome_26_needs_the_six_seals(self):
        # Exercise the next private boundary without exposing a public
        # outcome reader. The stored outcome must replace Unreported.
        def prior(*args):
            view = self.model.route_winner(*args, pause_number=56)
            return [*view[17], view[:17]] if view else view

        def project(state):
            result = self.model.route_result(state, RUN, 21548, "other", A, winner=prior)
            return model_flat.pack(result)

        caught = 0
        for client, pause in self.pauses56():
            asked = self.after_pause56(pause, client)[1]
            won, _, phases = self.outcomes57(asked, client)
            expected = self.view(won, ["RouteStart57"], 21548)
            for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                short = self.view(state, ["RouteObservation"], 21548)
                phase, saved, outcome, trail, archive = project(state)
                self.assertEqual((phase, saved, trail), (label, expected[17][0], expected[17][2]))
                self.assertEqual([phase, saved, outcome, trail], short[5:])
                self.assertEqual(archive, expected[:17])
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    self.assertEqual(self.view(changed, ["RouteObservation"], 21548), short)
                    self.assertEqual(project(changed), [])
                    caught += 1
        self.assertEqual(caught, 8)

    def test_ten_bodies_identify_the_start_but_not_the_resume(self):
        cases = []
        for previous, client in product((A, B), repeat=2):
            args = list(self.histories55(A, next(self.histories51())))[-1]
            pause, commands, logs = list(self.histories57(*args, previous, 0))[-1]
            self.assertTrue(commands[1] and pause[2])
            heard, asked = self.after_pause56(pause, client)[:2]
            won, ref = self.reference_grant(asked, client, 21527, number=57, height=21522)
            reads, proof = self.walk(won, at=21528)
            self.assertEqual(proof["outcome55"]["buffer"], ["Unknown"])
            self.assertEqual(proof["grant"]["buffer"][1][4], ["Hear", "resume57", 21522])
            handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
            controls = []
            # These are substitutions in evidence. A genuine writer
            # cannot reuse the ID of a deploy displaced by Buffer 57.
            for field, value in ((1, "resume55"), (1, "local54"), (1, "other57"), (2, 21521)):
                changed = deepcopy(won)
                changed[7][1][4][field] = value
                moved, other = self.walk(changed, at=21528)
                self.assertNotEqual(other["grant"]["buffer"], proof["grant"]["buffer"])
                self.assertEqual(dict(other["grant"], buffer=proof["grant"]["buffer"]), proof["grant"])
                self.assertEqual(dict(other, grant=proof["grant"]), proof)
                controls.append((moved.views[0], other))
            step = self.apply(heard, "agent", ["Step"], "other57", 21522, "Ask")
            peer = B if client == A else A
            for question, who, writer, when in (
                (step, client, "s57", 21527), (asked, client, "other57", 21527),
                (asked, peer, "s57", 21527), (asked, client, "s57", 21528),
            ):
                command = tagged(start(question), routed.ROUTES[who])
                alternate = self.apply(question, who, command, writer, when, "ModelStarted")
                moved, other = self.walk(alternate, at=21528)
                self.assertNotEqual(other["grant"]["request_body"], proof["grant"]["request_body"])
                self.assertEqual(dict(other, grant=proof["grant"]), proof)
                controls.append((moved.views[0], other))
            for log in logs[3]:
                cuts = (*[pair[1] for pair in logs[:3]], log)
                rows, verdict = evidence(commands, True, ref, reads.views[0], proof, cuts, handlers)
                cases.append((rows, verdict))
                for view, rebuilt in controls:
                    cases.append((evidence(commands, True, ref, view, rebuilt, cuts, handlers)[0], None))
                for alias in ("DestinationAfter56", "DestinationAfter57"):
                    cases.append(([(alias, *r[1:]) if r[0] == "DestinationStart57" else r for r in rows], None))
        self.assertEqual(len(cases), 88)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=4, NoArrival=4, withheld=80))

    def test_runner_only_before_the_outcome_and_no_second_start(self):
        for client, pause in self.pauses56():
            heard, asked, won, held, noted = self.after_pause56(pause, client)
            before = deepcopy(won)
            for other in (pause, heard, asked, held, noted):
                self.assertEqual(self.view(other, ["RouteStart57"], 21527), [])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, role, ["RouteStart57"], "read", 21527),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteStart57"], 21526), [])
            self.assertEqual(self.view(won, ["RouteInput57"], 21527), [])
            for who in (A, B):
                self.apply(won, who, tagged(start(asked), routed.ROUTES[who]), "again", 21528, "Ignored")
            reads, _ = self.walk(won)
            self.assertEqual({cmd[0] for cmd in reads.commands}, {
                "RouteStart57", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            self.assertEqual(won, before)

    def test_every_read_and_the_tenth_request_must_fit(self):
        for pause in self.examples56():
            asked = self.after_pause56(pause, B)[1]
            won, ref = self.reference_grant(asked, B, 21527, number=57, height=21522)
            size = len(ref.request["payload"])
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(won, capacity=limit)
            depths = []
            _, proof = self.walk(won, edit=lambda _, reply: depths.append(levels(reply)), capacity=size)
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["grant"]["request_body"], ref.request["payload"].hex())
            self.assertLess(len(bytes.fromhex(proof["outcome55"]["request_body"])), size)
        for stop in range(22):
            reads = Reads(won, 21527)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                started.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_history_cannot_regress_or_jump_beyond_26(self):
        _, queued = self.examples56()
        _, _, won, held, noted = self.after_pause56(queued, B)
        for later in (held, noted):
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                for count in (24 if name == "RouteHistory" else 25, 27):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(won, later=later, edit=edit)

    def test_missing_private_records_and_changes_to_the_live_grant(self):
        paths = [(5, p) for p in range(20, 26)] + [(5, "routes", p) for p in range(20, 26)]
        paths += [(5, "sends", p) for p in range(20, 25)] + [(9, p) for p in range(17, 23)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53, 55)]
        for pause in self.examples56():
            _, asked, won, *_ = self.after_pause56(pause, B)
            for path in paths:
                missing = deepcopy(won)
                data = missing
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteStart57"], "read", 21527))

            # Replaying the earlier Route and debit must never repair a
            # mismatch between the live assignment, index and first debit.
            for path, value in (
                ((2, 4, 1), "s55"), ((4, 1), ["ask53", "s53"]), ((4, 2, "s57"), ["Released"]),
                ((4, 2, "Route"), asked[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), asked[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "s55"), ((6,), asked[6]),
                ((5, "routes", 25, 0), "s57"), ((7, 1, 3, 1), "pause52"), ((7, 1, 5, 1), "ask53"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, queued=bool(pause[2])):
                    self.assertEqual(self.view(changed, ["RouteStart57"], 21527), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21526
            self.assertEqual(self.view(early, ["RouteStart57"], 21527), [])

    def test_same_height_allowed_but_ask_before_pause_refused(self):
        direct, _ = self.examples56()
        heard = self.apply(direct, "agent", ["Event", ["Number", 57], direct[1][1], "query-send"],
                           "event57", 21500, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask57", 21500, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s57", 21500, "ModelStarted")
        self.assertEqual(self.walk(won, at=21500)[1]["grant"]["started"], 21500)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21500))
        self.assertEqual(self.view(early, ["RouteStart57"], 21500), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteStart57"])
            reply["details"][1][17][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21500, edit=edit)

    def test_worker_rejects_mixed_seals_grants_and_writers(self):
        _, queued = self.examples56()
        won = self.after_pause56(queued, B)[2]
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (16, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for path, value in (
            ((0, 1, 0), 21526), ((0, 1, 2), 26), ((16, 0, 1, 2), 22),
            *(((i, 1, 2), 24 - i // 4) for i in (1, 4, 5, 8, 9, 12, 13)),
            *(((i, 0, 0, 3), "other") for i in (1, 5, 9, 13)),
            *((path, []) for path in lost),
            ((2, 1, 1, 1), "event57"), ((2, 2, 1, 2), 21528), ((2, 2, 3, 1), "pause54"),
            ((17, 0, 1, 1), 55), ((17, 0, 2), "event57"), ((17, 0, 4, 2), "East1"), ((17, 0, 6), 21526),
            ((17, 1, 1), 21526), ((17, 1, 2), 26), ((17, 1, 3, 1), "s53"), ((17, 1, 4, 1), True),
            ((17, 1, 4, 2), 3), ((17, 1, 4, 3, 0), "ask55"), ((17, 1, 4, 4), ["prior"]),
            ((17, 1, 5, 0, 2), []), ((17, 1, 5, 0, 2, 0), A), ((17, 1, 5, 0, 1), 21527),
            ((17, 1, 5, 2, 1, 1), 55), ((17, 1, 5, 2, 2, 3, 1, 1), 21),
            ((17, 1, 5, 2, 2, 3, 1, 3), "pause54"), ((17, 1, 5, 2, 2, 2, 1), "resume57"),
            ((17, 2), []), ((17, 2, 0, 0), "held53"), *(((17, 2, 1, i, 1), "other") for i in range(4)),
            ((17, 2, 1, 3, 2), 21501), ((17, 2, 1, 4, 2), True), ((17, 2, 1, 4, 2), 21523),
            ((17, 2, 1, 5, 1), "ask55"), ((17, 2, 1, 5, 2), 21521),
            *(((17, 2, 1, 4, 1), name) for name in ("", "s57", "local56", "input57", "send47", "peek-21548")),
        ):
            def edit(command, reply):
                if command == ["RouteStart57"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner55", "resume57", "peek-21528"):
            def collide(command, reply):
                if command == ["RouteStart57"]:
                    saved, claim, _ = reply["details"][1][17]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_guard_the_single_peek_and_private_index(self):
        self.check_start_guards(57)
