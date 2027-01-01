"""Cold recovery of question 45 against the winning grant, Pause and independent handler logs."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_encoding_worker, model_flat, model_spend_route as routed,
               model_spend_route_next as following)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_pair import replace
from .test_model_spend_route_sealed import Reads as Original, SealedFixture
from .test_query_start import CHECKOUT


class Reads(Original):
    model = following.MODEL


def evidence(win, page, ref, report, reads, proof, handlers, arrival):
    """Only the comparison has the actual writes, submission and destination counts."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, grant):
        start_id, (_, n), event, step, (_, _, route), who, when = grant
        return kind, str(n), event, step, start_id, who, route, str(when), atom([step, start_id])

    saved, view, (observed, (at, pos, head, old, slot)) = reads.views[0]
    current, item = proof["current"], proof["next"]
    key = atom([old[3], old[0]])
    facts = [
        ("Won43", atom([win.grant[3], win.grant[0]]), atom(win.grant), atom(win.request["payload"].hex())),
        ("Pause44", atom(page), atom(page[0])),
        ("Sealed", str(at), str(pos), str(head), key, atom(old), atom(observed)),
        (current["status"], str(current["observed"]), str(current["number"]), atom(current["key"]),
         atom(current["request_body"]), atom(current["checkpoint"])),
    ]
    if view[0] == "Held":
        _, author, when, (_, height, count, previous, (_, (_, frozen, _, _), _, (outcome, debit))), _ = view
        writer, lost, _, start_id, ask, (kind,) = report
        _, _, (position, *target) = reads.commands[1]
        _, reporter, reported, _, (via, (row,), prior) = reads.views[1]
        link, (_, (_, fields, base, context, offer, prediction, noted), delivery, result) = slot
        expected = [[19, old[3], old[0]], link, fields, base, context[1], old[2], len(win.ref.full[3]),
                    offer, prediction, noted, delivery, result, current["delivery_status"]]
        facts.extend([
            ("ModelReported", atom([ask, start_id]), writer, str(lost), kind),
            ("Held", str(height), str(count), atom(previous), atom(debit[3]), author, str(when), *outcome),
            ("HeldPath", str(position), atom(target), reporter, str(reported)),
            (via, str(row[0][0]), atom(row[0][1:]), atom(row), str(prior[1][0]), str(prior[2])),
            ("ExpectedRow", atom(expected)),
            ("Report", atom(item["key"]), item["report"][0], str(item["report"][1]), *item["report"][2]),
        ])
    else:
        _, height, count, previous, debit, frozen = view
        _, before, (position, *target) = reads.commands[1]
        prior = reads.views[1]
        facts.extend([
            (view[0], str(height), str(count), atom(previous), atom(debit[3])),
            (before, str(position), atom(target), str(prior[1][0]), str(prior[2])),
        ])
    (_, through, (client, start_id, called), recipe), _, (_, (_, n), (_, store, (_, event, step), (_, cursor))) = frozen
    command, (_, number), source, ask, (version, encoding, route) = ref.command
    facts.extend([
        ("Ask", str(ref.number), ref.full[2][1], ref.step, atom(ref.cursor), atom(ref.store[1]),
         ref.fields[3], str(ref.fields[1]), atom(ref.full)),
        (command, str(number), source, ask, atom(version), encoding, route, ref.client),
        reservation("ModelStarted", ref.grant), reservation("Reserved", saved),
        ("Frozen", str(n), event, step, atom(cursor), atom(store[1]), recipe, str(through), client, start_id, str(called)),
        ("Debit", debit[0], str(debit[1]), str(debit[2]), atom(debit[3])),
        ("Prepared", route, ref.request["request_id"], atom(ref.request["payload"].hex())),
        ("Rebuilt", str(item["observed"]), item["status"], str(item["number"]), item["event"],
         atom(item["previous"]), atom(item["key"]), item["client"], item["model_route"], atom(item["context"]),
         atom(item["request_body"]), str(item["spent"]), str(item["cap"]), item["destination"]),
    ])
    for name, handler in handlers.items():
        facts.append(("Handler", name, str(handler.served), "Received" if arrival and name == route else "Empty"))
    if arrival:
        facts.append(("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
                      str(arrival["status"])))
    return facts, ("Arrival" if arrival else "NoArrivalYet", view[0], route, ref.step)


