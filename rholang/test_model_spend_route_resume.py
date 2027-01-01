"""A fresh worker first arrives at the successor Ask or Start for question 44."""
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import model_encoding_worker, model_flat, model_spend_route as routed, model_spend_route_resume as resume
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_after import AfterFixture, Reads
from .test_model_spend_route_pair import replace


def evidence(path, other, decision, turn, win, scheduled, state, reads, proof, grant=None, payload=None):
    """Compare the actual writes with three reader replies and the cold reconstruction."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(name, value):
        writer, (_, number), event, step, (_, _, route), who, called = value
        return name, writer, str(number), event, step, route, who, str(called)

    saved, live, (head, prior) = reads.views[0]
    first, note, (repeated, _) = reads.views[2]
    at, _, count, previous, entry, released, late, phase = head
    event, spent, cap, key, _ = entry[3][1]
    kind, ask, fields, (_, used, limit, charged, _) = phase
    current, successor = proof["current"], proof["successor"]
    _, paid, ceiling, pinned, _ = successor["debit"]
    facts = [
        ("Pair", str(note[1]), atom(first), atom(note[3]), atom(repeated[1:7])),
        ("Prior", str(prior[0]), str(prior[1][0]), atom(prior[1:7]), atom(prior[5])),
        ("Written", atom(decision), atom(turn.page), atom(win.ref.full)),
        ("PastPage", atom(reads.views[1])),
        reservation(win.kind, win.grant), reservation("Saved", saved), reservation("Live", live),
        ("Head", str(at), str(count), atom(previous), event, str(spent), str(cap), *key, atom(released), atom(late)),
        ("Superseded", win.release[2][3], win.release[2][5], atom(win.release), atom(scheduled)),
        ("Prepared", win.request["request_id"], win.route, atom(win.request["payload"].hex())),
        (current["status"], str(current["observed"]), str(current["number"]), atom(current["context"]),
         current["event"], *current["key"], current["model_route"], current["client"], str(current["started"]),
         atom(current["request_body"]), atom(current["decision"]), atom(current["late"])),
        ("Resume", *state[2][1][1:], atom(model_flat.pack(state[2][2:]))),
        (kind, ask, atom(fields), event, str(used), str(limit), *charged),
        (successor["status"], str(successor["observed"]), str(successor["number"]), successor["event"],
         successor["step"], atom([*successor["assignment"], successor["recipe"]]), str(paid), str(ceiling), *pinned),
    ]
    for old, name in ((path, "first"), (other, "second")):
        writer, (_, number), _, step, *_ = old.receipt["details"]
        rebuilt = proof[name]
        facts.extend([
            ("Won", str(number), atom(old.receipt["details"]), atom([step, writer]), atom(old.request["payload"].hex())),
            ("Rebuilt", str(rebuilt["observed"]), str(rebuilt["number"]), rebuilt["status"],
             atom(rebuilt["key"]), atom(rebuilt["request_body"]),
             str(rebuilt["spent"]), str(rebuilt["cap"])),
        ])
    if grant is None:
        return facts, ("Open", *key, ask)
    facts.extend([
        reservation("ModelStarted", grant),
        ("Prepared44", grant[3], grant[4][2], atom(payload)),
        ("Reconstructed", successor["start"], successor["model_route"], successor["client"],
         str(successor["started"]), atom(successor["request_body"]),
         "Unknown" if successor["provider"] is None else "Known"),
    ])
    return facts, ("Started", grant[3], grant[0], grant[4][2])


class ResumeTests(AfterFixture):
    def open44(self, state):
        return self.apply(state, "agent", ["ResumeModel", *state[2][1:]], "ask44", 21158, "Ask")

    def claim44(self, opened, who):
        command = tagged(start(opened), routed.ROUTES[who])
        kind, won, effect, grant = issue(self.model, opened, who, command, "s44", 21165)
        self.assertEqual((kind, effect), ("ModelStarted", ["Quiet"]))
        self.assertEqual(model_flat.pack(grant), ["s44", *command[1:], who, 21165])
        self.assertEqual(won[4][3], [command[2], 2, 2, ["ask44", "s44"], []])
        return won, model_flat.pack(grant)

    def walk(self, state, path, other, win):
        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads, recover=resume.recover, height=21170)
        self.assertEqual(len(reads.commands), 19)
        self.assertEqual(reads.commands[:3], [["RouteDecision"], ["PastPage", ["Checkpoint", 15, 70, "pause42"]],
                                             ["RoutePair", 18]])
        self.assertEqual(self.peek(state, at=21170, kind="RouteAfter")[3], ["peek", []])
        self.assertEqual(reads.views[0][0], win.grant)
        self.assertEqual(reads.views[2][0], path.receipt["details"])
        self.assertEqual(reads.views[2][1][3], other.receipt["details"])
        for name, old in (("first", path), ("second", other), ("current", win)):
            item = proof[name]
            self.assertEqual((item["request_body"], item["model_route"]), (old.request["payload"].hex(), old.route))
            self.assertEqual((item["observed"], item["destination"], item["provider"]), (21170, "Unknown", None))
        self.assertEqual(proof["current"]["context"], win.ref.full)
        following = proof["successor"]
        self.assertEqual((following["asked"], following["step"], following["debit"]), (21158, "ask44", state[4][3]))
        self.assertTrue({"command", "relay", "offer", "delivery"}.isdisjoint(following))
        return reads, proof

    def test_cold_reads_with_independent_grants_and_release_writers(self):
        cases, controls = [], []
        same = 0
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late40 = None if who == client else (21034 if style else 21102)
                decision, other, _, _, sent = self.note41(path, client, who, 1 - style, late40)
                for mode, winner in product(("Event", "Resume"), (A, B)):
                    turn = self.intake(sent, mode)
                    _, win, offer, hold, late = self.outcomes(self.opened43(turn), winner, style)
                    _, released, closed = self.advance(win, offer, hold, late)
                    for state in (released, closed):
                        scheduled = [] if state is released else ["late43", 21153, win.answer[-1]]
                        args = path, other, decision, turn, win, scheduled
                        opened = self.open44(state)
                        reads, proof = self.walk(opened, path, other, win)
                        self.assertEqual((proof["current"]["late"], proof["successor"]["status"]), (scheduled, "Open"))
                        self.assertTrue({"key", "start", "request_body", "model_route"}.isdisjoint(proof["successor"]))
                        cases.append(evidence(*args, opened, reads, proof))
                        # Change the owner writer without changing the grants or request bytes.
                        prior = hold if state is released else late
                        changed = self.apply(prior, "owner", win.release[2], "alternate43", 21155, "Superseded")
                        for next_client in (A, B):
                            same += next_client == winner
                            won, grant = self.claim44(opened, next_client)
                            reads, rebuilt = self.walk(won, path, other, win)
                            for old in ("first", "second", "current"):
                                self.assertEqual(rebuilt[old], proof[old])
                            context = ["Context", win.ref.full[1], ["Question", grant[2], grant[3]], win.ref.full[3]]
                            fields = model_flat.pack(won[2][2:])
                            request = model_encoding_worker.reconstruct(
                                RUN, linked(["AwaitAnswer", ["Number", 44], context]), fields[:3], fields[3])
                            payload = request["payload"].hex()
                            item = rebuilt["successor"]
                            self.assertEqual((item["context"], item["request_body"]), (context, payload))
                            self.assertEqual((item["status"], item["destination"]), ("Unreported", "Unknown"))
                            cases.append(evidence(*args, won, reads, rebuilt, grant, payload))
                            self.apply(won, next_client, ["StartModel", *grant[1:5]], "again", 21171, "Ignored")

                            alternate, _ = self.claim44(self.open44(changed), next_client)
                            reads = Reads(alternate, 21170)
                            copy = resume.recover(RUN, reads, [], capacity=CAPACITY)
                            self.assertNotEqual(copy["current"]["decision"], win.release)
                            self.assertEqual(copy["current"]["request_body"], rebuilt["current"]["request_body"])
                            self.assertEqual(copy["successor"], rebuilt["successor"])
                            controls.append((evidence(*args, won, reads, copy, grant, payload)[0], None))

        self.assertEqual((len(cases), same, len(controls)), (384, 128, 256))
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual(len(controls), 51328 + 256)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_resume.mm2", cases + controls)
            self.assertEqual(counts, dict(Open=128, Started=256, withheld=len(controls)))

    def test_two_late_answers_and_a_report_in_each_gap(self):
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            *_, sent = self.note41(path, client, peer, style)
            for mode in ("Event", "Resume"):
                turn = self.intake(sent, mode)
                _, win, offer, hold, late = self.outcomes(self.opened43(turn), peer, style)
                _, released, _ = self.advance(win, offer, hold, late)
                opened = self.open44(released)
                won, grant = self.claim44(opened, client)
                report = ["ReportModel", *grant[1:4], grant[4][:2], grant[0], ["NoReply"]]
                for state in (opened, won):
                    original = resume.recover(RUN, Reads(state, 21170), [], capacity=CAPACITY)
                    self.assertEqual((original["first"]["late"], original["current"]["late"]), ([], []))
                    for gap in range(1, 19):
                        at = 21170 + gap
                        changed = state
                        if state is opened:
                            changed = self.apply(changed, client, ["StartModel", *grant[1:5]], "s44", at, "ModelStarted")
                        changed = self.apply(changed, client, path.answer, "late40", at + 1, "LateAnswer")
                        changed = self.apply(changed, peer, win.answer, "late43", at + 2, "LateAnswer")
                        later = self.apply(changed, client, report, "report44", at + 3, "ModelReported")
                        self.assertEqual(later[4][0], 20)
                        reads = Reads(state, 21170)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state, reads.height = later, 21174
                            return reads(commands)

                        with self.subTest(gap=gap, phase=state[2][0], client=client, mode=mode):
                            self.assertEqual(resume.recover(RUN, advance, [], capacity=CAPACITY), original)
                            self.assertEqual(reads.views[2][1][2], 20 if gap <= 2 else 19)
                            self.assertEqual(reads.views[3][0][2], 20 if gap <= 3 else 19)

    def test_conflicting_debits_reservations_and_writer_reuse(self):
        _, win, offer, hold, late = self.fixture43()
        _, released, closed = self.advance(win, offer, hold, late)
        opened = self.open44(closed)
        won, grant = self.claim44(opened, A)
        report = ["ReportModel", *grant[1:4], grant[4][:2], grant[0], ["NoReply"]]
        later = self.apply(won, A, report, "report44", 21166, "ModelReported")
        for state in (released, closed, later):
            with self.assertRaises(ValueError):
                resume.recover(RUN, Reads(state, 21170), [], capacity=CAPACITY)

        for state in (opened, won):
            specific = (((1, 0), "s41"), ((2, 0, 7, 3, 1), 2)) if state is opened else (
                ((1, 1, 1), 43), ((1, 4, 2), "West1"), ((2, 0, 7, 2, 2, 1), "s43"),
                ((2, 0, 7, 2, 2, 2), 21171), ((2, 0, 7, 3, 3, 0), "ask43"))
            for kind, changes in (
                ("RouteDecision", (
                    ((0, 4, 2), "East1"), ((2, 0, 0), 21169), ((2, 0, 2), 20), ((2, 0, 3, 1), "s40"),
                    ((2, 0, 4, 3, 1, 1), True), ((2, 0, 5, 2, 5), "s44"), ((2, 0, 5, 0), "send41"),
                    ((2, 0, 6, 0), "pause42"), ((2, 0, 6, 1), 21171), ((2, 0, 7, 2, 1), 21158),
                    ((2, 1, 7, -1, 3), "altered"), ((2, 1, 7, 3, 1), 1), *specific)),
                ("RoutePair", (
                    ((0, 0), "s41"), ((1, 0), 21170), ((1, 2), 18), ((1, 2), 21), ((1, 3, 0), "s43"),
                    ((1, 4, 1, 2, 1), "send43"), ((2, 0, 5, 0), "release43"), ((2, 0, 6), ["bad"]),
                    ((2, 1, 2), 20))),
                ("PastPage", (((0, 3), "changed"), ((1, 1, 2, 2), "hold43"))),
                ("SpendPrior", (((0, 2), 18), ((0, 2), 21), ((1, 2), 20))),
            ):
                for indices, wrong in changes:
                    def edit(command, reply):
                        if command[0] == kind:
                            replace(reply["details"][1], indices, wrong)

                    with self.subTest(kind=kind, indices=indices, wrong=wrong), self.assertRaises(ValueError):
                        resume.recover(RUN, Reads(state, 21170, edit), [], capacity=CAPACITY)

            for writer in ("s43", "send41", "release43", "late43", "pause42", "peek-21188"):
                def duplicate(command, reply):
                    if command == ["RouteDecision"]:
                        _, live, (head, _) = reply["details"][1]
                        head[7][1] = writer
                        if state is won:
                            head[7][3][3][0] = live[3] = writer

                with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "repeated writer"):
                    resume.recover(RUN, Reads(state, 21170, duplicate), [], capacity=CAPACITY)

            def timeout(commands):
                if commands == [("runner", ["RoutePair", 18])]:
                    raise TimeoutError
                return reads(commands)

            reads, heights = Reads(state, 21170), []
            with self.assertRaises(TimeoutError):
                resume.recover(RUN, timeout, heights, capacity=CAPACITY)
            self.assertEqual(len(heights), 2)
            length = 23477 if state is opened else 23486
            with self.assertRaisesRegex(ValueError, "capacity"):
                resume.recover(RUN, Reads(state, 21170), [], capacity=length - 1)
            resume.recover(RUN, Reads(state, 21170), [], capacity=length)

    def test_late_slot_can_fill_only_once_between_reads(self):
        path = self.paths["Buffer", B, 1]
        for old in (None, 21102):
            *_, sent = self.note41(path, B, A, 0, old)
            _, win, offer, hold, late = self.outcomes(self.opened43(self.intake(sent, "Resume")), B, 1)
            _, released, _ = self.advance(win, offer, hold, late)
            state = self.open44(released)
            for writer, at in (("other", 21169), ("other", 21173), ("ask44", 21171), ("peek-21172", 21172)):
                def replace_late(command, reply):
                    if command == ["RoutePair", 18]:
                        reply["details"][1][2][0][6] = [writer, at, path.answer[-1]]

                with self.subTest(old=old, writer=writer, at=at), self.assertRaises(ValueError):
                    resume.recover(RUN, Reads(state, 21170, replace_late), [], capacity=CAPACITY)
