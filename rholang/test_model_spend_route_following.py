"""Lose every receipt through Step 48. Compare both writers with the original commands."""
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
from . import model_spend_route_following as following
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
    model = following.MODEL


def evidence(script, ref, accepted, queued, step, view, proof, handlers, arrival, log):
    """The worker never sees the command schedule, original requests or either outside log."""
    symbols = {}

    def atom(value):
        if value == ["Unknown"]:
            return "Unknown"
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    def local_row(name, at, number, job, events):
        kind, writer, when = events[-1]
        return name, str(at), str(number), atom(job), atom(events[:-1]), kind, writer, str(when)

    prior, page, command, writer, journal = script
    grant, head, (seen, (at, pos, count, old, _)), ((_, number), job, events), trail = view
    when, position, (link, (_, _, _, (response, debit))), _, phase = head
    previous, item, local = proof["next"], proof["result"], proof["local"]
    route, source = ref.command[4][2], ref.full[2][1]
    mode = command[0]
    pending = ["held47", "input49", "query-send"] if queued else []
    expected = ["Buffered", pending, []] if queued else []
    first = ["Buffered", "input49", 21196] if queued else ["Held", "held47", 21195]
    writes = [first, ["Recorded", "owner47", 21197]]
    facts = [
        ("Prior", atom([prior.step, prior.grant[0]]), atom(page), atom(prior.request["payload"].hex())),
        ("Seal", str(at), str(pos), str(count), atom([old[3], old[0]]), atom(seen)),
        (previous["status"], str(previous["observed"]), str(previous["number"]), atom(previous["key"]),
         atom(previous["request_body"])),
        ("Prepared", ref.client, route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Started", atom(ref.grant), source, ref.step, ref.grant[0], ref.client, route, atom(ref.full)),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        ("Head", str(when), str(position), atom(link), atom(grant), debit[0], *debit[3],
         atom(model_body.response_bytes(response).hex()), atom(phase)),
        ("Recovered", str(item["observed"]), str(item["number"]), item["event"], *item["key"], item["client"],
         item["model_route"], atom(item["context"]), atom(item["request_body"]), str(item["client_response"]["status"]),
         atom(item["client_response"]["body"]), str(item["spent"]), str(item["cap"]),
         "Unknown" if item["provider"] is None else "Known", item["destination"], atom(item["delivery_status"]),
         atom(item["buffer"]), atom(item["pending_input"]), atom(item["delivery_events"])),
        ("Journal", atom(trail), atom(job[1] if job else [])),
        ("Confirm", atom(["OwnerConfirmed", "send47", "held47", "owner47"]), atom(pending), atom(writes), atom([accepted])),
        ("Step", atom(expected), atom(writes), step, "21198"),
        local_row("Peek", when, number, job, events),
        local_row("Local", local["observed"], local["number"], local["job"], local["events"]),
        ("Destination", atom([accepted]), atom(log)),
    ]
    facts.extend(("Count", name, str(handler.served)) for name, handler in handlers.items())
    if queued:
        mode, writer = "Replaced", "Unknown"
        facts.append(("Buffer", source, atom(pending)))
    elif journal:
        facts.append(("Resume", command[1][1], writer, atom(journal)))
        if trail and trail != ["Unknown"]:
            facts.append(("Hear", trail[0][1], trail[1][4][1], atom(trail)))
    else:
        facts.append(("Event", writer, command[3]))
    return facts, ("Delivered" if log else "NoArrival", mode, writer, step, route)


