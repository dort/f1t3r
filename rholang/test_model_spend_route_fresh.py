"""Take fresh or buffered input alone after three owner releases on the second MM2 repair."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_encoding_worker, model_flat,
               model_spend_page, model_spend_route as routed, model_spend_route_fresh as fresh,
               query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_history import HistoryFixture, TaggedScript, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = fresh.MODEL


def replay_client(run, batch, heights, *, before, grant, route):
    """Replay only the verified reads and win in an empty client directory. Stop before the wire."""
    with closing(fresh.live_start(before, batch, capacity=CAPACITY, current_route=lambda: route)) as live:
        command = next(live)
        destination, request = live.send(grant)
    return [command, destination, dict(request, payload=request["payload"].hex())]


class Prefix(TaggedScript):
    def __init__(self, source, model):
        super().__init__(source, model)
        self.decisions = {}

    def issue(self, actor, signal, expected):
        reply, writer = super().issue(actor, signal, expected)
        if expected == "Superseded":
            self.decisions[len(self.verdicts)] = [writer, self.heights[-1][2], deepcopy(signal)]
        return reply, writer


class FreshFixture(HistoryFixture):
    model = fresh.MODEL

    @classmethod
    def setUpClass(cls):
        cls.source = cls.model.install(RUN, model_clients.KEYS, preferred=A)
        script = Prefix(cls.source, cls.model)
        script.through_35()
        script.ask()
        script.release()
        live, refs, _ = script.grant()
        with closing(live):
            answer = live.send((200, model_body.response_bytes(model_body.reports(refs[-1])[0])))
        noted, _ = script.issue(A, answer, "Note")
        cls.offer = noted["state"][2][1]
        _, cls.send = script.issue("helper", ["Start", cls.offer], "Started")
        _, cls.hold = script.issue("owner", ["Unknown", cls.offer, cls.send], "Held")
        cls.prefix = script
        cls.opened = {mode: cls().open_input(mode) for mode in ("Event", "Buffer")}

    def open_input(self, mode):
        state = self.prefix.state
        event = ["Event", ["Number", 40], state[1][1], "query-send"]
        command = event
        if mode == "Buffer":
            state = self.apply(state, "agent", ["Buffer", self.hold, "query-send"], "input40", 21000, "Buffered")
            command = ["Resume", [self.hold, "input40", "query-send"]]
        confirm = ["Confirm", self.hold, [["Accepted", RUN, self.offer, self.send]]]
        state = self.apply(state, "owner", confirm, "confirm38", 21001, "Recorded")
        state = self.apply(state, "agent", ["Step"], "local39", 21002, "Ask")
        state = self.apply(state, "helper", ["Answer", ["Number", 39], ["Rests"]], "pause39", 21003, "Pause")
        if mode == "Buffer":
            self.apply(state, "agent", event, "competing", 21004, "Ignored")
        source = "event40" if mode == "Event" else "input40"
        heard = self.apply(state, "agent", command, source if mode == "Event" else "resume40", 21005, "Hear")
        self.apply(heard, "agent", command, "again", 21006, "Ignored")
        opened = self.apply(heard, "agent", ["Step"], "ask40", 21007, "Ask")
        self.assertEqual(opened[2][1], ["Question", source, "ask40"])
        self.assertEqual(opened[4], state[4])
        return opened

    def session(self, state, client, reads, current=None):
        before = self.observe(state, client, "read40", 21012)
        return fresh.live_start(before, reads, capacity=CAPACITY,
                                current_route=current or (lambda: routed.ROUTES[client]))

    def win(self, state, client, command):
        kind, won, effect, details = issue(self.model, state, client, command, "s40", 21030)
        self.assertEqual((kind, won[4][3]), ("ModelStarted", [command[2], 1, 2, ["ask40", "s40"], []]))
        receipt = model_flat.pack(dict(run=RUN, kind=kind, state=won[:3], effect=effect, details=details))
        return won, ("s40", receipt, self.observe(won, client, "after40", 21031))

    def answer40(self, mode, client, style, *, pages=Reads):
        state = self.opened[mode]
        reads = pages(state, 21013)
        handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
        with closing(self.session(state, client, reads)) as live:
            command = next(live)
            self.assertEqual(command, tagged(start(state), routed.ROUTES[client]))
            self.assertEqual([cmd[0] for cmd in reads.commands], ["RouteFresh"] + 14 * ["SpendPage"])
            self.assertEqual([pair[1][0] for pair in reads.views[0][2:]], [15, 13])
            won, grant = self.win(state, client, command)
            route, request = live.send(grant)
            self.assertEqual(route, routed.ROUTES[client])
            # Independently expand the Pause writes without any recovery reads.
            fields, _, wait = grant[2]["receipt"]["details"][2]
            warm = deepcopy(wait[2])
            while warm[3][-1][0] == "Checkpoint":
                cursor, chunk = model_flat.pack(state[-1][warm[3][-1][1]])
                self.assertEqual(cursor, warm[3][-1])
                warm[3][-1:] = chunk
            expected = linked([*wait[:2], warm])
            self.assertEqual(request, model_encoding_worker.reconstruct(RUN, expected, fields[:3], fields[3]))
            with TemporaryDirectory() as directory, closing(helpers.send_request(**request)) as wire:
                log = Path(directory) / route
                body = model_body.response_bytes(model_body.reports("s40")[style])
                answer = live.send(helpers.finish_exchange(handlers[route], log, wire, body))
                row, = helpers.read(log)
                self.assertTrue(query_start_worker.matches_bytes([row], request, body, status=200))
        data = dict(before=self.observe(state, client, "read40", 21012), grant=grant, route=route)
        _, replay = fresh_recovery(state, data, pages=pages, recover=replay_client, height=21013)
        self.assertEqual(replay, [command, route, dict(request, payload=request["payload"].hex())])
        counts = [handlers[name].served for name in ("East1", "West1")]
        self.assertEqual(counts, [1, 0] if client == A else [0, 1])
        self.apply(won, client, command, "retry", 21032, "Ignored")
        noted = self.apply(won, client, answer, "note40", 21033, "Note")
        self.check_rules(SimpleNamespace(source=self.source, state=state), won, answer, noted)
        self.apply(noted, client, answer, "again40", 21034, "Ignored")
        return SimpleNamespace(command=command, receipt=grant[1], view=reads.views[0], request=request, route=route,
                               counts=counts, row=row, body=body, warm=warm, won=won, answer=answer, noted=noted)


class FreshTests(FreshFixture):
    def finish(self, mode, client, style):
        path = self.answer40(mode, client, style)
        paused = self.pause(path.noted, 21100)
        path.restored = self.apply(paused, "owner", ["Rollback", paused[1][1]], "rollback", 21200, "Restored")
        self.assertNotEqual(path.restored[1][1], self.opened[mode][1][1])
        return path

    def test_each_survivor_wins_alone_and_the_archive_rebuilds_the_actual_exchange(self):
        cases = []
        for mode, client, style in product(self.opened, (A, B), (0, 1)):
            path = self.finish(mode, client, style)
            reads, proof = fresh_recovery(path.restored, dict(capacity=CAPACITY), pages=Reads,
                                          recover=fresh.recover, height=21300)
            self.assertEqual((len(reads.commands), reads.commands[0]), (18, ["RouteHistory", 17]))
            self.assertEqual(reads.views[0][3], path.receipt["details"])
            self.assertEqual((proof["model_route"], proof["context"], proof["request_body"]),
                             (path.route, path.warm, path.request["payload"].hex()))
            self.assertEqual(proof["client_response"], dict(status=200, body=path.body.hex()))
            self.assertEqual((proof["provider"], proof["destination"], proof["value"]),
                             (None, "Unknown", ["Ids", ["A", "C", "D"]]))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof))
            cases.extend(evidence(mode, client, self.prefix, path, reads.views, proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_fresh.mm2", cases)
            self.assertEqual(counts, dict(Recovered=8, withheld=824))

    def test_winner_before_each_read_and_after_the_last_guard(self):
        for mode, (client, peer) in product(self.opened, ((A, B), (B, A))):
            state = self.opened[mode]
            rival = tagged(start(state), routed.ROUTES[peer])
            pin = [*rival[1:4], rival[4][:2]]
            for gap in range(16):
                reads = Reads(state, 21013)
                won = self.apply(state, peer, rival, "rival", 21013 + gap, "ModelStarted")

                def advance(commands):
                    if len(reads.commands) == gap:
                        reads.state = won
                    return reads(commands)

                session = self.session(state, client, advance)
                with self.subTest(mode=mode, client=client, gap=gap), closing(session) as live:
                    if gap < 15:
                        error = model_spend_page.EmptyPage if gap else ValueError
                        with self.assertRaises(error):
                            next(live)
                        self.assertEqual((len(reads.commands), reads.views[-1]), (gap + 1, []))
                    else:
                        command = next(live)
                        self.assertEqual(len(reads.commands), 15)
                        kind, same, effect, details = issue(self.model, won, client, command, "lost", 21030)
                        self.assertEqual((kind, same, effect, details), ("Ignored", won, ["Quiet"], []))
                        receipt = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3],
                                                       effect=effect, details=details))
                        with self.assertRaises(ValueError):
                            live.send(("lost", receipt, self.observe(won, client, "after", 21031)))
                    self.assertEqual(reads.commands[0], ["RouteFresh"])
                    for page in reads.commands[1:]:
                        self.assertEqual(page[:2], ["SpendPage", pin])
                    self.assertEqual(won[4][3][3], ["ask40", "rival"])

    def test_own_route_and_original_win_are_required_after_the_page_walk(self):
        state = self.opened["Buffer"]
        for client, peer in ((A, B), (B, A)):
            route, other = routed.ROUTES[client], routed.ROUTES[peer]
            for fault in ("configuration", "receipt", "writer", "confirmation"):
                current = Mock(side_effect=[route, route, other if fault == "configuration" else route])
                with self.subTest(client=client, fault=fault), closing(
                        self.session(state, client, Reads(state, 21013), current)) as live:
                    command = next(live)
                    self.apply(state, client, tagged(start(state), other), "wrong", 21029, "Ignored")
                    won, (writer, receipt, after) = self.win(state, client, command)
                    if fault == "receipt":
                        receipt["details"][4][2] = other
                    if fault == "confirmation":
                        after = self.observe(state, client, "stale", 21032)
                    with self.assertRaises(ValueError):
                        live.send(("lost" if fault == "writer" else writer, receipt, after))
                    self.apply(won, peer, tagged(start(state), other), "peer", 21033, "Ignored")

    def test_joint_peek_waits_for_private_writes_only_while_the_ask_is_open(self):
        state = self.opened["Event"]

        def peek(snapshot, role="runner"):
            return issue(self.model, snapshot, role, ["RouteFresh"], "read", 21013)

        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(state, role), ("Ignored", state, ["Quiet"], []))
        self.assertEqual(peek(self.prefix.state)[3], ["read", []])
        view = model_flat.pack(peek(state)[3][1])
        keys = [(pair[7][4][6], pair[7][8][1]) for pair in view[2:]]
        for record, key in [(9, 14), (5, 16), (5, 15), (5, 14), (5, 13), (8, keys[0]), (8, keys[1])]:
            changed = deepcopy(state)
            del changed[record][key]
            with self.subTest(record=record, key=key):
                self.assertIsNone(peek(changed))
                won = self.apply(changed, A, tagged(start(state), "East1"), "s40", 21012, "ModelStarted")
                self.assertEqual(peek(won)[3], ["read", []])

    def test_two_releases_and_both_confirmations_are_checked_against_their_own_pages(self):
        state = self.opened["Buffer"]
        for indices, wrong in (
            ((0, 2, 2, 2, 1), "resume40"), ((1, 0, 1), 13), ((1, 1, 2, 2), ["Ids", []]),
            ((2, 0), 21012), ((2, 1, 0), 14), ((2, 3, 1), "different"), ((2, 5, 2, 6), "report"),
            ((2, 7, 9, 3), "different"), ((3, 0), 21014), ((3, 2), 15), ((3, 5, 2, 6), "report"),
            ((3, 7, 3, 1), 1), ((3, 7, 9, 3), "different"), ((3, 7, 5), ["other"]),
        ):
            def edit(command, reply):
                if command == ["RouteFresh"]:
                    replace(reply["details"][1], indices, wrong)

            reads = Reads(state, 21013, edit)
            with self.subTest(indices=indices), self.assertRaises(ValueError):
                next(self.session(state, B, reads))
            self.assertLessEqual(len(reads.commands), 2)

    def test_only_a_new_late_answer_can_change_between_the_two_release_reads(self):
        path = self.finish("Buffer", B, 0)
        writer, n, event, ask, version, role, _ = self.prefix.verdicts[14]
        answer = ["AnswerModel", n, event, ask, version[:2], writer,
                  ["Wants", "open_tasks"], model_body.reports(writer)[0]]
        late = self.apply(path.restored, role, answer, "late37", 21301, "LateAnswer")

        def recover(first, second):
            reads = Reads(first, 21300)

            def change(commands):
                if len(reads.commands) == 2:
                    reads.state = second
                return reads(commands)

            return fresh.recover(RUN, change, [], capacity=CAPACITY)

        original = recover(path.restored, path.restored)
        self.assertEqual(recover(path.restored, late), original)
        self.assertEqual(recover(late, late), original)
        with self.assertRaisesRegex(ValueError, "changed late answer"):
            recover(late, path.restored)
        wrong = deepcopy(late)
        wrong[4][2][writer][1][0] = "unrelated"
        with self.assertRaises(ValueError):
            recover(path.restored, wrong)

    def test_the_same_substitution_in_both_walks_needs_the_independent_decision(self):
        path = self.finish("Event", B, 1)
        cases = []
        for position in (13, 15):
            opened, restored = deepcopy((self.opened["Event"], path.restored))
            start_id = self.prefix.verdicts[position - 1][0]
            for snapshot in (opened, restored):
                snapshot[4][2][start_id][1][0] = "replacement"
            live = Reads(opened, 21013)
            with closing(self.session(opened, B, live)) as session:
                self.assertEqual(next(session), path.command)
            cold = Reads(restored, 21300)
            proof = fresh.recover(RUN, cold, [], capacity=CAPACITY)
            self.assertEqual(proof["request_body"], path.request["payload"].hex())
            path.view = live.views[0]
            facts, _ = next(evidence("Event", B, self.prefix, path, cold.views, proof))
            cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_fresh.mm2", cases),
                             dict(withheld=2))

    def test_emitted_joint_peek_and_directions(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteFresh"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteFresh"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteFresh"]]', 'index, height, *result', 'index, 0, *result'),
            ('["RouteFresh"]]', '*actual.toString(), record', '*actual.toString(), []'),
            ("contract routeFresh(", 'spendPast!(facts, store, job', 'spendPast!(facts, store, []'),
            ("contract routeFresh(", '["Archived" ...answer]', '_'),
            ("contract spendPrior(", 'position - 1, step, start', 'position, start, step'),
            ("contract routeFresh(", 'position > 3 and not (lost < called)', 'true'),
            ("contract routeFresh(", 'position - 1, step, start', 'position, start, step'),
            ("contract routeFresh(", 'old == (position - 2)', 'old == position'),
            ("contract routeFresh(", 'key == [step, start]', 'true'),
            ("contract routeFresh(", 'out!(view ++ [pair])', 'out!(view)'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(changed)


def evidence(mode, client, prefix, path, views, proof):
    """Only the comparison has the original decisions, Start receipt and two handler counts."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def pairs(kind, last, earlier):
        return (kind, str(last[1][0]), atom(last[5]), atom(last[3]),
                str(earlier[1][0]), atom(earlier[5]), atom(earlier[7][3][3]))

    def reservation(kind, fields):
        win, (_, number), event, step, (repair, recipe, route), role, at = fields
        return kind, str(number), event, step, atom(repair), recipe, role, route, win, str(at)

    (_, _, _, recipe), _, (_, (_, n), (_, store, (_, source, ask), _)) = path.view[0]
    action, (_, number), event, step, (repair, spelling, target) = path.command
    _, _, _, saved, (_, (_, note, _, (body, debit))) = views[0]
    user, spent, limit, key, _ = debit
    row = path.row
    previous = prefix.verdicts[13]
    facts = [
        ("Input", mode, "event40" if mode == "Event" else "input40"),
        ("Owner", "15", atom(prefix.decisions[15])),
        ("Owner", "13", atom(prefix.decisions[13])),
        ("Grant", "14", atom([previous[3], previous[0]])),
        pairs("OpenPairs", *path.view[2:]),
        pairs("PastPairs", views[1], views[2][1]),
        ("Ask", str(n), source, ask, atom(store[1]), recipe),
        (action, str(number), event, step, atom(repair), spelling, client, target),
        reservation("Won", path.receipt["details"]),
        reservation("Saved", saved),
        ("Rebuilt", str(proof["number"]), proof["event"], *proof["key"], str(proof["started"]),
         atom(proof["repair"]), proof["client"], proof["model_route"], atom(proof["request_body"]),
         "Unknown" if proof["provider"] is None else "Known"),
        ("Prepared", path.request["request_id"], path.route, atom(path.request["payload"].hex())),
        ("Handlers", *map(str, path.counts)),
        ("Arrival", path.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
         str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
        ("Note", user, str(spent), str(limit), *key, note[4][6], atom(note[4][-1]),
         atom(model_body.response_bytes(body).hex())),
        ("Result", path.noted[2][1][6], atom(path.noted[0][3][1][1][2])),
        ("RecoveredNote", proof["note"], atom(proof["value"]), atom(proof["client_response"]["body"]),
         proof["destination"]),
    ]
    yield facts, ("Recovered", event, path.route, proof["note"])
    yield from broken_relay_evidence(facts)
    # Agreement across both walks cannot substitute for the actual winning writers at 14.
    yield [(*fact[:3], "other", *fact[4:6], "other") if fact[0] in ("OpenPairs", "PastPairs")
           else fact for fact in facts], None
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in fact) if fact[0] != "Handlers"
           else ("Handlers", fact[2], fact[1]) for fact in facts], None
