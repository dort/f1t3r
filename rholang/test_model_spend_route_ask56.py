"""First runner observation of the local Step at 56 with five earlier seals."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_ask56 as ask
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers, bind, read
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_pair import replace
from .test_model_spend_route_send55 import Reads as Original, Send55Fixture, evidence as send_evidence


class Reads(Original):
    model = ask.MODEL


def evidence(commands, buffered, writer, view, proof, logs):
    """Only this comparison sees the original Step, inclusion height and destination logs."""
    atom = atoms()

    def row(name, at, number, job, events):
        kind, who, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, who, str(when)

    *prefix, head, ((_, number), job, events), trail = view
    delivery = [*prefix, head, [trail, job[1] if job else [], events[:2]]]
    rows, (fourth, third, second, first, _, *writers) = send_evidence(
        *commands, True, buffered, delivery, proof, logs, atom=atom, at_step=True)
    pending = ["held55", "input57", "query-send"] if buffered else []
    expected = ["Buffered", pending, []] if pending else []
    local = proof["local"]
    rows.extend([
        ("Step56", atom(pending), atom(expected), writer, "21500"),
        row("Peek56", head[0], number, job, events),
        row("Local56", local["observed"], local["number"], local["job"], local["events"]),
    ])
    return rows, (fourth, third, second, first, *writers, writer)


class Ask56Fixture(Send55Fixture):
    model = ask.MODEL
    pages = Reads

    def walk(self, state, *, at=21500, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21527
            return reads(commands)

        return reads, ask.recover(RUN, batch, [], capacity=capacity)

    def after_pause56(self, rested, client):
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume57"
        else:
            command, writer = ["Event", ["Number", 57], rested[1][1], "query-send"], "event57"
        heard = self.apply(rested, "agent", command, writer, 21522, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask57", 21522, "Ask")
        claim = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, claim, "s57", 21527, "ModelStarted")
        target = [*start(asked)[1:], "s57"]
        report = ["ReportModel", *target, ["NoReply"]]
        answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s57")[0]]
        held = self.apply(won, client, report, "report57", 21527, "ModelReported")
        noted = self.apply(won, client, answer, "note57", 21527, "Note")
        return heard, asked, won, held, noted

    def check_rendered_steps(self, cases, finish, number, at):
        # Evaluate the actual selectors, rewrite, tracker, guards, private
        # arguments and outgoing reply. Supply the private delivery from the model.
        tracker = Trackers(self.source)
        begin = tracker.tokens.index(f"routeAsk{number}", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)

        def locate(*tokens):
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        def pattern(name):
            locate("match", name, "{")
            tracker.pos += 3
            return tracker.expression("=>")

        outer, choice = pattern("facts"), pattern("choice")
        locate("match", "[", "job", ",")
        select = tracker.action("selected")
        locate("copy", "!", "(")
        before = tracker.action("copy")
        locate("if", "(", "result")
        tracker.take("if")
        guard = tracker.expression("{")
        locate(f"routeSend{number - 1}", "!", "(")
        tracker.pos += 3
        arguments = []
        for _ in range(6):
            arguments.append(tracker.expression(","))
            tracker.take(",")
        self.assertEqual(tracker.until((")",)), "*checked")
        locate("match", "view", "{")
        reply = tracker.action()
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, journal, *_ = state
            return model_flat.pack([facts, store, job, [decisions, journal, marker], index, at])

        checked = missed = erased = 0
        for pause, deliveries in cases:
            for done in deliveries:
                delivery = self.view(done, [f"RouteSend{number - 1}"], at)
                twins = []
                for writer in (f"local{number}", f"alternate{number}"):
                    state, rested = finish(done, writer)
                    twins.append(rested)
                    facts, store, job, journal, index, height = snapshot(state)
                    env = dict(facts=facts, store=store, job=job, journal=journal, index=index, height=height)
                    self.assertTrue(bind(outer, facts, env))
                    self.assertTrue(bind(choice, tracker.evaluate(select, env), env))
                    flat = env["before"] = tracker.evaluate(before, env)
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", flat, ["Step"])))
                    env["result"] = rule
                    env["updated"] = tracker.run("trackFollowing", env["trail"], "Ask", env["writer"],
                                                 env["when"], [], facts)
                    self.assertTrue(read(guard, env))
                    for change in (dict(updated=["other"]), dict(when=at + 1), dict(number=["Number", number - 2]),
                                   dict(index=[index[0] - 1, *index[1:]]), dict(result=[])):
                        self.assertFalse(read(guard, dict(env, **change)))
                    self.assertEqual([read(arg, env) for arg in arguments], snapshot(done))
                    view = self.view(state, [f"RouteAsk{number}"], height)
                    self.assertEqual(tracker.evaluate(reply, dict(env, view=delivery)), view)
                    self.assertEqual(tracker.evaluate(reply, dict(env, view=delivery[:-1])), [])
                    confirmed = delivery[-1][2][1][2]
                    self.assertEqual(tracker.evaluate(reply, dict(env, view=delivery, when=confirmed - 1)), [])
                    self.assertEqual(view[-2][2][-1], ["Ask", writer, height])
                    checked += 1
                    if state[7] and state[7][2] and state[7][2][1] == "send47":
                        self.assertEqual(len(state[7][2]), 7)
                        wrong = deepcopy(state)
                        wrong[7][2][1] = "send45"
                        short = self.view(state, ["RouteLocal"], height)
                        self.assertTrue(short)
                        self.assertEqual(self.view(wrong, ["RouteLocal"], height), short)
                        self.assertEqual(self.view(wrong, [f"RouteAsk{number}"], height), [])
                        missed += 1
                self.assertEqual(twins[0] == twins[1], not done[2] and not pause[2])
                erased += twins[0] == twins[1]
        return checked, missed, erased

    def check_step_guards(self, number, head, *extra):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            (f'["RouteAsk{number}"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                       ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            (f"contract routeAsk{number}(", (
                ('["Ask", _, _, _, _, _]', '["Ask", _, _, _, _, _, _]'), ("prior, [a, b]", "[], [a, b]"),
                ("[ref, [a, b], []]", "[ref, [], []]"), ('rewrite!("agent"', 'rewrite!("helper"'),
                ("trackFollowing!(trail", "trackFollowing!([]"), ("updated == journal.nth(1)", "true"),
                ("when > height", "false"), (f'["Number", {number}]', f'["Number", {number - 2}]'),
                (f"index.nth(0) == {head}", "true"),
                (f"routeSend{number - 1}!(before", f"routeSend{number - 3}!(before"), ("trail, marker", "trail, []"),
                ("when < confirmed", "false"), ("out!([latest, repeated", "out!([repeated, latest"),
                ("early, middle, past, original", "early, middle, past, evidence"),
                ('["Ask", writer, when]', '["Ask", owner, when]'), ("]], input]", "]], []]"), *extra)),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)


class Ask56Tests(Ask56Fixture):
    def test_east_after_east(self):
        self.compare_histories(A, A)

    def test_east_after_west(self):
        self.compare_histories(B, A)

    def test_west_after_east(self):
        self.compare_histories(A, B)

    def test_west_after_west(self):
        self.compare_histories(B, B)

    def compare_histories(self, previous, client):
        outcomes, layouts, withheld = self.compare_matrix(previous, client, self.compare_steps,
                                                           lambda verdict: (*verdict[:4], verdict[-1]))
        choices = product(*[("Delivered", "NoArrival")] * 4, ("local56", "alternate56"))
        self.assertEqual(outcomes, dict.fromkeys(choices, 1536))
        # Per layout omit each premise, change each argument and damage each log.
        # Per recovery double the handler count and substitute the competing Step.
        self.assertEqual((layouts, withheld), (7, 5082 + 7 * 10 + 3072 * 2))

    def compare_steps(self, pause, args, logs, client, encoding, seen):
        script, first, *_, second, _ = args[0][0]
        helper, ref, answer, target = self.helper55(pause, client, encoding)
        route = routed.ROUTES[client]
        handlers, row, empty, delivered = self.logs49(route, ref, answer, target)
        commands = args, bool(pause[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for buffered, done in zip((False, True), self.delivery55(helper)[2:], strict=True):
            *prior, (trail, pending, events) = self.view(done, ["RouteSend55"], 21500)
            twins = []
            for writer in ("local56", "alternate56"):
                state, paused = self.finish55(done, writer)
                self.assertEqual((state[4:6], state[8:]), (done[4:6], done[8:]))
                reads, proof = self.walk(state)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteAsk56"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 25, [20, "ask45", "s45"]])
                view = reads.views[0]
                job = ["Buffered", pending, []] if buffered else []
                path = [*events, ["Ask", writer, 21500]]
                self.assertEqual(view, [*prior, [["Number", 56], job, path], trail])
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "local",
                                              "outcome", "outcome51", "outcome53", "outcome55"})
                self.assertEqual(proof["local"], dict(observed=21500, number=56, job=job, events=path))
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", first), ("outcome51", second), ("outcome53", args[3]), ("outcome55", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                item = proof["outcome55"]
                self.assertEqual(item["context"], ref.full)
                self.assertEqual(item["client_response"], dict(status=200, body=model_body.response_bytes(answer).hex()))
                self.assertEqual((item["model_route"], item["position"], item["head"], item["cap"]), (route, 25, 25, 2))
                self.assertEqual((item["pending_input"], item["delivery_events"], item["buffer"]), (pending, events, trail))
                self.assertEqual(item["status"], "OwnerConfirmed")
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                if buffered:
                    for key in ("result", "outcome", "outcome51", "outcome53", "outcome55"):
                        self.assertEqual(proof[key]["buffer"], ["Unknown"])
                    for key in ("prior_rest", "rest", "rest52", "rest54"):
                        self.assertIsNone(proof[key]["step"])

                def make(cuts):
                    return evidence(commands, buffered, writer, view, proof, cuts)

                complete = make(full)
                rows = complete[0]
                layout = tuple(r[0] for r in rows)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=ask.recover, height=21500)
                    self.assertEqual((cold.views[0], rebuilt), (view, proof))
                yield from self.four_logs(make, complete, full, blank, destination="DestinationAt56", challenge=challenge)
                yield [(*r[:2], "2", r[3]) if r[:2] == ("Handler55", route) else r for r in rows], None
                twins.append((writer, view, proof, paused))
            self.assertEqual(twins[0][3] == twins[1][3], not buffered and not pause[2])
            for (writer, _, proof, _), (_, view, other, _) in (twins, twins[::-1]):
                self.assertNotEqual(proof["local"], other["local"])
                self.assertEqual(dict(proof, local=other["local"]), other)
                yield evidence(commands, buffered, writer, view, other, full)[0], None

    def test_first_step_survives_every_gap_through_outcome_26(self):
        races = 0
        for client, pause in self.pauses54():
            helper = self.helper55(pause, client)[0]
            for done in self.delivery55(helper)[2:]:
                local = self.apply(done, "agent", ["Step"], "local56", 21500, "Ask")
                # Even at the last gap Pause is later than every observed page.
                command = ["Answer", ["Number", 56], ["Rests"]]
                rested = self.apply(local, "helper", command, "pause56", 21521, "Pause")
                reads, expected = self.walk(local)
                for stage, later in enumerate((rested, *self.after_pause56(rested, client))):
                    self.assertEqual(self.view(later, ["RouteAsk56"], 21527), [])
                    self.assertEqual(later[4][0], 26 if stage >= 4 else 25)
                    for gap in range(1, 22):
                        with self.subTest(client=client, buffered=bool(done[2]), stage=stage, gap=gap):
                            moved, proof = self.walk(local, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = later[4][0]
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("local", "outcome55", "rest54", "outcome53", "rest52",
                                        "outcome51", "rest", "outcome", "prior_rest", "result"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
                            races += 1
        self.assertEqual(races, 16_128)

    def samples(self):
        _, pause = self.examples54()
        helper, ref, *_ = self.helper55(pause, B)
        direct, queued = (self.finish55(done)[0] for done in self.delivery55(helper)[2:])
        return ref, direct, queued

    def test_original_commands_distinguish_consistent_step_substitutions(self):
        cases = []
        for previous, client in product((A, B), repeat=2):
            pause, args, logs = next(row for row in self.histories55(previous, next(self.histories51())) if row[0][2])
            helper, ref, answer, target = self.helper55(pause, client)
            handlers, row, _, log55 = self.logs49(routed.ROUTES[client], ref, answer, target)
            full = tuple(pair[1] for pair in logs) + (log55,)
            commands = args, True, ref, handlers, answer, row, target
            for buffered, done in zip((False, True), self.delivery55(helper)[2:], strict=True):
                original = self.finish55(done)[0]
                reads, proof = self.walk(original)
                cases.append(evidence(commands, buffered, "local56", reads.views[0], proof, full))
                # Changing the Step consistently can evade replay. The two
                # earlier writers are still visible unless Buffer erased them.
                for writer, when in (("local56", 21499), ("local54", 21500), ("resume55", 21500)):
                    other = self.apply(done, "agent", ["Step"], writer, when, "Ask")
                    self.assertTrue(self.view(other, ["RouteAsk56"], 21500))
                    if not buffered and writer != "local56":
                        with self.assertRaises(ValueError):
                            self.walk(other)
                        continue
                    changed, rebuilt = self.walk(other)
                    self.assertEqual(dict(proof, local=rebuilt["local"]), rebuilt)
                    self.assertEqual(rebuilt["local"]["events"][-1], ["Ask", writer, when])
                    rows, _ = evidence(commands, buffered, "local56", changed.views[0], rebuilt, full)
                    cases.append((rows, None))
        self.assertEqual(len(cases), 24)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, withheld=16))

    def test_rendered_step_reconstructs_the_exact_private_delivery(self):
        cases = ((pause, self.delivery55(self.helper55(pause, client)[0])[2:]) for client, pause in self.pauses54())
        self.assertEqual(self.check_rendered_steps(cases, self.finish55, 56, 21500), (256, 4, 32))

    def test_runner_only_after_confirmation_and_no_call_for_the_local_ask(self):
        for client, pause in zip((A, B), self.examples54(), strict=True):
            earlier = self.after_pause54(pause, client)
            helper, _, _, target = self.helper55(pause, client)
            held, queued, done, recorded = self.delivery55(helper)
            for before in (pause, *earlier, helper, held, queued, done, recorded):
                self.assertEqual(self.view(before, ["RouteAsk56"], 21500), [])
            for pending in (done, recorded):
                for at in (21469, 21470):
                    trial = self.apply(pending, "agent", ["Step"], "local56", at, "Ask")
                    self.assertEqual(bool(self.view(trial, ["RouteAsk56"], 21470)), at == 21470)
                state, paused = self.finish55(pending)
                original = deepcopy(state)
                self.assertEqual(self.view(state, ["RouteAsk56"], 21499), [])
                self.assertTrue(self.view(state, ["RouteAsk56"], 21500))
                self.assertEqual(self.view(paused, ["RouteAsk56"], 21500), [])
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteAsk56"], "read", 21500),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    old = tagged(start(earlier[1]), routed.ROUTES[actor])
                    new = ["StartModel", ["Number", 56], old[2], "local56", old[4]]
                    for command in (old, new):
                        self.apply(state, actor, command, "again", 21500, "Ignored")
                self.apply(state, "helper", ["Start", target[2]], "repeat", 21500, "Ignored")
                self.assertEqual(state, original)

    def test_missing_private_records_and_inconsistent_markers(self):
        _, direct, queued = self.samples()
        paths = [(5, p) for p in range(20, 26)] + [(5, "routes", p) for p in range(20, 26)]
        paths += [(5, "sends", p) for p in range(20, 25)] + [(9, p) for p in range(17, 21)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53, 55)]
        for state, path in product((direct, queued), paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteAsk56"], "read", 21500))
        self.assertEqual(len(direct[7][2]), 6)
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 3, 1), 2), (direct, (4, 0), 24),
            (direct, (4, 0), 26), (queued, (4, 2, "Send"), ["helper", "send53", 21348]),
            (queued, (5, 25, 1, 0), "ask51"), (queued, (8, ("note55", "send55")), queued[8]["note53", "send53"]),
            (direct, (6, 1, 0), "other"), (direct, (6, 2, 1), 21469), (direct, (6, 2, 0), "other"),
            (direct, (7, 2), []), (direct, (7, 2, 1), "send53"), (direct, (7, 2, 4), "other"),
            (direct, (7, 2, 5), 21499), (queued, (7, 1, 2, 0), "Pause"), (queued, (7, 1, 1, 1), "other"),
            (queued, (7, 1, 2, 2), 21469), (queued, (7, 0, 1), "other"), (queued, (6,), [["held55", 21470]]),
        ):
            changed = deepcopy(state)
            replace(changed, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(changed, ["RouteAsk56"], 21500), [])

    def test_worker_rejects_mixed_heads_invented_trails_and_reused_writers(self):
        _, direct, queued = self.samples()
        lost = [(16,)]
        for prefix, offset in (((), 0), ((), 4), ((), 8), ((12,), 0)):
            lost.extend([(*prefix, offset + 2, 1), (*prefix, offset + 2, 2), (*prefix, offset + 3)])
        for state, path, value in (
            (direct, (15, 0), ["Number", 54]), (direct, (15, 2, 1, 1), "other"),
            (direct, (15, 2, 2, 0), "Pause"), (direct, (15, 2, 2, 2), True),
            (direct, (15, 2, 2, 2), 21469), (direct, (15, 2, 2, 2), 21501),
            (direct, (14, 0), 21499), (direct, (14, 1), 26), (direct, (14, 4, 1), "other"),
            (direct, (14, 4), ["Held", "send55", "held55"]), (direct, (13, 4, 2), "East1"),
            (direct, (0, 1, 2), 25), (direct, (1, 1, 2), 23), (direct, (4, 1, 2), 24),
            (direct, (8, 1, 2), 23), (direct, (12, 0, 1, 2), 22), (direct, (2, 2, 2, 1), "local56"),
            (direct, (16, 1, 4, 1), "local56"), (queued, (15, 1, 1, 1), "other"),
            (queued, (15, 2, 0, 1), "other"), (queued, (15, 2, 2, 1), "input57"),
            (queued, (15, 2, 2, 1), "input55"), *((queued, path, []) for path in lost),
            *((direct, (15, 2, 2, 1), w) for w in (
                "owner55", "held55", "send55", "note55", "s55", "ask55", "resume55", "pause54", "local54",
                "send53", "pause52", "send51", "pause50", "owner49", "pause48", "send47", "send45",
                "peek-21500", "peek-21521", "")),
        ):
            def edit(command, reply):
                if command == ["RouteAsk56"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_timeouts_and_ninth_request_capacity(self):
        ref, direct, queued = self.samples()
        for stop in range(22):
            reads = Reads(queued, 21500)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                ask.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for state in (direct, queued):
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(state, capacity=limit)
            depths = []
            _, proof = self.walk(state, capacity=size, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual(proof["outcome55"]["request_body"], ref.request["payload"].hex())

    def test_no_regression_or_jump_beyond_outcome_26(self):
        _, state, _ = self.samples()
        pause = self.apply(state, "helper", ["Answer", ["Number", 56], ["Rests"]], "pause56", 21521, "Pause")
        later = self.after_pause56(pause, B)[-1]
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (24 if name == "RouteHistory" else 25, 27):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(state, later=later, edit=edit)

    def test_guard_the_joint_peek_private_step_and_five_seals(self):
        self.check_step_guards(56, 25)

    def test_first_read_after_pause56_needs_the_sixth_seal_even_after_rollback(self):
        # Probe the next boundary without assuming a surviving Step reply.
        # An unbuffered Pause can discard the confirmation height entirely.
        def replay(state):
            latest, prior, (_, job, events), _ = self.model.route_closed(state, RUN, 21500, "read", A)
            _, (_, _, _, saved, (link, (_, note, _, (_, debit)))) = latest
            _, fields, base, context, offer, _, _ = note
            prefix = [] if job else [*state[7][:2], []] if events else state[7]
            # Use the store that produced the sealed Note, even after rollback.
            copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            result = self.model.replay_grant(copy, RUN, 21500, "read", A, ["Rest", [saved, latest, prior]],
                                             link, debit, frozen, winner=self.model.replay_start55)
            return model_flat.pack(result)

        caught = erased = 0
        for client, previous in self.pauses54():
            helper, _, _, target = self.helper55(previous, client)
            confirm = ["Confirm", "held55", [target]]
            for buffered, pending in zip((False, True), self.delivery55(helper)[:2], strict=True):
                twins = []
                for when in (21470, 21471):
                    done = self.apply(pending, "owner", confirm, "owner55", when, "Recorded")
                    step, pause = self.finish55(done)
                    twins.append(pause)
                    view = self.view(step, ["RouteAsk56"], 21500)
                    self.assertEqual(view[15][2][1], ["Recorded", "owner55", when])
                    self.assertEqual(self.view(pause, ["RouteAsk56"], 21500), [])
                    self.assertEqual(self.view(pause, ["RoutePause54"], 21500), [])
                    short = self.view(pause, ["RouteArchive"], 21500)
                    events = [*view[15][2], ["Pause", "pause56", 21500]]
                    kept = events if buffered else events[2:] if previous[2] else []
                    self.assertEqual(short[2], [*view[15][:2], kept])
                    projected = replay(pause)
                    self.assertEqual((projected[1], projected[4][:2]), (view[13], view[:2]))
                    rollback = ["Rollback", pause[1][1]]
                    if buffered:
                        self.apply(pause, "owner", rollback, "roll", 21500, "Ignored")
                        self.assertEqual([projected[3], *projected[4][3:12:4], projected[4][12][3]], [[]] * 5)
                        self.assertEqual([view[16], *view[3:12:4], view[12][3]], [["Unknown"]] * 5)
                    else:
                        self.assertEqual(projected[3:], [view[16], view[:13]])
                        restored = self.apply(pause, "owner", rollback, "roll", 21500, "Restored")
                        self.assertNotEqual(restored[1], pause[1])
                        self.assertEqual(replay(restored), projected)
                        if pause[7] and pause[7][2][1] == "send47":
                            for original in (pause, restored):
                                wrong = deepcopy(original)
                                wrong[7][2][1] = "send45"
                                self.assertEqual(self.view(wrong, ["RouteArchive"], 21500), short)
                                self.assertEqual(replay(wrong), [])
                                caught += 1
                self.assertEqual(twins[0] == twins[1], not buffered)
                erased += twins[0] == twins[1]
        self.assertEqual((caught, erased), (8, 64))