class FollowingTests(ReceiptFixture):
    model = following.MODEL
    pages = Reads

    def walk(self, state, *, at=21199, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, following.recover(RUN, reads, [], capacity=capacity)

    def test_fresh_workers_bind_both_writers_and_the_independent_logs(self):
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
                    original = self.view(pending, ["RouteReceipt"], 21199)
                    first_step = None
                    for step in ("local48", "alternate48"):
                        local = self.apply(pending, "agent", ["Step"], step, 21198, "Ask")
                        reads, proof = fresh_recovery(local, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=following.recover, height=21199)
                        view, item = reads.views[0], proof["result"]
                        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteFollowing"], 22))
                        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]])
                        self.assertEqual(set(proof), {"first", "second", "current", "next", "result", "local"})
                        self.assertEqual(view[:4], self.view(local, ["RouteStep"], 21199))
                        self.assertEqual((view[:3], view[4]), (original[:3], original[3][0]))
                        self.assertEqual(proof["local"]["events"], [*original[3][2], ["Ask", step, 21198]])
                        self.assertEqual((item["request_body"], item["context"]), (ref.request["payload"].hex(), ref.full))
                        self.assertEqual(item["client_response"], dict(status=200, body=body.hex()))
                        self.assertEqual((item["status"], item["provider"], item["destination"], item["spent"], item["cap"]),
                                         ("OwnerConfirmed", None, "Unknown", 1, 2))
                        self.assertEqual(item["buffer"], ["Unknown"] if queued else journal)
                        self.assertEqual(item["pending_input"], ["held47", "input49", "query-send"] if queued else [])
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                        args = script, ref, accepted, queued, step
                        # Both views and rebuilds are internally consistent.
                        # Only the command log can reject a paired substitution.
                        if first_step is None:
                            first_step = view, proof
                        else:
                            self.assertEqual(item, first_step[1]["result"])
                            wrong = evidence(*args, *first_step, handlers, row, delivered)
                            controls.append((wrong[0], None))
                        if resumed:
                            if writer == "alternate47":
                                prior = twins[queued, step]
                                self.assertEqual(view[:4], prior[0][:4])
                                if queued:
                                    self.assertEqual((view, proof), prior)
                                else:
                                    self.assertNotEqual(view[4], prior[0][4])
                                    controls.append((evidence(*args, *prior, handlers, row, delivered)[0], None))
                            twins[queued, step] = view, proof
                        args = *args, view, proof, handlers
                        for records in (empty, delivered):
                            cases.append(evidence(*args, row, records))
                        for wrong in (delivered * 2, [[*accepted[:-1], "send45"]]):
                            controls.append((evidence(*args, row, wrong)[0], None))
                        alternate = model_body.response_bytes(model_body.reports("s47")[1 - encoding])
                        wrong = dict(row, response_body=base64.b64encode(alternate).decode())
                        controls.append((evidence(*args, wrong, delivered)[0], None))
        self.assertEqual((len(cases), len(controls)), (96, 176))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 10_512)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_following.mm2", cases + controls)
            self.assertEqual(counts, dict(Delivered=48, NoArrival=48, withheld=len(controls)))

    def stages(self, resumed=True, client=A):
        (_, _, asked), _ = self.turns(resumed)
        won, _, outcomes = self.outcomes47(asked, client)
        accepted, states = self.deliveries(outcomes[-1])
        direct, queued = (self.apply(state, "agent", ["Step"], "local48", 21198, "Ask")
                          for state in states[1::2])
        return asked, accepted, (won, *outcomes, *states), direct, queued

    def after_pause(self, local):
        # The latest possible read before gap 21 is at 21,219.
        pause = ["Answer", ["Number", 48], ["Rests"]]
        rested = self.apply(local, "helper", pause, "pause48", 21219, "Pause")
        if rested[2]:
            command, writer = ["Resume", rested[2][1]], "resume49"
        else:
            command, writer = ["Event", ["Number", 49], rested[1][1], "query-send"], "event49"
        heard = self.apply(rested, "agent", command, writer, 21220, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask49", 21220, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s49", 21220, "ModelStarted")
        return rested, heard, asked, won

    def test_every_gap_through_pause_hear_ask_and_start(self):
        for resumed, client in product((False, True), (A, B)):
            _, _, _, direct, queued = self.stages(resumed, client)
            for local in (direct, queued):
                reads, expected = self.walk(local)
                self.assertEqual(len(reads.commands), 22)
                for stage, later in enumerate(self.after_pause(local)):
                    self.assertEqual(self.view(later, ["RouteFollowing"], 21220), [])
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=bool(local[2]), client=client, stage=stage, gap=gap):
                            moved, proof = self.walk(local, later=later, gap=gap)
                            self.assertEqual(moved.commands, reads.commands)
                            self.assertEqual(proof["local"], expected["local"])
                            self.assertEqual(proof["result"], expected["result"])
                            for key in ("first", "second", "current", "next"):
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def outcomes49(self, local):
        _, _, asked, won = self.after_pause(local)
        claim = [*start(asked)[1:], "s49"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s49")[0]]
        return (self.apply(won, A, report, "report49", 21220, "ModelReported"),
                self.apply(won, A, answer, "note49", 21220, "Note"))

    def test_outcome_49_can_advance_the_head_in_every_gap(self):
        # The first peek must remain at 21. Only the later counts can grow.
        for resumed, client in product((False, True), (A, B)):
            _, _, _, direct, queued = self.stages(resumed, client)
            for local in (direct, queued):
                reads, expected = self.walk(local)
                for later in self.outcomes49(local):
                    self.assertEqual(later[4][0], 22)
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=bool(local[2]), client=client,
                                          job=later[2][0], gap=gap):
                            moved, proof = self.walk(local, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = 22   # RouteHistory already observed 22.
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            self.assertEqual(proof["result"], expected["result"])
                            self.assertEqual(proof["local"], expected["local"])
                            for key in ("first", "second", "current", "next"):
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_counts_cannot_regress_or_disagree_within_one_read(self):
        _, _, _, direct, _ = self.stages()
        _, later = self.outcomes49(direct)
        for command, path, value in (
            ("RouteFollowing", (2, 1, 2), 22),
            ("RouteHistory", (2,), 20), ("RouteHistory", (2,), 23),
            ("ReleaseHistory", (2, 2), 21), ("ReleaseHistory", (2, 2), 23),
            ("ReleaseHistory", (1, 0, 0, 1), "ask49"),
            ("RoutePair", (1, 2), 21), ("RoutePair", (1, 2), 23),
            ("RoutePair", (2, 0, 2), 21), ("RoutePair", (2, 1, 2), 21),
            ("SpendPrior", (0, 2), 21), ("SpendPrior", (0, 2), 23), ("SpendPrior", (1, 2), 21),
        ):
            def edit(signal, reply):
                if signal[0] == command:
                    replace(reply["details"][1], path, value)

            with self.subTest(command=command, path=path, value=value), self.assertRaises(ValueError):
                self.walk(direct, later=later, edit=edit)

    def test_step_must_reproduce_both_the_facts_and_the_journal(self):
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for resumed in (False, True):
            asked, accepted, earlier, direct, queued = self.stages(resumed)
            for state in (asked, *earlier):
                self.assertEqual(self.view(state, ["RouteFollowing"], 21199), [])
            for pending, state in zip(earlier[-3::2], (direct, queued), strict=True):
                before = model_flat.pack(pending[0])
                rule, = (v for arm in arms if (v := emitted(arm.strip(), "agent", before, ["Step"])))
                self.assertEqual(rule, ["Ask", model_flat.pack(state[0]), ["AskModel", ["Number", 48], before[3][1]], []])
                updated = tracker.run("trackFollowing", model_flat.pack(pending[7]), "Ask", "local48", 21198, [], rule[1])
                self.assertEqual(updated, model_flat.pack(state[7]))
                # Both equal heights and an observation at the Step height are legal.
                same = self.apply(pending, "agent", ["Step"], "local48", 21197, "Ask")
                self.assertEqual(self.walk(same, at=21197)[1]["local"]["events"][-1], ["Ask", "local48", 21197])
                self.assertEqual(self.view(state, ["RouteFollowing"], 21197), [])
                original = deepcopy(state)
                for actor in ("owner", "helper", "agent", A, B):
                    self.assertEqual(issue(self.model, state, actor, ["RouteFollowing"], "read", 21199),
                                     ("Ignored", state, ["Quiet"], []))
                for actor in (A, B):
                    self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again47", 21199, "Ignored")
                self.apply(state, "helper", ["Start", accepted[2]], "again47", 21199, "Ignored")
                for path in ((5, 21), (5, 20), (5, "routes", 21), (5, "routes", 20), (5, "sends", 20),
                             (8, ("note47", "send47")), (8, ("note45", "send45")), (9, 17)):
                    broken = deepcopy(state)
                    data = broken
                    for key in path[:-1]:
                        data = data[key]
                    del data[path[-1]]
                    with self.subTest(path=path):
                        self.assertIsNone(issue(self.model, broken, "runner", ["RouteFollowing"], "read", 21199))
                self.assertEqual(state, original)

    def test_only_a_matching_result_slot_can_be_removed(self):
        _, _, _, direct, queued = self.stages()
        for state, path, value in (
            (direct, (0, 2), ["At", ["Zero"]]), (direct, (4, 2, "Send", 1), "send45"),
            (direct, (4, 3, 1), 2), (direct, (4, 2, "s47"), ["Released"]), (direct, (5, "routes", 21, 6), 21191),
            (direct, (6, 2, 0), "alternate48"), (direct, (6, 2, 1), 21199), (direct, (6,), []),
            (direct, (6, 1, 1), 21199), (direct, (7, 1, 5, 1), "ask45"), (direct, (7, 1, 4, 2), 21188),
            (direct, (7, 2), []), (direct, (7, 2, 0), "Pause"), (direct, (7, 2, 1), "send45"),
            (direct, (7, 2, 2), "held45"), (direct, (7, 2, 3), "owner45"), (direct, (7, 2, 4), "alternate48"),
            (direct, (7, 2, 5), 21199), (direct, (7,), queued[7]), (queued, (6,), direct[6]),
            (queued, (7, 1, 2, 0), "Hear"), (queued, (7, 1, 2, 2), 21196), (queued, (7, 1, 2, 2), 21200),
            (queued, (7, 1, 1, 1), "other"), (queued, (7, 0, 1), "other"), (queued, (7, 2), direct[7][2]),
        ):
            broken = deepcopy(state)
            broken[2] = deepcopy(state[2])
            replace(broken, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(broken, ["RouteFollowing"], 21199), [])

    def test_worker_refuses_changes_and_never_continues_after_a_timeout(self):
        _, _, _, direct, queued = self.stages()
        for state, path, value in (
            (direct, (0, 4, 2), "West1"), (direct, (1, 4, 1), "other"), (direct, (1, 4, 3), "owner45"),
            (direct, (2, 1, 2), 20), (direct, (3, 0, 1), 47), (direct, (3, 2, 2, 0), "Hear"),
            (direct, (3, 2, 2, 1), "resume47"), (direct, (3, 2, 2, 1), "ask47"),
            (direct, (3, 2, 2, 1), "pause46"), (direct, (3, 2, 2, 1), "owner47"),
            (direct, (3, 2, 2, 2), 21196), (direct, (3, 2, 2, 2), 21200), (direct, (3, 2, 2, 2), True),
            (direct, (4,), ["Unknown"]), (direct, (4, 1, 5, 1), "other"), (direct, (4, 1, 4, 2), 21188),
            (queued, (4,), []), (queued, (4,), direct[7]), (queued, (3, 1, 1, 1), "other"),
            (queued, (3, 2, 2, 1), "input49"), (queued, (3, 2, 0, 2), 21193),
        ):
            def edit(command, reply):
                if command == ["RouteFollowing"]:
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
                following.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_guard_the_joint_peek_and_replays(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteFollowing"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                     ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract trackFollowing(", (("step == ask", "true"), ("decision, writer, height", "decision, send, height"),
                                          ("send], hold, decision", "send], decision, hold"))),
            ("contract routeFollowing(", (
                ("[ref, path, []]", "[]"), ("[ref, [a, b], []]", "[]"), ("[a, b]])", "[b, a]])"),
                ('rewrite!("agent"', 'rewrite!("helper"'), ('writer, when, [], facts', 'writer, height, [], facts'),
                ("result ==", "[] =="), ("updated == journal.nth(1)", "true"), ("when > height", "false"),
                ("routeReceipt!(before", "routeReceipt!(facts"), ("journal.nth(0), trail, marker", "journal.nth(0), trail, []"),
                ("when < confirmed", "false"), ('["Ask", writer, when]', '["Ask", owner, when]'), ("]], input]", "]], []]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_which_confirmation_times_survive_the_seal(self):
        # No worker has access to the private state comparison here.
        # An unchanged state after Pause rules out recovering a lost height.
        for resumed, client in product((False, True), (A, B)):
            _, accepted, earlier, direct, queued = self.stages(resumed, client)
            held, _, buffered, _ = earlier[-4:]
            for pending, local in ((held, direct), (buffered, queued)):
                confirm = ["Confirm", "held47", [accepted]]
                done = self.apply(pending, "owner", confirm, "owner47", 21196, "Recorded")
                early = self.apply(done, "agent", ["Step"], "local48", 21198, "Ask")
                views = []
                seals = []
                states = []
                for state in (early, local):
                    view = self.view(state, ["RouteFollowing"], 21220)
                    pause = ["Answer", ["Number", 48], ["Rests"]]
                    after = self.apply(state, "helper", pause, "pause48", 21219, "Pause")
                    phase, (latest, rest), previous = self.view(after, ["RouteChange"], 21220)
                    self.assertEqual((phase, previous), ("Rest", view[2]))
                    self.assertEqual(latest[1][3:], [view[0], view[1][2]])
                    self.assertEqual(rest[2], [*view[3][2], ["Pause", "pause48", 21219]] if local[2] else [])
                    self.assertEqual(after[6], [])
                    if resumed and not local[2]:
                        self.assertEqual(after[7][2], ["Ask", *view[1][-1][1:], "local48", 21198,
                                                        ["Pause", "pause48", 21219]])
                    views.append(view)
                    seals.append(latest)
                    states.append(after)
                self.assertEqual([v[3][2][1] for v in views], [["Recorded", "owner47", h] for h in (21196, 21197)])
                self.assertEqual(seals[0], seals[1])
                self.assertEqual(states[0] == states[1], not local[2])
