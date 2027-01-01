"""First read at 19. Check an offer and a hold against independent writes and handler logs."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_outcome as outcome)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_pair import replace
from .test_model_spend_route_started import StartedFixture, Reads as Original
from .test_query_start import CHECKOUT


class Reads(Original):
    model = outcome.MODEL


def common_evidence(path, other, decision, turn, win, view, proof, handlers, row):
    """Only this comparison knows the winning submissions, original writes and handler logs."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, grant):
        writer, (_, n), source, ask, version, who, when = grant
        return kind, writer, str(n), source, ask, atom(version), who, str(when)

    def copy(item):
        return atom(item) if item else "Empty"

    saved, head, _, page, first, prior, pair = view
    at, count, (previous, (_, _, delivery, (_, debit))), *_ = head
    event, used, cap, key, _ = debit
    item, heard = proof["current"], proof["heard"]
    facts = [
        ("Owner", "40", atom(decision)),
        ("Prefix", str(prior[0]), str(prior[2]), atom([first[3], first[0]]),
         atom([prior[3][3], prior[3][0]]), atom(pair[0][5]), atom(page)),
        ("Written", atom(turn.page), atom([turn.saved, turn.rows, []] if turn.saved else []), atom(win.ref.full)),
        ("Intake", str(heard["observed"]), atom(heard["buffer"]), atom(item["context"])),
        reservation(win.kind, win.grant), reservation("Reserved", saved),
        ("Head", str(at), str(count), atom(previous), event, *key, str(used), str(cap), copy(delivery)),
        ("Prepared", win.request["request_id"], win.route, atom(win.command[4]), atom(win.request["payload"].hex())),
        ("Current", str(item["observed"]), str(item["position"]), str(item["number"]), item["event"],
         *item["key"], item["client"], str(item["started"]), item["model_route"], atom(item["request_body"]),
         str(item["spent"]), str(item["cap"]), "Unknown" if item["provider"] is None else "Known"),
    ]
    for old, name in ((path, "first"), (other, "second")):
        start, (_, n), _, step, *_ = old.receipt["details"]
        rebuilt = proof[name]
        facts.extend([
            ("Won", str(n), atom([step, start]), atom(old.request["payload"].hex())),
            ("Rebuilt", str(rebuilt["observed"]), str(rebuilt["number"]), rebuilt["status"],
             atom(rebuilt["key"]), atom(rebuilt["request_body"]), str(rebuilt["spent"]), str(rebuilt["cap"])),
        ])
    for route, handler in handlers.items():
        facts.append(("Handler", route, str(handler.served)))
    if row:
        facts.append(("Arrival", win.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
                      str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())))
    return facts, atom, copy


def evidence(path, other, decision, turn, win, view, proof, handlers, row, *, late=False):
    facts, atom, copy = common_evidence(path, other, decision, turn, win, view, proof, handlers, row)
    _, _, (_, (_, record, _, (body, _))), *phase = view[1]
    item = proof["current"]
    route, step, start = win.route, win.ref.step, win.grant[0]
    if record[0] == "ModelNote":
        _, _, _, _, offer, prediction, when = record
        adopted, job = phase
        _, value, forecast, winner, client = win.note
        facts.extend([
            ("Note", client, winner, "outcome43", "21151", atom(value), atom(forecast)),
            (record[0], offer[6], str(when), atom(offer[7]), atom(prediction),
             atom(model_body.response_bytes(body).hex()), atom(job[1]), atom(adopted)),
            ("Live", win.job[0], atom(win.job[1]), atom(win.adoption)),
            (item["status"], item["note"], str(item["at"]), atom(item["value"]), atom(item["prediction"]),
             atom(item["client_response"]["body"]), copy(item["delivery"])),
        ])
        return facts, ("Offered", route, step, start, "outcome43")
    author, lost, who, winner, ask, (missing,) = win.report
    writer, when, (kind,) = item["report"]
    scheduled = ["late43", 21153, win.answer[-1]] if late else []
    facts.extend([
        ("ModelReported", author, str(lost), who, winner, ask, missing),
        (record[0], record[2], str(record[3]), body[0], copy(phase[0][1])),
        (item["status"], writer, str(when), kind, copy(item["late"])),
        ("Schedule", copy(scheduled)),
    ])
    if row:
        facts.append(("Return", start, atom(model_body.response_bytes(win.answer[-1]).hex()), copy(scheduled)))
        return facts, ("HeldAfterArrival", route, step, start, copy(scheduled))
    return facts, ("HeldBeforeArrival", route, step, start)


