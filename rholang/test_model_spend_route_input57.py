"""First runner observation at 57 with no earlier input or Pause receipts."""
from collections import Counter
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, model_body, model_clients, model_flat, model_spend_route as routed,
               model_spend_route_input57 as intake)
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
from .test_model_spend_route_pause56 import Pause56Fixture, Reads as Original, evidence as pause_evidence


class Reads(Original):
    model = intake.MODEL


def input_rows(rows, atom, buffered, journal, question, change):
    """Match the submitted Event or Resume against the journal after the input."""
    if buffered:
        writer, event = "resume57", "input57"
        saved = ["held55", event, "query-send"]
        events = [["Buffered", event, 21470], ["Recorded", "owner55", 21470], ["Ask", "local56", 21500],
                  ["Pause", "pause56", 21500], ["Hear", writer, 21522]]
        if question:
            events.append(["Ask", question.step, question.height])
        rows.extend([
            ("Resume57", atom(["Buffered", saved, []]), event, writer, atom([saved, events, []])),
            ("Resumed57", journal[1][4][1], atom(journal)),
        ])
    else:
        writer = event = "event57"
        rows.append(("Event57", event, "query-send", atom(change)))
    return writer, event


def evidence(commands, buffered, question, restored, view, proof, logs):
    """Only the comparison sees the submitted commands, original Steps and four destination logs."""
    atom = atoms()
    *prior, (facts, (_, source), journal, attempt, extra) = view
    rows, verdict = pause_evidence(commands, buffered, "local56", 21470, prior, proof, logs, atom=atom)
    heard = proof["heard"]
    change = [["Restored", restored]] if restored else []
    observed = [["Restored", heard["restored"]]] if "restored" in heard else []
    rows.extend([
        ("Live57", source, atom(facts[3][1][1]), atom(journal), atom(attempt), atom(extra)),
        ("Heard57", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"]), atom(observed)),
    ])
    writer, event = input_rows(rows, atom, buffered, journal, question, change)
    if question:
        opened = proof["asked"]
        rows.extend([
            ("Step57", question.full[2][1], question.step, str(question.height), atom(question.query),
             atom(question.fields), atom(question.full), atom(question.prompt)),
            ("Open57", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]),
             atom(opened["context"]), atom(opened["prompt"])),
        ])
    else:
        rows.append(("HearOnly57", "21522", event, atom(change)))
    return rows, (*verdict, "Ask" if question else "Hear", writer)


