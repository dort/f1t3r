"""Recover delivery at 55 before any other peek, with and without Buffer 57."""
from collections import Counter
from copy import deepcopy
from itertools import combinations, product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_send55 as send
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_result55 import Reads as Original, Result55Fixture, evidence as outcome_evidence


class Reads(Original):
    model = send.MODEL


def evidence(args, resumed, ref, handlers, answer, arrival, target, confirmed, buffered, view, proof, logs,
             *, atom=None, at_step=False):
    """The original commands and four destination logs are available only for comparison."""
    atom = atom or atoms()
    *prior, saved, head, (trail, pending, events) = view
    status = "OwnerConfirmed" if confirmed else "Held"
    snapshot = [*prior, "Helper", saved, head, trail]
    rows, (_, third, second, first, *writers) = outcome_evidence(
        args, resumed, ref, handlers, answer, status, snapshot, proof, logs[:3], arrival, atom=atom,
        displaced=buffered)
    phase = [status, "send55", "held55", *(["owner55"] if confirmed else [])]
    expected = [["Buffered", "input57", 21470]] if buffered else [["Held", "held55", 21470]]
    if confirmed:
        expected.append(["Recorded", "owner55", 21470])
    job = ["held55", "input57", "query-send"] if buffered else []
    if buffered:
        _, earlier, *_, later, _ = args[0][0]
        sources = [r.full[2][1] for r in (earlier, later, args[3], ref)]
        rows.append(("Buffer57", *sources, atom(job)))
    _, note, delivery, _ = head[2][1]
    item = proof["outcome55"]
    rows.extend([
        ("HelperStart55", atom(target[2]), atom(["helper", "send55", 21448]), atom([target])),
        ("Decision55", atom([target]), status, atom(phase), atom(job), atom(expected)),
        ("Receipt55", atom(note[4]), atom(delivery), atom(head[4]), atom(pending), atom(events)),
        ("Recovered55", atom(item["delivery_status"]), atom(item["pending_input"]), atom(item["delivery_events"])),
        ("DestinationAt56" if at_step else "DestinationSend55", atom([target]), atom(logs[3])),
    ])
    return rows, ("Delivered" if logs[3] else "NoArrival", third, second, first, status, *writers)


