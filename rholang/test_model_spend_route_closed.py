"""Cold recovery after Pause 48, including the cases where evidence is lost."""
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
from . import model_spend_route_closed as closed
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_buffer_journal import Trackers
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_pair import replace
from .test_model_spend_route_receipt import ReceiptFixture, Reads as Original
from .test_query_start import CHECKOUT


class Reads(Original):
    model = closed.MODEL


def evidence(script, ref, accepted, queued, step, cursor, view, proof, handlers, arrival, log):
    """Compare the two seals and worker with the commands and logs the worker never saw."""
    symbols = {}

    def atom(value):
        if value == ["Unknown"] or value is None:
            return "Unknown"
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    prior, page, command, writer, journal = script
    (latest, head), (seen, (at, pos, count, old, _)), ((_, number), job, events), trail = view
    when, position, total, grant, (link, (_, _, _, (response, debit))) = head
    previous, item, local = proof["next"], proof["result"], proof["rest"]
    route, source = ref.command[4][2], ref.full[2][1]
    pending = ["held47", "input49", "query-send"] if queued else []
    suffix = [["Ask", step, 21198], ["Pause", "pause48", 21199]]
    facts = [
        ("Prior", atom([prior.step, prior.grant[0]]), atom(page), atom(prior.request["payload"].hex())),
        ("Seal", str(at), str(pos), str(count), atom([old[3], old[0]]), atom(seen)),
        (previous["status"], str(previous["observed"]), str(previous["number"]), atom(previous["key"]),
         atom(previous["request_body"])),
        ("Prepared", ref.client, route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Started", atom(ref.grant), source, ref.step, ref.grant[0], ref.client, route, atom(ref.full)),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        ("Head", str(when), str(position), str(total), atom(link), atom(grant), debit[0], *debit[3],
         atom(model_body.response_bytes(response).hex()), atom(latest[0]), atom([latest[1][1][2][1]])),
        ("Recovered", str(item["observed"]), str(item["number"]), item["event"], *item["key"], item["client"],
         item["model_route"], atom(item["context"]), atom(item["request_body"]), str(item["client_response"]["status"]),
         atom(item["client_response"]["body"]), str(item["spent"]), str(item["cap"]),
         "Unknown" if item["provider"] is None else "Known", item["destination"], atom(item["checkpoint"]),
         atom(item["delivery_status"]), atom(item["buffer"]), atom(item["pending_input"])),
        ("Journal", atom(trail), atom(job[1] if job else [])),
        ("Confirm", atom(["OwnerConfirmed", "send47", "held47", "owner47"]), atom([accepted]), atom(cursor), "pause48"),
        ("Peek", str(when), str(number), atom(job), atom(events), latest[0][3]),
        ("Rest", str(local["observed"]), str(local["number"]), atom(local["job"]), atom(local["events"]),
         local["pause"], local["step"] or "Unknown", atom(local["confirmed"])),
        ("Destination", atom([accepted]), atom(log)),
    ]
    facts.extend(("Count", name, str(handler.served)) for name, handler in handlers.items())
    if queued:
        mode, writer = "Replaced", "Unknown"
        writes = [["Buffered", "input49", 21196], ["Recorded", "owner47", 21197], *suffix]
        facts.append(("Buffer", source, atom(pending), atom(["Buffered", pending, []]), atom(writes), step, atom(21197)))
    elif journal:
        mode = "Resume"
        facts.extend([("Resume", command[1][1], writer, atom(journal)), ("Step", step, atom(suffix))])
        if trail and trail != ["Unknown"]:
            facts.append(("Hear", trail[0][1], trail[1][4][1], atom(trail)))
    else:
        mode, step = "Event", "Unknown"
        facts.append(("Event", writer, command[3]))
    return facts, ("Delivered" if log else "NoArrival", mode, writer, step, route)


