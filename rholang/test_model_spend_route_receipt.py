"""Start at the hold or confirmation for 47 with either generation of the Buffer journal."""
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
from . import model_spend_route_receipt as receipt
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
from .test_model_spend_route_result import ResultFixture, Reads as Original
from .test_query_start import CHECKOUT


class Reads(Original):
    model = receipt.MODEL


def evidence(script, ref, accepted, buffered, confirmed, view, proof, handlers, arrival, log):
    """The original commands and both outside logs stay out of the worker."""
    symbols = {}

    def atom(value):
        if value == ["Unknown"]:
            return "Unknown"
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    prior, page, command, writer, journal = script
    saved, head, (seen, (at, pos, count, old, _)), (trail, queued, events) = view
    when, position, (link, (_, record, delivery, (response, debit))), _, phase = head
    _, fields, base, context, offer, prediction, noted = record
    frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
    previous, item = proof["next"], proof["result"]
    route, source = ref.command[4][2], ref.full[2][1]
    facts = [
        ("Prior", atom([prior.step, prior.grant[0]]), atom(prior.grant), atom(page), atom(prior.request["payload"].hex())),
        ("Seal", str(at), str(pos), str(count), atom([old[3], old[0]]), atom(old), atom(seen)),
        (previous["status"], str(previous["observed"]), str(previous["number"]), atom(previous["key"]),
         atom(previous["request_body"])),
        ("Prepared", ref.client, route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Started", atom(ref.grant), source, ref.step, ref.grant[0], ref.client, route, atom(ref.full), atom(ref.live)),
        ("Reserved", atom(saved), saved[2], saved[3], saved[0], saved[5], saved[4][2]),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        ("Recovered", str(item["observed"]), str(item["position"]), str(item["number"]), atom(item["previous"]),
         item["event"], *item["key"], item["client"], item["model_route"], atom(item["context"]), atom(item["request_body"]),
         str(item["client_response"]["status"]), atom(item["client_response"]["body"]), str(item["spent"]),
         str(item["cap"]), "Unknown" if item["provider"] is None else "Known", item["destination"]),
        ("Note", ref.client, ref.grant[0], atom(["note47", 21193]), atom([["Ids", ["A", "C", "D"]], []]), atom(accepted[2])),
        ("Head", str(when), str(position), atom(link), debit[0], str(debit[1]), str(debit[2]), *debit[3],
         atom(frozen), atom([offer[6], noted]), atom([offer[7], prediction]), atom(offer),
         atom(model_body.response_bytes(response).hex()), atom(delivery), atom(phase)),
        ("Helper", atom(accepted[2]), "send47", atom(["helper", "send47", 21194]), atom([accepted])),
        ("HeldBy", "send47", "held47"),
        ("Read", atom([item["note"], item["at"]]), atom([item["value"], item["prediction"]]), atom(item["delivery"]),
         atom(item["delivery_status"]), item["status"], atom(item["buffer"]), atom(item["pending_input"]),
         atom(item["delivery_events"])),
        ("Journal", atom(trail), atom(queued), atom(events)),
        ("Destination", atom([accepted]), atom(log)),
    ]
    facts.extend(("Handler", name, str(handler.served)) for name, handler in handlers.items())
    mode = command[0]
    pending = []
    expected = [["Held", "held47", 21195]]
    if buffered:
        mode, writer = "Replaced", "Unknown"
        pending = ["held47", "input49", "query-send"]
        expected = [["Buffered", "input49", 21196]]
        facts.extend([("Replaced", source, *pending), ("Queued", *queued[:2], atom(queued))])
    elif journal:
        facts.append(("Resume", command[1][1], writer, atom(journal)))
        if trail and trail != ["Unknown"]:
            facts.append(("Hear", trail[0][1], trail[1][4][1], atom(trail)))
    else:
        facts.append(("Event", writer, command[3]))
    if confirmed:
        expected.append(["Recorded", "owner47", 21197])
        status = "OwnerConfirmed"
        facts.append(("Confirm", "send47", "held47", atom([accepted]), atom([status, "send47", "held47", "owner47"]),
                      atom(pending), atom(expected)))
    else:
        status = "Held"
        facts.append(("Hold", "send47", "held47", atom([status, "send47", "held47"]), atom(pending), atom(expected)))
    return facts, ("Delivered" if log else "NoArrival", status, mode, writer, route)


class ReceiptFixture(ResultFixture):
    def deliveries(self, claimed, at=21195):
        send = model_flat.pack(claimed[2][1])
        held = self.apply(claimed, "owner", ["Unknown", send, "send47"], "held47", at, "Held")
        queued = self.apply(held, "agent", ["Buffer", "held47", "query-send"], "input49", at + 1, "Buffered")
        accepted = ["Accepted", RUN, send, "send47"]
        confirm = ["Confirm", "held47", [accepted]]
        done = self.apply(held, "owner", confirm, "owner47", at + 2, "Recorded")
        buffered = self.apply(queued, "owner", confirm, "owner47", at + 2, "Recorded")
        return accepted, (held, done, queued, buffered)


class ReceiptTests(ReceiptFixture):
    model = receipt.MODEL
    pages = Reads

    def walk(self, state, *, at=21197, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, receipt.recover(RUN, reads, [], capacity=capacity)

    def test_fresh_workers_against_both_logs_and_the_original_journal(self):
        cases, controls = [], []
        for client, encoding in product((A, B), (0, 1)):
            route = routed.ROUTES[client]
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                resumed = writer != "event47"
                (_, _, asked), script = self.turns(resumed, who=client, encoding=encoding, writer=writer)
                old, earlier, page, command, _, events = script
                prior = self.original(old, earlier, client)
                won, ref, (_, _, _, claimed) = self.outcomes47(asked, client, encoding)
                grant = self.view(won, ["RouteGrant"], 21197)
                accepted, states = self.deliveries(claimed)
                journal = [command[1], [*events, ["Pause", "pause46", 21185], ["Hear", writer, 21186],
                           ["Ask", "ask47", 21187]], []] if resumed else []
                script = prior, page, command, writer, journal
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
                for (buffered, confirmed), state in zip(product((False, True), repeat=2), states, strict=True):
                    reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=receipt.recover, height=21197)
                    self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteReceipt"], 22))
                    self.assertEqual(reads.commands[3], ["ReleaseHistory", "Continue", 21, [20, "ask45", "s45"]])
                    self.assertEqual(set(proof), {"first", "second", "current", "next", "result"})
                    view, item = reads.views[0], proof["result"]
                    self.assertEqual(view[:3], self.view(state, ["RouteHelper"], 21197))
                    self.assertEqual((view[0], grant[2]), (grant[0], journal))
                    self.assertEqual(proof["next"]["request_body"], prior.request["payload"].hex())
                    self.assertEqual((item["request_body"], item["context"]), (ref.request["payload"].hex(), ref.full))
                    self.assertEqual(item["client_response"], dict(status=200, body=body.hex()))
                    self.assertEqual(item["status"], "OwnerConfirmed" if confirmed else "Held")
                    self.assertEqual((item["provider"], item["destination"], item["spent"], item["cap"]),
                                     (None, "Unknown", 1, 2))
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual(item["buffer"], ["Unknown"] if buffered else journal)
                    self.assertEqual(item["pending_input"], ["held47", "input49", "query-send"] if buffered else [])
                    args = script, ref, accepted, buffered, confirmed
                    if buffered:
                        # Substituting the real old history on both sides is
                        # still wrong. The live journal can no longer prove it.
                        wrong_view = deepcopy(view)
                        wrong_view[3][0] = journal
                        wrong_proof = dict(proof, result=dict(item, buffer=journal))
                        wrong = evidence(*args, wrong_view, wrong_proof, handlers, row, delivered)
                        controls.append((wrong[0], None))
                    elif resumed:
                        # Without the input script, a missing journal can
                        # pass as Event. MM2 has the original Resume.
                        lost = deepcopy(state)
                        lost[7] = []
                        other, rebuilt = self.walk(lost)
                        self.assertEqual(rebuilt["result"]["buffer"], [])
                        wrong = evidence(*args, other.views[0], rebuilt, handlers, row, delivered)
                        controls.append((wrong[0], None))
                    if resumed:
                        key = buffered, confirmed
                        if key in twins:
                            other_state, other_view, other_proof = twins[key]
                            self.assertEqual(view[:3], other_view[:3])
                            if buffered:
                                self.assertEqual((state, view, proof), twins[key])
                            else:
                                self.assertNotEqual(other_state[7], state[7])
                                self.assertNotEqual(other_view[3], view[3])
                                controls.append((evidence(*args, other_view, other_proof, handlers, row, delivered)[0], None))
                        twins[key] = state, view, proof
                    args = *args, view, proof, handlers
                    for records in (empty, delivered):
                        cases.append(evidence(*args, row, records))
                    for wrong in (delivered * 2, [[*accepted[:-1], "send45"]]):
                        controls.append((evidence(*args, row, wrong)[0], None))
                    alternate = model_body.response_bytes(model_body.reports("s47")[1 - encoding])
                    wrong = dict(row, response_body=base64.b64encode(alternate).decode())
                    controls.append((evidence(*args, wrong, delivered)[0], None))
        self.assertEqual((len(cases), len(controls)), (96, 192))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 12_592)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_receipt.mm2", cases + controls)
            self.assertEqual(counts, dict(Delivered=48, NoArrival=48, withheld=len(controls)))

    def test_each_gap_through_replacement_confirmation_and_pause(self):
        for resumed, client in product((False, True), (A, B)):
            (_, _, asked), _ = self.turns(resumed)
            _, _, (_, _, _, claimed) = self.outcomes47(asked, client)
            accepted, (held, done, queued, recorded) = self.deliveries(claimed)
            # At gap 21 the last read of the original state is at 21217.
            # Complete each suffix no earlier than that, before the next read.
            later = self.apply(held, "agent", ["Buffer", "held47", "query-send"], "input49", 21217, "Buffered")
            confirm = ["Confirm", "held47", [accepted]]
            after = self.apply(later, "owner", confirm, "owner47", 21218, "Recorded")
            direct = self.apply(held, "owner", confirm, "owner47", 21218, "Recorded")
            updated = self.apply(queued, "owner", confirm, "owner47", 21218, "Recorded")

            def finish(state):
                local = self.apply(state, "agent", ["Step"], "local48", 21219, "Ask")
                pause = ["Answer", ["Number", 48], ["Rests"]]
                return self.apply(local, "helper", pause, "pause48", 21220, "Pause")

            for initial, final in ((held, later), (held, direct), (held, finish(after)),
                                   (queued, finish(updated)), (done, finish(done)), (recorded, finish(recorded))):
                reads, expected = self.walk(initial)
                self.assertEqual(len(reads.commands), 22)
                for gap in range(1, len(reads.commands)):
                    with self.subTest(resumed=resumed, client=client, phase=initial[2][:1], gap=gap):
                        moved, proof = self.walk(initial, later=final, gap=gap)
                        self.assertEqual(moved.commands, reads.commands)
                        self.assertEqual(proof["result"], expected["result"])
                        for key in ("first", "second", "current", "next"):
                            self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_a_matching_live_phase_may_clear_the_marker_privately(self):
        (_, _, asked), _ = self.turns(True)
        won, _, earlier = self.outcomes47(asked)
        claimed = earlier[-1]
        accepted, states = self.deliveries(claimed)
        held, done, queued, recorded = states
        for other in (asked, won, *earlier, *self.finish47(claimed, buffer=True)):
            self.assertEqual(self.view(other, ["RouteReceipt"], 21220), [])
        for state in states:
            original = deepcopy(state)
            for actor in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, state, actor, ["RouteReceipt"], "peek", 21197),
                                 ("Ignored", state, ["Quiet"], []))
            for actor in (A, B):
                self.apply(state, actor, tagged(start(asked), routed.ROUTES[actor]), "again47", 21198, "Ignored")
            self.apply(state, "helper", ["Start", accepted[2]], "repeat47", 21198, "Ignored")
            self.assertEqual(self.view(state, ["RouteReceipt"], 21194), [])
            for path in ((5, 21), (5, 20), (5, "routes", 21), (5, "routes", 20), (5, "sends", 20),
                         (8, ("note45", "send45")), (9, 17)):
                broken = deepcopy(state)
                data = broken
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, broken, "runner", ["RouteReceipt"], "peek", 21197))
            for path, value in (
                ((0, 2), ["At", ["Zero"]]), ((4, 2, "Send", 1), "other"), ((4, 2, "Send", 2), 21192),
                ((4, 3, 1), 2), ((4, 2, "s47"), ["Released"]), ((4, 2, "Route", 4, 2), "West1"),
                ((5, "routes", 21, 6), 21191), ((5, "sends", 20, 1), []), ((5, 21, 1, 0), "ask43"),
                ((6,), asked[6]), ((7,), queued[7] if state[6] else held[7]),
            ):
                broken = deepcopy(state)
                replace(broken, path, value)
                with self.subTest(path=path):
                    self.assertEqual(self.view(broken, ["RouteReceipt"], 21197), [])
            self.assertEqual(state, original)
        for state, path, value in (
            (held, (6,), []), (held, (6, 0, 0), "other"), (held, (6, 0, 1), 21193),
            (held, (6, 0, 1), 21198), (held, (6,), done[6]), (held, (2, 2), "other"),
            (held, (7, 1, 4, 2), 21188), (done, (7, 1, 5, 1), "ask45"),
            (done, (6,), held[6]), (done, (6, 1, 0), "wrong"), (done, (6, 1, 1), 21194),
            (done, (6, 1, 1), 21198), (queued, (6,), held[6]), (queued, (7, 1, 0, 1), "other"),
            (queued, (7, 0, 0), "wrong"), (queued, (7, 1, 0, 2), 21193), (queued, (7, 1, 0, 2), 21198),
            (queued, (7, 1, 0, 0), "Held"), (recorded, (7, 1, 1, 1), "other"),
            (recorded, (7, 1, 1, 2), 21195), (recorded, (7, 1, 1, 2), 21198),
            (recorded, (7, 2), ["Ask"]), (recorded, (7,), queued[7]),
        ):
            broken = deepcopy(state)
            broken[2] = deepcopy(state[2])
            replace(broken, path, value)
            with self.subTest(path=path, value=value):
                self.assertEqual(self.view(broken, ["RouteReceipt"], 21197), [])
        for state in (done, recorded):
            missing = deepcopy(state)
            del missing[8]["note47", "send47"]
            self.assertIsNone(issue(self.model, missing, "runner", ["RouteReceipt"], "peek", 21197))

    def test_reject_changed_receipts_and_stop_at_any_missing_read(self):
        (_, _, asked), _ = self.turns(True)
        _, _, (_, _, _, claimed) = self.outcomes47(asked)
        _, (held, done, queued, recorded) = self.deliveries(claimed)
        for state, path, value in (
            (held, (0, 4, 2), "West1"), (held, (1, 4, 1), "other"), (held, (1, 4, 2), "other"),
            (held, (3, 0), ["Unknown"]), (held, (3, 0, 1, 4, 1), "held47"),
            (held, (3, 2, 0, 1), "other"), (held, (3, 2, 0, 2), 21193), (held, (3, 2, 0, 2), True),
            (done, (2, 1, 2), 20), (done, (1, 4, 3), "other"), (done, (3, 2, 1, 1), "other"),
            (done, (3, 2, 1, 2), 21194), (done, (3, 2, 1, 2), 21198), (done, (3, 0, 1, 4, 1), "owner47"),
            (queued, (3, 0), []), (queued, (3, 0), held[7]), (queued, (3, 1), []),
            (queued, (3, 1, 0), "other"), (queued, (3, 1, 1), "other"), (queued, (3, 2, 0, 1), "other"),
            (recorded, (3, 2, 1, 2), 21195), (recorded, (3, 2, 0, 2), 21198),
            (recorded, (3, 2, 1, 1), "send47"), (recorded, (3, 2, 1, 2), False),
        ):
            def edit(command, reply):
                if command == ["RouteReceipt"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(state, edit=edit)
        for limit in (True, 25650):
            with self.assertRaises(ValueError):
                self.walk(recorded, capacity=limit)
        self.walk(recorded, capacity=25651)
        for stop in range(22):
            reads = Reads(recorded, 21197)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                receipt.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_guard_the_joint_peek_phase_and_private_replay(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteReceipt"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                   ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeReceipt(", (
                ("routeHelper!(facts", "routeHelper!([]"), ("ref == queued", "true"),
                ("winner == sender", "true"), ("writer == owner", "true"), ("at > height", "false"),
                ('kind == "Held"', 'kind == "Buffered"'), ("writer == hold", "true"),
                ('[hold, writer, "query-send"]', 'queued'), ("at < sent", "false"), ("at > limit", "false"),
                ("debit == index.nth(3)", "true"), ("contains(saved.nth(0))", 'contains("other")'),
                ("proof.nth(0), []", "[], []"), ("n + 1", "n + 2"), ("slot.nth(1).nth(2)", "[]"),
                ("grant == saved", "true"), ("position, position", "position, count"),
                ("attempt ==", "[] =="), ('["Unknown"]', '[]'), ("proof.nth(2)", "[]"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_buffer_preserves_the_hold_writer_but_loses_its_height(self):
        for resumed, client in product((False, True), (A, B)):
            (_, _, asked), _ = self.turns(resumed)
            _, _, (_, _, _, claimed) = self.outcomes47(asked, client)
            accepted, (held, done, queued, recorded) = self.deliveries(claimed)
            # The same hold could have been committed at the helper's height.
            early = self.apply(claimed, "owner", ["Unknown", accepted[2], "send47"], "held47", 21194, "Held")
            confirm = ["Confirm", "held47", [accepted]]
            direct = self.apply(early, "owner", confirm, "owner47", 21197, "Recorded")
            for left, right in ((held, early), (done, direct)):
                a, b = (self.walk(state)[1]["result"] for state in (left, right))
                self.assertEqual(a["delivery_status"], b["delivery_status"])
                self.assertEqual([a["delivery_events"][0], b["delivery_events"][0]],
                                 [["Held", "held47", 21195], ["Held", "held47", 21194]])
            replaced = self.apply(early, "agent", ["Buffer", "held47", "query-send"], "input49", 21196, "Buffered")
            later = self.apply(replaced, "owner", confirm, "owner47", 21197, "Recorded")
            for left, right in ((queued, replaced), (recorded, later)):
                self.assertEqual(left, right)
                item = self.walk(right)[1]["result"]
                self.assertEqual(item["delivery_status"][2], "held47")
                self.assertEqual(item["delivery_events"][0], ["Buffered", "input49", 21196])
                self.assertEqual(item["buffer"], ["Unknown"])

    def test_which_writers_survive_the_next_step_and_pause(self):
        # Only the comparison can see private slots. Step and Rest can
        # return identical views for different surviving Resume writers.
        tracker = Trackers(self.source)
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def rewrite(actor, facts, command):
            rule, = (v for arm in arms if (v := emitted(arm.strip(), actor, model_flat.pack(facts), command)))
            return rule

        for client, encoding in product((A, B), (0, 1)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                resumed = writer != "event47"
                (_, _, asked), _ = self.turns(resumed, who=client, encoding=encoding, writer=writer)
                _, _, (_, _, _, claimed) = self.outcomes47(asked, client, encoding)
                _, (_, done, _, recorded) = self.deliveries(claimed)
                for queued, pending in ((False, done), (True, recorded)):
                    original = self.view(pending, ["RouteReceipt"], 21199)
                    pauses = []
                    for step in ("local48", "alternate48"):
                        local = self.apply(pending, "agent", ["Step"], step, 21198, "Ask")
                        pause = ["Answer", ["Number", 48], ["Rests"]]
                        after = self.apply(local, "helper", pause, "pause48", 21199, "Pause")
                        pauses.append(after)
                        for state in (local, after):
                            self.assertEqual(self.view(state, ["RouteReceipt"], 21199), [])
                        opened = self.view(local, ["RouteStep"], 21199)
                        rested = self.view(after, ["RouteRest"], 21199)
                        self.assertEqual(opened[:3], original[:3])
                        number, job, events = opened[3]
                        self.assertEqual(events, [*original[3][2], ["Ask", step, 21198]])
                        self.assertEqual(rested[1][2], [*events, ["Pause", "pause48", 21199]] if queued else [])
                        self.assertEqual(bool(self.view(local, ["BufferedTurn", []], 21199)), queued)
                        self.assertEqual(self.view(after, ["BufferedTurn", []], 21199), [])

                        # Replay the emitted Step on the private prefix.
                        # Its Ask is also attached to a completed Resume
                        # journal in trackFollowing, until the next Buffer.
                        facts = local[0]
                        before = ["State", ["Turn", ["Think"]], ["At", facts[4][1]], facts[3], ["Ready"]]
                        rule = rewrite("agent", before, ["Step"])
                        self.assertEqual(rule, ["Ask", model_flat.pack(facts),
                                                ["AskModel", number, model_flat.pack(facts[3][1])], []])
                        ask = tracker.run("trackFollowing", model_flat.pack(pending[7]), "Ask", step, 21198, [], rule[1])
                        self.assertEqual(ask, model_flat.pack(local[7]))
                        # The tracker sees the new Past before sealPast
                        # replaces those rows with a page cursor.
                        pause_rule = rewrite("helper", facts, pause)
                        self.assertEqual(pause_rule[1][3], ["Past", rested[0][0][1]])
                        closed = tracker.run("trackFollowing", ask, "Pause", "pause48", 21199, [], pause_rule[1])
                        self.assertEqual(closed, model_flat.pack(after[7]))
                        copy = [before, *local[1:]]
                        if queued:
                            copy[7] = [job[1], events[:2], []]
                        else:
                            copy[6] = local[6][:2]
                            if resumed:
                                self.assertEqual(self.view(copy, ["RouteReceipt"], 21199), [])
                                following = ["Ask", *opened[1][-1][1:], step, 21198]
                                self.assertEqual(local[7][2], following)
                                self.assertEqual(after[7][2], [*following, ["Pause", "pause48", 21199]])
                                copy[7] = [*local[7][:2], []]
                        self.assertEqual(copy, pending)
                        self.assertEqual(self.view(copy, ["RouteReceipt"], 21199), original)

                        if writer == "resume47":
                            twins[queued, step] = local, after, opened, rested
                        elif writer == "alternate47":
                            old, sealed, first, last = twins[queued, step]
                            self.assertEqual((opened, rested), (first, last))
                            self.assertEqual((old == local, sealed == after), (queued, queued))
                    self.assertEqual(pauses[0] == pauses[1], not (resumed or queued))
