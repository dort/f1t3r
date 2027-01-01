"""Lose the first grant receipt. Only the later outcome and the surviving journal remain."""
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
from . import model_spend_route_result as result
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_grant import GrantFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = result.MODEL


def evidence(script, report, ref, expected, body, view, proof, handlers, arrival):
    """Only the comparison has the original commands, grants and HTTP log."""
    symbols = {}

    def atom(value):
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, grant):
        start_id, (_, n), source, step, (version, recipe, route), client, when = grant
        return kind, str(n), source, step, start_id, atom([version, recipe]), route, client, str(when)

    prior, page, command, writer, journal = script
    phase, (saved, head, (seen, (at, pos, count, old, _))), trail = view
    previous, item = proof["next"], proof["result"]
    route = ref.command[4][2]
    facts = [
        ("Prior", atom([prior.step, prior.grant[0]]), atom(prior.grant), atom(page), atom(prior.request["payload"].hex())),
        ("Seal", str(at), str(pos), str(count), atom([old[3], old[0]]), atom(old), atom(seen)),
        (previous["status"], str(previous["observed"]), str(previous["number"]), atom(previous["key"]),
         atom(previous["request_body"])),
        ("Ask", str(ref.number), ref.full[2][1], ref.step, atom(ref.full)),
        reservation("ModelStarted", ref.grant), reservation("Reserved", saved),
        ("Prepared", ref.request["request_id"], route, atom(ref.live), atom(ref.request["payload"].hex())),
        ("Recovered", str(item["observed"]), str(item["position"]), str(item["number"]), atom(item["previous"]),
         item["event"], *item["key"], atom([item["repair"], item["recipe"]]), item["client"], str(item["started"]),
         item["model_route"], atom(item["context"]), atom(item["request_body"]), atom(item["buffer"]),
         str(item["spent"]), str(item["cap"]), "Unknown" if item["provider"] is None else "Known", item["destination"]),
    ]
    if journal:
        hold, source, text = command[1]
        facts.extend([("Buffer", source, hold, text), ("Resume", source, hold, writer, atom(journal))])
        if trail:
            facts.append(("Journal", trail[0][1], trail[1][4][1], atom(trail)))
    else:
        facts.append(("Event", str(command[1][1]), writer, command[3]))
    if phase == "Held":
        _, _, _, (_, when, position, link, (_, (_, frozen, author, lost), _, ((reason,), debit))), late = head
        sender, height, client, win, ask, (kind,) = report
        scheduled = ["late47", 21194, body] if expected == "Late" else []
        facts.extend([
            ("ModelReported", client, ask, win, atom([sender, height]), kind),
            ("ModelReport", phase, atom([author, lost]), reason, atom(late)),
            (item["status"], atom(item["report"][:2]), item["report"][2][0], atom(item["late"])),
            ("Schedule", atom(scheduled)),
        ])
        if scheduled:
            facts.append(("LateAnswer", atom(scheduled), atom(model_body.response_bytes(scheduled[2]).hex())))
        elif arrival:
            facts.append(("Unrecorded", atom(model_body.response_bytes(body).hex())))
    else:
        when, position, (link, (_, record, delivery, (response, debit))), _, _ = head
        _, fields, base, context, offer, prediction, noted = record
        frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        facts.extend([
            ("Note", ref.client, ref.grant[0], atom(["note47", 21193]), atom([["Ids", ["A", "C", "D"]], []])),
            ("ModelNote", phase, atom([offer[6], noted]), atom([offer[7], prediction]),
             atom(model_body.response_bytes(response).hex()), atom(delivery)),
            ("Answer", item["status"], atom([item["note"], item["at"]]), atom([item["value"], item["prediction"]]),
             atom(item["client_response"]["body"]), atom(item["delivery"])),
        ])
        if expected == "Started":
            facts.append(("Started", atom(["helper", "send47", 21194])))
    facts.append(("Head", str(when), str(position), atom(link), debit[0], str(debit[1]), str(debit[2]),
                  *debit[3], atom(frozen), atom(trail)))
    facts.extend(("Handler", target, str(handler.served)) for target, handler in handlers.items())
    if arrival:
        facts.append(("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
                      str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())))
    return facts, (expected, command[0], writer, route, ref.step)


