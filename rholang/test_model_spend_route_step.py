"""A local Step, its precise answer and a later independent seal."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, helpers, model_body, model_flat, model_spend_route as routed
from . import model_spend_route_helper as helper, model_spend_route_step as step
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_helper import HelperFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = step.MODEL


def evidence(win, page, ref, exchange, writes, reads, proof, pause, sealed):
    """Intern whole slots, including the raw HTTP field, separately from the tool rows."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def journal(job, events):
        first, recorded, (kind, writer, when) = events
        return atom(job), first[0], atom(first), atom(recorded), writer, atom([kind, when])

    grant, (at, position, slot, _, phase), (old, (then, pos, count, previous, _)), (number, job, events) = reads.views[0]
    latest, (_, index, head, saved, archived) = sealed
    _, before, pin = reads.commands[1]
    item, local = proof["next"], proof["local"]
    handlers, arrival = exchange
    route = ref.command[4][2]
    facts = [
        ("Won", ref.client, route, atom(ref.grant), ref.step, ref.grant[0]),
        ("Prepared", ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        ("Rebuilt", str(item["observed"]), str(item["number"]), *item["key"], item["model_route"],
         atom(item["request_body"]), str(item["client_response"]["status"]), atom(item["client_response"]["body"]),
         "Unknown" if item["provider"] is None else "Known", item["destination"]),
        ("Observed", str(at), str(position), atom(grant), atom(slot),
         atom(model_body.response_bytes(slot[1][3][0]).hex()), atom(phase)),
        ("Confirmed", atom(["OwnerConfirmed", "send45", "held45", "owner45"])),
        ("Previous", str(then), str(pos), str(count), atom(previous), atom(old)),
        ("Pause44", atom(win.grant), atom(page)),
        ("Sealed", str(index), str(head), atom(saved), atom(archived), atom(latest)),
        ("Pause46", atom(pause)),
        (before, *map(str, pin), reads.views[1][0]),
        ("Journal", str(number[1]), *journal(job, events)),
        ("Local", str(local["observed"]), str(local["number"]), *journal(local["job"], local["events"])),
        ("Writes", *journal(*writes)),
    ]
    facts.extend(("Handler", name, str(handler.served)) for name, handler in handlers.items())
    return facts, (writes[1][0][0], ref.step, ref.grant[0], writes[1][-1][1])


class StepFixture(HelperFixture):
    model = step.MODEL
    pages = Reads

    def local46(self, noted, queued, *, writer="local46", at=21184):
        _, (held, *_), (done, *_) = self.phases(noted)
        if queued:
            held = self.apply(held, "agent", ["Buffer", "held45", "query-send"], "buffer46", 21178, "Buffered")
            confirm = ["Confirm", "held45", [["Accepted", RUN, model_flat.pack(noted[2][1]), "send45"]]]
            done = self.apply(held, "owner", confirm, "owner45", 21179, "Recorded")
        first = ["Buffered", "buffer46", 21178] if queued else ["Held", "held45", 21177]
        job = ["Buffered", ["held45", "buffer46", "query-send"], []] if queued else []
        events = [first, ["Recorded", "owner45", 21179], ["Ask", writer, at]]
        kind, local, effect, details = issue(self.model, done, "agent", ["Step"], writer, at)
        self.assertEqual((kind, details, local[2]), ("Ask", [], job))
        # The GSLT output stays private. The controller's local Ask wraps
        # the same rows in Context with an empty inner job on both paths.
        facts = model_flat.pack(done[0])
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        rule, = (v for arm in arms if (v := emitted(arm.strip(), "agent", facts, ["Step"])))
        self.assertEqual(rule, ["Ask", model_flat.pack(local[0]), ["AskModel", ["Number", 46], facts[3][1]], []])
        self.assertEqual(model_flat.pack(effect), [*rule[2][:2], ["Context", model_flat.pack(done[1]), [], facts[3][1]]])
        return done, local, [job, events]

    def pause(self, local, at=21185):
        command = ["Answer", ["Number", 46], ["Rests"]]
        kind, paused, effect, details = issue(self.model, local, "helper", command, "pause46", at)
        self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
        return paused, model_flat.pack(details)

    def stages47(self, local, at, encoding):
        paused, _ = self.pause(local, at)
        if paused[2]:
            heard = self.apply(paused, "agent", ["Resume", paused[2][1]], "resume47", at + 1, "Hear")
        else:
            event = ["Event", ["Number", 47], paused[1][1], "query-send"]
            heard = self.apply(paused, "agent", event, "event47", at + 1, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask47", at + 2, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s47", at + 3, "ModelStarted")
        report = ["ReportModel", *start(asked)[1:], "s47", ["NoReply"]]
        lost = self.apply(won, A, report, "reported47", at + 4, "ModelReported")
        answer, written = self.answer47(won, at + 4, encoding)
        claimed = self.apply(answer, "helper", ["Start", written[0][1]], "send47", at + 5, "Started")
        return paused, won, lost, answer, claimed

    def local48(self, claimed, queued, *, writer="local48", at=21194):
        send = model_flat.pack(claimed[2][1])
        held = self.apply(claimed, "owner", ["Unknown", send, "send47"], "held47", 21191, "Held")
        if queued:
            held = self.apply(held, "agent", ["Buffer", "held47", "query-send"], "input49", 21192, "Buffered")
        confirm = ["Confirm", "held47", [["Accepted", RUN, send, "send47"]]]
        done = self.apply(held, "owner", confirm, "owner47", 21193, "Recorded")
        first = ["Buffered", "input49", 21192] if queued else ["Held", "held47", 21191]
        job = ["Buffered", ["held47", "input49", "query-send"], []] if queued else []
        events = [first, ["Recorded", "owner47", 21193], ["Ask", writer, at]]
        return self.apply(done, "agent", ["Step"], writer, at, "Ask"), [["Number", 48], job, events]

    def view(self, state, command, at=21186):
        kind, same, effect, details = issue(self.model, state, "runner", command, "other", at)
        self.assertEqual((kind, same, effect, details[0]), (command[0], state, ["Quiet"], "other"))
        return model_flat.pack(details[1])

    def walk(self, local, *, after=None, gap=1, edit=None):
        reads = Reads(local, 21184, edit)

        def batch(commands):
            if after is not None and len(reads.commands) == gap:
                reads.state, reads.height = after, 21218
            return reads(commands)

        return reads, step.recover(RUN, batch, [], capacity=CAPACITY)


class StepTests(StepFixture):
    def test_before_and_after_pause_against_the_actual_writers_and_exchange(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            _, other, _, _, sent = self.note41(path, client, B if client == A else A, 1 - style)
            for mode, first, who in product(("Event", "Resume"), (A, B), (A, B)):
                turn = self.intake(sent, mode)
                _, win, *outcomes = self.outcomes(self.opened43(turn), first, style)
                state, page = self.finish(win, *outcomes)
                _, asked, won, _ = self.advance45(state, who)
                ref = self.original(asked, won, who)
                route = routed.ROUTES[who]
                exchanges = []
                for report in model_body.reports("s45"):
                    handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
                    body = model_body.response_bytes(report)
                    with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                        log = Path(root) / route
                        self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                        arrival, = helpers.read(log)
                    exchanges.append((handlers, arrival))
                for queued in (False, True):
                    seals, observations = [], []
                    for encoding, exchange in enumerate(exchanges):
                        noted, _ = self.note45(asked, won, who, encoding)
                        done, local, writes = self.local46(noted, queued)
                        reads, proof = fresh_recovery(local, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=step.recover, height=21184)
                        self.assertEqual((len(reads.commands), reads.commands[:2]), (20, [
                            ["RouteStep"], ["ReleaseHistory", "Before", [20, "ask45", "s45"]]]))
                        self.assertEqual(proof["local"], dict(number=46, observed=21184, job=writes[0], events=writes[1]))
                        for name, history in (("first", path), ("second", other), ("current", win), ("next", ref)):
                            item = proof[name]
                            self.assertEqual(item["request_body"], history.request["payload"].hex())
                            self.assertEqual((item["provider"], item["destination"]), (None, "Unknown"))
                            self.assertTrue({"command", "offer", "relay"}.isdisjoint(item))
                        self.assertEqual(reads.views[0][:3], self.view(done, ["RouteHelper"], 21184))
                        self.assertEqual(self.view(local, ["RouteHelper"]), [])
                        paused, pause = self.pause(local)
                        sealed = self.view(paused, ["RouteSealed", 20])
                        self.assertEqual(sealed[0], pause)
                        self.assertEqual(sealed[1][3:], [ref.grant, reads.views[0][1][2]])
                        self.assertEqual(self.view(paused, ["RouteSealed", 19]), [])
                        self.assertEqual(self.view(paused, ["RouteStep"]), [])
                        seals.append(sealed)
                        observations.append((win, page, ref, exchange, writes, reads, proof, pause))
                        args = reads, proof, pause, sealed
                        cases.append(evidence(win, page, ref, exchange, writes, *args))
                        controls.append((evidence(win, page, ref, exchanges[1 - encoding], writes, *args)[0], None))
                        # A different valid Step reaches the very same page.
                        _, alternate, changed = self.local46(noted, queued, writer="other46")
                        other_pause, _ = self.pause(alternate)
                        self.assertEqual(self.view(other_pause, ["RouteSealed", 20]), sealed)
                        controls.append((evidence(win, page, ref, exchange, changed, *args)[0], None))
                    self.assertEqual(seals[0][0], seals[1][0])
                    self.assertNotEqual(seals[0][1][-1], seals[1][1][-1])
                    for observation, swapped in zip(observations, reversed(seals), strict=True):
                        controls.append((evidence(*observation, swapped)[0], None))
        self.assertEqual(len(cases), 256)
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual(len(controls), 23_040)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_step.mm2", cases + controls)
            self.assertEqual(counts, dict(Held=128, Buffered=128, withheld=len(controls)))

    def test_before_pause_checks_both_journals_and_the_actual_gslt_state(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        plain = self.local46(noted, False)
        queued = self.local46(noted, True)
        for done, local, writes in (plain, queued):
            original = deepcopy(local)
            for actor in ("agent", "helper", "owner", A, B):
                self.assertEqual(issue(self.model, local, actor, ["RouteStep"], "read", 21184),
                                 ("Ignored", original, ["Quiet"], []))
            self.assertEqual(self.view(done, ["RouteStep"]), [])
            self.assertEqual(self.view(local, ["RouteStep"], 21183), [])
            self.assertEqual(self.view(local, ["RouteStep"], 21184)[3], [["Number", 46], *writes])
            self.assertEqual(local, original)
            for path in ((5, 20), (5, "routes", 20), (5, "sends", 19), (8, ("note45", "send45")),
                         (8, ("outcome43", "send43")), (9, 16)):
                missing = deepcopy(local)
                target = missing
                for field in path[:-1]:
                    target = target[field]
                del target[path[-1]]
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteStep"], "read", 21184))
        for source, keys, bad in (
            (plain, (0, 2), plain[0][0][2]), (plain, (0, 4), ["Ready"]), (plain, (0, 1), ["Turn", ["Think"]]),
            (plain, (0, 3, 1, 1, 2, 2), "other"), (plain, (4, 2, "Route", 4, 2), "East1"),
            (plain, (5, 20, 3, 0, 4), "00"), (plain, (5, 20, 2, 5), ["other"]),
            (plain, (6,), []), (plain, (6, 0, 0), "other"), (plain, (6, 1, 0), "other"),
            (plain, (6, 0, 1), 21174), (plain, (6, 1, 1), 21176), (plain, (6, 2, 1), 21178),
            (queued, (6,), plain[1][6]), (queued, (2, 1, 0), "other"), (queued, (2, 1, 1), "other"),
            (queued, (7, 0, 1), "other"), (queued, (7, 2), ["bad"]), (queued, (7, 1, 0, 0), "Held"),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 1), "other"), (queued, (7, 1, 2, 0), "Pause"),
            (queued, (7, 1, 0, 2), 21174), (queued, (7, 1, 1, 2), 21177), (queued, (7, 1, 2, 2), 21178),
        ):
            changed = [deepcopy(value) for value in source[1]]
            replace(changed, keys, bad)
            with self.subTest(keys=keys):
                self.assertEqual(self.view(changed, ["RouteStep"]), [])

    def test_worker_refuses_reordered_reused_or_inconsistent_writers(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        for queued in (False, True):
            _, local, _ = self.local46(noted, queued)
            for keys, bad in (
                ((0,), ["Number", 45]), ((1,), [] if queued else ["Buffered", ["held45", "buffer", "query-send"], []]),
                ((2, 0, 0), "Recorded"), ((2, 0, 1), "other"), ((2, 0, 2), 21174),
                ((2, 1, 1), "other"), ((2, 1, 2), 21176), ((2, 2, 0), "Pause"), ((2, 2, 2), 21178),
                ((2, 2, 2), 21185), ((2, 2, 2), True), ((2, 2, 1), "owner45"), ((2, 2, 1), "note45"),
                ((2, 2, 1), "peek-21184"), ((2, 2, 1), "peek-21186"), ((2, 2, 1), "buffer46" if queued else "send45"),
            ):
                def edit(command, reply):
                    if command == ["RouteStep"]:
                        replace(reply["details"][1][3], keys, bad)

                with self.subTest(queued=queued, keys=keys, bad=bad), self.assertRaises(ValueError):
                    self.walk(local, edit=edit)

    def test_guard_checks_cover_the_join_replay_and_every_writer(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteStep"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                ('@index <<-', '@index <-'), ("height, *result", "0, *result"))),
            ("contract routeStep(", (
                ('"NoTurn"', '"Turn"'), ("journal.nth(2)", "journal.nth(1)"), ("ref == saved", "true"),
                ("hold, a], [owner, b", "owner, a], [hold, b"), ('"Recorded"', '"Ignored"'),
                ('rewrite!("agent", before', 'rewrite!("agent", facts'), ("routeHelper!(before", "routeHelper!(facts"),
                ('"AskModel", number, rows', '"AskModel", number, []'), ("writer == hold", "true"),
                ("hold, writer", "writer, hold"), ("decision == owner", "true"), ("first < sent", "false"),
                ("confirmed < first", "false"), ("asked < confirmed", "false"), ("asked > height", "false"),
                ("number, job, events", "number, [], events"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_cross_the_new_seal_in_every_gap_with_and_without_a_queued_input(self):
        for who, encoding, queued in product((A, B), (0, 1), (False, True)):
            _, asked, won, _ = self.example(who)
            noted, _ = self.note45(asked, won, who, encoding)
            _, local, _ = self.local46(noted, queued)
            reads, original = self.walk(local)
            self.assertEqual(len(reads.commands), 20)
            for gap in range(1, 20):
                stages = self.stages47(local, 21184 + gap, 1 - encoding)
                for i, stage in enumerate(stages):
                    with self.subTest(client=who, encoding=encoding, queued=queued, gap=gap, stage=i):
                        moved, proof = self.walk(local, after=stage, gap=gap)
                        self.assertEqual(len(moved.commands), (20, 20, 22, 23, 24)[i] if gap == 1 else 20)
                        for field in ("local", "next", "current"):
                            self.assertEqual(proof[field], original[field])
                        for name in ("first", "second"):
                            self.assertEqual(proof[name]["request_body"], original[name]["request_body"])

    def test_same_input_and_exact_response_when_another_outcome_displaces_the_note(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        other, _ = self.note45(asked, won, B, 1)
        _, local, _ = self.local46(noted, True)
        _, unqueued, _ = self.local46(noted, False)
        _, alternate, _ = self.local46(other, True)
        for stage in self.stages47(unqueued, 21185, 0)[2:]:
            with self.assertRaisesRegex(ValueError, "skipped the buffered input"):
                self.walk(local, after=stage)
        for stage in self.stages47(alternate, 21185, 0)[2:]:
            with self.assertRaises(ValueError):
                self.walk(local, after=stage)
        claimed = self.stages47(local, 21185, 0)[-1]
        for stop in range(24):
            reads = Reads(local, 21184)

            def interrupt(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                if len(reads.commands) == 1:
                    reads.state, reads.height = claimed, 21218
                return reads(commands)

            with self.assertRaises(TimeoutError):
                step.recover(RUN, interrupt, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_second_step_with_both_journals_and_independent_input_writers(self):
        cases, controls = [], []
        for who, encoding, queued in product((A, B), (0, 1), (False, True)):
            _, asked, won, _ = self.example(who)
            noted, _ = self.note45(asked, won, who, encoding)
            _, local, _ = self.local46(noted, queued)
            _, original = self.walk(local)
            paused, won47, _, _, claimed = self.stages47(local, 21185, 1 - encoding)
            page = self.pause(local)[1]
            self.assertEqual(self.view(paused, ["RouteSealed", 20])[0], page)
            grant = model_flat.pack(won47[4][2]["Route"])
            for more in (False, True):
                after, journal = self.local48(claimed, more)
                reads, proof = self.walk(local, after=after)
                for name in ("local", "current", "next"):
                    self.assertEqual(proof[name], original[name])
                self.assertEqual(len(reads.commands), 25)
                self.assertEqual(reads.views[1:5], [[], [], [], []])
                self.assertEqual(reads.commands[2:7], [["RouteNext"], ["RouteAnswer"], ["RouteHelper"],
                    ["RouteStep"], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]]])
                self.assertEqual(reads.views[5][3], journal)
                cases.append(race_evidence(queued, grant, journal, page, reads, proof))
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual((len(cases), len(controls)), (16, 880))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_step_race.mm2", cases + controls)
            self.assertEqual(counts, dict(Follow=16, withheld=len(controls)))

    def test_later_step_must_explain_the_empty_helper_read(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        done, local, _ = self.local46(noted, True)
        claimed = self.stages47(local, 21185, 1)[-1]

        def race(at, *, writer="local48", stop=None):
            later, _ = self.local48(claimed, True, writer=writer, at=at)
            reads = Reads(local, 21184)

            def batch(commands):
                i = len(reads.commands)
                if i == stop:
                    raise TimeoutError
                if i == 1:
                    reads.state, reads.height = claimed, 21190
                if i == 4:
                    # The empty RouteHelper was at 21194, the second RouteStep at 21195.
                    reads.state = later
                return reads(commands)

            return step.recover(RUN, batch, [], capacity=CAPACITY)

        self.assertEqual(race(21194)["local"]["events"][-1], ["Ask", "local46", 21184])
        with self.assertRaisesRegex(ValueError, "Step after empty RouteHelper"):
            race(21195)
        for writer in ("local46", "buffer46", "input49", "send47", "owner47", "pause46", "peek-21194"):
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                race(21194, writer=writer)
        for stop in range(1, 7):
            with self.assertRaises(TimeoutError):
                race(21194, stop=stop)

        # RouteHelper's installation has no RouteStep. Its last explicit
        # empty must remain a failure without trying another command.
        later, _ = self.local48(claimed, False)
        old = Original(done, 21180)

        def previous(commands):
            if len(old.commands) == 1:
                old.state, old.height = later, 21196
            return old(commands)

        with self.assertRaisesRegex(ValueError, "missing RouteHelper evidence"):
            helper.recover(RUN, previous, [], capacity=CAPACITY)
        self.assertEqual(old.commands[-1], ["RouteHelper"])
        self.assertEqual(len(old.commands), 5)


def race_evidence(queued, grant, journal, page, reads, proof):
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    saved, (at, pos, slot, _, _), _, local = reads.views[0]
    item, recovered = proof["next"], proof["local"]
    _, before, pin = reads.commands[1]
    later, (_, position, (link, _), _, phase), (observed, (_, previous, count, old, archived)), now = reads.views[5]
    _, follow, head, target = reads.commands[6]
    source = "buffer46" if queued else "event47"
    facts = [
        ("First", str(at), str(pos), atom(saved), atom(slot), saved[3], saved[0], atom(local),
         local[1][1][1] if local[1] else "None"),
        ("Recovered", str(recovered["observed"]), *item["key"],
         atom([["Number", recovered["number"]], recovered["job"], recovered["events"]])),
        (before, *map(str, pin), "Empty" if reads.views[1] == [] else "Other"),
        *((reads.commands[i][0], "Empty" if reads.views[i] == [] else "Other") for i in (2, 3, 4)),
        ("Sealed", str(previous), str(count), atom(old), atom(archived), atom(observed)),
        ("Pause46", atom(page)), ("Resume" if queued else "Event", source),
        ("Won", grant[2], atom(grant)),
        ("Step48", atom(journal), atom(["OwnerConfirmed", "send47", "held47", "owner47"])),
        (reads.commands[5][0], str(position), atom(later), later[2], *link, atom(now), atom(phase)),
        (follow, str(head), *map(str, target), reads.views[6][0]),
    ]
    return facts, ("Follow", "ask45", "s45", source)
