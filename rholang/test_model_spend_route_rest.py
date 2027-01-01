"""Recover at Rest with no local receipts, then race another turn at every read."""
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
from . import model_spend_route_rest as rest
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_pair import replace
from .test_model_spend_route_step import Reads as Original, StepFixture
from .test_query_start import CHECKOUT


class Reads(Original):
    model = rest.MODEL


def evidence(win, page, ref, exchange, writes, pause, reads, proof):
    """Intern full terms independently, including the raw HTTP response and both page identities."""
    symbols = {}

    def atom(value):
        if value == []:
            return "Empty"
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def pair(grant):
        return atom([grant[3], grant[0]])

    ((latest, (at, pos, count, grant, (link, entry))), (number, job, events)), old, history, path = reads.views[:4]
    earlier, item, local = proof["current"], proof["next"], proof["rest"]
    _, before, pin = reads.commands[3]
    via, (row,), released = path
    handlers, arrival = exchange
    route = ref.command[4][2]
    expected, trail = writes
    label = "Queued" if expected else "Ordinary"
    response = item["client_response"]
    facts = [
        ("Pause44", atom(page), atom(page[0])),
        ("PastPage", atom(reads.commands[1][1]), atom(old)),
        ("Won43", atom(win.grant), pair(win.grant), atom(win.request["payload"].hex())),
        ("RouteHistory", *map(str, history[:3]), atom(history[3]), pair(history[3])),
        ("Earlier", str(earlier["observed"]), str(earlier["number"]), atom(earlier["key"]),
         atom(earlier["request_body"]), atom(earlier["checkpoint"])),
        (via, str(row[0][0]), atom(row[0][1:]), str(released[1][0]), str(released[2])),
        ("Won45", atom(ref.grant), route, ref.step, ref.grant[0]),
        ("Prepared", ref.client, route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        (before, *map(str, pin)),
        (item["status"], str(item["observed"]), str(item["number"]), *item["key"], item["model_route"],
         atom(item["request_body"]), str(response["status"]), atom(response["body"]),
         "Unknown" if item["provider"] is None else "Known", item["destination"]),
        ("Pause46", atom(pause), atom(pause[1][-1]), pause[0][3]),
        ("Seal", str(at), str(pos), str(count), atom(grant), atom(link),
         atom(model_body.response_bytes(entry[3][0]).hex()), atom(latest), latest[0][3]),
        ("Confirmation", item["checkpoint"][3], *item["delivery_status"]),
        ("Writes", label, "pause46", atom(expected), atom(trail)),
        ("Journal", str(number[1]), atom(job), atom(events)),
        ("Rest", str(local["observed"]), str(local["number"]), atom(local["job"]), atom(local["events"])),
    ]
    facts.extend(("Handler", name, str(handler.served)) for name, handler in handlers.items())
    return facts, (label, ref.step, ref.grant[0], atom(trail) if expected else "Unknown")


class RestTests(StepFixture):
    model = rest.MODEL
    pages = Reads

    def sealed(self, noted, queued, *, writer="local46"):
        _, local, (job, events) = self.local46(noted, queued, writer=writer)
        paused, page = self.pause(local)
        # Compare the actual emitted Pause against the rows before packing the page.
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        facts = model_flat.pack(local[0])
        command = ["Answer", ["Number", 46], ["Rests"]]
        rule, = (v for arm in arms if (v := emitted(arm.strip(), "helper", facts, command)))
        restored = model_flat.pack(paused[0])
        restored[3][1] = page[1]
        self.assertEqual(rule, ["Pause", restored, ["Quiet"], []])
        return local, paused, page, [job, [*events, ["Pause", "pause46", 21185]] if queued else []]

    def walk_rest(self, state, *, at=21185, later=None, gap=1, edit=None, seal=False, stop=None, capacity=CAPACITY):
        reads = (Original if seal else Reads)(state, at, edit)

        def batch(commands):
            if len(reads.commands) == stop:
                raise TimeoutError
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, at + 40
            return reads(commands)

        recover = rest.recover_seal if seal else rest.recover
        return reads, recover(RUN, batch, [], capacity=capacity)

    def test_cold_requests_against_original_writers_and_handler(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            _, other, _, _, sent = self.note41(path, client, B if client == A else A, 1 - style)
            for mode, first, who in product(("Event", "Resume"), (A, B), (A, B)):
                turn = self.intake(sent, mode)
                _, win, *outcomes = self.outcomes(self.opened43(turn), first, style)
                state, page = self.finish(win, *outcomes)
                _, asked, won, _ = self.advance45(state, who)
                ref = self.original(asked, won, who)
                route = ref.command[4][2]
                exchanges = []
                for report in model_body.reports("s45"):
                    handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
                    body = model_body.response_bytes(report)
                    with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                        log = Path(root) / route
                        self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                        arrival, = helpers.read(log)
                    exchanges.append((handlers, arrival))
                for encoding, exchange in enumerate(exchanges):
                    noted, _ = self.note45(asked, won, who, encoding)
                    for queued in (False, True):
                        _, paused, pause, writes = self.sealed(noted, queued)
                        reads, proof = fresh_recovery(paused, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=rest.recover, height=21185)
                        self.assertEqual((len(reads.commands), reads.commands[:4]), (22, [
                            ["RouteRest"], ["PastPage", page[0]], ["RouteHistory", 19],
                            ["ReleaseHistory", "Before", [20, "ask45", "s45"]]]))
                        self.assertEqual(reads.views[0][0], self.view(paused, ["RouteSealed", 20], 21185))
                        self.assertEqual(reads.views[1], page)
                        self.assertEqual(proof["rest"], dict(observed=21185, number=46, job=writes[0], events=writes[1]))
                        for name, original in (("first", path), ("second", other), ("current", win), ("next", ref)):
                            item = proof[name]
                            self.assertEqual(item["request_body"], original.request["payload"].hex())
                            self.assertEqual((item["provider"], item["destination"]), (None, "Unknown"))
                            self.assertTrue({"command", "offer", "relay"}.isdisjoint(item))
                        args = pause, reads, proof
                        cases.append(evidence(win, page, ref, exchange, writes, *args))
                        controls.append((evidence(win, page, ref, exchanges[1 - encoding], writes, *args)[0], None))
                        _, alternate, _, changed = self.sealed(noted, queued, writer="different46")
                        self.assertEqual(self.view(alternate, ["RouteSealed", 20], 21185), reads.views[0][0])
                        different = self.view(alternate, ["RouteRest"], 21185)
                        self.assertEqual(different != reads.views[0], queued)
                        if queued:
                            controls.append((evidence(win, page, ref, exchange, changed, *args)[0], None))
        self.assertEqual((len(cases), len(controls)), (256, 384))
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual(len(controls), 25_216)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_rest.mm2", cases + controls)
            self.assertEqual(counts, dict(Ordinary=128, Queued=128, withheld=len(controls)))

    def test_existing_readers_start_at_either_head_even_after_a_second_local_step(self):
        for who, encoding, queued in product((A, B), (0, 1), (False, True)):
            _, asked, won, _ = self.example(who)
            noted, _ = self.note45(asked, won, who, encoding)
            local, paused, _, _ = self.sealed(noted, queued)
            _, expected = self.walk_rest(paused)
            stages = self.stages47(local, 21185, 1 - encoding)
            for i, state in enumerate((*stages, *(self.local48(stages[-1], q)[0] for q in (False, True)))):
                with self.subTest(who=who, encoding=encoding, queued=queued, stage=i):
                    reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Original,
                                                  recover=rest.recover_seal, height=21200)
                    self.assertEqual(len(reads.commands), (22, 22, 23, 24, 25, 26, 26)[i])
                    self.assertEqual(reads.commands[0], ["RouteSealed", 20])
                    self.assertEqual(reads.commands[2], ["RouteHistory", 19])
                    self.assertNotIn("rest", proof)
                    self.assertNotIn("local", proof)
                    self.assertEqual(proof["next"], dict(expected["next"], observed=21200, head=20 + int(i >= 2)))
                    self.assertEqual(proof["current"], dict(expected["current"], observed=21202, head=20 + int(i >= 2)))
                    if i >= 2:
                        self.assertEqual(reads.commands[3], ["RouteNext"])
                        self.assertEqual(reads.commands[len(reads.commands) - 19],
                                         ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]])

    def test_append_in_each_gap_keeps_the_first_observation(self):
        for queued, encoding in product((False, True), (0, 1)):
            _, asked, won, _ = self.example()
            noted, _ = self.note45(asked, won, B, encoding)
            local, paused, _, _ = self.sealed(noted, queued)
            _, expected = self.walk_rest(paused)
            stages = self.stages47(local, 21185, 1 - encoding)
            for i, stage in enumerate((*stages[1:], *(self.local48(stages[-1], q)[0] for q in (False, True)))):
                for gap in range(1, 22):
                    with self.subTest(queued=queued, encoding=encoding, stage=i, gap=gap):
                        reads, proof = self.walk_rest(paused, later=stage, gap=gap)
                        count = 22
                        if i and gap <= 3:
                            count += min(i, 4) + int(gap == 3)
                        self.assertEqual(len(reads.commands), count)
                        self.assertEqual(proof["rest"], expected["rest"])
                        self.assertEqual(proof["next"], expected["next"])
                        for name in ("first", "second", "current"):
                            self.assertEqual(proof[name]["request_body"], expected[name]["request_body"])
                        if gap == 3 and i:
                            self.assertEqual(reads.views[3], [])
                        if count > 22:
                            self.assertEqual(reads.commands[count - 19],
                                             ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]])

    def test_rest_checks_the_current_journal_and_the_private_seal(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        local, plain, _, _ = self.sealed(noted, False)
        _, queued, _, _ = self.sealed(noted, True)
        for state in (plain, queued):
            untouched = deepcopy(state)
            for actor in ("agent", "helper", "owner", A, B):
                self.assertEqual(issue(self.model, state, actor, ["RouteRest"], "read", 21185),
                                 ("Ignored", untouched, ["Quiet"], []))
            for key in ((5, 20), (5, "routes", 20), (8, ("note45", "send45")), (9, 17)):
                missing = deepcopy(state)
                data = missing
                for name in key[:-1]:
                    data = data[name]
                del data[key[-1]]
                self.assertIsNone(issue(self.model, missing, "runner", ["RouteRest"], "read", 21185))
            self.assertEqual(state, untouched)
        self.assertEqual(self.view(local, ["RouteRest"]), [])
        self.assertEqual(self.view(queued, ["RouteRest"], 21184), [])
        self.assertEqual(self.view(self.stages47(local, 21185, 0)[1], ["RouteRest"], 21189), [])
        for state, keys, wrong in (
            (plain, (0, 1), ["Turn", ["Think"]]), (plain, (0, 2), ["At", ["Zero"]]),
            (plain, (4, 1), ["other", "s45"]), (plain, (4, 3, 1), 2), (plain, (6,), [["stale", 1]]),
            (plain, (7, 0, 0), "held45"), (plain, (7, 1, 3, 1), "pause46"), (plain, (7,), queued[7]),
            (queued, (7,), []), (queued, (2,), []), (queued, (2, 1, 0), "other"), (queued, (7, 2), ["old"]),
            (queued, (7, 1, 0, 1), "other"), (queued, (7, 1, 1, 1), "other"), (queued, (7, 1, 3, 1), "other"),
            (queued, (7, 1, 0, 2), 21174), (queued, (7, 1, 1, 2), 21177),
            (queued, (7, 1, 2, 2), 21178), (queued, (7, 1, 3, 2), 21183),
        ):
            changed = deepcopy(state)
            replace(changed, keys, wrong)
            with self.subTest(keys=keys, wrong=wrong):
                self.assertEqual(self.view(changed, ["RouteRest"]), [])

    def test_reject_changed_pages_writers_debits_responses_and_predecessors(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        _, paused, _, _ = self.sealed(noted, True)
        for name, keys, wrong in (
            ("RouteRest", (1, 0, 1), 46.0), ("RouteRest", (1, 1), []), ("RouteRest", (1, 2, 3, 1), "other"),
            ("RouteRest", (1, 2, 0, 1), "other"), ("RouteRest", (1, 2, 1, 1), "other"),
            ("RouteRest", (1, 2, 2, 1), "owner45"), ("RouteRest", (1, 2, 2, 1), "peek-21186"),
            ("RouteRest", (1, 2, 2, 1), "ask43"), ("RouteRest", (1, 2, 2, 2), True),
            ("RouteRest", (1, 2, 2, 2), 21178), ("RouteRest", (1, 2, 3, 2), 21186),
            ("RouteRest", (0, 0, 0, 2), 79), ("RouteRest", (0, 0, 1, 4, 3), "other"),
            ("RouteRest", (0, 1, 2), 21), ("RouteRest", (0, 1, 3, 4, 2), "East1"),
            ("RouteRest", (0, 1, 4, 0, 0), "other"), ("RouteRest", (0, 1, 4, 1, 3, 0, 4), "00"),
            ("RouteRest", (0, 1, 4, 1, 3, 1, 1), 2), ("RouteRest", (0, 1, 4, 1, 1, 5), ["other"]),
            ("PastPage", (0, 3), "other"), ("PastPage", (1, 1, 2, 2), "other"),
            ("RouteHistory", (0,), 21185), ("RouteHistory", (1,), 20), ("RouteHistory", (2,), 19),
            ("RouteHistory", (3, 0), "other"), ("RouteHistory", (4, 1, 2, 1), "send45"),
            ("ReleaseHistory", (1, 0, 0, 2), "changed"), ("ReleaseHistory", (1, 0, 6), 70),
        ):
            def edit(command, reply):
                if command[0] == name:
                    replace(reply["details"][1], keys, wrong)

            with self.subTest(name=name, keys=keys, wrong=wrong), self.assertRaises(ValueError):
                self.walk_rest(paused, edit=edit)
        with self.assertRaises(ValueError):
            self.walk_rest(paused, capacity=1)

    def test_first_observation_of_each_head_limits_the_outcome_height(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        local, paused, _, _ = self.sealed(noted, True)
        _, started, report, offer, helper = self.stages47(local, 21185, 1)

        def race(initial, at, change, gap, observed, *, seal=False):
            reads = (Original if seal else Reads)(initial, at)

            def batch(commands):
                i = len(reads.commands)
                if i == gap:
                    reads.state, reads.height = change, observed - i
                if i == gap + 1:
                    reads.height = 21200
                return reads(commands)

            return (rest.recover_seal if seal else rest.recover)(RUN, batch, [], capacity=CAPACITY)

        # Started at 21188, Note or NoReply at 21189. The first indication
        # of 21 may be the seal itself, RouteHistory, or an empty Before.
        for changed in (report, offer, helper):
            for gap in (0, 2, 3):
                with self.subTest(gap=gap, head=changed[2][0]):
                    proof = race(paused, 21185, changed, gap, 21189, seal=gap == 0)
                    self.assertEqual(proof["next"]["head"], 21 if gap == 0 else 20)
                    with self.assertRaises(ValueError):
                        race(paused, 21185, changed, gap, 21188, seal=gap == 0)
            # A later report must not predate an observed head of 20.
            # The seal alone can follow an Ask that has already won.
            race(started, 21189, changed, 2, 21191, seal=True)
            with self.assertRaisesRegex(ValueError, "predates last observation"):
                race(started, 21190, changed, 2, 21192, seal=True)
            with self.assertRaisesRegex(ValueError, "predates last observation"):
                race(started, 21188, changed, 3, 21191, seal=True)
            # Rest gives a stronger lower bound. There was no Ask yet.
            with self.assertRaisesRegex(ValueError, "Ask predates"):
                race(paused, 21188, changed, 2, 21191)
        with self.assertRaisesRegex(ValueError, "regressed"):
            self.walk_rest(report, seal=True, at=21189, later=started)

    def test_cannot_change_the_page_note_or_queued_input_during_the_walk(self):
        _, asked, won, _ = self.example()
        noted, _ = self.note45(asked, won, B)
        different, _ = self.note45(asked, won, B, 1)
        local, paused, _, _ = self.sealed(noted, True)
        unqueued = self.local46(noted, False)[1]
        alternate = self.local46(different, True)[1]
        for source in (unqueued, alternate):
            for change in self.stages47(source, 21185, 1)[2:]:
                for gap in (1, 2, 3):
                    with self.assertRaises(ValueError):
                        self.walk_rest(paused, later=change, gap=gap)
        after = self.local48(self.stages47(local, 21185, 1)[-1], True)[0]
        reads, proof = self.walk_rest(paused, later=after, gap=3)
        self.assertEqual(len(reads.commands), 27)
        self.assertEqual(proof["rest"]["events"][2][1], "local46")
        for stop in range(27):
            with self.subTest(stop=stop), self.assertRaises(TimeoutError):
                self.walk_rest(paused, later=after, gap=3, stop=stop)
        for keys, wrong in (((2, 0, 0, 3), "other"), ((2, 1, 3, 5), A), ((3, 2, 2, 1), "local46"),
                            ((3, 2, 2, 1), "buffer46"), ((3, 2, 2, 1), "peek-21232")):
            def change_step(command, reply):
                if command == ["RouteStep"]:
                    replace(reply["details"][1], keys, wrong)

            with self.subTest(keys=keys, wrong=wrong), self.assertRaises(ValueError):
                self.walk_rest(paused, later=after, gap=3, edit=change_step)

    def test_guard_checks_for_private_gslt_replay_and_queued_identity(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteRest"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                ('@index <<-', '@index <-'), ("height, *result", "0, *result"))),
            ("contract routeRest(", (
                ('["Turn", ["Rest"]]', '["Turn", ["Think"]]'), ("journal.nth(2)", "journal.nth(0)"),
                ("index, count, height", "index, 19, height"), ("answered + 2", "answered + 1"),
                ("key == [ask, start]", "true"), ("debit == spent", "true"), ("old != hold", "true"),
                ("prior != pause", "true"), ("saved == [ref, input", "saved == [ref, writer"),
                ("ref == hold", "true"), ("input == writer", "true"), ("owner == decision", "true"),
                ("sealed == pause", "true"), ("a < sent", "false"), ("b < a", "false"), ("c < b", "false"),
                ("d < c", "false"), ("d > height", "false"), ('["Step"]', '["Other"]'),
                ('result.nth(1)', 'facts'), ('["Rests"]', '["Other"]'), ('"AskModel", number, rows', '"AskModel", number, []'),
                ('"Pause", ["State"', '"Ignored", ["State"'), ("number, job, events", "number, [], events"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