class OutcomeFixture(StartedFixture):
    model = outcome.MODEL
    pages = Reads

    def outcomes(self, opened, winner, style):
        won, win = self.win43(opened, winner)
        self.independent(opened, won, win)
        refs = [*win.command[1:4], win.command[4][:2], "s43"]
        win.answer = ["AnswerModel", *refs, ["Wants", "open_tasks"], model_body.reports("s43")[style]]
        win.missing = ["ReportModel", *refs, ["NoReply"]]
        kind, offered, effect, details = issue(self.model, won, winner, win.answer, "outcome43", 21151)
        self.assertEqual((kind, effect), ("Note", ["Quiet"]))
        self.check_rules(SimpleNamespace(source=self.source, state=won), won, win.answer, offered)
        win.note, win.job = model_flat.pack([details, offered[2]])
        win.adoption = model_flat.pack(won[3][won[1][2][0]])
        held = self.apply(won, winner, win.missing, "outcome43", 21151, "ModelReported")
        win.report = self.reports["43"]
        late = self.apply(held, winner, win.answer, "late43", 21153, "LateAnswer")
        self.assertEqual((late[0], late[5]), (won[0], held[5]))
        return won, win, offered, held, late

    def read_outcome(self, state, at=21154, role="runner"):
        return self.peek(state, role, at, "RouteOutcome")

    def fixture43(self):
        *_, sent = self.note41(self.paths["Buffer", B, 1], B, A, 0)
        opened = self.opened43(self.intake(sent, "Resume"))
        return self.outcomes(opened, B, 1)


