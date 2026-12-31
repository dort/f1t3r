"""Lose both winning clients and audit a released NoReply with its archived successor."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_past_worker,
               model_spend_page, model_spend_route as routed, model_spend_route_history as history,
               model_spend_route_pair as paired)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN, URI
from .test_model_past_repair import issue
from .test_model_release_race import compact_size, levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_history import HistoryFixture, TaggedScript, Reads as Original
from .test_query_start import CHECKOUT


class Reads(Original):
    model = paired.MODEL


def evidence(path, result, proof):
    """The two verdicts, prepared requests and handler counts are outside the runner's view."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, details):
        start, (_, n), event, step, (repair, recipe, route), who, at = details
        return kind, str(n), event, step, start, who, route, str(at), atom(repair), recipe

    def debit(kind, budget):
        event, used, cap, key, _ = budget
        return kind, event, str(used), str(cap), *key

    first, (_, position, _, second, (link, entry)), (release, _) = result
    _, (_, _, _, _, offer, _, _), _, (response, spent) = entry
    _, (_, _, lost, _), _, ((outcome,), budget) = release[4]
    owner, _, (action, (_, n), event, ask, repair, start, report, role) = release[5]
    one, two = proof["first"], proof["second"]
    late = release[6]
    facts = [
        reservation("Saved", first), reservation("Saved", second),
        (*debit(outcome, budget), lost, atom(late) if late else "None"),
        (action, owner, str(n), event, ask, atom(repair), start, report, role),
        ("First", proof["decision"][0], one["report"][0], atom(one["late"]) if one["late"] else "None"),
        ("Link", str(position), str(release[1][0]), *link),
        (*debit("Note", spent), offer[6], atom(model_body.response_bytes(response).hex()), atom(offer[7])),
        ("Second", two["note"], atom(two["client_response"]["body"]), atom(two["value"])),
        ("Result", path.noted[2][1][6], atom(path.noted[0][3][1][1][2])),
    ]
    if late:
        facts.append(("Late", atom(late), atom(model_body.response_bytes(late[2]).hex())))
    for grant, item in ((path.one, one), (path.two, two)):
        step = grant.request["request_id"]
        counts = [sum(row["request_deploy_id"] == step for row in path.rows[route]) for route in ("East1", "West1")]
        facts.extend([
            reservation("Won", grant.details),
            ("Prepared", step, grant.route, atom(grant.request["payload"].hex())),
            ("Rebuilt", str(item["number"]), *item["key"], item["client"], item["model_route"],
             str(item["started"]), atom(proof["repair"]), atom(item["request_body"]),
             "Unknown" if item["provider"] is None else "Known"),
            ("Counts", step, *map(str, counts)),
        ])
    for route, rows in path.rows.items():
        for row in rows:
            step = row["request_deploy_id"]
            # Where the first response is missing the comparison can only name an arrival.
            answer = "None" if step == ask and not late else atom(base64.b64decode(row["response_body"]).hex())
            facts.append(("Arrival", route, step, atom(base64.b64decode(row["body"]).hex()), str(row["status"]), answer))
    label = "Late" if late else "Arrived" if path.one.answer else "Absent"
    yield facts, (label, path.one.route, path.two.route, offer[6])
    yield from broken_relay_evidence(facts)
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in fact) if fact[0] != "Counts"
           else (fact[0], fact[1], fact[3], fact[2]) for fact in facts], None