class ResultFixture(GrantFixture):
    model = result.MODEL
    pages = Reads

    def outcomes47(self, asked, client=A, encoding=1):
        won, ref = self.reference47(asked, client, 21192)
        report = ["ReportModel", *start(asked)[1:], "s47", ["NoReply"]]
        answer = ["AnswerModel", *start(asked)[1:], "s47", ["Wants", "open_tasks"], model_body.reports("s47")[encoding]]
        held = self.apply(won, client, report, "reported47", 21193, "ModelReported")
        late = self.apply(held, client, answer, "late47", 21194, "LateAnswer")
        offered = self.apply(won, client, answer, "note47", 21193, "Note")
        send = model_flat.pack(offered[2][1])
        claimed = self.apply(offered, "helper", ["Start", send], "send47", 21194, "Started")
        return won, ref, (held, late, offered, claimed)


class ResultTests(ResultFixture):
    def walk(self, state, *, at=21194, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, result.recover(RUN, reads, [], capacity=capacity)

    def test_rebuild_from_each_outcome_against_the_original_script_and_handler(self):
        cases, controls = [], []
        for client, encoding in product((A, B), (0, 1)):
            route = routed.ROUTES[client]
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                queued = writer != "event47"
                (_, _, asked), script = self.turns(queued, who=client, encoding=encoding, writer=writer)
                old, earlier, page, command, _, events = script
                prior = self.original(old, earlier, client)
                won, ref, states = self.outcomes47(asked, client, encoding)
                grant = self.view(won, ["RouteGrant"], 21194)
                journal = [command[1], [*events, ["Pause", "pause46", 21185], ["Hear", writer, 21186],
                           ["Ask", "ask47", 21187]], []] if queued else []
                body = model_body.reports("s47")[encoding]
                args = (prior, page, command, writer, journal), self.reports["47"], ref
                handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                    row = None
                    for label, state in zip(("NoArrivalYet", "Late", "Offered", "Started"), states, strict=True):
                        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=result.recover, height=21194)
                        self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteResult"], 22))
                        self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]])
                        self.assertEqual(set(proof), {"first", "second", "current", "next", "result"})
                        view, item = reads.views[0], proof["result"]
                        self.assertEqual(view[:2], self.view(state, ["RouteChange"], 21194))
                        self.assertEqual((view[1][0], view[2]), (grant[0], grant[2]))
                        self.assertEqual((view[2], item["buffer"]), (journal, journal))
                        self.assertEqual(proof["next"]["request_body"], prior.request["payload"].hex())
                        self.assertEqual((item["context"], item["request_body"]), (ref.full, ref.request["payload"].hex()))
                        self.assertEqual((item["spent"], item["cap"], item["provider"], item["destination"]),
                                         (1, 2, None, "Unknown"))
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                        if label in ("NoArrivalYet", "Late"):
                            self.assertEqual((item["status"], item["report"]), ("Held", ["reported47", 21193, ["NoReply"]]))
                            self.assertEqual(item["late"], ["late47", 21194, body] if label == "Late" else [])
                            self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
                        else:
                            self.assertEqual((item["status"], item["value"]), (label, ["Ids", ["A", "C", "D"]]))
                            self.assertEqual(item["client_response"]["body"], model_body.response_bytes(body).hex())
                            self.assertEqual(item["delivery"], ["helper", "send47", 21194] if label == "Started" else [])
                        cases.append(evidence(*args, label, body, view, proof, handlers, row))
                        if queued:
                            if label in twins:
                                twin, other = twins[label]
                                self.assertEqual(twin[:2], view[:2])
                                self.assertNotEqual(twin[2], view[2])
                                controls.append((evidence(*args, label, body, twin, other, handlers, row)[0], None))
                            twins[label] = view, proof
                            missing = deepcopy(state)
                            missing[7] = []
                            other, rebuilt = self.walk(missing)
                            self.assertEqual(rebuilt["result"]["buffer"], [])
                            controls.append((evidence(*args, label, body, other.views[0], rebuilt, handlers, row)[0], None))
                        if row is None:
                            log = Path(root) / route
                            response = model_body.response_bytes(body)
                            self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, response), (200, response))
                            row, = helpers.read(log)
                            self.assertEqual(self.walk(state)[1], proof)
                            cases.append(evidence(*args, "Arrived", body, view, proof, handlers, row))
                        else:
                            # The other JSON encoding carries the same message and Start.
                            wrong = dict(row, response_body=base64.b64encode(
                                model_body.response_bytes(model_body.reports("s47")[1 - encoding])).decode())
                            controls.append((evidence(*args, label, body, view, proof, handlers, wrong)[0], None))
        self.assertEqual((len(cases), len(controls)), (60, 84))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 6996)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_result.mm2", cases + controls)
            self.assertEqual(counts, dict(NoArrivalYet=12, Arrived=12, Late=12, Offered=12, Started=12,
                                          withheld=len(controls)))

    def test_first_phase_survives_a_change_in_every_gap(self):
        for queued, client in product((False, True), (A, B)):
            (_, _, asked), _ = self.turns(queued)
            # Even at gap 21 the last old observation is at 21212.
            # None of the changes may predate that observation.
            _, held, offered, _ = self.later(asked, client=client, started=21192, outcome_at=21192)
            send = model_flat.pack(offered[2][1])
            answer = ["AnswerModel", *start(asked)[1:], "s47", ["Wants", "open_tasks"], model_body.reports("s47")[1]]
            late = self.apply(held, client, answer, "late47", 21192, "LateAnswer")
            claimed = self.apply(offered, "helper", ["Start", send], "send47", 21192, "Started")
            delayed = self.apply(held, client, answer, "late47", 21212, "LateAnswer")
            started = self.apply(offered, "helper", ["Start", send], "send47", 21212, "Started")
            local, _ = self.finish47(started, buffer=True)
            _, paused = self.finish47(claimed, buffer=True)
            self.assertNotEqual(paused[7], claimed[7])
            older = self.paths["Buffer", B, 1].answer
            both = self.apply(late, B, older, "late40", 21212, "LateAnswer")
            for initial, later in ((held, delayed), (late, both), (offered, started), (offered, local),
                                   (claimed, paused)):
                reads, expected = self.walk(initial, at=21192)
                self.assertEqual(len(reads.commands), 22)
                for gap in range(1, len(reads.commands)):
                    with self.subTest(queued=queued, client=client, phase=initial[2][0], gap=gap):
                        moved, proof = self.walk(initial, at=21192, later=later, gap=gap)
                        self.assertEqual(moved.commands, reads.commands)
                        self.assertEqual(proof["result"], expected["result"])
                        for key in ("first", "second", "current", "next"):
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_new_buffer_erases_the_only_difference_between_two_resume_writers(self):
        for client, encoding in product((A, B), (0, 1)):
            twins = []
            for writer in ("resume47", "alternate47"):
                (_, _, asked), _ = self.turns(True, who=client, encoding=encoding, writer=writer)
                _, _, (_, _, _, claimed) = self.outcomes47(asked, client, encoding)
                send = model_flat.pack(claimed[2][1])
                held = self.apply(claimed, "owner", ["Unknown", send, "send47"], "held47", 21195, "Held")
                confirm = ["Confirm", "held47", [["Accepted", RUN, send, "send47"]]]
                done = self.apply(held, "owner", confirm, "owner47", 21196, "Recorded")
                buffered = self.apply(held, "agent", ["Buffer", "held47", "query-send"], "input49", 21196, "Buffered")
                trail = self.view(claimed, ["RouteResult"], 21194)[2]
                self.assertEqual(trail[1][4], ["Hear", writer, 21186])
                for state, status in ((held, "Held"), (done, "OwnerConfirmed")):
                    self.assertEqual(state[7], trail)
                    self.assertEqual(self.view(state, ["RouteChange"], 21196)[1][1][-1][0], status)
                    self.assertEqual(self.view(state, ["RouteResult"], 21196), [])
                self.assertEqual(buffered[7], [["held47", "input49", "query-send"], [["Buffered", "input49", 21196]], []])
                self.assertEqual(self.view(buffered, ["RouteResult"], 21196), [])
                twins.append((claimed, held, done, buffered))
            left, right = twins
            for a, b in zip(left[:3], right[:3], strict=True):
                self.assertNotEqual(a[7], b[7])
                self.assertEqual(a[:7] + a[8:], b[:7] + b[8:])
                self.assertEqual(self.view(a, ["RouteChange"], 21196), self.view(b, ["RouteChange"], 21196))
            self.assertEqual(left[3], right[3])

    def test_private_grant_replay_with_or_without_the_new_delivery_marker(self):
        for who, encoding, client in product((A, B), (0, 1), (A, B)):
            for writer in ("event47", "resume47", "alternate47"):
                queued = writer != "event47"
                (_, _, asked), _ = self.turns(queued, who=who, encoding=encoding, writer=writer)
                won, _, (_, _, _, claimed) = self.outcomes47(asked, client, encoding)
                original = self.view(won, ["RouteGrant"], 21197)
                self.assertTrue(original)
                send = model_flat.pack(claimed[2][1])
                held = self.apply(claimed, "owner", ["Unknown", send, "send47"], "held47", 21195, "Held")
                buffered = self.apply(held, "agent", ["Buffer", "held47", "query-send"], "input49", 21196, "Buffered")
                confirm = ["Confirm", "held47", [["Accepted", RUN, send, "send47"]]]
                marker = [["held47", 21195], ["owner47", 21197]]
                for pending, events, expected in ((held, marker, original), (buffered, [], [])):
                    done = self.apply(pending, "owner", confirm, "owner47", 21197, "Recorded")
                    self.assertEqual((pending[6], done[6]), (events[:1], events))
                    for state, phase in ((pending, "Held"), (done, "OwnerConfirmed")):
                        changed = self.view(state, ["RouteChange"], 21197)
                        self.assertEqual((changed[0], changed[1][0], changed[1][1][-1][0]),
                                         ("Helper", original[0], phase))
                        self.assertEqual(self.view(state, ["RouteResult"], 21197), [])
                        # Only this test sees the slots. A new hold belongs to
                        # delivery 47, not to the Ask which preceded its grant.
                        copy = self.grant_prefix47(state)
                        self.assertEqual(self.view(copy, ["RouteGrant"], 21197), [])
                        copy[6] = []
                        self.assertEqual(self.view(copy, ["RouteGrant"], 21197), expected)

    def test_joint_peek_requires_the_live_outcome_and_archived_helper(self):
        (_, heard, asked), _ = self.turns(True)
        won, _, states = self.outcomes47(asked)
        held, late, offered, claimed = states
        send = model_flat.pack(claimed[2][1])
        pending = self.apply(claimed, "owner", ["Unknown", send, "send47"], "held47", 21195, "Held")
        for other in (heard, asked, won, pending, *self.finish47(claimed, buffer=True)):
            self.assertEqual(self.view(other, ["RouteResult"], 21218), [])
        for state in states:
            original = deepcopy(state)
            missing = deepcopy(state)
            del missing[4][2]["Send"]
            self.assertEqual(self.view(missing, ["RouteResult"], 21194), [])
            for actor in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, state, actor, ["RouteResult"], "peek", 21194),
                                 ("Ignored", state, ["Quiet"], []))
            self.assertEqual(self.view(state, ["RouteResult"], 21192), [])
            for actor in (A, B):
                self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again47", 21195, "Ignored")
            for path in ((5, 21), (5, 20), (5, "routes", 21), (5, "routes", 20), (5, "sends", 20),
                         (8, ("note45", "send45")), (9, 17)):
                broken = deepcopy(state)
                data = broken
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, broken, "runner", ["RouteResult"], "peek", 21194))
            for path, value in (
                ((0, 1), ["Turn", ["Rest"]]), ((0, 2), ["At", ["Zero"]]),
                ((4, 2, "s47"), ["Released"]), ((4, 2, "Send"), ["helper", "wrong", 21194]),
                ((4, 1, 0), "wrong"), ((4, 2, "Route", 4, 2), "West1"), ((4, 3, 1), 2),
                ((5, 21, 1, 0), "ask43"), ((5, 20, 3, 1, 1), 2), ((5, "sends", 20, 1), []),
                ((5, "routes", 21, 6), 21191), ((6,), asked[6]), ((7, 1, 3, 1), "pause44"),
                ((7, 1, 4, 2), 21188), ((7, 1, 5, 1), "ask45"),
            ):
                broken = deepcopy(state)
                replace(broken, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(broken, ["RouteResult"], 21194), [])
            self.assertEqual(state, original)
        for state, path, value in (
            (held, (2, 4), "wrong"), (held, (5, 21, 2, 1, 1), "wrong"),
            (late, (2, 8, 1), 21192), (late, (2, 8, 1), 21195), (late, (2, 8, 2), model_body.reports("s45")[1]),
            (offered, (2, 1, 6), "wrong"), (offered, (5, 21, 2, 3, 2, 2), "other"),
            (claimed, (4, 2, "Send", 1), "wrong"), (claimed, (4, 2, "Send", 2), 21192),
        ):
            broken = deepcopy(state)
            broken[2] = deepcopy(state[2])  # Keep the archived offer independent of the live job.
            replace(broken, path, value)
            with self.subTest(path=path):
                self.assertEqual(self.view(broken, ["RouteResult"], 21194), [])

    def test_refuse_inconsistent_receipts_and_missing_replies(self):
        (_, _, asked), _ = self.turns(True)
        _, _, (held, late, offered, claimed) = self.outcomes47(asked)
        for state, path, value in (
            (held, (0,), "Helper"), (held, (1, 1, 1), "late47"), (held, (1, 1, 3, 2), 20),
            (late, (1, 1, 4, 0), "ask47"), (late, (1, 1, 4, 1), 21195),
            (offered, (1, 0, 4, 2), "West1"), (offered, (1, 1, 4, 1, 6), "other"),
            (offered, (1, 1, 2, 1, 3, 1, 1), True), (offered, (1, 1, 2, 1, 3, 0, 3), "s45"),
            (claimed, (0,), "Offered"), (claimed, (1, 1, 4, 0), "Held"), (claimed, (1, 1, 4, 1), "other"),
            (claimed, (1, 2, 1, 2), 20), (claimed, (1, 2, 0, 0, 3), "wrong"),
            (held, (2, 1, 4, 1), "reported47"), (offered, (2, 1, 4, 1), "note47"),
            (claimed, (2, 1, 4, 1), "send47"), (late, (2, 1, 4, 1), "late47"),
            (claimed, (2, 1, 5, 2), 21188), (late, (2, 1, 4, 1), "peek-21194"),
        ):
            def edit(command, reply):
                if command == ["RouteResult"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)
        for limit in (True, 25650):
            with self.assertRaises(ValueError):
                self.walk(claimed, capacity=limit)
        self.walk(claimed, capacity=25651)
        for stop in range(22):
            reads = Reads(claimed, 21194)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                result.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_only_the_private_prefix_may_restore_send(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteResult"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                  ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeResult(", (
                ('["Started", _, _]', '["Held", _, _]'), ('get("Send")', 'get("Route")'),
                ('not (index.nth(2).contains(saved.nth(0)))', 'true'), ('view.nth(0) != "Held"', 'true'),
                ("journal.nth(2) == []", "true"), ("routeChange!(facts", "routeChange!([]"),
                ("at < lost", "false"), ("at > height", "false"), ("body ==", "[] =="),
                ('kind == "Started"', 'kind == "Held"'), ("position == (count - 1)", "true"),
                ("debit == index.nth(3)", "true"), ("index.nth(1) == debit.nth(3)", "true"),
                ("n + 1", "n + 2"), ('routeGrant!(["State"', 'routeGrant!(["Other"'), ("claim, recipe], journal", "[], recipe], journal"),
                ('set("Send", slot.nth(1).nth(2))', 'set("Send", [])'), ("grant == saved", "true"),
                ("attempt == choice.nth(2)", "true"), ("position, position", "position, count"),
                ("view ++ [trail]", "view ++ [[]]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