class OutcomeTests(OutcomeFixture):
    def verify_walk(self, state, path, other, win, won):
        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                      recover=outcome.recover, height=21154)
        self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteOutcome"]))
        self.assertEqual([release[2] for release in reads.views[1]], [19, 19])
        view = reads.views[0]
        saved, head = view[:2]
        self.assertEqual((saved, head[:2]), (win.grant, [21154, 19]))
        self.assertEqual(view[2:], model_flat.pack(self.read_started(won, 21154)[3][1][2:]))
        current = proof["current"]
        self.assertEqual(current["context"], win.ref.full)
        for grant, name in ((path, "first"), (other, "second"), (win, "current")):
            self.assertEqual(proof[name]["request_body"], grant.request["payload"].hex())
            self.assertEqual(proof[name]["model_route"], grant.route)
        self.assertEqual((current["position"], current["spent"], current["cap"],
                          current["provider"], current["destination"]), (19, 1, 2, None, "Unknown"))
        self.assertTrue({"offer", "command", "relay", "successor"}.isdisjoint(current))
        if state[2][0] == "Offered":
            live = self.peek(state, at=21154, kind="RouteOffer")[3][1]
            self.assertEqual(view[:2], model_flat.pack(live))
            self.assertEqual((current["status"], current["delivery"]), ("Offered", []))
            self.assertEqual(current["value"], ["Ids", ["A", "C", "D"]])
            body = model_body.response_bytes(win.answer[-1])
            self.assertEqual(current["client_response"], dict(status=200, body=body.hex()))
            self.assertNotIn("late", current)
        else:
            live = self.peek(state, at=21154, kind="RouteHold")[3][1]
            self.assertEqual(head, model_flat.pack([*live[1:4], ["Held", live[4]]]))
            self.assertEqual(current["status"], "Held")
            self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(current))
        for command in (win.command, win.missing):
            self.apply(state, win.client, command, "again", 21172, "Ignored")
        return view, proof

    def test_three_requests_and_one_original_post(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late40 = None if who == client else (21034 if style else 21102)
                decision, other, _, _, sent = self.note41(path, client, who, 1 - style, late40)
                for mode, winner in product(("Event", "Resume"), (A, B)):
                    turn = self.intake(sent, mode)
                    opened = self.opened43(turn)
                    won, win, offer, hold, late = self.outcomes(opened, winner, style)
                    handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                    with TemporaryDirectory() as root, closing(helpers.send_request(**win.request)) as wire:
                        view, proof = self.verify_walk(hold, path, other, win, won)
                        self.assertEqual(proof["current"]["late"], [])
                        cases.append(evidence(path, other, decision, turn, win, view, proof, handlers, None))
                        log = Path(root) / win.route
                        body = model_body.response_bytes(win.answer[-1])
                        self.assertEqual(helpers.finish_exchange(handlers[win.route], log, wire, body), (200, body))
                        row, = helpers.read(log)
                        self.assertEqual(sum(h.served for h in handlers.values()), 1)
                        self.assertEqual(outcome.recover(RUN, Reads(hold, 21154), [], capacity=CAPACITY), proof)
                        cases.append(evidence(path, other, decision, turn, win, view, proof, handlers, row))
                    # Alternative publications for the same Start and the same handler log.
                    for state in (late, offer):
                        view, proof = self.verify_walk(state, path, other, win, won)
                        if state is late:
                            self.assertEqual(proof["current"]["late"], ["late43", 21153, win.answer[-1]])
                        cases.append(evidence(path, other, decision, turn, win, view, proof, handlers, row,
                                              late=state is late))
                        # A different valid serialization preserves the request, writer and tool result.
                        changed = [*win.answer[:-1], model_body.reports("s43")[1 - style]]
                        if state is late:
                            alt = self.apply(hold, winner, changed, "late43", 21153, "LateAnswer")
                        else:
                            alt = self.apply(won, winner, changed, "outcome43", 21151, "Note")
                        reads = Reads(alt, 21154)
                        rebuilt = outcome.recover(RUN, reads, [], capacity=CAPACITY)
                        self.assertEqual(rebuilt["current"]["request_body"], proof["current"]["request_body"])
                        self.assertNotEqual(rebuilt["current"], proof["current"])
                        facts, _ = evidence(path, other, decision, turn, win, reads.views[0], rebuilt, handlers, row,
                                            late=state is late)
                        controls.append((facts, None))
        self.assertEqual((len(cases), len(controls)), (256, 128))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 30784 + 256 + 128)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_outcome.mm2", cases + controls)
            self.assertEqual(counts, dict(HeldBeforeArrival=64, HeldAfterArrival=128, Offered=64, withheld=len(controls)))

    def test_later_helper_release_and_both_late_writers_in_each_read_gap(self):
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            *_, sent = self.note41(path, client, peer, style)
            for mode in ("Event", "Resume"):
                opened = self.opened43(self.intake(sent, mode))
                _, win, offer, hold, _ = self.outcomes(opened, peer, style)
                _, number, event, step, (repair, _), start, *_ = win.answer
                release = ["SupersedeModel", number, event, step, repair, start, "outcome43", "owner"]
                for initial in (offer, hold):
                    expected = outcome.recover(RUN, Reads(initial, 21154), [], capacity=CAPACITY)
                    self.assertEqual(expected["first"]["late"], [])
                    for gap in range(1, 17):
                        at = 21154 + gap
                        changed = self.apply(initial, client, path.answer, "late40", at, "LateAnswer")
                        if initial is offer:
                            later = self.apply(changed, "helper", ["Start", win.job[1]], "send43", at + 1, "Started")
                        else:
                            updated = self.apply(changed, peer, win.answer, "late43", at + 1, "LateAnswer")
                            head = self.read_outcome(updated, at + 1)[3][1]
                            self.assertEqual((head[1][3][1][0], head[6][0][6][0]), ("late43", "late40"))
                            later = self.apply(updated, "owner", release, "release43", at + 2, "Superseded")
                        self.assertEqual(self.read_outcome(later, at + 3)[3], ["peek", []])
                        reads = Reads(initial, 21154)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state = later
                                reads.height += 3
                            return reads(commands)

                        with self.subTest(mode=mode, client=client, gap=gap, status=expected["current"]["status"]):
                            self.assertEqual(outcome.recover(RUN, advance, [], capacity=CAPACITY), expected)

    def test_live_job_reservation_and_sealed_grant(self):
        won, win, offer, hold, late = self.fixture43()
        self.assertEqual(self.read_outcome(won)[3], ["peek", []])
        for state in (offer, hold, late):
            self.assertEqual(self.read_outcome(state, 21150)[3], ["peek", []])
            self.assertEqual(self.read_outcome(state)[1:3], (state, ["Quiet"]))
            self.assertEqual(self.read_started(state, 21154)[3], ["peek", []])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(self.read_outcome(state, role=role), ("Ignored", state, ["Quiet"], []))
            for indices, wrong in (
                ((2,), hold[2] if state is offer else offer[2]), ((3,), {}), ((4, 1, 1), "s41"),
                ((4, 2, "Send"), ["helper", "send41", 21122]), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 3, 1), 2), ((5, 19, 1, 1), "s40"), ((5, 19, 3, 1, 3, 1), "s41"),
                ((5, 18, 3, 1, 1), 1), ((5, "sends", 18, 0, 1), "s40"), ((5, "sends", 18, 1), []),
                ((5, "routes", 19, 0), "s41"), ((5, "routes", 18, 0), "s43"), ((5, "routes", 17, 0), "s43"),
                ((6,), ["wrong"]), ((7, 1, 5, 1), "ask40"), ((7, 1, 5, 2), 21130),
            ):
                damaged = deepcopy(state)
                replace(damaged, indices, wrong)
                with self.subTest(job=state[2][0], indices=indices):
                    self.assertEqual(self.read_outcome(damaged)[3], ["peek", []])
        # The Note still has the right offer, grant and adoption. A different
        # prediction disagrees only when the tool is privately replayed.
        wrong = deepcopy(offer)
        wrong[5][19][2][5] = ["changed"]
        self.assertTrue(self.peek(wrong, at=21154, kind="RouteOffer")[3][1])
        self.assertEqual(self.read_outcome(wrong)[3], ["peek", []])
        self.apply(hold, "helper", ["Start", win.job[1]], "stale", 21155, "Ignored")

    def test_missing_slots_wait_and_a_timeout_contributes_no_height(self):
        _, _, offer, hold, _ = self.fixture43()
        for state in (offer, hold):
            for index, table, key in ((9, None, 15), (8, None, ("note41", "send41")), (5, "routes", 19),
                                      (5, "routes", 18), (5, "routes", 17), (5, "sends", 18), (5, "sends", 17),
                                      (5, None, 19), (5, None, 18), (5, None, 17)):
                damaged = deepcopy(state)
                del (damaged[index][table] if table else damaged[index])[key]
                self.assertIsNone(self.read_outcome(damaged))
                damaged[2] = []
                self.assertEqual(self.read_outcome(damaged)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RouteOutcome"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            outcome.recover(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_worker_rejects_unrelated_writer_answer_job_or_archive_count(self):
        _, _, offer, _, late = self.fixture43()
        for state in (offer, late):
            common = (
                ((0, 1, 1), 41), ((0, 4, 2), "East1"), ((0, 5), A), ((0, 6), 21148),
                ((1, 0), 21153), ((1, 1), 18), ((1, 2, 0, 1), "s40"), ((1, 2, 1, 2), ["helper", "send43", 21152]),
                ((1, 2, 1, 3, 1, 1), True), ((1, 2, 1, 3, 1, 2), 3), ((2, 2, 1, 4, 2), 21132),
                ((3, 1, 2, 2), ["Ids", ["A", "D"]]), ((4, 4, 2), "East1"), ((5, 2), 19), ((6, 0, 2), 19),
            )
            specific = (
                ((1, 2, 1, 1, 5), ["changed"]), ((1, 2, 1, 1, 6), 21148), ((1, 2, 1, 3, 0, 3), "s41"),
                ((1, 3), []), ((1, 4, 0), "Held"), ((1, 4, 1, 6), "note41"),
            ) if state is offer else (
                ((1, 2, 1, 1, 2), "note41"), ((1, 2, 1, 1, 3), 21148), ((1, 2, 1, 3, 0), ["Other"]),
                ((1, 3, 0), "Offered"), ((1, 3, 1, 0), "resume43"), ((1, 3, 1, 1), 21155),
                ((1, 3, 1, 2, 3), "s40"),
            )
            for indices, wrong in (*common, *specific):
                def edit(command, reply):
                    if command == ["RouteOutcome"]:
                        replace(reply["details"][1], indices, wrong)

                with self.subTest(job=state[2][0], indices=indices), self.assertRaises(ValueError):
                    outcome.recover(RUN, Reads(state, 21154, edit), [], capacity=CAPACITY)
            # Reusing a writer in both the offer and its live job can
            # preserve every local equality while colliding with an older write.
            for writer in ("note41", "send41", "resume43", "peek-21170"):
                def duplicate(command, reply):
                    if command == ["RouteOutcome"]:
                        head = reply["details"][1][1]
                        if state is offer:
                            head[2][1][1][4][6] = head[4][1][6] = writer
                        else:
                            head[2][1][1][2] = writer

                with self.subTest(writer=writer), self.assertRaises(ValueError):
                    outcome.recover(RUN, Reads(state, 21154, duplicate), [], capacity=CAPACITY)
            for counts in ((18, 18), (18, 19), (19, 18), (20, 20)):
                def regress(command, reply):
                    if command[0] == "SpendPrior":
                        for half, count in zip(reply["details"][1], counts, strict=True):
                            half[2] = count

                with self.subTest(counts=counts), self.assertRaises(ValueError):
                    outcome.recover(RUN, Reads(state, 21154, regress), [], capacity=CAPACITY)
            for limit in (True, 0, 23476):
                with self.assertRaisesRegex(ValueError, "capacity"):
                    outcome.recover(RUN, Reads(state, 21154), [], capacity=limit)
            outcome.recover(RUN, Reads(state, 21154), [], capacity=23477)

    def test_rendered_outcome_keeps_the_shorter_prefix_private(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteOutcome"]]', 'actor == "runner"', 'actor == "helper"'),
            ('["RouteOutcome"]]', '@journal <<- cell', '@journal <- cell'),
            ('["RouteOutcome"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteOutcome"]]', 'height, *result', '0, *result'),
            ("contract routeOutcome(", "routeOffer!", "routeHold!"),
            ("contract routeOutcome(", "journal.nth(0)", "{}"),
            ("contract routeOutcome(", "if (ok)", "if (true)"),
            ("contract routeOutcome(", '["Held", late]', '["Held", []]'),
            ("contract routeOutcome(", "offer.nth(4)", "offer.nth(3)"),
            ("contract outcomePrefix(", "debit == index.nth(3)", "true"),
            ("contract outcomePrefix(", "index.nth(0) - 1, old", "index.nth(0), old"),
            ("contract outcomePrefix(", '["helper", _, _]', '[]'),
            ("contract outcomePrefix(", "n + 1", "n + 2"),
            ("contract outcomePrefix(", "claim, recipe], journal", "[], recipe], journal"),
            ("contract outcomePrefix(", 'index.nth(0) - 1, [old', 'index.nth(0), [old'),
            ("contract outcomePrefix(", 'slot.nth(1).nth(2)', 'index.nth(2).get("Send")'),
            ("contract outcomePrefix(", 'attempt == frozen', 'true'),
            ("contract outcomePrefix(", '[saved, head]', '[saved, attempt]'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
