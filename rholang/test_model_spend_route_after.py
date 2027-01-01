"""Recover three model attempts without a read before helper Start or owner release."""
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_after as after, model_spend_route_outcome as outcome)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_outcome import OutcomeFixture, Reads as Original, common_evidence
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = after.MODEL


def evidence(path, other, decision, turn, win, view, proof, handlers, row, *, log=None, late=False):
    facts, atom, copy = common_evidence(path, other, decision, turn, win, view, proof, handlers, row)
    item = proof["current"]
    facts.append(("Destination", item["destination"]))
    route, step, start_id = win.route, win.ref.step, win.grant[0]
    _, _, (_, (_, record, _, (body, _))), *phase = view[1]
    if record[0] == "ModelNote":
        _, _, _, _, offer, prediction, when = record
        adopted, (kind, live, sender) = phase
        _, value, forecast, winner, client = win.note
        expected = atom([["Accepted", RUN, win.job[1], win.sender]])
        facts.extend([
            ("Note", client, winner, "outcome43", "21151", atom(value), atom(forecast)),
            (record[0], offer[6], str(when), atom(offer[7]), atom(prediction),
             atom(model_body.response_bytes(body).hex()), atom(offer), atom(adopted)),
            ("Helper", atom(win.job[1]), atom(win.adoption), win.sender, atom(["helper", win.sender, 21155]), expected),
            ("Job", kind, atom(live), sender),
            (item["status"], item["note"], str(item["at"]), atom(item["value"]), atom(item["prediction"]),
             atom(item["client_response"]["body"]), copy(item["delivery"])),
        ])
        if log is None:
            return facts, None
        facts.append(("Log", expected, copy(log)))
        return facts, ("Delivered" if log else "NoDeliveryYet", route, step, start_id, win.sender)
    author, lost, who, winner, ask, (missing,) = win.report
    writer, when, (kind,) = item["report"]
    (_, observed, saved), = phase
    command = win.release[2]
    scheduled = ["late43", 21153, win.answer[-1]] if late else []
    facts.extend([
        ("ModelReported", author, str(lost), who, winner, ask, missing),
        ("Superseded", command[3], command[5], command[6], atom(win.release)),
        (record[0], record[2], str(record[3]), body[0], atom(observed), copy(saved)),
        (item["status"], writer, str(when), kind, atom(item["decision"]), copy(item["late"])),
        ("Schedule", copy(scheduled)),
    ])
    if row:
        facts.append(("Return", start_id, atom(model_body.response_bytes(win.answer[-1]).hex()), copy(scheduled)))
        return facts, ("ReleasedAfterArrival", route, step, start_id, copy(scheduled))
    return facts, ("ReleasedBeforeArrival", route, step, start_id)


class AfterFixture(OutcomeFixture):
    model = after.MODEL
    pages = Reads

    def advance(self, win, offer, hold, late):
        kind, claimed, effect, details = issue(self.model, offer, "helper", ["Start", win.job[1]], "send43", 21155)
        self.assertEqual((kind, effect, details), ("Started", ["Quiet"], ["send43"]))
        win.sender, = details
        _, number, event, step, (repair, _), winner, *_ = win.answer
        release = ["SupersedeModel", number, event, step, repair, winner, "outcome43", "owner"]
        kind, released, effect, details = issue(self.model, hold, "owner", release, "release43", 21155)
        win.release = model_flat.pack(details)
        self.assertEqual((kind, effect, win.release), ("Superseded", ["Quiet"], ["release43", 21155, release]))
        closed = self.apply(late, "owner", release, "release43", 21155, "Superseded")
        return claimed, released, closed