class ClosedFixture(ReceiptFixture):
    model = closed.MODEL
    pages = Reads

    def walk(self, state, *, at=21199, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, closed.recover(RUN, reads, [], capacity=capacity)

    def close_turn(self, pending, step="local48", at=21198, when=21199):
        local = self.apply(pending, "agent", ["Step"], step, at, "Ask")
        pause = ["Answer", ["Number", 48], ["Rests"]]
        kind, state, effect, page = issue(self.model, local, "helper", pause, "pause48", when)
        self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
        return local, state, model_flat.pack(page)

    def stages(self, resumed=True, client=A):
        (_, _, asked), _ = self.turns(resumed)
        _, _, outcomes = self.outcomes47(asked, client)
        accepted, states = self.deliveries(outcomes[-1])
        return asked, accepted, states

    def later_states(self, state, *, intake_at=21220):
        # With the first read at 21199 all 21 gaps can precede height 21220.
        if state[2]:
            command, writer = ["Resume", state[2][1]], "resume49"
        else:
            command, writer = ["Event", ["Number", 49], state[1][1], "query-send"], "event49"
        heard = self.apply(state, "agent", command, writer, intake_at, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask49", intake_at, "Ask")
        return heard, asked, *self.outcomes49(asked, A, 21220, 21220)

    def outcomes49(self, asked, client, at, when):
        won = self.apply(asked, client, tagged(start(asked), routed.ROUTES[client]), "s49", at, "ModelStarted")
        claim = [*start(asked)[1:], "s49"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s49")[0]]
        reported = self.apply(won, client, report, "report49", when, "ModelReported")
        noted = self.apply(won, client, answer, "note49", when, "Note")
        offer = model_flat.pack(noted[2][1])
        started = self.apply(noted, "helper", ["Start", offer], "send49", when, "Started")
        held = self.apply(started, "owner", ["Unknown", offer, "send49"], "held49", when, "Held")
        buffered = self.apply(held, "agent", ["Buffer", "held49", "query-send"], "input51", when, "Buffered")
        confirm = ["Confirm", "held49", [["Accepted", RUN, offer, "send49"]]]
        done = self.apply(buffered, "owner", confirm, "owner49", when, "Recorded")
        local = self.apply(done, "agent", ["Step"], "local50", when, "Ask")
        sealed = self.apply(local, "helper", ["Answer", ["Number", 50], ["Rests"]], "pause50", when, "Pause")
        return won, reported, noted, sealed


class ClosedTests(ClosedFixture):
    def test_rebuild_against_original_commands_and_independent_logs(self):
        cases, controls = [], []
        for client, encoding in product((A, B), (0, 1)):
            route = routed.ROUTES[client]
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                resumed = writer != "event47"
                (_, _, asked), script = self.turns(resumed, who=client, encoding=encoding, writer=writer)
                old, earlier, page, command, _, events = script
                journal = [command[1], [*events, ["Pause", "pause46", 21185], ["Hear", writer, 21186],
                           ["Ask", "ask47", 21187]], []] if resumed else []
                script = self.original(old, earlier, client), page, command, writer, journal
                _, ref, (_, _, _, claimed) = self.outcomes47(asked, client, encoding)
                accepted, (_, done, _, recorded) = self.deliveries(claimed)
                body = model_body.response_bytes(model_body.reports("s47")[encoding])
                handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
                with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                    log = Path(root) / route
                    self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                    row, = helpers.read(log)
                    destination = Path(root) / "destination"
                    destination.touch()
                    empty = helpers.read(destination)
                    helpers.append(destination, accepted)
                    delivered = helpers.read(destination)
                for queued, pending in ((False, done), (True, recorded)):
                    first_step = None
                    for step in ("local48", "alternate48"):
                        local, state, latest = self.close_turn(pending, step)
                        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=closed.recover, height=21199)
                        view, item, rest = reads.views[0], proof["result"], proof["rest"]
                        self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteClosed"]))
                        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]])
                        self.assertEqual(set(proof), {"first", "second", "current", "next", "result", "rest"})
                        earlier_view = self.view(local, ["RouteFollowing"], 21199)
                        self.assertEqual((view[0][0], view[1]), (latest, earlier_view[2]))
                        self.assertEqual(view[0][1][3:], [earlier_view[0], earlier_view[1][2]])
                        self.assertEqual(item["buffer"], ["Unknown"] if queued else journal)
                        self.assertEqual(item["pending_input"], ["held47", "input49", "query-send"] if queued else [])
                        self.assertEqual((item["request_body"], item["context"]), (ref.request["payload"].hex(), ref.full))
                        self.assertEqual(item["client_response"], dict(status=200, body=body.hex()))
                        self.assertEqual((item["status"], item["provider"], item["destination"], item["spent"], item["cap"]),
                                         ("Archived", None, "Unknown", 1, 2))
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                        kept = [*earlier_view[3][2], ["Pause", "pause48", 21199]]
                        self.assertEqual(rest["events"], kept if queued else kept[-2:] if resumed else [])
                        self.assertEqual(rest["step"], step if queued or resumed else None)
                        self.assertEqual(rest["confirmed"], 21197 if queued else None)
                        args = script, ref, accepted, queued, step, latest[0]
                        if first_step is None:
                            first_step = view, proof
                        elif resumed or queued:
                            self.assertEqual(view[:2], first_step[0][:2])
                            controls.append((evidence(*args, *first_step, handlers, row, delivered)[0], None))
                        else:
                            self.assertEqual((view, proof), first_step)
                        if writer == "resume47":
                            twins[queued, step] = view, proof
                        if writer == "alternate47":
                            prior = twins[queued, step]
                            self.assertEqual(view[:3], prior[0][:3])
                            if queued:
                                self.assertEqual((view, proof), prior)
                            else:
                                controls.append((evidence(*args, *prior, handlers, row, delivered)[0], None))
                        # The same answer can be sealed by a different writer.
                        # Even a consistent substitution in both observations
                        # must disagree with the original Pause receipt.
                        other = self.apply(local, "helper", ["Answer", ["Number", 48], ["Rests"]],
                                           "other48", 21199, "Pause")
                        changed, rebuilt = self.walk(other)
                        self.assertEqual(rebuilt["result"]["request_body"], item["request_body"])
                        self.assertEqual(rebuilt["rest"]["pause"], "other48")
                        controls.append((evidence(*args, changed.views[0], rebuilt, handlers, row, delivered)[0], None))
                        if resumed and not queued:
                            # Synthetic deletion of the entire journal leaves
                            # an apparent Event. Only the script can reject it.
                            erased = [*state[:7], [], *state[8:]]
                            changed, rebuilt = self.walk(erased)
                            self.assertIsNone(rebuilt["rest"]["step"])
                            controls.append((evidence(*args, changed.views[0], rebuilt, handlers, row, delivered)[0], None))
                        args = *args, view, proof, handlers
                        for records in (empty, delivered):
                            cases.append(evidence(*args, row, records))
                        for wrong in (delivered * 2, [[*accepted[:-1], "send45"]]):
                            controls.append((evidence(*args, row, wrong)[0], None))
                        alternate = model_body.response_bytes(model_body.reports("s47")[1 - encoding])
                        wrong = dict(row, response_body=base64.b64encode(alternate).decode())
                        controls.append((evidence(*args, wrong, delivered)[0], None))
        self.assertEqual((len(cases), len(controls)), (96, 236))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 10_380)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_closed.mm2", cases + controls)
            self.assertEqual(counts, dict(Delivered=48, NoArrival=48, withheld=len(controls)))

    def test_first_seal_survives_the_next_turn_in_every_gap(self):
        for resumed, client in product((False, True), (A, B)):
            _, _, states = self.stages(resumed, client)
            for pending in states[1::2]:
                _, state, _ = self.close_turn(pending)
                reads, expected = self.walk(state)
                for stage, later in enumerate(self.later_states(state)):
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, client=client, queued=bool(state[2]), stage=stage, gap=gap):
                            moved, proof = self.walk(state, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if stage >= 3 and gap < 3:
                                commands[3][2] = 22
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            self.assertEqual(proof["rest"], expected["rest"])
                            self.assertEqual(proof["result"], expected["result"])
                            for key in ("first", "second", "current", "next"):
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_sealed_tool_survives_rollback_and_never_grants_a_repeat(self):
        for resumed, client in product((False, True), (A, B)):
            asked, accepted, states = self.stages(resumed, client)
            for pending in states[1::2]:
                local, state, _ = self.close_turn(pending)
                for earlier in (asked, pending, local):
                    self.assertEqual(self.view(earlier, ["RouteClosed"], 21199), [])
                before = deepcopy(state)
                for actor in ("agent", "owner", "helper", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteClosed"], "read", 21199),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "repeat47", 21199, "Ignored")
                self.apply(state, "helper", ["Start", accepted[2]], "repeatSend", 21199, "Ignored")
                _, proof = self.walk(state)
                self.assertEqual(state, before)
                rollback = ["Rollback", state[1][1]]
                if state[2]:
                    self.apply(state, "owner", rollback, "rollback", 21199, "Ignored")
                else:
                    restored = self.apply(state, "owner", rollback, "rollback", 21199, "Restored")
                    self.assertNotEqual(restored[1], state[1])
                    self.assertEqual(self.walk(restored)[1], proof)

    def test_only_a_new_buffer_dates_the_confirmation(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for resumed in (False, True):
            _, accepted, (held, done, buffered, recorded) = self.stages(resumed)
            for pending, late in ((held, done), (buffered, recorded)):
                confirm = ["Confirm", "held47", [accepted]]
                early = self.apply(pending, "owner", confirm, "owner47", 21196, "Recorded")
                results = []
                for current in (early, late):
                    local, state, page = self.close_turn(current)
                    # The tracker sees unsealed rows before the cursor replaces them.
                    command = ["Answer", ["Number", 48], ["Rests"]]
                    facts = model_flat.pack(local[0])
                    rule, = (r for arm in arms if (r := emitted(arm.strip(), "helper", facts, command)))
                    self.assertEqual(rule[1][3], ["Past", page[1]])
                    result = tracker.run("trackFollowing", model_flat.pack(local[7]), "Pause", "pause48", 21199, [], rule[1])
                    self.assertEqual(result, model_flat.pack(state[7]))
                    results.append(self.walk(state)[1])
                    # Equal heights for confirmation, Step, Pause and read are legal.
                    _, same, _ = self.close_turn(current, at=21197, when=21197)
                    self.assertEqual(self.walk(same, at=21197)[1]["rest"]["pause"], "pause48")
                self.assertEqual(results[0] == results[1], not late[2])
                self.assertEqual([proof["rest"]["confirmed"] for proof in results],
                                 [21196, 21197] if late[2] else [None, None])

    def test_sealed_confirmation_and_pause_must_explain_the_same_result(self):
        asked, _, (_, done, _, recorded) = self.stages()
        local, direct, _ = self.close_turn(done)
        _, queued, _ = self.close_turn(recorded)
        _, event, _ = self.close_turn(self.stages(False)[2][1])
        self.assertEqual(event[7][2][-1][1], "pause44")
        self.assertEqual(self.walk(event)[1]["rest"]["events"], [])
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 2, "Send", 1), "send45"),
            (direct, (4, 2, "s47"), ["Released"]), (direct, (4, 3, 1), 2),
            (direct, (4, 2, "Route", 6), 21191), (direct, (5, "routes", 21, 6), 21191),
            (direct, (5, "sends", 20, 1), []), (direct, (6,), asked[6]), (direct, (7,), local[7]),
            (direct, (7, 1, 3, 1), "pause44"), (direct, (7, 1, 4, 2), 21188), (direct, (7, 1, 5, 1), "ask45"),
            (direct, (7, 2), []), (direct, (7, 2), event[7][2]), (direct, (7, 2, 1), "send45"),
            (direct, (7, 2, 2), "held45"), (direct, (7, 2, 3), "owner45"), (direct, (7, 2, 5), 21193),
            (direct, (7, 2, 5), 21200), (direct, (7, 2, 6, 1), "pause46"), (direct, (7, 2, 6, 2), 21197),
            (direct, (7, 2, 6, 2), 21200), (event, (7, 2), direct[7][2]), (event, (7, 2, 6, 1), "pause48"),
            (event, (7, 2, 1), "send47"), (event, (7, 2, 2), "held47"), (event, (7, 2, 3), "owner47"),
            (queued, (7,), direct[7]), (queued, (7, 1, 1, 1), "owner45"), (queued, (7, 1, 2, 2), 21196),
            (queued, (7, 1, 3, 1), "pause46"), (queued, (7, 1, 3, 2), 21200), (queued, (7, 2), direct[7][2]),
        ):
            broken = deepcopy(state)
            replace(broken, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(broken, ["RouteClosed"], 21199), [])
        for state in (direct, queued, event):
            for path in ((5, 21), (5, 20), (5, "routes", 21), (5, "routes", 20), (5, "sends", 20),
                         (8, ("note47", "send47")), (8, ("note45", "send45")), (9, 17), (9, 18)):
                broken = deepcopy(state)
                data = broken
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, broken, "runner", ["RouteClosed"], "read", 21199))

    def test_worker_checks_both_pages_and_all_writers_before_returning(self):
        _, _, (_, done, _, recorded) = self.stages()
        _, direct, _ = self.close_turn(done)
        _, queued, _ = self.close_turn(recorded)
        for state, path, value in (
            (direct, (0, 0, 1, 1, 2, 3), "owner45"), (direct, (0, 0, 1, 4, 3), "pause44"),
            (direct, (0, 1, 0), 21198), (direct, (0, 1, 2), 22), (direct, (0, 1, 3, 4, 2), "West1"),
            (direct, (0, 1, 4, 0, 0), "ask43"), (direct, (1, 1, 2), 20), (direct, (1, 0, 0, 3), "pause44"),
            (direct, (2, 0, 1), 48.0), (direct, (2, 2), []), (direct, (2, 2, 0, 1), "s47"),
            (direct, (2, 2, 0, 1), "resume47"), (direct, (2, 2, 0, 1), "local46"),
            (direct, (2, 2, 0, 1), "pause48"), (direct, (2, 2, 0, 1), "owner45"),
            (direct, (2, 2, 0, 2), 21193), (direct, (2, 2, 0, 2), True), (direct, (2, 2, 1, 1), "other"),
            (direct, (2, 2, 1, 2), 21197), (direct, (2, 2, 1, 2), 21200), (direct, (3,), []),
            (direct, (3,), ["Unknown"]), (direct, (3, 1, 4, 2), 21188), (direct, (3, 1, 5, 1), "ask45"),
            (queued, (2, 1, 1, 0), "held45"), (queued, (2, 2, 1, 1), "owner45"),
            (queued, (2, 2, 2, 1), "input49"), (queued, (3,), []), (queued, (3,), done[7]),
        ):
            def edit(command, reply):
                if command == ["RouteClosed"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)
        for limit in (True, 25650):
            with self.assertRaises(ValueError):
                self.walk(direct, capacity=limit)
        self.walk(direct, capacity=25651)
        for stop in range(22):
            reads = Reads(queued, 21199)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                closed.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_guard_the_joint_peek_sealed_projection_and_grant(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteClosed"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                  ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract trackFollowing(", (("held == hold", "true"), ('["Pause", writer, height]', '["Pause", send, height]'))),
            ("contract routeClosed(", (
                ("job, journal, index, height", "job, journal, index, 0"), ("source == saved.nth(2)", "true"),
                ("send == sender", "true"), ("held == hold", "true"), ("decision == owner", "true"),
                ("writer == pause", "true"), ("at < sent", "false"), ("when < at", "false"), ("when > height", "false"),
                ('["Ask", step, at],', '["Ask", writer, at],'), ("writer != pause", "true"), ("input != hold", "true"),
                ('original, ["ModelJob"', 'store, ["ModelJob"'), ("journal.nth(0), prefix", "journal.nth(0), []"),
                ("position, link, index", "count, link, index"), ("grant == saved", "true"), ("seal ==", "[] =="),
                ("attempt ==", "[] =="), ('["Unknown"]', "[]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_remains_after_hear_and_the_open_ask_for_49(self):
        # Only this comparison can see the private journal. RouteInput
        # returns the trail for 49 and can omit a surviving result for 48.
        for client, queued in product((A, B), (False, True)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                (_, _, asked), _ = self.turns(writer != "event47", writer=writer)
                _, _, outcomes = self.outcomes47(asked, client)
                _, (_, done, _, recorded) = self.deliveries(outcomes[-1])
                for step in ("local48", "alternate48"):
                    _, prior, _ = self.close_turn(recorded if queued else done, step)
                    expected = self.view(prior, ["RouteClosed"], 21220)
                    for i, state in enumerate(self.later_states(prior)[:2]):
                        self.assertEqual(self.view(state, ["RouteClosed"], 21220), [])
                        opened = self.view(state, ["RouteInput"], 21220)
                        self.assertEqual(opened[4], expected[0])
                        self.assertEqual(bool(opened[3]), bool(i))
                        facts, store, _, decisions, index, slots, _, trail = state[:8]
                        if queued:
                            self.assertEqual(opened[2], trail)
                            self.assertEqual(len(trail[1]), 5 + i)
                            pending, before = ["Buffered", trail[0], []], [trail[0], trail[1][:4], []]
                        else:
                            self.assertEqual(opened[2], [])
                            pending, before = [], trail
                        counter = ["At", facts[4][1]] if i else facts[2]
                        previous = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
                        copy = [previous, store, pending, decisions, index, slots, [], before, *state[8:]]
                        self.assertEqual(copy, prior)
                        self.assertEqual(self.view(copy, ["RouteClosed"], 21220), expected)
                        if writer == "resume47":
                            twins[step, i] = opened, expected
                        if writer == "alternate47":
                            other, earlier = twins[step, i]
                            self.assertEqual(opened, other)
                            self.assertEqual(expected == earlier, queued)
