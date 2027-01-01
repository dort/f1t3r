"""First runner read after input 49, with no receipt for the previous Rest."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, model_body, model_clients, model_spend_route as routed, model_spend_route_intake as intake
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_closed import ClosedFixture, Reads as Original
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = intake.MODEL


KEYS = ("first", "second", "current", "next", "result")


def atoms():
    symbols = {}

    def atom(value):
        if value is None or value == ["Unknown"]:
            return "Unknown"
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    return atom


def prior_evidence(script, ref, closed, journal, proof, atom, *, displaced=False):
    latest, prior, ((_, number), job, events), trail = closed
    page, (at, position, count, _, slot) = latest
    previous, (when, old, head, _, _) = prior
    last, rest = proof["result"], proof["prior_rest"]
    rows = [
        ("Written", script.event, atom(script.requests), atom(script.answer), atom(script.previous),
         atom(script.page), atom(script.page[0]), "pause48"),
        ("Seals", str(when), str(old), str(head), atom(previous), str(at), str(position), str(count),
         atom(page), atom(page[0]), page[0][3], atom(model_body.response_bytes(slot[1][3][0]).hex())),
        ("Archive", str(last["observed"]), str(last["number"]), last["event"],
         atom([proof[k]["request_body"] for k in KEYS]), atom(last["client_response"]["body"]),
         atom(last["checkpoint"]), atom(last["provider"]), last["destination"], atom(last["buffer"])),
        ("Projection", str(number), atom(job), atom(events), atom(trail)),
        ("Rest", str(rest["observed"]), str(rest["number"]), atom(rest["job"]), atom(rest["events"]),
         rest["pause"], rest["step"] or "Unknown", atom(rest["confirmed"])),
    ]
    if displaced:
        # A later Buffer command supersedes both input journals.
        return rows, "Unknown", "Unknown", "Unknown"
    if script.job:
        old_writer, local = "Replaced", "local48"
        new = [script.job[1], [*script.events, ["Hear", "resume49", 21200]], []]
        if ref:
            new[1].append(["Ask", ref.step, ref.height])
        rows.extend([("Buffer49", atom(script.job), atom(script.events), local, atom(21197)),
                     ("Resume49", atom(script.job), "input49", "resume49", atom(new))])
        if journal:
            rows.append(("Resumed", journal[1][4][1], atom(journal)))
    else:
        rows.append(("Event49", "event49", "query-send"))
        if script.trail:
            old_writer, local = script.writer, "local48"
            rows.append(("Resume47", old_writer, atom(script.trail), atom(script.events), local))
            if trail and trail != ["Unknown"]:
                rows.append(("Surviving", trail[1][4][1], atom(trail)))
        else:
            old_writer, local = "Event", "Unknown"
            rows.append(("Event47", "query-send"))
    who = "resume49" if script.job else "event49"
    return rows, old_writer, local, who


def evidence(script, ref, view, proof):
    """Compare private submissions and pages with both sides of the first read."""
    atom = atoms()
    closed, (facts, (_, source), journal, attempt, _) = view
    rows, old_writer, local, who = prior_evidence(script, ref, closed, journal, proof, atom)
    heard = proof["heard"]
    rows.extend([
        ("Live", source, atom(facts[3][1][1]), atom(journal), atom(attempt)),
        ("Heard", str(heard["observed"]), str(heard["number"]), heard["source"],
         atom(heard["checkpoint"]), atom(heard["buffer"])),
    ])
    if ref:
        opened = proof["asked"]
        rows.extend([
            ("Step49", ref.full[2][1], ref.step, str(ref.height), atom(ref.query), atom(ref.fields), atom(ref.prompt)),
            ("Open", str(opened["observed"]), str(opened["number"]), opened["source"], opened["step"],
             str(opened["asked"]), atom([*opened["assignment"], opened["recipe"]]), atom(opened["prompt"])),
        ])
        return rows, ("Ask", old_writer, local, who, ref.step)
    rows.append(("HearOnly", "21200", "input49" if script.job else "event49"))
    return rows, ("Hear", old_writer, local, who)


class IntakeFixture(ClosedFixture):
    def first_three(self):
        first = self.paths["Buffer", B, 1]
        _, second, *_ = self.note41(first, B, A, 0)
        _, third, *_ = self.fixture43()
        return first, second, third

    def sealed_inputs(self, prefix, client, encoding, writer):
        """Original commands and five request bodies, independent of the recovery worker."""
        resumed = writer != "event47"
        (_, _, asked), script = self.turns(resumed, who=client, encoding=encoding, writer=writer)
        old, won, previous, command, _, events = script
        fourth = self.original(old, won, client)
        _, fifth, outcomes = self.outcomes47(asked, client, encoding)
        _, (_, done, _, recorded) = self.deliveries(outcomes[-1])
        requests = [s.request["payload"].hex() for s in (*prefix, fourth, fifth)]
        trail = [command[1], [*events, ["Pause", "pause46", 21185], ["Hear", writer, 21186],
                 ["Ask", "ask47", 21187]], []] if resumed else []
        for queued, pending in ((False, done), (True, recorded)):
            _, paused, page = self.close_turn(pending)
            job = ["Buffered", ["held47", "input49", "query-send"], []] if queued else []
            kept = [["Ask", "local48", 21198], ["Pause", "pause48", 21199]] if resumed or queued else []
            if queued:
                kept = [["Buffered", "input49", 21196], ["Recorded", "owner47", 21197], *kept]
            expected = SimpleNamespace(
                requests=requests, key=[fifth.step, fifth.grant[0]], previous=previous, page=page, trail=trail,
                event=command[1][1] if resumed else writer, writer=writer, job=job, events=kept,
                answer=model_body.response_bytes(model_body.reports("s47")[encoding]).hex())
            yield queued, paused, expected


class IntakeTests(IntakeFixture):
    model = intake.MODEL
    pages = Reads

    def walk(self, state, *, at=21200, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, intake.recover(RUN, reads, [], capacity=capacity)

    def test_first_read_against_five_original_requests_and_an_unclaimed_prompt(self):
        cases, controls = [], []
        prefix = self.first_three()
        for client, encoding in product((A, B), (0, 1)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                for queued, paused, expected in self.sealed_inputs(prefix, client, encoding, writer):
                    for i, state in enumerate(self.later_states(paused, intake_at=21200)[:2]):
                        ref = self.written(state, "ask49", 21200, 21200) if i else None
                        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=intake.recover, height=21200)
                        view = reads.views[0]
                        self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteIntake"]))
                        self.assertEqual(view[0], self.view(paused, ["RouteClosed"], 21200))
                        self.assertEqual([proof[k]["request_body"] for k in KEYS], expected.requests)
                        self.assertEqual(proof["result"]["buffer"], ["Unknown"] if queued else expected.trail)
                        self.assertEqual(proof["prior_rest"]["events"], expected.events)
                        self.assertNotIn("pending_input", proof["result"])
                        self.assertEqual(proof["heard"]["buffer"], state[7] if queued else [])
                        self.assertEqual(proof["heard"]["source"], "input49" if queued else "event49")
                        self.assertEqual("asked" in proof, bool(ref))
                        if ref:
                            self.assertEqual(proof["asked"], dict(observed=21200, number=49, source=ref.full[2][1],
                                step="ask49", asked=21200, assignment=ref.fields[:3], recipe=ref.fields[3],
                                context=ref.full, prompt=ref.prompt))
                        cases.append(evidence(expected, ref, view, proof))
                        if writer == "resume47":
                            twins[queued, i] = view, proof
                        if writer == "alternate47":
                            twin = twins[queued, i]
                            self.assertEqual((view, proof) == twin, queued)
                            if not queued:
                                controls.append((evidence(expected, ref, *twin)[0], None))
                        if queued:
                            # The task and prompt are identical even if another
                            # writer resumed this buffer or it looks like Event.
                            for replacement in ("alternate49", None):
                                if replacement:
                                    other = self.apply(paused, "agent", ["Resume", expected.job[1]],
                                                       replacement, 21200, "Hear")
                                    if ref:
                                        other = self.apply(other, "agent", ["Step"], ref.step, ref.height, "Ask")
                                else:
                                    other = deepcopy(state)
                                    other[7] = []
                                changed, result = self.walk(other)
                                self.assertEqual(proof.get("asked"), result.get("asked"))
                                controls.append((evidence(expected, ref, changed.views[0], result)[0], None))
                        if ref:
                            changed = dict(proof, asked=dict(proof["asked"], prompt=ref.prompt + " "))
                            controls.append((evidence(expected, ref, view, changed)[0], None))
        self.assertEqual((len(cases), len(controls)), (48, 80))
        for rows, _ in cases:
            controls.extend(broken_relay_evidence(rows))
        self.assertEqual(len(controls), 3_632)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_intake.mm2", cases + controls)
            self.assertEqual(counts, dict(Hear=24, Ask=24, withheld=len(controls)))

    def test_first_input_survives_a_later_outcome_in_every_gap(self):
        for resumed, client in product((False, True), (A, B)):
            _, _, states = self.stages(resumed, client)
            for pending in states[1::2]:
                _, paused, _ = self.close_turn(pending)
                phases = self.later_states(paused, intake_at=21200)
                for i, initial in enumerate(phases[:2]):
                    reads, expected = self.walk(initial)
                    for stage, later in enumerate(phases[i + 1:], i + 1):
                        for gap in range(1, 22):
                            with self.subTest(resumed=resumed, client=client, queued=bool(paused[2]),
                                              opened=bool(i), stage=stage, gap=gap):
                                moved, proof = self.walk(initial, later=later, gap=gap)
                                commands = deepcopy(reads.commands)
                                if stage >= 3 and gap < 3:
                                    commands[3][2] = 22
                                self.assertEqual(moved.commands, commands)
                                self.assertEqual(moved.views[0], reads.views[0])
                                for key in ("prior_rest", "heard", "asked", "result"):
                                    self.assertEqual(proof.get(key), expected.get(key))
                                for key in KEYS:
                                    self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_sees_an_input_and_only_before_start(self):
        for resumed, queued in product((False, True), repeat=2):
            _, _, states = self.stages(resumed)
            _, paused, _ = self.close_turn(states[3 if queued else 1])
            heard, opened, *later = self.later_states(paused, intake_at=21200)
            for state in (paused, *later):
                self.assertEqual(self.view(state, ["RouteIntake"], 21220), [])
            for state in (heard, opened):
                original = deepcopy(state)
                for role in ("owner", "agent", A, B, "helper"):
                    self.assertEqual(issue(self.model, state, role, ["RouteIntake"], "read", 21200),
                                     ("Ignored", state, ["Quiet"], []))
                reads, proof = self.walk(state)
                self.assertEqual(state, original)
                self.assertFalse({"start", "grant", "command", "relay"} & proof.keys())
                self.assertEqual({c[0] for c in reads.commands}, {
                    "RouteIntake", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                    "SpendPrior", "RepairPage", "PastPair"})
                for path in ((5, 21), (5, 20), (5, "routes", 21), (5, "routes", 20), (5, "sends", 20),
                             (8, ("note45", "send45")), (8, ("note47", "send47")), (9, 17), (9, 18)):
                    broken = deepcopy(state)
                    data = broken
                    for key in path[:-1]:
                        data = data[key]
                    del data[path[-1]]
                    self.assertIsNone(issue(self.model, broken, "runner", ["RouteIntake"], "read", 21200))

    def test_opening_cannot_predate_the_last_observable_pause(self):
        _, _, (_, done, _, recorded) = self.stages(True)
        for pending in (done, recorded):
            _, paused, _ = self.close_turn(pending)
            heard, opened = self.later_states(paused, intake_at=21199)[:2]
            self.assertEqual(self.walk(opened)[1]["asked"]["asked"], 21199)
            if not paused[2]:
                # Change both the window and ModelAsk. RouteInput checks
                # the helper height but misses the older result's Pause.
                early = deepcopy(opened)
                early[2][3] -= 1
                early[6][2] -= 1
                self.assertTrue(self.view(early, ["RouteInput"], 21200))
                self.assertEqual(self.view(early, ["RouteIntake"], 21200), [])
                for path, value in (((7, 2, 1), "send45"), ((7, 2, 3), "owner45"),
                                    ((7, 2, 6, 1), "pause44"), ((7, 2), [])):
                    changed = deepcopy(heard)
                    replace(changed, path, value)
                    self.assertTrue(self.view(changed, ["RouteInput"], 21200))
                    self.assertEqual(self.view(changed, ["RouteIntake"], 21200), [])
            else:
                for path, value in (((7, 1, 3, 1), "pause46"), ((7, 1, 4, 2), 21198),
                                    ((7, 1, 5, 1), "ask47"), ((7, 2), ["Ask"])):
                    changed = deepcopy(opened)
                    replace(changed, path, value)
                    self.assertEqual(self.view(changed, ["RouteIntake"], 21200), [])

    def test_rollback_after_pause_preserves_the_old_request_but_cannot_open_a_routed_ask(self):
        for resumed in (False, True):
            _, _, (_, done, _, _) = self.stages(resumed)
            _, paused, _ = self.close_turn(done)
            heard = self.later_states(paused, intake_at=21200)[0]
            _, expected = self.walk(heard)
            restored = self.apply(paused, "owner", ["Rollback", paused[1][1]], "restore", 21200, "Restored")
            current = self.apply(restored, "agent", ["Event", ["Number", 49], "restore", "query-send"],
                                 "event49", 21200, "Hear")
            _, proof = self.walk(current)
            self.assertEqual(proof["heard"].pop("restored"), restored[1])
            self.assertEqual(proof, expected)
            asked = self.apply(current, "agent", ["Step"], "ask49", 21201, "Ask")
            self.assertEqual(self.view(asked, ["RouteIntake"], 21201), [])

    def test_worker_requires_one_history_and_disjoint_writers(self):
        _, _, (_, done, _, recorded) = self.stages(True)
        direct, opened = self.later_states(self.close_turn(done)[1], intake_at=21200)[:2]
        resumed, queued = self.later_states(self.close_turn(recorded)[1], intake_at=21200)[:2]
        for state, path, value in (
            (direct, (0, 0, 1, 0), 21199), (direct, (0, 1, 1, 2), 22), (direct, (0, 3), []),
            (direct, (1, 0, 2, 1, 1), 49.0), (direct, (1, 0, 3, 1, 1, 3), "pause46"),
            (direct, (1, 1, 1), "resume47"), (direct, (1, 1, 1), "local48"), (direct, (1, 1, 1), "peek-21200"),
            (opened, (1, 3, 0, 1), 21202), (opened, (1, 3, 0, 2), [A, "s49", 21200]),
            (opened, (1, 3, 2, 2, 2, 2), "owner47"), (opened, (1, 3, 2, 1, 1), 47),
            (resumed, (1, 2), []), (resumed, (1, 1, 1), "event49"),
            (resumed, (1, 2, 1, 0, 2), 21195), (resumed, (1, 2, 1, 2, 1), "other48"),
            (resumed, (1, 2, 1, 3, 2), 21198), (resumed, (1, 2, 1, 4, 2), 21198),
            (resumed, (1, 2, 1, 4, 1), "input49"), (resumed, (1, 2, 1, 4, 1), "ask45"),
            (queued, (1, 2, 1, 4, 2), True), (queued, (1, 2, 1, 4, 1), "ask49"),
            (queued, (1, 2, 1, 5, 1), "ask47"), (queued, (1, 2, 1, 5, 2), 21199),
            (queued, (1, 3), []), (queued, (1, 4), [["Restored", queued[1]]]),
        ):
            def edit(command, reply):
                if command == ["RouteIntake"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)
        for stop in range(22):
            reads = Reads(queued, 21200)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                intake.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        for capacity in (True, 25650):
            with self.assertRaises(ValueError):
                self.walk(queued, capacity=capacity)
        self.walk(queued, capacity=25651)

    def test_guard_the_joint_peek_and_both_projections(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteIntake"]]', (('actor == "runner"', 'actor == "owner"'), ("@journal <<-", "@journal <-"),
                                  ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeIntake(", (
                ("journal, index, height", "journal, index, 0"), ("journal.nth(2).nth(5)", "facts.nth(2)"),
                ("journal.nth(2).nth(2)", "height"), ("[], journal.nth(1)", "[], []"),
                ("slice(0, 4)", "slice(0, 5)"), ("before.nth(0)", "[]"), ("before.nth(1)", "[]"),
                ("seal != view.nth(4)", "false"), ("time.nth(1)", "height"),
                ("request, evidence, attempt, extra", "request, [], attempt, extra"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_start_49_replaces_before_the_first_read(self):
        # A comparison with private state, outside the worker. RouteGrant
        # returns the new Start and its seal but can omit the older Resume.
        for queued, peer in product((False, True), (A, B)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                (_, _, asked), _ = self.turns(writer != "event47", writer=writer)
                _, _, outcomes = self.outcomes47(asked, peer)
                _, (_, done, _, recorded) = self.deliveries(outcomes[-1])
                _, paused, _ = self.close_turn(recorded if queued else done)
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                expected = self.view(opened, ["RouteIntake"], 21220)
                for client in (A, B):
                    command = tagged(start(opened), routed.ROUTES[client])
                    won = self.apply(opened, client, command, "s49", 21220, "ModelStarted")
                    self.assertEqual(self.view(won, ["RouteIntake"], 21220), [])
                    view = self.view(won, ["RouteGrant"], 21220)
                    self.assertEqual(view[2:], [expected[1][2], expected[0][0]])
                    if writer == "resume47":
                        twins[client] = view, expected
                    if writer == "alternate47":
                        other, before = twins[client]
                        self.assertEqual(view, other)
                        self.assertEqual(expected == before, queued)

                    # Restore just the open assignment, ModelAsk and the
                    # two index fields on a private copy of the winning state.
                    grant, claim, _, seal = issue(self.model, won, "runner", ["RouteGrant"], "read", 21220)[3][1]
                    facts, store, job, decisions, index, slots, marker = won[:7]
                    _, (_, event, step), _, through, _, recipe = job
                    self.assertEqual((marker, grant, claim[0]), ([], index[2]["Route"], "Unreported"))
                    witness = ["ModelAsk", step, through - model_clients.WINDOW, ["Request", event],
                               store[1], ["At", facts[4][1]]]
                    _, (_, _, _, old, (_, (_, _, _, (_, debit)))) = seal
                    for route, budget in ((old, debit), (grant, debit), (old, index[3])):
                        prior = [*index[:2], dict(index[2], Route=route), budget]
                        copy = [facts, store, [*job[:4], [], recipe], decisions, prior, slots, witness, *won[7:]]
                        complete = route == old and budget == debit
                        self.assertEqual(copy == opened, complete)
                        self.assertEqual(self.view(copy, ["RouteIntake"], 21220), expected if complete else [])