class Input57Fixture(Pause56Fixture):
    model = intake.MODEL
    pages = Reads

    def walk(self, state, *, at=21522, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21548
            return reads(commands)

        return reads, intake.recover(RUN, batch, [], capacity=capacity)

    def restored57(self, rested, writer="roll"):
        restored = self.apply(rested, "owner", ["Rollback", rested[1][1]], writer, 21500, "Restored")
        event = ["Event", ["Number", 57], writer, "query-send"]
        return self.apply(restored, "agent", event, "event57", 21522, "Hear"), model_flat.pack(restored[1])

    def pauses56(self):
        for client, previous in self.pauses54():
            helper = self.helper55(previous, client)[0]
            for done in self.delivery55(helper)[2:]:
                yield client, self.finish55(done)[1]

    def examples56(self):
        _, previous = self.examples54()
        helper = self.helper55(previous, B)[0]
        return [self.finish55(done)[1] for done in self.delivery55(helper)[2:]]

    def compare_projections(self, previous, client, scenarios, key, *, histories=None, verify=None):
        # Interning hides payload differences once the exact byte comparisons
        # have passed. Run every recovery, but send each distinct fact vector
        # to MORK once. Equal vectors must predict the same complete verdict.
        outcomes, seen, projections = Counter(), set(), {}
        pending, counts = [], Counter()
        mork = os.getenv("MORK_BIN")
        withheld = 0
        if histories is None:
            histories = self.histories51()
        for history in histories:
            for pause, args, logs in self.histories55(previous, history):
                for rows, verdict in scenarios(pause, args, logs, client, history[-1], seen):
                    if verdict:
                        outcomes[key(verdict)] += 1
                    else:
                        withheld += 1
                    vector = tuple(rows)
                    if vector in projections:
                        self.assertEqual(projections[vector], verdict)
                        continue
                    projections[vector] = verdict
                    if mork:
                        pending.append((rows, verdict))
                        if len(pending) == 1024:
                            counts.update(compare_actions(Path(mork), "model_spend_route_winner.mm2", pending))
                            pending.clear()
        if mork:
            if pending:
                counts.update(compare_actions(Path(mork), "model_spend_route_winner.mm2", pending))
            self.assertEqual(counts, Counter(v[0] if v else "withheld" for v in projections.values()))
        if verify is not None:
            verify(projections.items())
        return outcomes, len(seen), withheld

    def check_rendered_input(self, number, at, paused_at, pauses, advance, restore):
        # Evaluate the two GSLT arms, journal updates and the emitted
        # intake projection. Supply model results for its nested reads.
        tracker = Trackers(self.source)
        begin = tracker.tokens.index(f"routeInput{number}", tracker.tokens.index("contract"))
        end = tracker.tokens.index("contract", begin)

        def locate(*tokens):
            tracker.pos, = (i for i in range(begin, end) if tracker.tokens[i:i + len(tokens)] == list(tokens))

        locate("match", "view", "{")
        tracker.pos += 3
        pattern = tracker.expression("=>")
        locate("if", "(", "journal")
        clock = tracker.action("clock")
        locate("if", "(", "evidence")
        history = tracker.action("history")
        locate(f"routePause{number - 1}", "!", "(")
        tracker.pos += 3
        arguments = []
        for _ in range(6):
            arguments.append(tracker.expression(","))
            tracker.take(",")
        self.assertEqual(tracker.until((")",)), "*found")
        locate("match", "prior", "{")
        reply = tracker.action()
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def snapshot(state):
            facts, store, job, decisions, index, _, marker, trail, *_ = state
            return model_flat.pack([facts, store, job, [decisions, trail, marker], index, at + 1])

        checked = missed = 0
        for client, pause in pauses:
            heard, opened = advance(pause, client)[:2]
            event = ["Event", "query-send"]
            writer = f"resume{number}" if pause[2] else f"event{number}"
            paths = [(pause, pause, heard, event, writer), (pause, heard, opened, ["Step"], f"ask{number}")]
            if not pause[2]:
                restored = self.apply(pause, "owner", ["Rollback", pause[1][1]], "roll", paused_at, "Restored")
                paths.append((restored, restored, restore(pause)[0], event, writer))
            for rest, before, live, signal, identity in paths:
                facts, store, job, journal, index, height = snapshot(live)
                old = model_flat.pack(before[0])
                rule, = (r for arm in arms if (r := emitted(arm.strip(), "agent", old, signal)))
                self.assertEqual(rule[:2], ["Ask" if signal == ["Step"] else "Hear", facts])
                self.assertEqual(tracker.run("trackFollowing", model_flat.pack(before[7]), rule[0],
                                             identity, at, [], facts), journal[1])
                view = self.view(live, ["RouteInput"], height)
                env = dict(view=view, facts=facts, store=store, job=job, journal=journal, index=index, height=height)
                self.assertTrue(bind(pattern, view, env))
                env["time"] = tracker.evaluate(clock, env)
                env["before"] = tracker.evaluate(history, env)
                self.assertEqual(env["time"][1], at if signal == ["Step"] else height)
                self.assertEqual([read(arg, env) for arg in arguments], snapshot(rest))
                prior = self.view(rest, [f"RoutePause{number - 1}"], height)
                expected = self.view(live, [f"RouteInput{number}"], height)
                self.assertTrue(expected)
                self.assertEqual(tracker.evaluate(reply, dict(env, prior=prior)), expected)
                self.assertEqual(tracker.evaluate(reply, dict(env, prior=prior[:-1])), [])
                changed = deepcopy(prior)
                changed[0][0][0][3] = "other"
                self.assertEqual(tracker.evaluate(reply, dict(env, prior=changed)), [])
                if prior[2][2]:
                    self.assertEqual(tracker.evaluate(reply, dict(env, prior=prior, time=[None, paused_at - 1])), [])
                checked += 1
                if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                    wrong = deepcopy(live)
                    wrong[7][2][1] = "send45"
                    short = self.view(live, ["RouteOpening"], height)
                    self.assertTrue(short)
                    self.assertEqual(self.view(wrong, ["RouteOpening"], height), short)
                    self.assertEqual(self.view(wrong, [f"RouteInput{number}"], height), [])
                    with self.assertRaises(ValueError):
                        self.walk(wrong)
                    missed += 1
        return checked, missed

    def check_intake_guards(self, number):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            (f'["RouteInput{number}"]]', (
                ('actor == "runner"', 'actor == "owner"'), ("@journal <<-", "@journal <-"),
                ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            (f"contract routeInput{number}(", (
                ("routeInput!(", "routeOpening!("), ("journal, index, height", "journal, index, 0"),
                ("journal.nth(2).nth(5)", "facts.nth(2)"), ("journal.nth(2).nth(2)", "height"),
                ("[], journal.nth(1)", "[], []"), ("slice(0, 4)", "slice(0, 5)"),
                (f"routePause{number - 1}!(", f"routePause{number - 3}!("), ("store, before.nth(0)", "[], before.nth(0)"),
                ("before.nth(0)", "[]"), ("before.nth(1)", "[]"), ("[_, _, events], _", "[_, _, events]"),
                ("seal != view.nth(4)", "false"), ("time.nth(1)", "height"), ("prior ++", "[] ++"),
                ("request, evidence, attempt, extra", "request, [], attempt, extra"),
                ("request, evidence, attempt, extra", "request, evidence, attempt, []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)


class Input57Tests(Input57Fixture):
    def test_east_after_east(self):
        self.compare_histories(A, A)

    def test_east_after_west(self):
        self.compare_histories(B, A)

    def test_west_after_east(self):
        self.compare_histories(A, B)

    def test_west_after_west(self):
        self.compare_histories(B, B)

    def compare_histories(self, previous, client):
        outcomes, layouts, withheld = self.compare_projections(
            previous, client, self.compare_inputs, lambda verdict: (*verdict[:4], *verdict[-2:]))
        arrivals = product(("Delivered", "NoArrival"), repeat=4)
        paths = {("Hear", "event57"): 1536, ("Hear", "resume57"): 768,
                 ("Ask", "event57"): 768, ("Ask", "resume57"): 768}
        self.assertEqual(outcomes, {(*logs, *path): n for logs in arrivals for path, n in paths.items()})
        # Each surviving layout has a Hear and an Ask. Only Event can follow rollback.
        # Drop each premise, change each argument, swap or duplicate
        # destination logs and replace the newest writer per recovery.
        self.assertEqual((layouts, withheld), (20, 15_124 + 20 * 10 + 3840))

    def compare_inputs(self, previous, args, logs, client, encoding, seen):
        script, first, *_, second, _ = args[0][0]
        helper, ref, answer, target = self.helper55(previous, client, encoding)
        handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
        commands = args, bool(previous[2]), ref, handlers, answer, row, target
        full = tuple(pair[1] for pair in logs) + (delivered,)
        blank = tuple(pair[0] for pair in logs) + (empty,)
        for done in self.delivery55(helper)[2:]:
            _, pause = self.finish55(done)
            buffered = bool(pause[2])
            heard, opened = self.after_pause56(pause, client)[:2]
            question = self.written(opened, "ask57", 21522, 21522)
            paths = [(heard, None, []), (opened, question, [])]
            if not buffered:
                rollback, store = self.restored57(pause)
                paths.append((rollback, None, store))
            for state, expected, restored in paths:
                reads, proof = self.walk(state)
                view = reads.views[0]
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput57"], 22))
                self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 25, [20, "ask45", "s45"]])
                self.assertEqual(view[:17], self.view(pause, ["RoutePause56"], 21522))
                self.assertEqual(view[17], self.view(state, ["RouteOpening"], 21522)[5])
                self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
                for key, request in (("outcome", first), ("outcome51", second), ("outcome53", args[3]), ("outcome55", ref)):
                    item = proof[key]
                    self.assertEqual(item["request_body"], request.request["payload"].hex())
                    self.assertEqual((item["provider"], item["destination"], item["spent"]), (None, "Unknown", 1))
                    self.assertNotIn("pending_input", item)
                self.assertEqual(proof["rest56"]["confirmed"], 21470 if buffered else None)
                self.assertEqual(proof["rest56"]["step"], "local56" if buffered or previous[2] else None)
                self.assertEqual(proof["heard"]["buffer"], state[7] if buffered else [])
                self.assertEqual(proof["heard"].get("restored", []), restored)
                self.assertEqual("asked" in proof, bool(expected))
                self.assertNotIn("grant", proof)
                if expected:
                    self.assertEqual(proof["asked"], dict(observed=21522, number=57, source=expected.full[2][1],
                        step="ask57", asked=21522, assignment=expected.fields[:3], recipe=expected.fields[3],
                        context=expected.full, prompt=expected.prompt))

                def make(cuts):
                    return evidence(commands, buffered, expected, restored, view, proof, cuts)

                complete = make(full)
                layout = tuple(r[0] for r in complete[0]), bool(restored)
                challenge = layout not in seen
                if challenge:
                    seen.add(layout)
                    cold, rebuilt = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                   recover=intake.recover, height=21522)
                    self.assertEqual((cold.views, rebuilt), (reads.views, proof))
                yield from self.four_logs(make, complete, full, blank, destination="DestinationAfter57",
                                          challenge=challenge)

                # The worker can accept a consistent change to the latest writer.
                # The submitted command is the independent evidence for it.
                if expected:
                    other = self.apply(heard, "agent", ["Step"], "other57", 21522, "Ask")
                elif buffered:
                    other = self.apply(pause, "agent", ["Resume", pause[2][1]], "other57", 21522, "Hear")
                elif restored:
                    other = self.restored57(pause, "other57")[0]
                else:
                    event = ["Event", ["Number", 57], pause[1][1], "query-send"]
                    other = self.apply(pause, "agent", event, "other57", 21522, "Hear")
                moved, rebuilt = self.walk(other)
                self.assertNotEqual(rebuilt, proof)
                yield evidence(commands, buffered, expected, restored, moved.views[0], rebuilt, full)[0], None

    def test_first_input_survives_every_gap_through_outcome_26_and_fallback(self):
        races = 0
        for client, pause in self.pauses56():
            heard, opened = self.after_pause56(pause, client)[:2]
            # The last gap follows a read at 21542. Place every
            # competing write after that height and before the next read.
            for initial in (heard, opened):
                changes = []
                asked = initial
                if initial is heard:
                    asked = self.apply(heard, "agent", ["Step"], "ask57", 21543, "Ask")
                    changes.append(asked)
                claim = tagged(start(asked), routed.ROUTES[client])
                won = self.apply(asked, client, claim, "s57", 21548, "ModelStarted")
                target = [*start(asked)[1:], "s57"]
                report = ["ReportModel", *target, ["NoReply"]]
                answer = ["AnswerModel", *target, ["Wants", "open_tasks"], model_body.reports("s57")[0]]
                changes.extend([won, self.apply(won, client, report, "report57", 21548, "ModelReported"),
                                self.apply(won, client, answer, "note57", 21548, "Note")])
                self.assertEqual([state[4][0] for state in changes[-3:]], [25, 26, 26])
                races += self.check_gaps(initial, changes)
            if not pause[2]:
                restored, _ = self.restored57(pause)
                ordinary = self.apply(restored, "agent", ["Step"], "ask57", 21543, "Ask")
                self.assertEqual(ordinary[2], ["Question", "event57", "ask57"])
                self.assertEqual(self.view(ordinary, ["RouteInput57"], 21548), [])
                races += self.check_gaps(restored, [ordinary])
        self.assertEqual(races, 20_160)

    def check_gaps(self, initial, changes):
        reads, expected = self.walk(initial)
        for later, gap in product(changes, range(1, 22)):
            with self.subTest(gap=gap, head=later[4][0], asked="asked" in expected):
                moved, proof = self.walk(initial, later=later, gap=gap)
                commands = deepcopy(reads.commands)
                if gap < 3:
                    commands[3][2] = later[4][0]
                self.assertEqual(moved.commands, commands)
                self.assertEqual(moved.views[0], reads.views[0])
                self.assertEqual(proof.keys(), expected.keys())
                for key in ("heard", "asked", "rest56", "outcome55", "rest54", "outcome53",
                            "rest52", "outcome51", "rest", "outcome", "prior_rest", "result"):
                    self.assertEqual(proof.get(key), expected.get(key))
                for key in KEYS:
                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])
        return 21 * len(changes)

    def test_rendered_hear_ask_and_private_rest_use_the_same_snapshot(self):
        counts = self.check_rendered_input(57, 21522, 21500, self.pauses56(), self.after_pause56, self.restored57)
        self.assertEqual(counts, (320, 6))

    def test_runner_only_at_hear_or_open_routed_ask(self):
        for pause in self.examples56():
            heard, opened, *later = self.after_pause56(pause, B)
            for state in (pause, *later):
                self.assertEqual(self.view(state, ["RouteInput57"], 21527), [])
            for state in (heard, opened):
                before = deepcopy(state)
                for role in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, role, ["RouteInput57"], "read", 21522),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, before)
                self.assertEqual(set(proof), {*KEYS, "prior_rest", "rest", "rest52", "rest54", "rest56",
                                              "outcome", "outcome51", "outcome53", "outcome55", "heard"}
                                 | ({"asked"} if state is opened else set()))
                self.assertEqual({command[0] for command in reads.commands}, {
                    "RouteInput57", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                self.assertEqual(self.view(state, ["RoutePause56"], 21522), [])
            if not pause[2]:
                restored, store = self.restored57(pause)
                _, proof = self.walk(restored)
                self.assertEqual(proof["heard"].pop("restored"), store)
                self.assertEqual(proof, self.walk(heard)[1])
                fallback = self.apply(restored, "agent", ["Step"], "ask57", 21522, "Ask")
                self.assertEqual(fallback[2], ["Question", "event57", "ask57"])
                self.assertEqual(self.view(fallback, ["RouteInput57"], 21522), [])
                with self.assertRaises(ValueError):
                    self.walk(fallback)

    def test_worker_rejects_spliced_seals_mismatched_inputs_and_reused_writers(self):
        direct, queued = self.examples56()
        event, opened = self.after_pause56(direct, A)[:2]
        resume, asked = self.after_pause56(queued, B)[:2]
        restored, _ = self.restored57(direct)
        lost = [(3,)]
        for prefix in ((6,), (10,), (14,), (16, 2)):
            lost.extend([(*prefix, 1), (*prefix, 2), (*prefix[:-1], prefix[-1] + 1)])
        for state, path, value in (
            (event, (0, 1, 0), 21521), (event, (0, 1, 2), 26), (event, (16, 0, 1, 2), 22),
            *((event, (i, 1, 2), 25 - i // 4 - 1) for i in (1, 4, 5, 8, 9, 12, 13)),
            *((event, (i, 0, 0, 3), "other") for i in (1, 5, 9, 13)),
            (event, (3,), []), (event, (2, 2, 1, 2), 21523),
            (event, (17, 0, 2, 1, 1), 57.0), (event, (17, 0, 3, 1, 1, 3), "pause54"),
            (opened, (17, 3, 0, 1), 21499 + model_clients.WINDOW), (opened, (17, 3, 0, 2), [A, "s57", 21522]),
            (opened, (17, 3, 2, 1, 1), 55), (opened, (17, 3, 2, 2, 2, 2), "owner55"),
            (resume, (17, 2), []), (resume, (17, 1, 1), "event57"), (resume, (2, 1, 1, 1), "event57"),
            (resume, (2, 2, 2, 1), "different"), *((resume, path, []) for path in lost),
            *((resume, (17, 2, 1, i, 1), "other") for i in range(4)),
            (resume, (17, 2, 1, 4, 2), 21499), (asked, (17, 2, 1, 4, 2), True),
            (asked, (17, 2, 1, 5, 1), "ask55"), (asked, (17, 2, 1, 5, 2), 21521),
            (asked, (17, 3), []), (asked, (17, 4), [["Restored", asked[1]]]),
            (restored, (17, 4, 0, 1, 1), "pause56"), (restored, (17, 4, 0, 1, 2), []),
            *((event, (17, 1, 1), writer) for writer in ("send47", "input55", "resume55", "local56", "peek-21522")),
            *((asked, (17, 2, 1, 4, 1), writer) for writer in
              ("", "input57", "send47", "note55", "owner55", "ask57", "peek-21543")),
        ):
            def edit(command, reply):
                if command == ["RouteInput57"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)

    def test_missing_private_records_can_suspend_either_input(self):
        paths = [(5, p) for p in range(20, 26)] + [(5, "routes", p) for p in range(20, 26)]
        paths += [(5, "sends", p) for p in range(20, 25)] + [(9, p) for p in range(17, 23)]
        paths += [(8, (f"note{n}", f"send{n}")) for n in (45, 47, 49, 51, 53, 55)]
        direct, queued = self.examples56()
        states = [*self.after_pause56(direct, A)[:2], *self.after_pause56(queued, B)[:2], self.restored57(direct)[0]]
        for state, path in product(states, paths):
            missing = deepcopy(state)
            data = missing
            for key in path[:-1]:
                data = data[key]
            del data[path[-1]]
            with self.subTest(path=path):
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteInput57"], "read", 21522))

    def test_first_step_can_share_the_pause_height_but_cannot_precede_it(self):
        for pause in self.examples56():
            if pause[2]:
                command, writer = ["Resume", pause[2][1]], "resume57"
            else:
                command, writer = ["Event", ["Number", 57], pause[1][1], "query-send"], "event57"
            heard = self.apply(pause, "agent", command, writer, 21500, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask57", 21500, "Ask")
            self.assertEqual(self.walk(asked, at=21500)[1]["asked"]["asked"], 21500)
            early = deepcopy(asked)
            early[2][3] -= 1
            early[6][2] -= 1
            if pause[2]:
                early[7][1][5][2] -= 1
            else:
                self.assertTrue(self.view(early, ["RouteInput"], 21522))
            self.assertEqual(self.view(early, ["RouteInput57"], 21522), [])

    def test_timeouts_and_capacity_at_the_ninth_request(self):
        for pause in self.examples56():
            opened = self.after_pause56(pause, B)[1]
            depths = []
            _, proof = self.walk(opened, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            size = len(bytes.fromhex(proof["outcome55"]["request_body"]))
            for limit in (True, size - 1):
                with self.assertRaises(ValueError):
                    self.walk(opened, capacity=limit)
            self.assertEqual(self.walk(opened, capacity=size)[1], proof)
        for stop in range(22):
            reads = Reads(opened, 21522)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                intake.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_no_regression_or_jump_past_the_next_outcome(self):
        _, pause = self.examples56()
        heard, *_, later = self.after_pause56(pause, B)
        for name, path in (
            ("RouteHistory", (2,)), ("ReleaseHistory", (2, 2)), ("RoutePair", (1, 2)),
            ("RoutePair", (2, 0, 2)), ("RoutePair", (2, 1, 2)), ("SpendPrior", (0, 2)), ("SpendPrior", (1, 2)),
        ):
            for count in (24 if name == "RouteHistory" else 25, 27):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, count)

                with self.subTest(name=name, path=path, count=count), self.assertRaises(ValueError):
                    self.walk(heard, later=later, edit=edit)

    def test_guard_the_private_projection_and_each_journal_choice(self):
        self.check_intake_guards(57)

    def test_unchanged_nine_bodies_and_prompt_cannot_identify_the_resume(self):
        cases = []
        for previous, client in product((A, B), repeat=2):
            before, args, logs = next(row for row in self.histories55(previous, next(self.histories51())) if row[0][2])
            helper, ref, answer, target = self.helper55(before, client)
            handlers, row, empty, delivered = self.logs49(routed.ROUTES[client], ref, answer, target)
            commands = args, True, ref, handlers, answer, row, target
            direct, queued = (self.finish55(done)[1] for done in self.delivery55(helper)[2:])
            event = self.after_pause56(direct, client)[0]
            earlier = self.apply(direct, "agent", ["Event", ["Number", 57], direct[1][1], "query-send"],
                                 "event57", 21521, "Hear")
            self.assertEqual(earlier, event)
            self.assertEqual(event[7][1][4][1], "resume55")
            event[2][1] = "resume55"
            with self.assertRaises(ValueError):
                self.walk(event)

            heard, opened = self.after_pause56(queued, client)[:2]
            question = self.written(opened, "ask57", 21522, 21522)
            for state, step in ((heard, None), (opened, question)):
                reads, proof = self.walk(state)
                self.assertEqual(proof["outcome55"]["buffer"], ["Unknown"])
                self.assertIsNone(proof["rest54"]["step"])
                # Reusing a real deploy ID is impossible. Substitute it
                # in the read to test what the surviving evidence proves.
                trials = [(reads, proof)]
                for field, value in ((1, "local54"), (1, "resume55"), (1, "other57"), (2, 21521)):
                    changed = deepcopy(state)
                    changed[7][1][4][field] = value
                    moved, rebuilt = self.walk(changed)
                    self.assertNotEqual(rebuilt["heard"], proof["heard"])
                    self.assertEqual(dict(rebuilt, heard=proof["heard"]), proof)
                    trials.append((moved, rebuilt))
                for log in (empty, delivered):
                    cuts = tuple(pair[1] for pair in logs) + (log,)
                    for index, (seen, recovered) in enumerate(trials):
                        facts, verdict = evidence(commands, True, step, [], seen.views[0], recovered, cuts)
                        cases.append((facts, None if index else verdict))
                        if not index:
                            # The private projection of Rest is not a standalone Pause read.
                            cases.append(([("DestinationAfter56", *r[1:]) if r[0] == "DestinationAfter57" else r
                                           for r in facts], None))
        self.assertEqual(len(cases), 96)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", cases)
            self.assertEqual(counts, dict(Delivered=8, NoArrival=8, withheld=80))

    def test_first_read_after_start57_needs_the_six_seals_and_preceding_debit(self):
        # Probe the next boundary. Restore Route and the old debit on a
        # private copy only. The public input read must fail after Start.
        caught = 0
        for client, pause in self.pauses56():
            _, opened, won, *_ = self.after_pause56(pause, client)
            expected = self.view(opened, ["RouteInput57"], 21527)
            self.assertEqual(self.view(won, ["RouteInput57"], 21527), [])
            short = self.view(won, ["RouteReservation"], 21527)
            self.assertEqual(short[:4], expected[:4])
            self.assertEqual(short[5][2], expected[17][2])
            self.assertEqual(short[5][0][0], "s57")
            self.assertEqual(short[5][1][4], [expected[17][1][1], 1, 2, ["ask57", "s57"], []])
            projected = self.before_start(won, at=21527)
            self.assertEqual(projected, opened)
            self.assertEqual(self.view(projected, ["RouteInput57"], 21527), expected)
            for field in (2, 3):
                incomplete = deepcopy(projected)
                incomplete[4][field] = won[4][field]
                self.assertEqual(self.view(incomplete, ["RouteInput57"], 21527), [])
            if not pause[2] and pause[7] and pause[7][2][1] == "send47":
                changed = deepcopy(won)
                changed[7][2][1] = "send45"
                self.assertEqual(self.view(changed, ["RouteReservation"], 21527), short)
                self.assertEqual(self.view(self.before_start(changed, at=21527), ["RouteInput57"], 21527), [])
                caught += 1
        self.assertEqual(caught, 2)