class PairTests(HistoryFixture):
    @classmethod
    def setUpClass(cls):
        cls.model = paired.MODEL
        cls.source = cls.model.install(RUN, model_clients.KEYS, preferred=A)
        script = TaggedScript(cls.source, cls.model)
        script.through_35()
        cls.seed = script.state
        if len(script.verdicts) != 14 or len(cls.seed[5]["routes"]) != 14:
            raise AssertionError("missing route prefix")

    def open(self, state, n, height):
        event = ["Event", ["Number", n], state[1][1], "query-send"]
        heard = self.apply(state, "agent", event, f"event{n}", height, "Hear")
        return self.apply(heard, "agent", ["Step"], f"ask{n}", height + 1, "Ask")

    def exchange_at(self, state, client, n, height, accept, handlers, logs):
        before = self.observe(state, client, f"before{n}", height)
        reads = Reads(state, height + 1)
        route = routed.ROUTES[client]
        if n == 37:
            session = model_spend_page.live_start(before, reads, capacity=CAPACITY, fresh=True)
        else:
            session = routed.live_start(before, reads, capacity=CAPACITY, current_route=lambda: route)
        writer = f"s{n}"
        with closing(session):
            signal = next(session)
            command = tagged(signal, route) if n == 37 else signal
            self.assertEqual(command, tagged(start(state), route))
            self.assertEqual(len(reads.commands), 14 if n == 37 else 16)
            kind, won, effect, details = issue(self.model, state, client, command, writer, height + 18)
            self.assertEqual(kind, "ModelStarted")
            receipt = model_flat.pack(dict(run=RUN, kind=kind, state=won[:3], effect=effect, details=details))
            actual = deepcopy(receipt["details"])
            self.assertEqual(actual, [writer, *command[1:], client, height + 18])
            confirmed = self.observe(won, client, f"after{n}", height + 19)
            if n == 37:
                # The earlier guarded worker knows the two-part repair and recipe only.
                receipt["details"][4] = signal[4]
                request = session.send((writer, receipt, confirmed))
            else:
                selected, request = session.send((writer, receipt, confirmed))
                self.assertEqual(selected, route)
            answer = None
            with closing(helpers.send_request(**request)) as wire:
                if accept:
                    response = model_body.response_bytes(model_body.reports(writer)[n - 37])
                    answer = session.send(helpers.finish_exchange(handlers[route], logs[route], wire, response))
        return SimpleNamespace(won=won, details=actual, request=request, answer=answer,
                               route=route, claim=[*command[1:4], command[4][:2], writer])

    def path(self, first, second, *, accept=True):
        handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        with TemporaryDirectory() as root:
            logs = {route: Path(root) / route for route in handlers}
            opened = self.open(self.seed, 37, 21000)
            one = self.exchange_at(opened, first, 37, 21007, accept, handlers, logs)
            report = ["ReportModel", *one.claim, ["NoReply"]]
            held = self.apply(one.won, first, report, "lost37", 21027, "ModelReported")
            repair = held[1][1]
            command = ["SupersedeModel", ["Number", 37], "event37", "ask37", repair, "s37", "lost37", "owner"]
            released = self.apply(held, "owner", command, "release37", 21028, "Superseded")
            wake = ["ResumeModel", "event37", "ask37", "s37", "lost37", "release37"]
            awake = self.apply(released, "agent", wake, "wake38", 21029, "Ask")
            two = self.exchange_at(awake, second, 38, 21035, True, handlers, logs)
            rows = {route: helpers.read(path) if path.exists() else [] for route, path in logs.items()}
        for route, handler in handlers.items():
            self.assertEqual(handler.served, len(rows[route]))
        self.assertEqual(sum(map(len, rows.values())), 1 + int(accept))
        noted = self.apply(two.won, second, two.answer, "note38", 21055, "Note")
        self.check_rules(SimpleNamespace(source=self.source, state=awake), two.won, two.answer, noted)
        self.apply(noted, second, two.answer, "again38", 21056, "Ignored")
        paused = self.pause(noted, 21100)
        # Leave room for all fourteen possible interruptions before Event 40.
        fresh = self.open(paused, 40, 21150)
        start40 = tagged(start(fresh), routed.ROUTES[A])
        won = self.apply(fresh, A, start40, "s40", 21157, "ModelStarted")
        scripted = ["AnswerModel", *start40[1:4], start40[4][:2], "s40",
                    ["Wants", "open_tasks"], model_body.reports("s40")[0]]
        latest = self.apply(won, A, scripted, "note40", 21158, "Note")
        closed = self.pause(latest, 21160)
        restored = self.apply(closed, "owner", ["Rollback", repair], "rollback", 21200, "Restored")
        self.assertNotEqual(restored[1][1], repair)
        self.assertEqual(restored[4][0], 17)
        self.assertEqual(restored[4][2]["Route"][0], "s40")
        return SimpleNamespace(one=one, two=two, rows=rows, held=held, noted=noted,
                               paused=paused, restored=restored)

    def late(self, path):
        client = path.one.details[5]
        state = self.apply(path.restored, client, path.one.answer, "late37", 21201, "LateAnswer")
        self.assertEqual((state[:4], state[5:]), (path.restored[:4], path.restored[5:]))
        self.assertEqual(state[4][3], path.restored[4][3])
        self.apply(state, client, path.one.answer, "again37", 21202, "Ignored")
        return state

    def test_both_winners_after_displacement_and_rollback(self):
        cases = []
        for first, second in product((A, B), repeat=2):
            missing = self.path(first, second, accept=False)
            served = self.path(first, second)
            self.assertEqual(missing.restored, served.restored)
            for path, state in ((missing, missing.restored), (served, served.restored), (served, self.late(served))):
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=paired.recover, height=21300)
                self.assertEqual((len(reads.commands), reads.commands[0]), (15, ["RoutePair", 16]))
                old = Original(state, 21300)
                earlier = history.recover(RUN, old, [], capacity=CAPACITY)
                self.assertEqual((len(old.commands), old.commands[2:]), (16, reads.commands[1:]))
                self.assertNotIn("model_route", earlier["first"])
                saved, view, records = reads.views[0]
                self.assertEqual((saved, view[3]), (path.one.details, path.two.details))
                self.assertEqual((view[0], records[0][0], records[1][0], proof["observed"]), (21300,) * 4)
                self.assertEqual(bool(proof["first"]["late"]), state is not path.restored)
                self.assertEqual(proof["decision"][0], "release37")
                self.assertEqual(proof["second"]["value"], ["Ids", ["A", "C", "D"]])
                for name, grant in (("first", path.one), ("second", path.two)):
                    item = proof[name]
                    self.assertEqual((item["model_route"], item["started"]), (grant.details[4][2], grant.details[6]))
                    self.assertEqual(item["request_body"], grant.request["payload"].hex())
                    self.assertEqual(item["request_body"], earlier[name]["request_body"])
                    self.assertIsNone(item["provider"])
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                cases.extend(evidence(path, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_pair.mm2", cases)
            self.assertEqual(counts, dict(Absent=4, Arrived=4, Late=4, withheld=1560))

    def test_one_larger_reply_and_the_same_fourteen_pages(self):
        def measure(reader, recover):
            receipts = []

            def capture(commands):
                # Align page heights and reader IDs after the saved submission.
                if len(receipts) == 1 and commands[0][1][0] != "SpendPrior":
                    reader.height += 1
                replies = reader(commands)
                receipts.append(replies[0][0])
                return replies

            recover(RUN, capture, [], capacity=CAPACITY)
            return receipts

        path = self.path(A, B)
        for state, extra in ((path.paused, 0), (path.restored, 0), (self.late(path), 404)):
            current = measure(Reads(state, 21300), paired.recover)
            original = measure(Original(state, 21300), history.recover)
            self.assertEqual([compact_size(item) for item in original[:2]], [2341, 8630 + extra])
            self.assertEqual((compact_size(current[0]), levels(current[0])), (11069 + extra, 17))
            self.assertEqual(current[1:], original[2:])

    def test_a_recorded_release_need_not_have_a_preceding_confirmed_pair(self):
        state = self.path(B, A).restored
        routes = model_flat.pack(state[5]["routes"])
        self.assertEqual(sorted(routes), list(range(1, 18)))
        answers = {}
        releases = {}
        for position in routes:
            reads = Reads(state, 21300)
            reads([("runner", ["RoutePair", position])])
            if reads.views[0]:
                first, view, (release, _) = reads.views[0]
                self.assertEqual([first, view[3]], [routes[position - 1], routes[position]])
                self.assertEqual(release[1], [position - 1, first[3], first[0]])
                answers[position] = (first[1][1], view[3][1][1])
            if state[5][position][2][0] == "ModelReport":
                # Here the harness supplies both writers independently of RoutePair.
                target = [position, *state[5][position][0]]
                reads([("runner", ["ReleaseHistory", target])])
                reads([("runner", ["SpendPrior", target])])
                recorded, prior = reads.views[1:]
                self.assertEqual((recorded[1], recorded[-1]), (target, ["Archived"]))
                if prior:
                    self.assertEqual(prior[0][1:], recorded[1:])
                releases[position] = bool(prior)
        self.assertEqual(releases, {1: False, 11: False, 13: True, 15: True})
        self.assertEqual(answers, {14: (34, 35), 16: (37, 38)})

    def test_late_arrival_and_a_later_head_during_each_page_walk(self):
        path = self.path(B, A)
        updated = self.late(path)
        for gap in range(1, 15):
            reads = Reads(path.paused, 21110)

            def advance(commands):
                if len(reads.commands) == gap:
                    reads.state = updated
                    reads.height = 21300 - gap
                return reads(commands)

            heights = []
            proof = paired.recover(RUN, advance, heights, capacity=CAPACITY)
            self.assertIs(reads.state, updated)
            self.assertLess(heights[gap - 1][2], 21150)
            self.assertGreater(heights[gap][2], 21201)
            self.assertEqual(proof["observed"], 21110)
            self.assertEqual((reads.views[0][1][2], proof["first"]["late"]), (16, []))
            for name, grant in (("first", path.one), ("second", path.two)):
                self.assertEqual(proof[name]["route_observed"], proof["observed"])
                self.assertEqual(proof[name]["request_body"], grant.request["payload"].hex())
        fresh = paired.recover(RUN, Reads(updated, 21320), [], capacity=CAPACITY)
        self.assertEqual(fresh["first"]["late"], ["late37", 21201, path.one.answer[-1]])

    def test_only_the_linked_archived_note_can_select_the_prior_route(self):
        path = self.path(A, B)

        def peek(state, pos=16, role="runner"):
            return issue(self.model, state, role, ["RoutePair", pos], "peek", 21300)

        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(path.restored, role=role), ("Ignored", path.restored, ["Quiet"], []))
        for bad in (True, 0, -1, 2**63, [], "16"):
            with self.assertRaises(ValueError):
                model_past_worker.command_term(RUN, URI, ["RoutePair", bad])
            self.assertEqual(self.model.pair(path.restored, RUN, bad, 21300), [])
        for state in (path.held, path.two.won, path.noted):
            self.assertEqual(peek(state)[3], ["peek", []])
        for position in (1, 4, 15, 17, 18):
            self.assertEqual(peek(path.restored, position)[3], ["peek", []])
        # SpendPrior cannot use a report at 3 or earlier. Even with no
        # private values available this can be decided from the index.
        sparse = deepcopy(path.restored)
        sparse[5] = {}
        for position in (1, 2, 3, 4, 18):
            self.assertEqual(peek(sparse, position)[3], ["peek", []])
        # A second NoReply with late bytes is still a hold under option C.
        report = ["ReportModel", *path.two.claim, ["NoReply"]]
        held = self.apply(path.two.won, B, report, "lost38", 21055, "ModelReported")
        late = self.apply(held, B, path.two.answer, "late38", 21056, "LateAnswer")
        self.assertEqual((late[:2], late[4][3]), (path.two.won[:2], path.two.won[4][3]))
        for state in (held, late):
            self.assertEqual(peek(state)[3], ["peek", []])
            self.apply(state, "agent", ["Step"], "retry", 21057, "Ignored")
            wake = ["ResumeModel", "event37", "ask37", "s37", "lost37", "release37"]
            self.apply(state, "agent", wake, "stale", 21058, "Ignored")
        for key, position in product(("routes", "sends", None), (15, 16)):
            changed = deepcopy(path.restored)
            del (changed[5][key] if key else changed[5])[position]
            self.assertIsNone(peek(changed))
            self.assertTrue(peek(changed, 14)[3][1])
        # Link, reporter, closure, spent unit, store and question must agree
        # before reading a possibly missing private route at position 15.
        for indices, wrong in (
            ((5, 16, 1, 1), "foreign"), ((5, 15, 2, 2), "different-report"),
            ((4, 2, "s37", 1, 2, 6), "other"), ((4, 2, "s37", 1, 1), 21030),
            ((5, 15, 3, 1, 1), 2), ((5, 16, 3, 1, 1), 1),
            ((5, 16, 2, 2), "wrong-base"), ((5, 16, 2, 3, 3), []),
        ):
            changed = deepcopy(path.restored)
            del changed[5]["routes"][15]
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(peek(changed)[3], ["peek", []])
        former = deepcopy(path.restored)
        del former[4][2]["Route"], former[5]["routes"][17]
        self.assertEqual(peek(former)[3], peek(path.restored)[3])

    def test_no_reply_is_unobserved_and_an_older_reservation_is_an_empty_reply(self):
        state = self.path(A, B).restored
        for position in (15, 16):
            damaged = deepcopy(state)
            del damaged[5]["routes"][position]
            self.assertIsNone(issue(self.model, damaged, "runner", ["RoutePair", 16], "peek", 21300))

            def timeout(commands):
                self.assertEqual(commands, [("runner", ["RoutePair", 16])])
                raise TimeoutError("unobserved")

            heights = []
            with self.assertRaises(TimeoutError):
                paired.recover(RUN, timeout, heights, capacity=CAPACITY)
            self.assertEqual(heights, [])

            # A slot containing a previous reservation can answer immediately.
            damaged[5]["routes"][position] = state[5]["routes"][14]
            reads = Reads(damaged, 21300)
            with self.assertRaisesRegex(ValueError, "missing RoutePair evidence"):
                paired.recover(RUN, reads, heights, capacity=CAPACITY)
            self.assertEqual(heights, [["peek-21300", "RoutePair", 21300]])
            self.assertEqual(reads.views, [[]])

    def test_private_record_and_returned_evidence_must_each_match(self):
        state = self.path(A, B).restored
        for indices, wrong in (
            ((0,), "other"), ((1,), ["Zero"]), ((2,), "event40"), ((3,), "ask40"),
            ((4, 0), "other"), ((4, 1), "Spaced1"), ((4, 2), "West1"), ((5,), B), ((6,), 21026),
        ):
            changed = deepcopy(state)
            replace(changed[5]["routes"][15], indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.model.pair(changed, RUN, 16, 21300), [])
                self.refuse(state, (0, *indices), wrong)
        for indices, wrong in (
            ((1, 0), 21301), ((1, 1), 17), ((1, 2), 18), ((1, 3, 4, 2), "East1"),
            ((1, 4, 0, 1), "s40"), ((1, 4, 1, 2, 2), 21301), ((2, 0, 0), 21299),
            ((2, 0, 1, 0), 13), ((2, 0, 5, 2, 6), "foreign"), ((2, 1, 0), 21301),
        ):
            with self.subTest(indices=indices):
                self.refuse(state, indices, wrong)

    def refuse(self, state, indices, wrong):
        def edit(command, reply):
            if command[0] == "RoutePair":
                replace(reply["details"][1], indices, wrong)

        reads = Reads(state, 21300, edit)
        with self.assertRaises(ValueError):
            paired.recover(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(reads.commands, [["RoutePair", 16]])

    def test_matching_edits_to_both_private_copies_need_independent_evidence(self):
        path = self.path(A, B)
        cases = []
        for pos, name in ((15, "first"), (16, "second")):
            changed = deepcopy(path.restored)
            changed[5]["routes"][pos][-1] += 1
            fields = changed[5][pos][2][1]
            if pos == 15:
                fields = fields[0]
            fields[2][-1] += 1
            reads = Reads(changed, 21300)
            proof = paired.recover(RUN, reads, [], capacity=CAPACITY)
            for key, grant in (("first", path.one), ("second", path.two)):
                self.assertEqual(proof[key]["request_body"] == grant.request["payload"].hex(), key != name)
            facts, _ = next(evidence(path, reads.views[0], proof))
            # Substitute even the prepared and received bytes. The winning
            # receipt independently fixes the original Start height.
            step = proof[name]["key"][0]
            payload, = (row[-2] for row in facts if row[0] == "Rebuilt" and row[2] == step)
            substituted = []
            for row in facts:
                if (row[0] == "Prepared" and row[1] == step) or (row[0] == "Arrival" and row[2] == step):
                    row = (*row[:3], payload, *row[4:])
                substituted.append(row)
            cases.append((substituted, None))
        if os.getenv("MORK_BIN"):
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_pair.mm2", cases),
                             dict(withheld=2))

    def test_emitted_runner_path_and_reservation_checks(self):
        for old, new in (
            ('["RoutePair", position]] => {\n              for (@actor <- role) {\n                if (actor == "runner")',
             '["RoutePair", position]] => {\n              for (@actor <- role) {\n                if (actor == "owner")'),
            ('index, position, height, *later', 'index, 16, height, *later'),
            ('if (position > 4) { routeHistory!', 'if (position > 0) { routeHistory!'),
            ('old != step and first != winner and\n                not (sent < noted)', 'true'),
            ('not (sent < noted) and not (sent > height)', 'true'),
            ('[position - 1, old, first], height, *found', '[position, old, first], height, *found'),
            ('[_, closed, _], _, ["Archived"]], _]', '[_, closed, _], _, _], _]'),
            ('input == event and repair == original.nth(1) and origin == base', 'true'),
            ('number == ["Number", (n + 1)] and not (closed > (through - 4))', 'true'),
            ('context == ["Context", original, ["Question", event, step], past]', 'true'),
            ('selected!([position - 1])', 'selected!([position])'),
            ('@saved <<- @[*routes, pair]', '@saved <- @[*routes, pair]'),
            ('saved == [first, ["Number", n], input, old,', 'saved == [first, ["Number", n], input, step,'),
            ('out!([saved, view, records])', 'out!([index.nth(2).get("Route"), view, records])'),
        ):
            with self.subTest(old=old):
                self.assertEqual(self.source.count(old), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(self.source.replace(old, new))


def replace(value, indices, wrong):
    for key in indices[:-1]:
        value = value[key]
    value[indices[-1]] = wrong
