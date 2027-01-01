"""A later outcome, helper or Pause can win while the worker reads the sealed turn."""
from copy import deepcopy
from functools import partial
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_flat, model_spend_route as routed,
               model_spend_route_change as change, model_spend_route_rest as rest)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_pair import replace
from .test_model_spend_route_rest import Reads as Original
from .test_model_spend_route_step import StepFixture


class Reads(Original):
    model = change.MODEL

    def __init__(self, *args, later=None, gap=1, **kwargs):
        super().__init__(*args, **kwargs)
        self.later, self.gap = later, gap

    def __call__(self, commands):
        if len(self.commands) == self.gap and self.later is not None:
            self.state, self.height = self.later, 21200
        return super().__call__(commands)


def evidence(reads, proof, job, page, won, response, pause, journal):
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    (first, (_, pos, head, grant, slot)), (_, pending, _) = reads.views[0]
    i = reads.commands.index(["RouteChange"])
    phase, ((latest, (at, position, count, saved, (link, entry))), trail), (old, history) = reads.views[i]
    _, command, next_head, pin = reads.commands[i + 1]
    via, _, release = reads.views[i + 1]
    event = job[1][1] if job else "event47"
    item = proof["next"]
    facts = [
        ("First", str(pos), str(head), atom(grant), atom(slot), atom(first), grant[3], grant[0], atom(pending)),
        ("Pause46", atom(page), atom(job), event),
        ("Repeated", *map(str, history[:3]), atom(history[3]), atom(history[4]), atom(old)),
        ("Original", *item["key"], atom([item["checkpoint"], first[1]]), atom(proof["rest"]["job"]),
         item["destination"]),
        (phase, str(at), str(position), str(count), atom(saved), saved[2], *link, atom(entry[3][0]),
         atom(latest), atom([latest[1][-1], old[1]]), atom(trail)),
        ("ModelStarted", str(won[1][1]), atom(won), won[2]),
        ("AnswerModel", "47", atom(response)),
        ("Pause48", atom(pause), atom(journal)),
        (command, str(next_head), *map(str, pin), via, str(release[1][0])),
    ]
    return facts, ("Linked", "ask45", "s45", event)


