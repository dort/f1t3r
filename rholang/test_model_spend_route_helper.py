"""First observation of a helper for 45, independent response bytes and delivery evidence."""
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
from . import model_spend_route_helper as helper
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_answer import AnswerFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = helper.MODEL


def evidence(win, page, ref, writes, reads, proof, handlers, arrival, log):
    """Only the comparison sees the original writers, HTTP exchange and destination."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    grant, head, (loaded, (at, position, count, earlier, _)) = reads.views[0]
    height, pos, (link, (ask, record, delivery, (packed, _))), adopted, phase = head
    offer = record[4]
    (_, live), decision, (_, value, predicted, writer, client) = writes
    _, before, pin = reads.commands[1]
    via, (row,), prior = reads.views[1]
    current, item = proof["current"], proof["next"]
    answer = item["client_response"]
    route = ref.command[4][2]
    accepted = atom([["Accepted", RUN, live, "send45"]])
    facts = [
        ("Predecessor", atom([win.grant[3], win.grant[0]]), atom(win.grant), atom(page), atom(page[0])),
        ("Sealed", str(at), str(position), str(count), atom([earlier[3], earlier[0]]), atom(earlier), atom(loaded)),
        (current["status"], str(current["observed"]), str(current["number"]), atom(current["key"]),
         atom(current["checkpoint"])),
        (before, *map(str, pin)),
        (via, str(row[0][0]), atom(row[0][1:]), str(prior[1][0]), str(prior[2])),
        ("Prepared", ref.client, route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Won", atom(ref.grant), ref.step, ref.grant[0], ref.client, route, atom(ref.full), atom(ref.cursor)),
        ("Reserved", atom(grant), grant[3], grant[0], grant[5], grant[4][2]),
        ("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
         str(arrival["status"]), atom(base64.b64decode(arrival["response_body"]).hex())),
        ("Rebuilt", str(item["observed"]), str(item["number"]), *item["key"], item["client"], item["model_route"],
         atom(item["context"]), atom(item["request_body"]), str(answer["status"]), atom(answer["body"]),
         "Unknown" if item["provider"] is None else "Known", item["destination"]),
        ("Note", client, writer, "note45", atom([value, predicted]), atom(live), atom(decision)),
        ("Head", str(height), str(pos), atom(link), ask, offer[6], atom([offer[7], record[5]]), atom(offer),
         atom(adopted), atom(model_body.response_bytes(packed).hex()), atom(delivery), atom(phase)),
        ("Helper", atom(live), "send45", atom(["helper", "send45", 21175]), accepted),
        ("Recovered", item["note"], atom([item["value"], item["prediction"]]), atom(item["delivery"]),
         atom(item["delivery_status"])),
        (item["status"], atom(phase), *phase[1:]),
        ("Destination", accepted, atom(log) if log else "Empty"),
    ]
    facts.extend(("Handler", name, str(handler.served)) for name, handler in handlers.items())
    if phase[0] != "Started":
        facts.append(("Unknown", "send45", "held45"))
    if phase[0] == "OwnerConfirmed":
        facts.append(("Confirm", "held45", accepted, "owner45"))
        label = "Confirmed"
    else:
        label = "Delivered" if log else "NoArrival"
    return facts, (label, phase[0], ref.step, writer, "send45")


class HelperTests(AnswerFixture):
    model = helper.MODEL
    pages = Reads

    def phases(self, noted, sender="send45", hold="held45", owner="owner45"):
        send = model_flat.pack(noted[2][1])
        kind, started, effect, details = issue(self.model, noted, "helper", ["Start", send], sender, 21175)
        self.assertEqual((kind, effect, details), ("Started", ["Quiet"], [sender]))
        self.apply(started, "helper", ["Start", send], "again", 21176, "Ignored")
        held = self.apply(started, "owner", ["Unknown", send, sender], hold, 21177, "Held")
        confirm = ["Confirm", hold, [["Accepted", RUN, send, sender]]]
        done = self.apply(held, "owner", confirm, owner, 21179, "Recorded")
        return [(started, 21176, ["Started", sender]), (held, 21178, ["Held", sender, hold]),
                (done, 21180, ["OwnerConfirmed", sender, hold, owner])]

    def walk(self, initial, *, after=None, gap=1, edit=None):
        state, at, phase = initial
        reads = Reads(state, at, edit)

        def batch(commands):
            if after is not None and len(reads.commands) == gap:
                reads.state, reads.height = after, 21218
            return reads(commands)

        proof = helper.recover(RUN, batch, [], capacity=CAPACITY)
        item = proof["next"]
        self.assertEqual((item["observed"], item["status"], item["delivery_status"]), (at, phase[0], phase))
        self.assertEqual(item["delivery"], ["helper", phase[1], 21175])
        return reads, proof

    def test_first_read_survives_pause_and_both_later_outcomes(self):
        for who, encoding in product((A, B), (0, 1)):
            _, asked, won, _ = self.example(who)
            noted, _ = self.note45(asked, won, who, encoding)
            phases = self.phases(noted)
            for initial in phases:
                reads, expected = self.walk(initial)
                self.assertEqual(len(reads.commands), 20)
                for gap in range(1, 20):
                    # Complete only the commands still missing, after the gap.
                    live, _, phase = initial
                    at = 21180 + gap
                    send = model_flat.pack(noted[2][1])
                    if phase[0] == "Started":
                        live = self.apply(live, "owner", ["Unknown", send, "send45"], "held45", at, "Held")
                    if phase[0] != "OwnerConfirmed":
                        confirm = ["Confirm", "held45", [["Accepted", RUN, send, "send45"]]]
                        live = self.apply(live, "owner", confirm, "owner45", at + 1, "Recorded")
                    paused, started, reported = self.follow46(live, at)
                    answered, _ = self.answer47(started, 21193 + gap, encoding)
                    for stage, state in enumerate((paused, started, reported, answered)):
                        with self.subTest(phase=initial[2], gap=gap, stage=stage, who=who, encoding=encoding):
                            moved, proof = self.walk(initial, after=state, gap=gap)
                            self.assertEqual(proof["next"], expected["next"])
                            self.assertEqual(proof["current"], expected["current"])
                            self.assertEqual(len(moved.commands), (20, 20, 22, 23)[stage] if gap == 1 else 20)
                            for name in ("first", "second"):
                                self.assertEqual(proof[name]["request_body"], expected[name]["request_body"])

    def test_compare_original_exchange_and_independent_destination(self):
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
                for encoding, report in enumerate(model_body.reports("s45")):
                    handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
                    body = model_body.response_bytes(report)
                    with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                        log = Path(root) / route
                        self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                        arrival, = helpers.read(log)
                    noted, writes = self.note45(asked, won, who, encoding)
                    exchanges.append((handlers, arrival, noted, writes, body))
                self.assertEqual(exchanges[0][3], exchanges[1][3])
                for encoding, (handlers, arrival, noted, writes, body) in enumerate(exchanges):
                    accepted = ["Accepted", RUN, writes[0][1], "send45"]
                    with TemporaryDirectory() as root:
                        destination = Path(root) / "destination"
                        destination.touch()
                        empty = helpers.read(destination)
                        helpers.append(destination, accepted)
                        delivered = helpers.read(destination)
                    for live, at, phase in self.phases(noted):
                        reads, proof = fresh_recovery(live, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=helper.recover, height=at)
                        self.assertEqual(reads.commands[:2], [
                            ["RouteHelper"], ["ReleaseHistory", "Before", [20, "ask45", "s45"]]])
                        self.assertEqual(len(reads.commands), 20)
                        item = proof["next"]
                        self.assertEqual((item["observed"], item["delivery_status"]), (at, phase))
                        self.assertEqual((item["client_response"], item["context"], item["delivery"]),
                                         (dict(status=200, body=body.hex()), ref.full, ["helper", "send45", 21175]))
                        for name, expected in (("first", path), ("second", other), ("current", win), ("next", ref)):
                            found = proof[name]
                            self.assertEqual(found["request_body"], expected.request["payload"].hex())
                            self.assertEqual((found["provider"], found["destination"]), (None, "Unknown"))
                            self.assertTrue({"command", "offer", "relay"}.isdisjoint(found))
                        args = win, page, ref, writes, reads, proof
                        cases.append(evidence(*args, handlers, arrival, delivered))
                        no_log = evidence(*args, handlers, arrival, empty)
                        if phase[0] == "OwnerConfirmed":
                            controls.append((no_log[0], None))
                        else:
                            cases.append(no_log)
                        alternate = exchanges[1 - encoding][:2]
                        controls.append((evidence(*args, *alternate, delivered)[0], None))
                        for wrong in (delivered * 2, [[*accepted[:-1], "send43"]]):
                            controls.append((evidence(*args, handlers, arrival, wrong)[0], None))
        self.assertEqual((len(cases), len(controls)), (640, 1280))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 71_296)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_helper.mm2", cases + controls)
            self.assertEqual(counts, dict(Confirmed=128, Delivered=256, NoArrival=256, withheld=len(controls)))

    def peek_helper(self, state, at=21180, actor="runner"):
        return issue(self.model, state, actor, ["RouteHelper"], "reader", at)

    def test_only_a_live_claim_with_the_exact_answer_and_confirmation(self):
        _, asked, won, _ = self.example()
        offered, _ = self.note45(asked, won, B)
        phases = self.phases(offered)
        (started, *_), (held, *_), (done, *_) = phases
        for state, at, phase in phases:
            original = deepcopy(state)
            for role in ("agent", "helper", "owner", A, B):
                self.assertEqual(self.peek_helper(state, at, role), ("Ignored", original, ["Quiet"], []))
            grant, head, page = self.peek_helper(state, at)[3][1]

            def read(command):
                return issue(self.model, state, "runner", command, "other", at)[3][1]

            self.assertEqual(read(["DeliveryStatus", []]), [at, [], 20, *head[2], phase])
            self.assertEqual(read(["RouteHistory", 20]), [at, 20, 20, grant, head[2]])
            self.assertEqual(read(["RouteSealed", 19]), page)
            self.assertEqual(read(["RouteAnswer"]), [])
            self.assertEqual(state, original)
            for keys in ((5, 20), (5, "routes", 20), (5, "sends", 19),
                         (8, ("outcome43", "send43")), (9, 16)):
                missing = deepcopy(state)
                target = missing
                for k in keys[:-1]:
                    target = target[k]
                del target[keys[-1]]
                self.assertIsNone(self.peek_helper(missing))
        ready = self.apply(done, "agent", ["Step"], "local46", 21181, "Ask")
        for state in (offered, ready):
            self.assertEqual(self.peek_helper(state, 21182)[3], ["reader", []])
        self.assertEqual(self.peek_helper(started, 21174)[3], ["reader", []])
        for state, keys, bad in (
            (started, (2, 2), "other"), (held, (2, 1, 6), "other"),
            (held, (4, 2, "Send", 2), 21172), (held, (4, 2, "Route", 4, 2), "East1"),
            (held, (5, 20, 3, 0, 4), "00"), (held, (5, 20, 2, 5), ["other"]),
            (done, (8, ("note45", "send45"), 2, 3), "other"), (done, (2,), held[2]),
            (done, (0, 3, 1, 1, 2, 2), "other"), (done, (4, 3, 1), 2),
        ):
            changed = [deepcopy(field) for field in state]
            replace(changed, keys, bad)
            with self.subTest(keys=keys):
                self.assertEqual(self.peek_helper(changed)[3], ["reader", []])
        missing = deepcopy(done)
        del missing[8]["note45", "send45"]
        self.assertIsNone(self.peek_helper(missing))

    def test_later_page_must_keep_every_writer_already_observed(self):
        _, asked, won, _ = self.example()
        offered, _ = self.note45(asked, won, B)
        other, _ = self.note45(asked, won, B, 1)
        phases = self.phases(offered)
        for start, variant in enumerate((dict(sender="otherSend"), dict(hold="otherHold"), dict(owner="otherOwner"))):
            after = self.phases(offered, **variant)[2][0]
            _, started, lost = self.follow46(after, 21180)
            answered, _ = self.answer47(started, 21193, 0)
            for i, initial in enumerate(phases):
                for changed in (lost, answered):
                    with self.subTest(start=start, i=i):
                        if i >= start:
                            with self.assertRaises(ValueError):
                                self.walk(initial, after=changed)
                        else:
                            # Neither the helper nor the hold predicts an unobserved owner writer.
                            self.walk(initial, after=changed)
        # A valid later outcome cannot explain a first observation that
        # postdates its Ask, even if the helper started well before both.
        done, _, phase = phases[2]
        _, started, lost = self.follow46(done, 21180)
        answered, _ = self.answer47(started, 21193, 0)
        for changed in (lost, answered):
            with self.assertRaisesRegex(ValueError, "later Ask predates"):
                self.walk((done, 21189, phase), after=changed)
        alternate = self.phases(other)[2][0]
        _, started, lost = self.follow46(alternate, 21180)
        answered, _ = self.answer47(started, 21193, 0)
        for initial in phases:
            for changed in (lost, answered):
                with self.assertRaises(ValueError):
                    self.walk(initial, after=changed)

    def test_refuse_inconsistent_replies_and_stop_on_timeout(self):
        _, asked, won, _ = self.example()
        offered, _ = self.note45(asked, won, B)
        done = self.phases(offered)[2]
        for keys, bad in (
            ((0, 4, 2), "East1"), ((1, 0), 21179), ((1, 1), 19), ((1, 2, 0, 1), "s41"),
            ((1, 2, 1, 2), []), ((1, 2, 1, 2, 1), "other"), ((1, 2, 1, 2, 2), 21181),
            ((1, 2, 1, 3, 0, 4), "00"), ((1, 3, 1), "other"), ((1, 4, 1), "other"),
            ((1, 4, 2), "note45"), ((1, 4, 3), "held45"), ((1, 4, 3), "peek-21180"),
            ((1, 4), ["Offered", "send45"]), ((1, 4), ["OwnerConfirmed", "send45", "held45"]),
            ((2, 0, 0, 3), "other"), ((2, 1, 2), 19),
        ):
            def edit(command, reply):
                if command == ["RouteHelper"]:
                    replace(reply["details"][1], keys, bad)

            with self.subTest(keys=keys, bad=bad), self.assertRaises(ValueError):
                self.walk(done, edit=edit)
        _, started, _ = self.follow46(done[0], 21180)
        answered, _ = self.answer47(started, 21193, 1)
        for stop in range(23):
            reads = Reads(done[0], done[1])

            def interrupt(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                if len(reads.commands) == 1:
                    reads.state, reads.height = answered, 21218
                return reads(commands)

            with self.assertRaises(TimeoutError):
                helper.recover(RUN, interrupt, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_buffer_must_keep_the_hold_before_and_after_confirmation(self):
        _, asked, won, _ = self.example()
        offered, _ = self.note45(asked, won, B)
        _, held, done = self.phases(offered)
        buffered = self.apply(held[0], "agent", ["Buffer", "held45", "query-send"], "buffer46", 21178, "Buffered")
        send = model_flat.pack(offered[2][1])
        confirm = ["Confirm", "held45", [["Accepted", RUN, send, "send45"]]]
        confirmed = self.apply(buffered, "owner", confirm, "owner45", 21179, "Recorded")
        for actual, ordinary in ((buffered, held), (confirmed, done)):
            original = deepcopy(actual)
            self.assertEqual(self.walk((actual, *ordinary[1:]))[1], self.walk(ordinary)[1])
            self.assertEqual(actual, original)
            wrong = deepcopy(actual)
            wrong[2][1][0] = "other"
            self.assertEqual(self.peek_helper(wrong)[3], ["reader", []])
        local = self.apply(confirmed, "agent", ["Step"], "local46", 21181, "Ask")
        paused = self.apply(local, "helper", ["Answer", ["Number", 46], ["Rests"]], "pause46", 21182, "Pause")
        self.apply(paused, "agent", ["Resume", ["held45", "buffer46", "query-send"]], "resume46", 21183, "Hear")

    def test_rendered_reader_checks_the_real_phase_and_restores_only_the_private_copy(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteHelper"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                  ('@index <<-', '@index <-'), ('height, *result', '0, *result'))),
            ("contract routeHelper(", (
                ("job, index, [], height", "[], index, [], height"), ('"helper"', '"owner"'),
                ("sent < noted", "sent < 0"), ("sent > height", "false"), ("prior!(facts)", "prior!([])"),
                ("note, winner", "winner, note"), ("@saved <<-", "@saved <-"), ("row == saved", "true"),
                ('"query-send"', '"other"'), ("ref == hold", "true"), ('["Past", tail]', '["Past", []]'),
                ("routeAnswer!(before", "routeAnswer!(facts"), ('"Offered"', '"Started"'),
                ('set("Send", [])', 'set("Route", [])'), ("index.nth(3)", "index.nth(2)"),
                ("previous, view.nth(4)", "previous, []"), ("adopted, phase", "adopted, []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
