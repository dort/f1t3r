"""First read after Event or Resume, before or after the open Step for 47."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, model_body, model_flat, model_spend_route as routed, model_spend_route_input as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_pair import replace
from .test_model_spend_route_step import Reads as Original, StepFixture


class Reads(Original):
    model = intake.MODEL

    def __init__(self, *args, later=None, gap=1, **kwargs):
        super().__init__(*args, **kwargs)
        self.later, self.gap = later, gap

    def __call__(self, commands):
        if self.later is not None and len(self.commands) == self.gap:
            self.state, self.height = self.later, 21220
        return super().__call__(commands)


def evidence(prior, response, page, command, writer, journal, state, reference, view, proof, *, rollback=None):
    """Keep actual commands and the independently expanded prompt outside the worker."""
    symbols = {}

    def atom(value):
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    facts, (_, event), trail, attempt, (sealed, (at, pos, count, grant, (_, entry))), *extra = view
    item, heard = proof["next"], proof["heard"]
    phase = "Restored" if rollback else "Ask" if reference else "Hear"
    observed_phase = extra[0][0] if extra else "Ask" if attempt else "Hear"
    expected = [
        ("ModelStarted", "45", atom(prior.grant), prior.step, prior.grant[0], atom(prior.request["payload"].hex())),
        ("AnswerModel", "45", atom(model_body.response_bytes(response).hex())),
        ("Pause46", atom(page), atom(page[0])),
        ("Command", phase, atom(model_flat.pack(state[0])), atom(reference.query if reference else [])),
    ]
    observed = [
        ("Seal", str(at), str(pos), str(count), atom(grant), atom(model_body.response_bytes(entry[3][0]).hex()),
         atom(sealed), atom(sealed[0])),
        (item["status"], str(item["observed"]), str(item["number"]), *item["key"], atom(item["request_body"]),
         atom(item["client_response"]["body"]), item["destination"]),
        ("State", str(at), observed_phase, atom(facts), event, atom(facts[3][1][1]), atom(trail),
         atom(attempt)),
        ("Observed", str(heard["observed"]), str(heard["number"]), heard["source"], atom(heard["checkpoint"]),
         atom(heard["buffer"])),
    ]
    if journal:
        hold, source, text = command[1]
        expected.extend([("Buffer", source, hold, text), ("Resume", source, hold, writer, atom(journal))])
        if trail:
            observed.append(("Journal", trail[0][1], trail[1][4][1], atom(trail)))
    else:
        source = writer
        expected.append(("Event", str(command[1][1]), writer, command[3]))
    action = (phase, command[0], source, writer)
    if rollback:
        expected.extend([("Rollback", atom(prior.store), rollback, atom(state[1])),
                         ("EventTarget", writer, command[2])])
        if extra:
            current = extra[0][1]
            observed.append(("Stores", str(at), atom(entry[1][3][1]), current[1], atom(current)))
        if "restored" in heard:
            observed.append(("Fallback", str(heard["observed"]), heard["restored"][1], atom(heard["restored"])))
        action += (rollback,)
    if reference:
        opened = proof["asked"]
        expected.append(("Step", str(reference.number), reference.full[2][1], reference.step,
                         str(reference.height), atom(reference.fields), atom(reference.query), atom(reference.prompt)))
        observed.append(("Open", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
                         str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]), atom(opened["prompt"])))
        action += (reference.step,)
    return expected + observed, action


class InputFixture(StepFixture):
    model = intake.MODEL
    pages = Reads

    def turns(self, queued, *, who=B, encoding=0, writer=None, step="ask47", at=21187):
        _, old, won, _ = self.example(who)
        noted, _ = self.note45(old, won, who, encoding)
        _, local, (job, events) = self.local46(noted, queued)
        paused, page = self.pause(local)
        writer = writer or ("resume47" if queued else "event47")
        command = ["Resume", job[1]] if queued else ["Event", ["Number", 47], paused[1][1], "query-send"]
        heard = self.apply(paused, "agent", command, writer, 21186, "Hear")
        self.apply(heard, "agent", command, "duplicate", 21186, "Ignored")
        asked = self.apply(heard, "agent", ["Step"], step, at, "Ask")
        self.apply(asked, "agent", ["Step"], "duplicate", at, "Ignored")
        self.assertEqual(paused[4], asked[4])
        return (paused, heard, asked), (old, won, page, command, writer, events)

    def later(self, asked, *, client=A, started=21188, winner="s47", outcome_at=None):
        when = started + 1 if outcome_at is None else outcome_at
        won = self.apply(asked, client, tagged(start(asked), routed.ROUTES[client]), winner, started, "ModelStarted")
        report = ["ReportModel", *start(asked)[1:], winner, ["NoReply"]]
        held = self.apply(won, client, report, "reported47", when, "ModelReported")
        command = ["AnswerModel", *start(asked)[1:], winner, ["Wants", "open_tasks"], model_body.reports(winner)[1]]
        offered = self.apply(won, client, command, "note47", when, "Note")
        send = model_flat.pack(offered[2][1])
        claimed = self.apply(offered, "helper", ["Start", send], "send47", when + 1, "Started")
        return won, held, offered, claimed

    def finish47(self, claimed, *, buffer):
        send = model_flat.pack(claimed[2][1])
        pending = self.apply(claimed, "owner", ["Unknown", send, "send47"], "held47", 21213, "Held")
        if buffer:
            pending = self.apply(pending, "agent", ["Buffer", "held47", "query-send"], "input49", 21214, "Buffered")
        confirm = ["Confirm", "held47", [["Accepted", RUN, send, "send47"]]]
        done = self.apply(pending, "owner", confirm, "owner47", 21215, "Recorded")
        local = self.apply(done, "agent", ["Step"], "local48", 21216, "Ask")
        pause = ["Answer", ["Number", 48], ["Rests"]]
        after = self.apply(local, "helper", pause, "pause48", 21217, "Pause")
        return local, after


class InputTests(InputFixture):
    def walk(self, state, *, at=21187, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, intake.recover(RUN, reads, [], capacity=capacity)

    def test_both_first_observations_against_original_commands_and_pause_pages(self):
        cases, controls = [], []
        for who, encoding, queued in product((A, B), (0, 1), (False, True)):
            siblings = {}
            for writer in (("resume47", "alternate47") if queued else ("event47",)):
                states, original = self.turns(queued, who=who, encoding=encoding, writer=writer)
                paused, heard, asked = states
                old, won, page, command, _, events = original
                prior = self.original(old, won, who)
                opened = self.written(asked, step="ask47", height=21187, at=21187)
                self.assertEqual(len(opened.full[3]), 79)
                self.assertEqual(opened.full[3], [["User", "query-send"], *page[1][:-1], *prior.full[3][1:]])
                seal = self.view(paused, ["RouteSealed", 20], 21185)
                rows = [*events, ["Pause", "pause46", 21185], ["Hear", writer, 21186]]
                for state, at, ref in ((heard, 21186, None), (asked, 21187, opened)):
                    if ref:
                        rows.append(["Ask", "ask47", 21187])
                    journal = [command[1], deepcopy(rows), []] if queued else []
                    source = command[1][1] if queued else writer
                    reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=intake.recover, height=at)
                    self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteInput"], 22))
                    view = reads.views[0]
                    self.assertEqual(view[:4], [model_flat.pack(state[0]), ["Request", source], journal,
                                                ref.query if ref else []])
                    self.assertEqual(view[4], [seal[0], [at, *seal[1][1:]]])
                    self.assertEqual(proof["heard"], dict(observed=at, number=47, source=source,
                                                         checkpoint=page[0], buffer=journal))
                    self.assertEqual(proof["next"]["request_body"], prior.request["payload"].hex())
                    for key in ("first", "second", "current", "next"):
                        self.assertIsNone(proof[key]["provider"])
                        self.assertEqual(proof[key]["destination"], "Unknown")
                    self.assertEqual("asked" in proof, ref is not None)
                    if ref:
                        self.assertEqual(proof["asked"], dict(observed=at, number=47, source=source, step=ref.step,
                            asked=ref.height, assignment=ref.fields[:3], recipe=ref.fields[3],
                            context=ref.full, prompt=ref.prompt))
                    responses = model_body.reports("s45")
                    args = page, command, writer, journal, state, ref
                    cases.append(evidence(prior, responses[encoding], *args, view, proof))
                    controls.append((evidence(prior, responses[1 - encoding], *args, view, proof)[0], None))
                    if queued:
                        # Without this journal the bare request could also
                        # be an Event. Only the independent script rules it out.
                        missing = deepcopy(state)
                        missing[7] = []
                        other, result = self.walk(missing, at=at)
                        self.assertEqual(result["heard"]["buffer"], [])
                        controls.append((evidence(prior, responses[encoding], *args, other.views[0], result)[0], None))
                    if at in siblings:
                        # Both histories are valid. Only row five and the
                        # independent Resume distinguish the two writers.
                        other, recovered = siblings[at]
                        changed = deepcopy(other)
                        changed[2][1][4][1] = writer
                        self.assertEqual(changed, view)
                        self.assertEqual(recovered.get("asked"), proof.get("asked"))
                        controls.append((evidence(prior, responses[encoding], *args, other, recovered)[0], None))
                    siblings[at] = view, proof
        self.assertEqual((len(cases), len(controls)), (24, 48))
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual(len(controls), 1584)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_input.mm2", cases + controls)
            self.assertEqual(counts, dict(Hear=12, Ask=12, withheld=len(controls)))

    def test_first_phase_survives_an_append_in_every_gap(self):
        for queued in (False, True):
            (_, heard, asked), _ = self.turns(queued)
            # The final gap starts no later than 21207. Even the last
            # successful Before can therefore precede this new debit.
            won, held, offered, claimed = self.later(asked, started=21210)
            local, after = self.finish47(claimed, buffer=not queued)
            for state, at in ((heard, 21186), (asked, 21187)):
                _, baseline = self.walk(state, at=at)
                for later, phase in ((won, None), (held, "Held"), (offered, "Offered"),
                                     (claimed, "Helper"), (local, "Step"), (after, "Rest")):
                    for gap in range(1, 22):
                        with self.subTest(queued=queued, at=at, phase=phase, gap=gap):
                            reads, proof = self.walk(state, at=at, later=later, gap=gap)
                            changed = phase is not None and gap <= 3
                            self.assertEqual(len(reads.commands), 22 + changed * (1 + (gap == 3)))
                            self.assertEqual(reads.commands.count(["RouteChange"]), int(changed))
                            if changed:
                                self.assertEqual(reads.views[reads.commands.index(["RouteChange"])][0], phase)
                            self.assertEqual(proof["heard"], baseline["heard"])
                            self.assertEqual(proof.get("asked"), baseline.get("asked"))
                            self.assertEqual(proof["next"], baseline["next"])
                            for key in ("first", "second", "current"):
                                self.assertEqual(proof[key]["request_body"], baseline[key]["request_body"])

    def test_existing_step_and_start_bounds_are_different_from_hear(self):
        for queued in (False, True):
            (_, heard, asked), _ = self.turns(queued)
            _, held, offered, claimed = self.later(asked)
            local, (n, _, _) = self.local48(claimed, True)
            after = self.apply(local, "helper", ["Answer", n, ["Rests"]], "pause48", 21195, "Pause")
            for later in (held, offered, after):
                self.walk(heard, at=21187, later=later)
                self.walk(asked, at=21188, later=later)
                with self.assertRaisesRegex(ValueError, "later Ask predates"):
                    self.walk(heard, at=21188, later=later)
                with self.assertRaisesRegex(ValueError, "Start predates"):
                    self.walk(asked, at=21189, later=later)
            # Same input, but an independently valid Step or a later Ask
            # height. Both are possible after Hear, neither after Ask.
            for step, when in (("alternate", 21187), ("ask47", 21188)):
                other = self.apply(heard, "agent", ["Step"], step, when, "Ask")
                for later in self.later(other, started=21189)[1:]:
                    self.walk(heard, at=21186, later=later)
                    with self.assertRaises(ValueError):
                        self.walk(asked, later=later)
            # Either client can win once the preference window has ended.
            for later in self.later(asked, client=B, started=21192)[1:]:
                self.walk(asked, at=21192, later=later)
            (_, _, alternate), _ = self.turns(not queued)
            for later in self.later(alternate)[1:]:
                for state in (heard, asked):
                    with self.assertRaises(ValueError):
                        self.walk(state, later=later)

    def test_reject_changed_input_journal_seal_and_assignment(self):
        (_, heard, asked), _ = self.turns(True)
        for keys, value in (
            ((0, 1), ["Turn", ["Think"]]), ((0, 3, 1, 1, 3), "pause44"), ((1, 1), "resume47"),
            ((2, 0, 1), "event47"), ((2, 1, 0, 1), "resume47"), ((2, 1, 1, 1), "confirm41"),
            ((2, 1, 2, 1), "ask47"), ((2, 1, 3, 1), "other"), ((2, 1, 4, 0), "Ask"),
            ((2, 1, 4, 1), "local46"), ((2, 1, 4, 1), "buffer46"), ((2, 1, 4, 1), "peek-21187"),
            ((2, 1, 4, 1), "ask43"), ((2, 1, 4, 2), 21184), ((2, 1, 4, 2), 21188),
            ((2, 1, 5, 1), "other"), ((2, 1, 5, 2), 21186), ((2, 1, 5, 2), 21187.0),
            ((3,), []), ((3, 0, 0), B), ((3, 0, 1), 21190), ((3, 0, 2), [A, "s47", 21187]),
            ((3, 0, 3), "Spaced1"), ((3, 1), "other"), ((3, 2, 1, 1), 45),
            ((3, 2, 2, 1, 1), "other"), ((3, 2, 2, 2, 1), "event47"), ((3, 2, 2, 3, 1, 3), "other"),
            ((4, 0, 0, 3), "other"), ((4, 1, 2), 21), ((4, 1, 3, 0), "s47"),
        ):
            def edit(command, reply):
                if command == ["RouteInput"]:
                    replace(reply["details"][1], keys, value)

            with self.subTest(keys=keys, value=value), self.assertRaises(ValueError):
                self.walk(asked, edit=edit)
        for state in (heard, asked):
            with self.assertRaises(ValueError):
                self.walk(state, capacity=1)
            with self.assertRaises(ValueError):
                self.walk(state, capacity=True)
        _, _, offered, _ = self.later(asked, started=21210)
        for stop in range(24):
            reads = Reads(asked, 21187, later=offered, gap=3)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                intake.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_one_runner_snapshot_replays_hear_without_advancing_the_cell(self):
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for queued in (False, True):
            (paused, heard, asked), _ = self.turns(queued)
            original = deepcopy((paused, heard, asked))
            before = model_flat.pack(paused[0])
            rule, = (v for arm in arms if (v := emitted(arm.strip(), "agent", before, ["Event", "query-send"])))
            self.assertEqual(rule, ["Hear", model_flat.pack(heard[0]), ["Quiet"], []])
            for state in (paused, *self.later(asked)):
                self.assertEqual(self.view(state, ["RouteInput"], 21191), [])
            for state in (heard, asked):
                for actor in ("agent", "helper", "owner", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteInput"], "read", 21187),
                                     ("Ignored", state, ["Quiet"], []))
                expected = self.view(state, ["RouteInput"], 21187)
                self.assertTrue(expected)
                for path in ((5, 20), (5, "routes", 20), (8, ("note45", "send45")), (9, 17)):
                    missing = deepcopy(state)
                    data = missing
                    for key in path[:-1]:
                        data = data[key]
                    del data[path[-1]]
                    self.assertIsNone(issue(self.model, missing, "runner", ["RouteInput"], "read", 21187))
                if not queued:
                    self.assertEqual(len(state[7][1]), 6)
                    self.assertEqual(expected[2], [])
                    clean = deepcopy(state)
                    clean[7] = []
                    self.assertEqual(self.view(clean, ["RouteInput"], 21187), expected)
                for path, wrong in (
                    ((4, 3, 1), 2), ((4, 1, 1), "s47"), ((1, 1), "other"),
                    ((7, 1, 3, 1), "other" if queued else "pause46"),
                    ((7, 1, 4, 2), 21188) if queued else ((7, 0, 1), "event47"),
                ):
                    changed = deepcopy(state)
                    replace(changed, path, wrong)
                    self.assertEqual(self.view(changed, ["RouteInput"], 21187), [])
            for path, wrong in (((6, 1), "other"), ((6, 2), 21186), ((6, 3, 1), "other"),
                                ((2, 5), "Spaced1"), ((7, 1, 5, 1), "other" if queued else "ask47")):
                changed = deepcopy(asked)
                replace(changed, path, wrong)
                self.assertEqual(self.view(changed, ["RouteInput"], 21187), [])
            self.assertEqual(original, (paused, heard, asked))

    def test_event_after_rollback_keeps_the_archive_and_no_routed_question(self):
        cases, controls = [], []
        for who, encoding in product((A, B), (0, 1)):
            (paused, ordinary, opened), (old, won, page, *_) = self.turns(False, who=who, encoding=encoding)
            prior = self.original(old, won, who)
            response = model_body.reports("s45")[encoding]
            rollback = ["Rollback", paused[1][1]]
            (queued, resumed, _), _ = self.turns(True, who=who, encoding=encoding)
            self.apply(queued, "owner", rollback, "blocked", 21186, "Ignored")
            other = None
            for writer in ("restore46", "another46"):
                restored = self.apply(paused, "owner", rollback, writer, 21186, "Restored")
                command = ["Event", ["Number", 47], writer, "query-send"]
                heard = self.apply(restored, "agent", command, "event47", 21187, "Hear")
                asked = self.apply(heard, "agent", ["Step"], "ask47", 21188, "Ask")
                self.assertEqual(asked[2], ["Question", "event47", "ask47"])
                self.assertEqual(self.view(asked, ["RouteInput"], 21188), [])
                reads, proof = fresh_recovery(heard, dict(capacity=CAPACITY), pages=Reads,
                                              recover=intake.recover, height=21187)
                self.assertEqual((len(reads.commands), reads.views[0][-1]), (22, ["Restored", restored[1]]))
                self.assertEqual(proof["heard"]["restored"], restored[1])
                self.assertEqual(proof["next"]["request_body"], prior.request["payload"].hex())
                self.assertEqual(proof["next"]["context"][1], prior.store)
                self.assertNotIn("asked", proof)
                args = prior, response, page, command, "event47", [], heard, None
                cases.append(evidence(*args, reads.views[0], proof, rollback=writer))
                if other:
                    controls.append((evidence(*args, *other, rollback=writer)[0], None))
                other = reads.views[0], proof
                direct, result = self.walk(ordinary)
                controls.append((evidence(*args, direct.views[0], result, rollback=writer)[0], None))

                def append_store(signal, reply):
                    if signal == ["RouteInput"]:
                        reply["details"][1].append(["Restored", restored[1]])

                for state in (opened, resumed):
                    with self.assertRaises(ValueError):
                        self.walk(state, edit=append_store)
                for key, wrong in ((0, 4), (1, "event47"), (1, "pause46"), (1, "ask43"),
                                   (1, "peek-21187"), (2, []), (3, prior.store[3]), (4, [])):
                    def edit(signal, reply):
                        if signal == ["RouteInput"]:
                            reply["details"][1][-1][1][key] = wrong

                    with self.assertRaises(ValueError):
                        self.walk(heard, edit=edit)
                for later in self.later(opened)[1:]:
                    with self.assertRaisesRegex(ValueError, "restored tool"):
                        self.walk(heard, later=later)
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual((len(cases), len(controls)), (8, 540))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_input.mm2", cases + controls)
            self.assertEqual(counts, dict(Restored=8, withheld=len(controls)))

    def test_route_next_after_start_cannot_distinguish_the_two_resume_writers(self):
        for client, at in ((A, 21188), (B, 21192)):
            observations = []
            for writer in ("resume47", "alternate47"):
                (_, _, asked), _ = self.turns(True, writer=writer)
                won, *_ = self.later(asked, client=client, started=at)
                self.assertEqual(won[6], [])
                self.assertEqual(won[7][1][4][1], writer)
                self.assertEqual(self.view(won, ["RouteInput"], at), [])
                grant, claim, seal = self.view(won, ["RouteNext"], at)
                self.assertEqual((grant[2], claim[:3], seal[1][:3]),
                                 ("buffer46", ["Unreported", at, 20], [at, 20, 20]))
                observations.append([grant, claim, seal])
            self.assertEqual(*observations)

    def test_rendered_guard_keeps_the_projection_and_both_replays(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteInput"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                 ('@index <<-', '@index <-'), ("height, *result", "0, *result"))),
            ("contract routeInput(", (
                ("source == event", "true"), ("counter == [", "counter != ["), ("beforeAsk!(journal.nth(1)", "beforeAsk!([]"),
                ("queryAttempt!(facts", "queryAttempt!([]"), ('modelStep!("agent"', 'modelStep!("owner"'),
                ("waiting == job", "true"), ("old != source", "true"), ("input == source", "true"),
                ("resumed < when", "resumed > when"), ("resumed > limit", "resumed > height"),
                ('rewrite!("agent"', 'rewrite!("owner"'), ("routeRest!(before", "routeRest!(facts"),
                ("[journal.nth(0), prior, []]", "journal"), ("source != previous", "true"),
                ("store == original", "true"), ("origin == base", "true"), ("evidence, attempt", "[], attempt"),
                ("[attempt, evidence, original]", "[[], [], original]"), ("fallback != []", "true"),
                ("revision + 1", "revision"), ("fallback, [], rows", "fallback, [], []"),
                ('["Restored", store]', '["Restored", original]'))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