class ChangeTests(StepFixture):
    model = change.MODEL
    pages = Reads

    def prepare(self, who=B, encoding=0, queued=True):
        _, asked, won, _ = self.example(who)
        noted, _ = self.note45(asked, won, who, encoding)
        _, local, (job, _) = self.local46(noted, queued)
        paused, page = self.pause(local)
        return paused, page, job, self.stages47(local, 21185, 1 - encoding)

    def finish48(self, claimed, more):
        local, (n, job, events) = self.local48(claimed, more)
        kind, after, effect, details = issue(self.model, local, "helper", ["Answer", n, ["Rests"]], "pause48", 21195)
        self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
        journal = [n, job, [*events, ["Pause", "pause48", 21195]] if more else []]
        return local, after, model_flat.pack(details), journal

    def check(self, paused, later, *, gap=1, edit=None):
        reads = Reads(paused, 21185, edit, later=later, gap=gap)
        return reads, change.recover(RUN, reads, [], capacity=CAPACITY)

    def test_both_pauses_against_the_input_commands_and_grant(self):
        cases, controls = [], []
        for who, encoding, queued in product((A, B), (0, 1), (False, True)):
            paused, page, job, (_, won, _, _, claimed) = self.prepare(who, encoding, queued)
            command = ["Resume", job[1]] if queued else ["Event", ["Number", 47], paused[1][1], "query-send"]
            heard = self.apply(paused, "agent", command, "resume47" if queued else "event47", 21186, "Hear")
            asked = self.apply(heard, "agent", ["Step"], "ask47", 21187, "Ask")
            result, same, effect, grant = issue(
                self.model, asked, A, tagged(start(asked), routed.ROUTES[A]), "s47", 21188)
            self.assertEqual((result, same, effect), ("ModelStarted", won, ["Quiet"]))
            grant = model_flat.pack(grant)
            responses = model_body.reports("s47")
            baseline = change.recover(RUN, Reads(paused, 21185), [], capacity=CAPACITY)
            for more in (False, True):
                _, after, later, journal = self.finish48(claimed, more)
                for gap in (1, 2, 3):
                    reads, proof = fresh_recovery(paused, dict(capacity=CAPACITY), pages=partial(
                        Reads, later=after, gap=gap), recover=change.recover, height=21185)
                    self.assertEqual(len(reads.commands), 23 + int(gap == 3))
                    self.assertEqual(reads.commands[-20:-18], [
                        ["RouteChange"], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]]])
                    self.assertEqual(reads.views[-20][0], "Rest")
                    for key in ("rest", "next"):
                        self.assertEqual(proof[key], baseline[key])
                    for key in ("first", "second", "current"):
                        self.assertEqual(proof[key]["request_body"], baseline[key]["request_body"])
                    args = reads, proof, job, page, grant
                    cases.append(evidence(*args, responses[1 - encoding], later, journal))
                    controls.append((evidence(*args, responses[encoding], later, journal)[0], None))
                    wrong = [*grant[:2], "event47" if queued else "buffer46", *grant[3:]]
                    controls.append((evidence(*args[:-1], wrong, responses[1 - encoding], later, journal)[0], None))
        self.assertEqual(len(cases), 48)
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual(len(controls), 2736)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_change.mm2", cases + controls)
            self.assertEqual(counts, dict(Linked=48, withheld=len(controls)))

    def test_each_phase_uses_one_snapshot_in_every_gap(self):
        for queued in (False, True):
            paused, _, _, (_, _, report, offered, started) = self.prepare(queued=queued)
            _, held, done = self.phases47(started)
            local, later, _, _ = self.finish48(started, queued)
            _, original = self.check(paused, None)
            for state, phase, command in (
                (report, "Held", "RouteNext"), (offered, "Offered", "RouteAnswer"),
                (started, "Helper", "RouteHelper"), (held, "Helper", "RouteHelper"),
                (done, "Helper", "RouteHelper"), (local, "Step", "RouteStep"), (later, "Rest", "RouteRest"),
            ):
                result = self.view(state, ["RouteChange"], 21200)
                self.assertEqual(result[:2], [phase, self.view(state, [command], 21200)])
                self.assertTrue(result[1])
                for gap in range(1, 22):
                    with self.subTest(queued=queued, phase=phase, gap=gap):
                        reads, proof = self.check(paused, state, gap=gap)
                        self.assertEqual(len(reads.commands), 23 if gap < 3 else 24 if gap == 3 else 22)
                        self.assertEqual(reads.commands.count(["RouteChange"]), int(gap <= 3))
                        self.assertEqual(proof["rest"], original["rest"])
                        self.assertEqual(proof["next"], original["next"])

    def phases47(self, started):
        send = model_flat.pack(started[2][1])
        held = self.apply(started, "owner", ["Unknown", send, "send47"], "held47", 21191, "Held")
        confirm = ["Confirm", "held47", [["Accepted", RUN, send, "send47"]]]
        return started, held, self.apply(held, "owner", confirm, "owner47", 21193, "Recorded")

    def test_only_the_new_report_or_note_has_to_explain_the_first_observation_of_21(self):
        paused, _, _, (_, _, report, offered, started) = self.prepare()
        _, after, _, _ = self.finish48(started, True)

        def race(at, outcome):
            reads = Reads(paused, 21185)

            def batch(commands):
                if len(reads.commands) == 2:
                    reads.state, reads.height = outcome, at - 2
                if len(reads.commands) == 3:
                    reads.state, reads.height = (report if outcome is report else after), 21193
                return reads(commands)

            return change.recover(RUN, batch, [], capacity=CAPACITY)

        for state in (report, offered):
            self.assertEqual(race(21189, state)["next"]["head"], 20)
            with self.assertRaises(ValueError):
                race(21188, state)
        # The helper at 21190 and Pause at 21195 both followed the first
        # observation of 21. Neither had to exist when the Note landed.
        self.assertEqual(self.view(after, ["RouteChange"], 21196)[0], "Rest")
        old = Original(paused, 21185)

        def earlier_copy(commands):
            if len(old.commands) == 1:
                old.state, old.height = after, 21200
            return old(commands)

        with self.assertRaisesRegex(ValueError, "missing RouteStep evidence"):
            rest.recover(RUN, earlier_copy, [], capacity=CAPACITY)
        self.assertEqual(old.commands[-1], ["RouteStep"])

    def test_reject_changes_to_either_seal_and_the_input_between_them(self):
        paused, _, _, stages = self.prepare()
        _, after, _, _ = self.finish48(stages[-1], True)
        for alternate in (self.prepare(queued=False), self.prepare(encoding=1)):
            _, wrong, _, _ = self.finish48(alternate[-1][-1], True)
            with self.assertRaises(ValueError):
                self.check(paused, wrong)
        for keys, wrong in (
            ((0,), "Helper"), ((2, 0, 0, 3), "other"), ((2, 1, 2), 20), ((2, 1, 3, 0), "other"),
            ((2, 1, 4, 1, 3, 0), model_body.reports("s45")[1]),
            ((1, 0, 0, 0, 3), "other"), ((1, 0, 0, 1, 4, 3), "other"),
            ((1, 0, 1, 3, 4, 2), "West1"), ((1, 0, 1, 4, 0, 0), "other"),
            ((1, 0, 1, 4, 1, 1, 5), ["other"]), ((1, 0, 1, 4, 1, 3, 0), ["NoReply"]),
            ((1, 1, 0, 1), 46), ((1, 1, 1), []), ((1, 1, 2, 3, 2), 21205),
            ((1, 1, 2, 2, 1), "s47"), ((1, 1, 2, 2, 1), "local46"), ((1, 1, 2, 2, 1), "buffer46"),
            ((1, 1, 2, 2, 1), "peek-21203"), ((1, 1, 2, 2, 1), "pause46"),
        ):
            def edit(command, reply):
                if command == ["RouteChange"]:
                    replace(reply["details"][1], keys, wrong)

            with self.subTest(keys=keys, wrong=wrong), self.assertRaises(ValueError):
                self.check(paused, after, edit=edit)
        for stop in range(24):
            reads = Reads(paused, 21185, later=after, gap=3)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                change.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_runner_peeks_both_seals_and_cannot_replace_a_missing_record(self):
        _, _, _, (_, started, _, _, claimed) = self.prepare()
        self.assertEqual(self.view(started, ["RouteChange"], 21200), [])
        _, after, _, _ = self.finish48(claimed, True)
        original = deepcopy(after)
        for actor in ("agent", "helper", "owner", A, B):
            self.assertEqual(issue(self.model, after, actor, ["RouteChange"], "read", 21200),
                             ("Ignored", original, ["Quiet"], []))
        for key in ((5, 20), (5, 21), (5, "routes", 20), (5, "routes", 21), (5, "sends", 20),
                    (8, ("note45", "send45")), (8, ("note47", "send47")), (9, 17), (9, 18)):
            missing = deepcopy(after)
            data = missing
            for name in key[:-1]:
                data = data[name]
            del data[key[-1]]
            with self.subTest(key=key):
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteChange"], "read", 21200))
        self.assertEqual(after, original)

    def test_guard_checks_for_selection_and_previous_page(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteChange"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                  ('@index <<-', '@index <-'), ("height, *result", "0, *result"))),
            ("contract routeChange(", (
                ('["Reported"', '["Other"'), ('"Offered", _', '"Started", _'), ('["NoTurn"]', '["Turn"]'),
                ('"Rest"]], _', '"Think"]], _'), ('selected!("Helper")', 'selected!("Step")'),
                ('routeNext!(facts', 'routeNext!([]'), ('routeStep!(facts', 'routeStep!([]'),
                ('routeAnswer!(facts', 'routeAnswer!([]'), ('routeHelper!(facts', 'routeHelper!([]'),
                ('routeRest!(facts', 'routeRest!([]'), ("routeSealed!(rows", "routeSealed!([]"),
                ("count - 1", "count"), ("previous != []", "true"), ("phase, view, previous", "phase, view, []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