class Send55Fixture(Result55Fixture):
    model = send.MODEL
    pages = Reads

    def walk(self, state, *, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, 21470, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21500
            return reads(commands)

        return reads, send.recover(RUN, batch, [], capacity=capacity)

    def helper55(self, pause, client, encoding=0):
        asked = self.after_pause54(pause, client)[1]
        _, ref, phases = self.outcomes55(asked, client, encoding)
        helper = phases[-1]
        target = ["Accepted", RUN, model_flat.pack(helper[2][1]), "send55"]
        return helper, ref, model_body.reports("s55")[encoding], target

    def finish55(self, state, writer="local56"):
        local = self.apply(state, "agent", ["Step"], writer, 21500, "Ask")
        pause = ["Answer", ["Number", 56], ["Rests"]]
        return local, self.apply(local, "helper", pause, "pause56", 21500, "Pause")

    def four_logs(self, make, complete, full, empty, *, destination, challenge):
        names = ["Destination51", "DestinationAfter53", "DestinationAfter55", destination]
        yield from self.destination_logs(make, complete, full, empty, names, challenge=challenge)

    def destination_logs(self, make, complete, full, empty, names, *, challenge):
        """Vary only the destination facts across all independent cuts."""
        rows, verdict = complete
        count = len(names)
        self.assertEqual((len(full), len(empty)), (count, count))
        blank, _ = make(empty)
        indices = [i for i, (a, b) in enumerate(zip(rows, blank, strict=True)) if a != b]
        self.assertEqual([rows[i][0] for i in indices], names)
        for arrivals in product((False, True), repeat=count):
            facts = rows.copy()
            for i, arrived in zip(indices, arrivals):
                if not arrived:
                    facts[i] = blank[i]
            yield facts, (*("Delivered" if x else "NoArrival" for x in reversed(arrivals)), *verdict[count:])

        if challenge:
            yield from broken_relay_evidence(rows)
            for i, j in combinations(range(count), 2):
                swap = list(full)
                swap[i], swap[j] = swap[j], swap[i]
                yield make(swap)[0], None
            for i in range(count):
                twice = list(full)
                twice[i] = full[i] * 2
                yield make(twice)[0], None

    def compare_matrix(self, previous, client, scenarios, key):
        counts, outcomes, seen = Counter(), Counter(), set()
        mork = os.getenv("MORK_BIN")
        pending = []
        withheld = 0
        for history in self.histories51():
            for pause, args, logs in self.histories55(previous, history):
                for rows, verdict in scenarios(pause, args, logs, client, history[-1], seen):
                    if verdict:
                        outcomes[key(verdict)] += 1
                    else:
                        withheld += 1
                    if mork:
                        pending.append((rows, verdict))
                        if len(pending) == 1024:
                            counts.update(compare_actions(Path(mork), "model_spend_route_winner.mm2", pending))
                            pending.clear()
        if mork:
            if pending:
                counts.update(compare_actions(Path(mork), "model_spend_route_winner.mm2", pending))
            self.assertEqual(counts, dict(Delivered=24576, NoArrival=24576, withheld=withheld))
        return outcomes, len(seen), withheld

    def delivery_terms(self, number):
        """Read the selectors, guard and private replay from the rendered installation."""
        tracker = Trackers(self.source)
        begin = tracker.tokens.index(f"routeSend{number}", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)

        def locate(*tokens):
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        def first_arm(*tokens):
            locate(*tokens)
            tracker.take("match")
            tracker.until(("{",))
            tracker.take("{")
            return tracker.expression("=>")

        outer = first_arm("match", "view", "{")
        locate("match", "[", "job", ",")
        select = tracker.action("evidence")
        locate("match", "[", "phase", ",")
        check = tracker.action("checked")
        pattern = first_arm("match", "[", "check", ",")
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
        return tracker, outer, select, check, pattern, guard, arguments, branch

    def check_delivery_guards(self, number, head, width, journals):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            (f'["RouteSend{number}"]]', (
                ('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            (f"contract routeSend{number}(", (
                (f"index.nth(0) == {head}", "index.nth(0) > 1"), ("routeHelper!(", "routeAnswer!("),
                ("ref == queued", "true"), ("winner == sender", "true"), ("writer == owner", "true"),
                ("at > height", "false"), ("at < sent", "false"), ("at > limit", "false"),
                ("count == index.nth(0)", "true"), ("debit == index.nth(3)", "true"),
                ("index.nth(1) == debit.nth(3)", "true"), (f"routeStart{number}!(", f"routeStart{number - 2}!("),
                ("position, previous, index", "count, previous, index"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'),
                ("slot.nth(1).nth(2)), debit", "slot.nth(1).nth(2)), []"),
                ("grant == saved", "true"), ("attempt == [[priority", "attempt != [[priority"),
                ("position, position", "position, count"), (f"result.slice(0, {width})", "result"),
                *((f'{name}.nth(0), ["Unknown"]', f"{name}.nth(0), []") for name in journals),
                ('["Unknown"], queued', "trail, queued"), ("saved, view.nth(1)", f"saved, result.nth({width})"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)


class Send55Tests(Send55Fixture):
    def test_east_after_east(self):
        self.compare_histories(A, A)

    def test_east_after_west(self):
        self.compare_histories(B, A)

    def test_west_after_east(self):
        self.compare_histories(A, B)

    def test_west_after_west(self):
        self.compare_histories(B, B)

    def compare_histories(self, previous, client):
        outcomes, layouts, withheld = self.compare_matrix(previous, client, self.compare_delivery,
                                                           lambda verdict: verdict[:5])
        choices = product(*[("Delivered", "NoArrival")] * 4, ("Held", "OwnerConfirmed"))
        self.assertEqual(outcomes, dict.fromkeys(choices, 1536))
        # Per layout swap every pair of logs and duplicate each log.
        # Per recovery double the selected count. For each Buffer
        # also splice in the discarded histories.
        self.assertEqual((layouts, withheld), (14, 9870 + 14 * 10 + 3072 + 1536))

    def compare_delivery(self, pause, args, logs, client, encoding, seen):
        script, first, *_, second, _ = args[0][0]
        helper, ref, answer, target = self.helper55(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        original = self.view(helper, ["RouteResult55"], 21470)
        for (confirmed, buffered), state in zip(product((False, True), repeat=2), self.delivery55(helper), strict=True):
            reads, proof = self.walk(state)
            self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteSend55"], 22))
            self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 25, [20, "ask45", "s45"]])
            view = reads.views[0]
            saved, head, seal, journal = self.view(state, ["RouteReceipt"], 21470)
            self.assertEqual(view[13:], [saved, head, journal])
            self.assertEqual(seal, [view[0][0], [21470, 24, 25, *view[0][1][3:]]])
            self.assertEqual((saved, head[:4]), (original[14], original[15][:4]))
            self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54",
                                          "outcome", "outcome51", "outcome53", "outcome55"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            for key, request in (("outcome", first), ("outcome51", second), ("outcome53", args[3]), ("outcome55", ref)):
                item = proof[key]
                self.assertEqual(item["request_body"], request.request["payload"].hex())
                self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
            item = proof["outcome55"]
            self.assertEqual(item["context"], ref.full)
            self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
            self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 25, 25, 2))
            self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
            self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
            self.assertEqual(item["pending_input"], ["held55", "input57", "query-send"] if buffered else [])
            self.assertEqual((item["delivery_status"], item["delivery_events"]), (head[4], journal[2]))
            if buffered:
                for key in ("result", "outcome", "outcome51", "outcome53", "outcome55"):
                    self.assertEqual(proof[key]["buffer"], ["Unknown"])
                for key, n in (("prior_rest", 48), ("rest", 50), ("rest52", 52), ("rest54", 54)):
                    self.assertEqual(proof[key], dict(observed=21470, number=n, pause=f"pause{n}", job=["Unknown"],
                                                      events=["Unknown"], step=None, confirmed=None))
            else:
                self.assertEqual(view[:13], original[:13])
                self.assertEqual(item["buffer"], original[16])

            reference = args, bool(pause[2]), ref, handlers, answer, row, target, confirmed, buffered, view, proof
            full = tuple(pair[1] for pair in logs) + (delivered,)
            complete = evidence(*reference, full)
            rows = complete[0]
            layout = tuple(r[0] for r in rows), confirmed
            first_layout = layout not in seen
            if first_layout:
                seen.add(layout)
                cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                               recover=send.recover, height=21470)
                self.assertEqual((cold.views[0], rebuilt), (view, proof))
            yield from self.four_logs(lambda cuts: evidence(*reference, cuts), complete, full,
                                      tuple(pair[0] for pair in logs) + (empty,),
                                      destination="DestinationSend55", challenge=first_layout)
            yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler55", route) else r for r in rows], None
            if buffered:
                mixed = [*original[:13], saved, head, [original[16], *journal[1:]]]
                yield evidence(*reference[:-2], mixed, proof, full)[0], None

    def test_delivery_survives_each_gap_through_pause56(self):
        raced = 0
        for client, pause in self.pauses54():
            helper, _, _, target = self.helper55(pause, client)
            held, pending, done, recorded = self.delivery55(helper)
            buffer = self.apply(held, "agent", ["Buffer", "held55", "query-send"], "input57", 21500, "Buffered")
            confirm = ["Confirm", "held55", [target]]
            direct, later, updated = (self.apply(state, "owner", confirm, "owner55", 21500, "Recorded")
                                      for state in (held, buffer, pending))
            for initial, changes in ((held, [buffer, direct, later, *self.finish55(later)]),
                                     (pending, [updated, *self.finish55(updated)]),
                                     (done, self.finish55(done)), (recorded, self.finish55(recorded))):
                reads, expected = self.walk(initial)
                for final, gap in product(changes, range(1, 22)):
                    moved, proof = self.walk(initial, later=final, gap=gap)
                    self.assertEqual(moved.commands, reads.commands)
                    self.assertEqual(moved.views[0], reads.views[0])
                    for key in ("outcome55", "rest54", "outcome53", "rest52", "outcome51",
                                "rest", "outcome", "prior_rest", "result"):
                        self.assertEqual(proof[key], expected[key])
                    for key in KEYS:
                        self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                    raced += 1
        self.assertEqual(raced, 16_128)

    def test_rendered_replay_uses_only_the_surviving_journal(self):
        # Execute the selectors and guards from the installation, supplying
        # the live helper result and the result of the private grant check.
        tracker, outer, select, check, pattern, guard, arguments, branch = self.delivery_terms(55)

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, 21470])

        intact = displaced = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            for encoding in (0, 1):
                won, _, phases = self.outcomes55(asked, client, encoding)
                original = self.view(won, ["RouteStart55"], 21470)
                for state in self.delivery55(phases[-1]):
                    facts, store, job, journal, index, height = snapshot(state)
                    view = self.view(state, ["RouteHelper"], height)
                    env = dict(view=view, facts=facts, store=store, job=job, journal=journal, index=index, height=height)
                    self.assertTrue(bind(outer, view, env))
                    env["proof"] = tracker.evaluate(select, env)
                    decision = tracker.evaluate(check, env)
                    self.assertTrue(bind(pattern, [decision, env["offer"][4]], env))
                    self.assertTrue(read(guard, env))
                    self.assertFalse(read(guard, dict(env, at=env["sent"] - 1)))
                    replay = won
                    if env["queued"]:
                        replay = [*won[:7], [], *won[8:]]
                        self.assertFalse(read(guard, dict(env, writer=env["hold"])))
                        displaced += 1
                    else:
                        intact += 1
                    self.assertEqual([read(arg, env) for arg in arguments], snapshot(replay))
                    result = self.view(replay, ["RouteStart55"], height)
                    self.assertEqual(result[-1][:2], original[-1][:2])
                    expected = self.view(state, ["RouteSend55"], height)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result)), expected)
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=result[:-1])), [])
                    wrong = deepcopy(result)
                    wrong[0][1][2] = 25
                    self.assertEqual(tracker.evaluate(branch, dict(env, result=wrong)), [])
                    if env["queued"]:
                        self.assertEqual([expected[i] for i in (3, 7, 11)] + [expected[12][3], expected[15][0]],
                                         [["Unknown"]] * 5)
                    else:
                        self.assertEqual(expected[:13], original[:13])
        self.assertEqual((intact, displaced), (256, 256))

    def test_runner_only_and_no_repeat_while_held_or_confirmed(self):
        missed = 0
        for client, pause in self.pauses54():
            asked = self.after_pause54(pause, client)[1]
            won, _, phases = self.outcomes55(asked, client)
            held, queued, done, recorded = self.delivery55(phases[-1])
            for state in (pause, asked, won, *phases, *self.finish55(done), *self.finish55(recorded)):
                self.assertEqual(self.view(state, ["RouteSend55"], 21500), [])
            for state in (held, queued, done, recorded):
                before = deepcopy(state)
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteSend55"], "read", 21470),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again", 21471, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(phases[-1][2][1])], "again", 21471, "Ignored")
                self.assertEqual(self.view(state, ["RouteSend55"], 21469), [])
                self.assertTrue(self.view(state, ["RouteSend55"], 21470))
                self.assertEqual(state, before)
                if state[7] and state[7][2] and state[7][2][1] == "send47":
                    changed = deepcopy(state)
                    changed[7][2][1] = "send45"
                    short = self.view(state, ["RouteSend"], 21470)
                    self.assertTrue(short)
                    self.assertEqual(self.view(changed, ["RouteSend"], 21470), short)
                    self.assertEqual(self.view(changed, ["RouteSend55"], 21470), [])
                    missed += 1
        self.assertEqual(missed, 4)

    def test_missing_private_records_and_inconsistent_live_delivery(self):
        _, pause = self.examples54()
        helper = self.helper55(pause, B)[0]
        held, queued, done, recorded = self.delivery55(helper)
        paths = [(5, p) for p in range(20, 26)] + [(5, "routes", p) for p in range(20, 26)]
        paths += [(5, "sends", p) for p in range(20, 25)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53)]
        for state in (held, queued, done, recorded):
            missing = paths + ([(8, ("note55", "send55"))] if state in (done, recorded) else [])
            for path in missing:
                changed = deepcopy(state)
                data = changed
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, changed, "runner", ["RouteSend55"], "read", 21470))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 0), 24), ((4, 0), 26), ((4, 1, 0), "ask53"),
                ((4, 2, "s55"), ["Released"]), ((4, 2, "Send"), ["helper", "send53", 21348]),
                ((4, 2, "Route", 4, 2), "East1"), ((4, 3, 1), 2), ((4, 3, 3, 1), "s53"),
                ((5, 25, 1, 0), "ask51"), ((5, "routes", 25, 6), 21426),
                *(((5, "sends", p, 1), []) for p in range(20, 25)),
            ):
                changed = deepcopy(state)
                replace(changed, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(changed, ["RouteSend55"], 21470), [])
        for state, path, value in (
            (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21447), (held, (7, 1, 4, 2), 21423),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 0, 2), 21447), (queued, (7, 2), ["Ask"]),
            (done, (6,), held[6]), (done, (6, 1, 1), 21469), (done, (7, 1, 5, 1), "ask53"),
            (recorded, (7, 1, 1, 1), "other"), (recorded, (7, 1, 1, 2), 21469), (recorded, (7,), queued[7]),
            *((s, (8, ("note55", "send55")), s[8]["note53", "send53"]) for s in (done, recorded)),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(changed, ["RouteSend55"], 21470), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, pause = self.examples54()
        held, queued, done, recorded = self.delivery55(self.helper55(pause, B)[0])
        # Every private Rest contributes three displaced fields, including
        # the nested pair at 48. The delivery journal supplies the last one.
        lost = [(15, 0)]
        for prefix, offset in (((), 0), ((), 4), ((), 8), ((12,), 0)):
            lost.extend([(*prefix, offset + 2, 1), (*prefix, offset + 2, 2), (*prefix, offset + 3)])
        for state, path, value in (
            (held, (13, 4, 2), "East1"), (held, (14, 4, 1), "other"), (held, (14, 4, 2), "other"),
            (held, (14, 4), ["Started", "send55"]), (held, (14, 1), 24), (held, (14, 0), 21469),
            (held, (15, 0), []), (held, (15, 0, 1, 4, 1), "held55"), (held, (15, 2, 0, 2), 21447),
            (held, (15, 2, 0, 2), True), (done, (15, 0, 1, 4, 1), "owner55"), (done, (14, 4, 3), "other"),
            (done, (0, 1, 2), 25), (done, (1, 1, 2), 23), (done, (2, 2, 2, 1), "owner55"),
            (done, (15, 2, 1, 2), 21469), (done, (15, 2, 1, 2), 21471), (done, (15, 2, 1, 1), "other"),
            (queued, (15, 0), held[7]), (queued, (15, 1), []), (queued, (15, 1, 1), "other"),
            (queued, (15, 2, 0, 1), "other"), (queued, (15, 1, 0), "other"),
            (queued, (2, 0), ["Number", 52]), (queued, (6, 0), ["Number", 50]),
            (queued, (10, 0), ["Number", 48]), (queued, (12, 2, 0), ["Number", 50]),
            (recorded, (14, 2, 1, 2, 2), 21447), (recorded, (15, 2, 1, 2), 21469),
            (recorded, (15, 2, 0, 2), 21471), (recorded, (15, 2, 1, 2), False),
            *((recorded, path, []) for path in lost),
        ):
            def edit(command, reply):
                if command == ["RouteSend55"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

        for writer in ("send47", "pause50", "note51", "ask53", "note53", "note55", "ask55", "peek-21471", "peek-21491"):
            def collide(command, reply):
                if command == ["RouteSend55"]:
                    _, pending, events = reply["details"][1][-1]
                    pending[1] = events[0][1] = writer

            with self.subTest(writer=writer), self.assertRaises(ValueError):
                self.walk(recorded, edit=collide)

    def test_timeouts_history_heads_and_ninth_request_capacity(self):
        _, pause = self.examples54()
        helper, ref, *_ = self.helper55(pause, B)
        states = self.delivery55(helper)
        for stop in range(22):
            reads = Reads(states[-1], 21470)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                send.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in states:
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome55"]["request_body"], ref.request["payload"].hex())
            for name, path in (
                ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
                ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
            ):
                for count in (24, 26):
                    def edit(command, reply):
                        if command[0] == name:
                            replace(reply["details"][1], path, count)

                    with self.subTest(command=name, path=path, count=count), self.assertRaises(ValueError):
                        self.walk(state, edit=edit)

    def test_guard_the_peek_private_replay_and_all_five_trails(self):
        self.check_delivery_guards(55, 25, 13, ("local", "rest", "past", "prior"))

    def test_buffer57_erases_resume55_but_preserves_its_own_writer(self):
        # Two reachable histories have identical bytes and different Resume
        # writers. Only the earlier read can distinguish them after Buffer.
        _, pause = self.examples54()
        for client in (A, B):
            histories = []
            for writer in ("resume55", "alternate55"):
                heard = self.apply(pause, "agent", ["Resume", pause[2][1]], writer, 21422, "Hear")
                ask = self.apply(heard, "agent", ["Step"], "ask55", 21422, "Ask")
                histories.append(self.delivery55(self.outcomes55(ask, client)[2][-1]))
            for i, (left, right) in enumerate(zip(*histories, strict=True)):
                a, b = self.walk(left)[1]["outcome55"], self.walk(right)[1]["outcome55"]
                self.assertEqual(a["request_body"], b["request_body"])
                if i in (0, 2):
                    self.assertEqual([item["buffer"][1][4][1] for item in (a, b)], ["resume55", "alternate55"])
                else:
                    self.assertEqual(left, right)
                    self.assertEqual(a, b)
                    self.assertEqual(a["pending_input"], ["held55", "input57", "query-send"])
                    self.assertEqual(a["buffer"], ["Unknown"])

    def test_original_commands_detect_a_consistent_substitution_at_57(self):
        cases = []
        for previous, client in product((A, B), repeat=2):
            pause, args, logs = next(row for row in self.histories55(previous, next(self.histories51())) if row[0][2])
            helper, ref, answer, target = self.helper55(pause, client)
            handlers, row, _, log55 = self.logs49(routed.ROUTES[client], ref, answer, target)
            full = tuple(pair[1] for pair in logs) + (log55,)
            held, queued, done, recorded = self.delivery55(helper)
            for confirmed, earlier, state in ((False, held, queued), (True, done, recorded)):
                commands = args, True, ref, handlers, answer, row, target, confirmed, True
                before, previous_proof = self.walk(earlier)
                reads, proof = self.walk(state)
                view = reads.views[0]
                cases.append(evidence(*commands, view, proof, full))
                self.assertEqual(previous_proof["rest54"]["step"], "local54")
                self.assertIsNone(proof["rest54"]["step"])
                for writer in ("local54", "resume55", "other57"):
                    other = deepcopy(state)
                    other[2][1][1] = other[7][0][1] = other[7][1][0][1] = writer
                    changed, rebuilt = self.walk(other)
                    self.assertEqual(rebuilt["outcome55"]["pending_input"][1], writer)
                    for key in (*KEYS, "outcome", "outcome51", "outcome53", "outcome55"):
                        self.assertEqual(proof[key]["request_body"], rebuilt[key]["request_body"])
                    cases.append((evidence(*commands, changed.views[0], rebuilt, full)[0], None))

                # Splice both halves of a genuine pre-Buffer history into
                # the current receipt and proof, leaving input 57 in place.
                old = before.views[0]
                mixed = [*old[:13], *view[13:15], [old[15][0], *view[15][1:]]]
                invented = dict(previous_proof, outcome55=dict(proof["outcome55"], buffer=old[15][0]))

                def splice(command, reply):
                    if command == ["RouteSend55"]:
                        reply["details"][1] = mixed

                with self.assertRaises(ValueError):
                    self.walk(state, edit=splice)
                cases.append((evidence(*commands, mixed, invented, full)[0], None))
        self.assertEqual(len(cases), 40)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=32))

    def test_first_read_after_step56_loses_the_joint_delivery(self):
        # Compare the existing local reader with a private reconstruction
        # of the last confirmed delivery. No second public read can do it.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        checked = missed = erased = 0
        for client, pause in self.pauses54():
            helper = self.helper55(pause, client)[0]
            for state in self.delivery55(helper)[2:]:
                delivery = self.view(state, ["RouteSend55"], 21500)
                source, pending, events = delivery[-1]
                twins = []
                for writer in ("local56", "alternate56"):
                    local, paused = self.finish55(state, writer)
                    twins.append(paused)
                    self.assertEqual(self.view(local, ["RouteSend55"], 21500), [])
                    self.assertEqual(self.view(local, ["RouteAsk54"], 21500), [])
                    short = self.view(local, ["RouteLocal"], 21500)
                    self.assertEqual(short[:2], delivery[13:15])
                    job = ["Buffered", pending, []] if pending else []
                    self.assertEqual(short[3:], [[["Number", 56], job, [*events, ["Ask", writer, 21500]]], source])

                    facts, marker, trail = local[0], local[6], local[7]
                    before = ["State", ["Turn", ["Think"]], ["At", facts[4][1]], facts[3], ["Ready"]]
                    if pending:
                        trail = [trail[0], trail[1][:2], []]
                    else:
                        marker = marker[:2]
                        if trail and len(trail[2]) == 6:
                            trail = [trail[0], trail[1], []]
                    copy = [before, *local[1:6], marker, trail, *local[8:]]
                    flat = model_flat.pack(before)
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", flat, ["Step"])))
                    self.assertEqual(rule, ["Ask", model_flat.pack(facts), ["AskModel", ["Number", 56], flat[3][1]], []])
                    updated = tracker.run("trackFollowing", model_flat.pack(trail), "Ask", writer, 21500, [], rule[1])
                    self.assertEqual(updated, model_flat.pack(local[7]))
                    self.assertEqual(copy, state)
                    self.assertEqual(self.view(copy, ["RouteSend55"], 21500), delivery)
                    checked += 1
                    if trail and trail[2] and trail[2][1] == "send47":
                        wrong = deepcopy(local)
                        wrong[7][2][1] = "send45"
                        self.assertEqual(self.view(wrong, ["RouteLocal"], 21500), short)
                        changed = [*copy[:7], wrong[7], *copy[8:]]
                        self.assertEqual(self.view(changed, ["RouteSend55"], 21500), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not pending and not pause[2])
                erased += twins[0] == twins[1]
        self.assertEqual((checked, missed, erased), (256, 4, 32))