class NextFixture(SealedFixture):
    model = following.MODEL
    pages = Reads

    def original(self, asked, won, client):
        ref = self.written(asked, step="ask45", height=21164, at=21165)
        ref.client = client
        ref.command = tagged(start(asked), routed.ROUTES[client])
        kind, after, effect, grant = issue(self.model, asked, client, ref.command, "s45", 21171)
        self.assertEqual((kind, after, effect), ("ModelStarted", won, ["Quiet"]))
        ref.grant = model_flat.pack(grant)
        fields, base, wait = self.observe(won, client, "check45", 21172)["receipt"]["details"][2]
        self.assertEqual([fields[:2] + [[], fields[3]], base, wait], ref.query)
        ref.request = model_encoding_worker.reconstruct(RUN, linked([*wait[:2], ref.full]), fields[:3], fields[3])
        return ref

    def example(self, client=B):
        _, win, *outcomes = self.fixture43()
        state, _ = self.finish(win, *outcomes)
        return self.advance45(state, client)

    def late(self, asked, reported, client, at):
        command = ["AnswerModel", *start(asked)[1:], "s45", ["Wants", "open_tasks"], model_body.reports("s45")[0]]
        return self.apply(reported, client, command, "late45", at, "LateAnswer")


class NextTests(NextFixture):
    def test_four_requests_with_and_without_a_report_or_an_arrival(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            _, other, _, _, sent = self.note41(path, client, peer, 1 - style)
            for mode, first, winner in product(("Event", "Resume"), (A, B), (A, B)):
                turn = self.intake(sent, mode)
                _, win, *outcomes = self.outcomes(self.opened43(turn), first, style)
                state, page = self.finish(win, *outcomes)
                _, asked, won, reported = self.advance45(state, winner)
                ref = self.original(asked, won, winner)
                route = routed.ROUTES[winner]
                checks = []
                for source, height, phase in ((won, 21172, "Unreported"), (reported, 21174, "Held")):
                    reads, proof = fresh_recovery(source, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=following.recover, height=height)
                    self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteNext"], 20))
                    if phase == "Held":
                        via, (row,), prior = reads.views[1][4]
                        self.assertEqual((via, row[0], row[6], prior[1][0]), ("Via", [19, "ask43", "s43"], 71, 17))
                    self.assertEqual(reads.views[0][0], ref.grant)
                    self.assertEqual(reads.views[0][2][0], page)
                    self.assertEqual(reads.views[0][1], model_flat.pack(
                        issue(self.model, source, "runner", ["ModelClaim", "ask45"], "independent", height)[3][1]))
                    item = proof["next"]
                    self.assertEqual((item["observed"], item["status"], item["number"]), (height, phase, 45))
                    self.assertEqual((item["model_route"], item["client"], item["previous"]),
                                     (route, winner, ["ask43", "s43"]))
                    self.assertEqual((item["spent"], item["cap"], item["provider"], item["destination"]),
                                     (1, 2, None, "Unknown"))
                    self.assertEqual((item["context"], len(item["context"][3])), (ref.full, 75))
                    self.assertEqual(len(ref.request["payload"]), 24554)
                    for name, old in (("first", path), ("second", other), ("current", win), ("next", ref)):
                        self.assertEqual(proof[name]["request_body"], old.request["payload"].hex())
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(proof[name]))
                    for who in (A, B):
                        retry = tagged(start(asked), routed.ROUTES[who])
                        self.apply(source, who, retry, "repeat", 21175, "Ignored")
                    checks.append((reads, proof))
                handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                    for arrived in (False, True):
                        row = None
                        if arrived:
                            log = Path(root) / route
                            body = model_body.response_bytes(model_body.reports("s45")[style])
                            self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                            row, = helpers.read(log)
                            self.assertEqual(base64.b64decode(row["body"]), ref.request["payload"])
                            again = following.recover(RUN, Reads(reported, 21174), [], capacity=CAPACITY)
                            self.assertEqual(checks[1][1], again)
                        for reads, proof in checks:
                            cases.append(evidence(win, page, ref, self.reports["45"], reads, proof, handlers, row))
                # A different Pause can seal the same four rows and produce
                # identical wire bytes. Only the comparison has the actual writer.
                alternate, _ = self.finish(win, *outcomes, pause="otherPause")
                _, alternate_ask, alternate_win, changed = self.advance45(alternate, winner)
                alt = self.original(alternate_ask, alternate_win, winner)
                self.assertEqual(alt.request, ref.request)
                reads, proof = self.walk(changed, 21174)
                self.assertEqual(proof["next"]["request_body"], ref.request["payload"].hex())
                controls.append((evidence(win, page, alt, self.reports["45"], reads, proof, handlers, row)[0], None))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual((len(cases), len(controls)), (256, 31040))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_next.mm2", cases + controls)
            self.assertEqual(counts, dict(NoArrivalYet=128, Arrival=128, withheld=len(controls)))

    def walk(self, source, height, *, gap=None, after=None, edit=None):
        reads = Reads(source, height, edit)

        def batch(commands):
            if len(reads.commands) == gap:
                reads.state = after
            return reads(commands)

        return reads, following.recover(RUN, batch, [], capacity=CAPACITY)

    def test_report_then_late_answer_in_every_gap(self):
        for client in (A, B):
            _, asked, won, reported = self.example(client)
            late = self.late(asked, reported, client, 21175)
            for state, height, after in ((won, 21172, reported), (reported, 21174, late)):
                baseline, original = self.walk(state, height)
                for gap in range(1, len(baseline.commands)):
                    reads, proof = self.walk(state, height, gap=gap, after=after)
                    with self.subTest(client=client, height=height, gap=gap):
                        self.assertEqual(proof["next"], original["next"])
                        self.assertEqual(proof["current"], original["current"])
                        if height == 21172 and gap == 1:
                            self.assertEqual(reads.views[1], [])
                            self.assertEqual(reads.commands[2:4], [["RouteNext"],
                                             ["ReleaseHistory", "Held", [20, "ask45", "s45"]]])
                            self.assertEqual(len(reads.commands), 22)
                        else:
                            self.assertEqual(reads.commands, baseline.commands)
            _, proof = self.walk(late, 21176)
            self.assertEqual(proof["next"]["late"], ["late45", 21175, model_body.reports("s45")[0]])
            self.assertEqual(proof["next"]["request_body"], original["next"]["request_body"])
            self.assertEqual(proof["next"]["status"], "Held")

    def test_only_the_runner_can_peek_and_missing_private_writes_suspend(self):
        received, asked, won, reported = self.example()

        def read(source, actor="runner"):
            return issue(self.model, source, actor, ["RouteNext"], "reader", 21174)

        for state in (received, asked):
            self.assertEqual(read(state)[3], ["reader", []])
        for source in (won, reported):
            for actor in ("agent", "owner", "helper", A, B):
                self.assertEqual(read(source, actor), ("Ignored", source, ["Quiet"], []))
            original = deepcopy(source)
            self.assertTrue(read(source)[3][1])
            self.assertEqual(original, source)
            for keys, value in (
                ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Route", 5), A), ((4, 2, "Route", 6), 21170),
                ((4, 3, 1), 2), ((4, 3, 3, 1), "s43"), ((5, "routes", 19, 0), "s45"),
                ((8, ("outcome43", "send43"), 2, 3), "other"), ((9, 16, 0, 3), "other"),
            ):
                changed = [deepcopy(field) for field in source]
                replace(changed, keys, value)
                with self.subTest(keys=keys):
                    self.assertEqual(read(changed)[3], ["reader", []])
            for keys in [(5, 19), (5, "routes", 19), (8, ("outcome43", "send43")), (9, 16)] + (
                    [(5, 20), (5, "routes", 20), (5, "sends", 19)] if source is reported else []):
                changed = deepcopy(source)
                field = changed
                for key in keys[:-1]:
                    field = field[key]
                del field[keys[-1]]
                with self.subTest(keys=keys):
                    self.assertIsNone(read(changed))
        for keys, value in (((5, "routes", 20, 4, 2), "East1"), ((5, 20, 1, 1), "s41"),
                            ((5, 20, 2, 1, 2, 2, 3, 2, 1, 3), "other")):
            # Isolate the stored report. The linked model can share a
            # checkpoint object between facts, the report and the page.
            changed = [deepcopy(field) for field in reported]
            replace(changed, keys, value)
            with self.subTest(keys=keys):
                self.assertEqual(read(changed)[3], ["reader", []])

    def test_runner_rejects_changed_link_debit_confirmation_and_via_path(self):
        _, asked, won, reported = self.example()
        for source, command, changes in (
            (won, "RouteNext", (
                ((0, 4, 2), "East1"), ((0, 6), 21172), ((1, 1), 21173), ((1, 2), 20), ((1, 3, 0), "ask41"),
                ((1, 4, 1), True), ((1, 4, 2), 3), ((1, 4, 3, 1), "s43"), ((1, 5, 2, 1, 1), 44),
                ((1, 5, 2, 2, 3, 1, 3), "other"), ((2, 0, 0, 3), "other"), ((2, 1, 2), 20))),
            (reported, "RouteNext", (
                ((0, 4, 2), "East1"), ((1, 1), "pause44"), ((1, 2), 21171), ((1, 3, 1), 21172),
                ((1, 3, 2), 19), ((1, 3, 3, 1), "s41"), ((1, 3, 4, 3, 1, 1), 2), ((1, 4), ["malformed"]),
                ((2, 1, 2), 19), ((2, 1, 3, 4, 2), "East1"))),
            (reported, "ReleaseHistory", (
                ((1,), "other"), ((2,), 21172), ((3,), ["malformed"]), ((4, 0), "TooFar"), ((4, 1), []),
                ((4, 1, 0, 0, 0), 18), ((4, 1, 0, 1, 1), "s40"), ((4, 1, 0, 2, 2, 0), A),
                ((4, 1, 0, 6), 2), ((4, 1, 0, 7, 6), "another"), ((4, 1, 0, 10, 1), "send41"),
                ((4, 1, 0, 11, 1, 1), 2), ((4, 1, 0, 12, 3), "other"), ((4, 2, 2), 19))),
        ):
            for keys, value in changes:
                def edit(signal, reply):
                    if signal[0] == command:
                        replace(reply["details"][1], keys, value)

                height = 21172 if source is won else 21174
                with self.subTest(command=command, keys=keys), self.assertRaises(ValueError):
                    self.walk(source, height, edit=edit)
        late = self.late(asked, reported, B, 21175)
        with self.assertRaisesRegex(ValueError, "changed late"):
            self.walk(late, 21176, gap=1, after=reported)
        with self.assertRaisesRegex(ValueError, "capacity"):
            following.recover(RUN, Reads(reported, 21174), [], capacity=24553)

    def test_only_a_matching_report_can_explain_a_displaced_head(self):
        _, asked, won, reported = self.example()
        for stop in range(4):
            reads = Reads(won, 21172)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                if reads.commands:
                    reads.state = reported
                return reads(commands)

            with self.assertRaises(TimeoutError):
                following.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

        # A real report for the other winner and one after the empty verdict
        # both fit the same checkpoint and question. Neither explains the gap.
        other = self.example(A)[-1]
        delayed = self.apply(won, B, ["ReportModel", *start(asked)[1:], "s45", ["NoReply"]],
                             "report45", 21174, "ModelReported")
        for change in (other, delayed):
            with self.assertRaises(ValueError):
                self.walk(won, 21172, gap=1, after=change)

    def test_answer_before_report_cannot_explain_displacement_as_a_hold(self):
        for winner in (A, B):
            _, asked, won, _ = self.example(winner)
            answer = ["AnswerModel", *start(asked)[1:], "s45", ["Wants", "open_tasks"], model_body.reports("s45")[0]]
            noted = self.apply(won, winner, answer, "note45", 21173, "Note")
            # The same grant can produce a Note at 20. Before is empty in
            # both cases, but a first answer cannot supply the missing report.
            with self.assertRaisesRegex(ValueError, "missing RouteNext evidence"):
                self.walk(won, 21172, gap=1, after=noted)
            # Once Before has answered, the earlier proof remains valid.
            reads, proof = self.walk(won, 21172, gap=2, after=noted)
            self.assertEqual((len(reads.commands), proof["next"]["status"]), (20, "Unreported"))
            self.assertEqual(proof["next"], self.walk(won, 21172)[1]["next"])

    def test_logical_length_in_both_kinds_of_held_path(self):
        # Fork before each outcome. The Held branch must count exactly
        # the rows seen by every earlier question, even on a full page.
        _, win, *outcomes = self.fixture43()
        state, _ = self.finish(win, *outcomes)
        lengths = [len(win.ref.full[3])]
        for i in range(5):
            n, at = 45 + 2 * i, 21163 + 20 * i
            event = ["Event", ["Number", n], state[1][1], "query-send"]
            received = self.apply(state, "agent", event, f"event{n}", at, "Hear")
            asked = self.apply(received, "agent", ["Step"], f"ask{n}", at + 1, "Ask")
            command = tagged(start(asked), routed.ROUTES[A])
            won = self.apply(asked, A, command, f"s{n}", at + 8, "ModelStarted")
            refs = [*start(asked)[1:], f"s{n}"]
            reported = self.apply(won, A, ["ReportModel", *refs, ["NoReply"]], f"report{n}", at + 10, "ModelReported")
            target = [20 + i, f"ask{n}", f"s{n}"]
            history = issue(self.model, reported, "runner", ["ReleaseHistory", "Held", target], "peek", at + 11)
            tag, _, _, _, path = model_flat.pack(history[3][1])
            self.assertEqual((tag, path[0]), ("Held", "Via" if i < 4 else "TooFar"))
            self.assertEqual([row[6] for row in (path[1] if i < 4 else path[3])], lengths)
            if i == 4:
                break
            lengths.insert(0, len(self.written(asked, f"ask{n}", at + 1, at + 2).full[3]))
            answer = ["AnswerModel", *refs, ["Wants", "open_tasks"], model_body.reports(f"s{n}")[0]]
            noted = self.apply(won, A, answer, f"note{n}", at + 10, "Note")
            offer = model_flat.pack(noted[2][1])
            sent = self.apply(noted, "helper", ["Start", offer], f"send{n}", at + 11, "Started")
            held = self.apply(sent, "owner", ["Unknown", offer, f"send{n}"], f"hold{n}", at + 12, "Held")
            confirm = ["Confirm", f"hold{n}", [["Accepted", RUN, offer, f"send{n}"]]]
            done = self.apply(held, "owner", confirm, f"confirm{n}", at + 13, "Recorded")
            local = self.apply(done, "agent", ["Step"], f"local{n + 1}", at + 14, "Ask")
            rest = ["Answer", ["Number", n + 1], ["Rests"]]
            state = self.apply(local, "helper", rest, f"pause{n + 1}", at + 15, "Pause")

    def test_rendered_peek_uses_the_current_and_archived_reservations(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteNext"]]', (('actor == "runner"', 'actor == "owner"'), ('@journal <<-', '@journal <-'),
                                ('@index <<-', '@index <-'), ('height, *result', '0, *result'))),
            ("contract pastInfo(", (("total + (past.length() - 1)", "past.length()"),)),
            ("contract priorDelivery(", (("info.nth(1), offer", "past.length(), offer"),)),
            ("contract routeNext(", (
                ('"East1"', '"West1"'), ('number == n', 'true'), ('version == store.nth(1)', 'true'),
                ('called > height', 'false'), ('input, 1, 2', 'input, 2, 2'), ('journal.nth(0)', '[]'),
                ('readOutcome!', 'readClaim!'), ('called > lost', 'false'), ('lost > height', 'false'),
                ('reportRoute!([count]', 'reportRoute!([count - 1]'), ('count - 1, previous', 'count, previous'),
                ('claim == [client, start, called]', 'true'), ('called > through', 'true'),
                ('encoding == recipe', 'true'), ('"Question", input, step', '"Question", step, input'),
                ('index, position, height', 'index, 19, height'), ('cursor == checkpoint', 'true'),
                ('link == [ask, first]', 'true'), ('source != input', 'true'), ('base == original', 'true'),
                ('out!([grant, view, sealed])', 'out!([grant, sealed, view])'))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