class AfterTests(AfterFixture):
    def observe_after(self, state, at=21156, role="runner"):
        return self.peek(state, role, at, "RouteAfter")

    def walk(self, state, path, other, win):
        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads, recover=after.recover, height=21156)
        self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteAfter"]))
        self.assertEqual([half[2] for half in reads.views[1]], [19, 19])
        view = reads.views[0]
        saved, head = view[:2]
        self.assertEqual((saved, head[:2]), (win.grant, [21156, 19]))
        self.assertEqual(self.read_outcome(state, 21156)[3], ["peek", []])
        pair = model_flat.pack(issue(self.model, state, "runner", ["RoutePair", 18], "pair", 21156)[3][1])
        self.assertEqual(pair[1][:3], [21156, 18, 19])
        self.assertEqual((view[4], view[5][3:], view[6][0][5:]), (pair[0], pair[1][3:], pair[2][0][5:]))
        for grant, name in ((path, "first"), (other, "second"), (win, "current")):
            self.assertEqual(proof[name]["request_body"], grant.request["payload"].hex())
            self.assertEqual(proof[name]["model_route"], grant.route)
        item = proof["current"]
        self.assertEqual(item["context"], win.ref.full)
        self.assertEqual((item["position"], item["observed"], item["spent"], item["cap"], item["provider"],
                          item["destination"]), (19, 21156, 1, 2, None, "Unknown"))
        self.assertTrue({"offer", "command", "relay", "successor"}.isdisjoint(item))
        if state[2][0] == "Started":
            prior = issue(self.model, state, "runner", ["RouteHistory", 19], "history", 21156)[3][1]
            self.assertEqual(model_flat.pack(prior[3:]), [saved, head[2]])
            self.assertEqual(head[4], ["Started", win.job[1], win.sender])
            self.assertEqual((item["status"], item["delivery"]), ("Started", ["helper", win.sender, 21155]))
            self.assertEqual(item["value"], ["Ids", ["A", "C", "D"]])
            self.apply(state, "helper", ["Start", win.job[1]], "again", 21175, "Ignored")
        else:
            original, live, (release, _) = model_flat.pack(self.peek(state, at=21156, kind="RouteDecision")[3][1])
            self.assertEqual((original, live, head[2]), (saved, saved, release[3:5]))
            self.assertEqual((item["status"], item["decision"], item["late"]), ("Released", win.release, release[6]))
            self.assertTrue({"value", "delivery", "client_response"}.isdisjoint(item))
            self.apply(state, "owner", win.release[2], "again", 21175, "Ignored")
        self.apply(state, win.client, win.command, "again", 21175, "Ignored")
        return view, proof

    def test_independent_arrivals_and_two_valid_writers_for_each_phase(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late40 = None if who == client else (21034 if style else 21102)
                decision, other, _, _, sent = self.note41(path, client, who, 1 - style, late40)
                for mode, winner in product(("Event", "Resume"), (A, B)):
                    turn = self.intake(sent, mode)
                    _, win, offer, hold, late = self.outcomes(self.opened43(turn), winner, style)
                    claimed, released, closed = self.advance(win, offer, hold, late)
                    handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                    args = path, other, decision, turn, win
                    with TemporaryDirectory() as root, closing(helpers.send_request(**win.request)) as wire:
                        view, proof = self.walk(released, path, other, win)
                        self.assertEqual(proof["current"]["late"], [])
                        cases.append(evidence(*args, view, proof, handlers, None))
                        log = Path(root) / win.route
                        body = model_body.response_bytes(win.answer[-1])
                        self.assertEqual(helpers.finish_exchange(handlers[win.route], log, wire, body), (200, body))
                        row, = helpers.read(log)
                        self.assertEqual(after.recover(RUN, Reads(released, 21156), [], capacity=CAPACITY), proof)
                        cases.append(evidence(*args, view, proof, handlers, row))
                        late_view, late_proof = self.walk(closed, path, other, win)
                        self.assertEqual(late_proof["current"]["late"], ["late43", 21153, win.answer[-1]])
                        cases.append(evidence(*args, late_view, late_proof, handlers, row, late=True))
                        send_view, send_proof = self.walk(claimed, path, other, win)
                        dest = Path(root) / "destination"
                        dest.touch()
                        cases.append(evidence(*args, send_view, send_proof, handlers, row, log=helpers.read(dest)))
                        helpers.append(dest, ["Accepted", RUN, win.job[1], win.sender])
                        self.assertEqual(after.recover(RUN, Reads(claimed, 21156), [], capacity=CAPACITY), send_proof)
                        arrivals = helpers.read(dest)
                        cases.append(evidence(*args, send_view, send_proof, handlers, row, log=arrivals))
                        for wrong in ([*arrivals, *arrivals], [["Accepted", RUN, win.job[1], "send41"]]):
                            controls.append((evidence(*args, send_view, send_proof, handlers, row, log=wrong)[0], None))
                    # A consistent second writer passes the worker. Only the
                    # independent winning verdict identifies the substitution.
                    for state, role, cmd, kind in ((offer, "helper", ["Start", win.job[1]], "Started"),
                                                   (hold, "owner", win.release[2], "Superseded")):
                        alternate = self.apply(state, role, cmd, "alternate43", 21155, kind)
                        reads = Reads(alternate, 21156)
                        rebuilt = after.recover(RUN, reads, [], capacity=CAPACITY)
                        expected = send_proof if state is offer else proof
                        self.assertEqual(rebuilt["current"]["request_body"], expected["current"]["request_body"])
                        self.assertNotEqual(rebuilt["current"], expected["current"])
                        facts, _ = evidence(*args, reads.views[0], rebuilt, handlers, row, log=arrivals)
                        controls.append((facts, None))
        self.assertEqual((len(cases), len(controls)), (320, 256))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 41920 + 320 + 256)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_after.mm2", cases + controls)
            self.assertEqual(counts, dict(ReleasedBeforeArrival=64, ReleasedAfterArrival=128, NoDeliveryYet=64,
                                          Delivered=64, withheld=len(controls)))

    def test_hold_confirmation_late_answers_and_successor_in_every_gap(self):
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            *_, sent = self.note41(path, client, peer, style)
            for mode in ("Event", "Resume"):
                opened = self.opened43(self.intake(sent, mode))
                _, win, offer, hold, late = self.outcomes(opened, peer, style)
                claimed, released, _ = self.advance(win, offer, hold, late)
                for initial in (claimed, released):
                    expected = after.recover(RUN, Reads(initial, 21156), [], capacity=CAPACITY)
                    self.assertEqual(expected["first"]["late"], [])
                    for gap in range(1, 17):
                        at = 21156 + gap
                        changed = self.apply(initial, client, path.answer, "late40", at, "LateAnswer")
                        if initial is claimed:
                            unknown = ["Unknown", win.job[1], win.sender]
                            stopped = self.apply(changed, "owner", unknown, "hold43", at + 1, "Held")
                            confirm = ["Confirm", "hold43", [["Accepted", RUN, win.job[1], win.sender]]]
                            later = self.apply(stopped, "owner", confirm, "confirm43", at + 2, "Recorded")
                            self.assertEqual(self.observe_after(stopped, at + 1)[3], ["peek", []])
                        else:
                            updated = self.apply(changed, peer, win.answer, "late43", at + 1, "LateAnswer")
                            fresh = self.observe_after(updated, at + 1)[3][1]
                            self.assertEqual((fresh[1][3][2][0], fresh[6][0][6][0]), ("late43", "late40"))
                            wake = ["ResumeModel", *updated[2][1:]]
                            resumed = self.apply(updated, "agent", wake, "ask44", at + 2, "Ask")
                            command = tagged(start(resumed), routed.ROUTES[client])
                            won = self.apply(resumed, client, command, "s44", at + 9, "ModelStarted")
                            report = ["ReportModel", *command[1:4], command[4][:2], "s44", ["NoReply"]]
                            later = self.apply(won, client, report, "report44", at + 10, "ModelReported")
                            self.assertEqual(later[4][0], 20)
                        self.assertEqual(self.observe_after(later, at + 11)[3], ["peek", []])
                        reads = Reads(initial, 21156)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state = later
                                reads.height += 11
                            return reads(commands)

                        with self.subTest(mode=mode, phase=initial[2][0], gap=gap, client=client):
                            self.assertEqual(after.recover(RUN, advance, [], capacity=CAPACITY), expected)
                            count = 20 if gap == 1 and initial is released else 19
                            self.assertEqual([part[2] for part in reads.views[1]], [count, count])

    def test_snapshot_job_writers_and_sealed_pair(self):
        won, win, offer, hold, late = self.fixture43()
        claimed, released, closed = self.advance(win, offer, hold, late)
        for prior in (won, offer, hold, late):
            self.assertEqual(self.observe_after(prior)[3], ["peek", []])
        for state in (claimed, released, closed):
            self.assertEqual(self.observe_after(state, 21154)[3], ["peek", []])
            self.assertEqual(self.observe_after(state)[1:3], (state, ["Quiet"]))
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(self.observe_after(state, role=role), ("Ignored", state, ["Quiet"], []))
            specific = (
                ((2, 1, 6), "note41"), ((4, 2, "Send", 0), "owner"), ((4, 2, "Send", 2), 21150),
                ((4, 2, "Send"), []), ((4, 2, "s43"), []), ((5, 19, 2, 5), ["changed"]),
            ) if state is claimed else (
                ((4, 2, "s43", 1, 2, 5), "s41"), ((4, 2, "s43", 1, 1), 21150),
                ((4, 2, "Send"), ["helper", "send43", 21155]), ((2, 4), "lost40"),
            )
            for indices, wrong in (
                ((2, -1), "other"), ((3,), {}), ((4, 1, 1), "s41"), ((4, 2, "Route", 4, 2), "East1"),
                ((4, 3, 1), 2), ((5, 19, 1, 1), "s40"), ((5, 18, 3, 1, 1), 1), ((5, "sends", 18, 1), []),
                ((5, "routes", 19, 0), "s41"), ((5, "routes", 18, 0), "s43"), ((5, "routes", 17, 0), "s43"),
                ((6,), ["wrong"]), ((7, 1, 5, 1), "ask40"), *specific,
            ):
                damaged = deepcopy(state)
                # The in-memory fixture shares the offer with the archived
                # Note. Mutate just the job when checking the join.
                damaged[2] = deepcopy(state[2])
                replace(damaged, indices, wrong)
                with self.subTest(job=state[2][0], indices=indices):
                    self.assertEqual(self.observe_after(damaged)[3], ["peek", []])
            damaged = deepcopy(state)
            del damaged[4][2]["Send"]
            self.assertEqual(self.observe_after(damaged)[3], ["peek", []])

        # A consistent substitution survives the local replay. The
        # worker checks this writer against the preceding Note as well.
        changed = deepcopy(claimed)
        changed[2][1][6] = changed[5][19][2][4][6] = "note41"
        self.assertTrue(self.observe_after(changed)[3][1])
        with self.assertRaisesRegex(ValueError, "repeated writer"):
            after.recover(RUN, Reads(changed, 21156), [], capacity=CAPACITY)

    def test_missing_slots_and_timeout(self):
        _, win, offer, hold, late = self.fixture43()
        for state in self.advance(win, offer, hold, late):
            for index, table, key in ((9, None, 15), (8, None, ("note41", "send41")), (5, "routes", 19),
                                      (5, "routes", 18), (5, "routes", 17), (5, "sends", 18), (5, "sends", 17),
                                      (5, None, 19), (5, None, 18), (5, None, 17)):
                damaged = deepcopy(state)
                del (damaged[index][table] if table else damaged[index])[key]
                self.assertIsNone(self.observe_after(damaged))
                damaged[2] = []
                self.assertEqual(self.observe_after(damaged)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RouteAfter"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            after.recover(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_reject_switched_phase_wrong_decision_conflicting_writers_and_counts(self):
        _, win, offer, hold, late = self.fixture43()
        claimed, _, closed = self.advance(win, offer, hold, late)
        for state, prior in ((claimed, offer), (closed, late)):
            def switch(command, reply):
                if command in (["RouteAfter"], ["RouteOutcome"]):
                    kind = "RouteOutcome" if command == ["RouteAfter"] else "RouteAfter"
                    target = prior if kind == "RouteOutcome" else state
                    reply["details"][1] = model_flat.pack(self.peek(target, at=21156, kind=kind)[3][1])

            for model in (after, outcome):
                with self.assertRaises(ValueError):
                    model.recover(RUN, Reads(state, 21156, switch), [], capacity=CAPACITY)
            specific = (
                ((1, 2, 1, 2), []), ((1, 2, 1, 2, 2), 21150), ((1, 2, 1, 2, 2), 21157),
                ((1, 2, 1, 1, 5), ["changed"]), ((1, 3), []), ((1, 4, 1, 6), "note41"), ((1, 4, 2), "send41"),
            ) if state is claimed else (
                ((1, 3, 1, 1), 21150), ((1, 3, 1, 1), 21157), ((1, 3, 1, 2, 3), "ask41"),
                ((1, 3, 1, 2, 5), "s41"), ((1, 3, 1, 2, 6), "lost40"), ((1, 3, 1, 2, 7), "agent"),
                ((1, 3, 2, 0), "release43"), ((1, 3, 2, 1), 21157), ((1, 3, 2, 2, 3), "s40"),
            )
            for indices, wrong in (
                ((0, 1, 1), 41), ((0, 4, 2), "East1"), ((1, 0), 21155), ((1, 1), 18), ((1, 2, 0, 1), "s40"),
                ((1, 2, 1, 3, 1, 1), True), ((3, 1, 2, 2), ["Ids", ["A", "D"]]), ((5, 2), 19),
                ((6, 0, 2), 19), *specific,
            ):
                def edit(command, reply):
                    if command == ["RouteAfter"]:
                        replace(reply["details"][1], indices, wrong)

                with self.subTest(indices=indices), self.assertRaises(ValueError):
                    after.recover(RUN, Reads(state, 21156, edit), [], capacity=CAPACITY)
            for writer in ("s43", "outcome43", "send41", "resume43", "peek-21172"):
                def duplicate(command, reply):
                    if command == ["RouteAfter"]:
                        head = reply["details"][1][1]
                        if state is claimed:
                            head[2][1][2][1] = head[4][2] = writer
                        else:
                            head[3][1][0] = writer

                with self.subTest(writer=writer), self.assertRaises(ValueError):
                    after.recover(RUN, Reads(state, 21156, duplicate), [], capacity=CAPACITY)
            for counts in ((18, 18), (19, 20), (20, 19), (21, 21)):
                def regress(command, reply):
                    if command[0] == "SpendPrior":
                        for half, count in zip(reply["details"][1], counts, strict=True):
                            half[2] = count

                with self.subTest(counts=counts), self.assertRaises(ValueError):
                    after.recover(RUN, Reads(state, 21156, regress), [], capacity=CAPACITY)
            with self.assertRaisesRegex(ValueError, "capacity"):
                after.recover(RUN, Reads(state, 21156), [], capacity=23476)
            after.recover(RUN, Reads(state, 21156), [], capacity=23477)

    def test_rendered_reader_keeps_the_helper_and_release_checks_separate(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteAfter"]]', 'actor == "runner"', 'actor == "helper"'),
            ('["RouteAfter"]]', '@journal <<- cell', '@journal <- cell'),
            ('["RouteAfter"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteAfter"]]', 'height, *result', '0, *result'),
            ("contract routeAfter(", 'get("Send")', 'get("Route")'),
            ("contract routeAfter(", 'sender == winner', 'true'),
            ("contract routeAfter(", 'claimed > height', 'false'),
            ("contract routeAfter(", 'records.contains(start)', 'false'),
            ("contract routeAfter(", '["Offered", offer]', 'job'),
            ("contract routeAfter(", 'records.set("Send", [])', 'records'),
            ("contract routeAfter(", 'record.nth(6) > claimed', 'false'),
            ("contract routeAfter(", 'records.get("Send")', '[]'),
            ("contract routeAfter(", 'adopted, job', 'adopted, []'),
            ("contract routeAfter(", '["Released" ...rest], _, []', '["Released" ...rest], _, _'),
            ("contract routeAfter(", 'routeDecision!', 'routeHold!'),
            ("contract routeAfter(", 'decision, late, ["Released"]', 'decision, late, _'),
            ("contract routeAfter(", 'view.nth(2).nth(0).nth(4)', 'view.nth(2).nth(0).nth(3)'),
            ("contract routeAfter(", '["Released", decision, late]', '["Released", decision, []]'),
            ("contract routeAfter(", 'frozen, *out', '[], *out'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
