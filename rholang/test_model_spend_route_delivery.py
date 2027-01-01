"""Check a helper hold and owner statement against the sealed grants and a separate log."""
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import helpers, model_spend_route_delivery as delivery
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_after import AfterFixture, Reads
from .test_model_spend_route_pair import replace


def evidence(path, other, decision, turn, win, reads, proof, log, confirmed):
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def key(grant):
        return atom([grant[3], grant[0]])

    status, history, earlier, page, pair = reads.views[:5]
    at, _, count, previous, entry, phase = status
    saved, note, (repeated, _) = pair
    current = proof["current"]
    step, start = win.ref.step, win.grant[0]
    offer = win.job[1]
    accepted = atom([["Accepted", RUN, offer, win.sender]])
    found = current["delivery_status"]
    facts = [
        ("Earlier", str(earlier[0]), str(earlier[1][0]), str(earlier[2]), atom(earlier[5]),
         atom(earlier[1][1:]), atom(earlier[7][3][3])),
        ("Pair", str(note[1]), key(saved), key(note[3]), atom(repeated[5])),
        ("Written", atom(decision), atom(turn.page), atom(win.ref.full)), ("Pause", atom(page)),
        (win.kind, atom(win.grant), step, start, win.route, atom(win.request["payload"].hex())),
        ("Status", str(at), str(count), atom(previous), atom(status[3:5]), atom(entry[1][4]), entry[2][1], atom(phase)),
        ("History", str(history[1]), str(history[2]), atom(history[3]), atom(history[4])),
        ("Current", str(current["observed"]), str(current["number"]), *current["key"], current["model_route"],
         atom(current["context"]), atom(current["request_body"]), current["delivery"][1], atom(found),
         current["destination"]),
        ("Helper", atom(offer), win.sender, accepted),
        ("Unknown", win.sender, "hold43"), (found[0], atom(found), *found[1:]),
        ("Log", accepted, atom(log) if log else "Empty"),
    ]
    for old, name in ((path, "first"), (other, "second")):
        grant = old.receipt["details"]
        item = proof[name]
        facts.append(("Won", str(grant[1][1]), key(grant), atom(old.request["payload"].hex())))
        facts.append(("Rebuilt", str(item["observed"]), str(item["number"]), item["status"],
                      atom(item["key"]), atom(item["request_body"])))
    if confirmed:
        facts.append(("Confirm", "hold43", accepted, "confirm43"))
        return facts, ("Confirmed", step, start, "confirm43")
    return facts, ("HeldDelivered" if log else "HeldEmpty", step, start, "hold43")


class DeliveryFixture(AfterFixture):
    def stop(self, claimed, win, at=21157, writer="hold43"):
        return self.apply(claimed, "owner", ["Unknown", win.job[1], win.sender], writer, at, "Held")

    def confirm(self, held, win, at=21158, writer="confirm43"):
        command = ["Confirm", "hold43", [["Accepted", RUN, win.job[1], win.sender]]]
        return self.apply(held, "owner", command, writer, at, "Recorded")

    def pause(self, confirmed, at):
        step = self.apply(confirmed, "agent", ["Step"], "local44", at, "Ask")
        return self.apply(step, "helper", ["Answer", ["Number", 44], ["Rests"]], "pause44", at + 1, "Pause")


class DeliveryTests(DeliveryFixture):
    def walk(self, state, path, other, win, phase):
        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                      recover=delivery.recover, height=21160)
        self.assertEqual(len(reads.commands), 21)
        self.assertEqual(reads.commands[:3], [["DeliveryStatus", []], ["RouteHistory", 19],
                                             ["ReleaseHistory", "Before", [19, *proof["current"]["key"]]]])
        self.assertEqual((reads.views[1][3], reads.views[1][4]), (win.grant, reads.views[0][3:5]))
        for name, old in (("first", path), ("second", other), ("current", win)):
            item = proof[name]
            self.assertEqual(item["observed"], 21160 if name == "current" else 21162)
            self.assertEqual(item["request_body"], old.request["payload"].hex())
            self.assertEqual((item["model_route"], item["destination"], item["provider"]), (old.route, "Unknown", None))
        item = proof["current"]
        self.assertEqual((item["status"], item["delivery_status"], item["context"]), (phase[0], phase, win.ref.full))
        self.assertTrue({"command", "offer", "relay"}.isdisjoint(item))
        return reads, proof

    def test_separate_log_and_consistent_alternative_writers(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late40 = None if who == client else (21034 if style else 21102)
                decision, other, _, _, sent = self.note41(path, client, who, 1 - style, late40)
                for mode, winner in product(("Event", "Resume"), (A, B)):
                    turn = self.intake(sent, mode)
                    _, win, offer, hold, late = self.outcomes(self.opened43(turn), winner, style)
                    claimed, _, _ = self.advance(win, offer, hold, late)
                    held = self.stop(claimed, win)
                    confirmed = self.confirm(held, win)
                    args = path, other, decision, turn, win
                    with TemporaryDirectory() as root:
                        dest = Path(root) / "destination"
                        dest.touch()
                        reads, waiting = self.walk(held, path, other, win, ["Held", win.sender, "hold43"])
                        cases.append(evidence(*args, reads, waiting, helpers.read(dest), False))
                        helpers.append(dest, ["Accepted", RUN, win.job[1], win.sender])
                        log = helpers.read(dest)
                        self.assertEqual(delivery.recover(RUN, Reads(held, 21160), [], capacity=CAPACITY), waiting)
                        cases.append(evidence(*args, reads, waiting, log, False))
                        phase = ["OwnerConfirmed", win.sender, "hold43", "confirm43"]
                        reads, recorded = self.walk(confirmed, path, other, win, phase)
                        cases.append(evidence(*args, reads, recorded, log, True))
                        for wrong in ([], log + log, [["Accepted", RUN, win.job[1], "send41"]]):
                            controls.append((evidence(*args, reads, recorded, wrong, True)[0], None))
                        alternate = self.stop(claimed, win, writer="otherHold")
                        changed = self.confirm(held, win, writer="otherConfirm")
                        for state in (alternate, changed):
                            reads = Reads(state, 21160)
                            proof = delivery.recover(RUN, reads, [], capacity=CAPACITY)
                            self.assertEqual(proof["current"]["request_body"], recorded["current"]["request_body"])
                            controls.append((evidence(*args, reads, proof, log, state is changed)[0], None))
        self.assertEqual((len(cases), len(controls)), (192, 320))
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
        self.assertEqual(len(controls), 16064 + 320)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_delivery.mm2", cases + controls)
            self.assertEqual(counts, dict(HeldEmpty=64, HeldDelivered=64, Confirmed=64, withheld=len(controls)))

    def test_pause_and_late_answer_in_every_gap(self):
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            *_, sent = self.note41(path, client, peer, style)
            for mode in ("Event", "Resume"):
                turn = self.intake(sent, mode)
                _, win, offer, hold, late = self.outcomes(self.opened43(turn), peer, style)
                claimed, _, _ = self.advance(win, offer, hold, late)
                held = self.stop(claimed, win)
                for state in (held, self.confirm(held, win)):
                    initial = delivery.recover(RUN, Reads(state, 21160), [], capacity=CAPACITY)
                    self.assertEqual(initial["first"]["late"], [])
                    for gap in range(1, 21):
                        at = 21160 + gap
                        confirmed = self.confirm(state, win, at) if state is held else state
                        changed = self.apply(confirmed, client, path.answer, "late40", at + 1, "LateAnswer")
                        paused = self.pause(changed, at + 2)
                        reads = Reads(state, 21160)

                        def advance(commands):
                            if len(reads.commands) == gap:
                                reads.state, reads.height = paused, 21164
                            return reads(commands)

                        with self.subTest(mode=mode, gap=gap, phase=initial["current"]["status"]):
                            proof = delivery.recover(RUN, advance, [], capacity=CAPACITY)
                            self.assertEqual(proof["current"], initial["current"])
                            if gap <= 2:
                                # ReleaseHistory, the third read, is the first
                                # observation of the late slot for question 40.
                                self.assertEqual(proof["first"], dict(initial["first"], observed=21166,
                                                                      late=["late40", at + 1, path.answer[-1]]))
                                self.assertEqual(proof["second"], dict(initial["second"], observed=21166))
                            else:
                                self.assertEqual(proof, initial)
                    self.assertEqual(issue(self.model, paused, "runner", ["DeliveryStatus", []], "peek", 21200)[3],
                                     ["peek", []])
                    self.assertTrue(issue(self.model, paused, "runner", ["RouteHistory", 19], "peek", 21200)[3][1])
                    with self.assertRaises(ValueError):
                        delivery.recover(RUN, Reads(paused, 21200), [], capacity=CAPACITY)

    def test_phase_slot_and_writers_must_agree(self):
        _, win, offer, hold, late = self.fixture43()
        claimed, _, _ = self.advance(win, offer, hold, late)
        held = self.stop(claimed, win)
        confirmed = self.confirm(held, win)
        for state in (offer, claimed):
            with self.assertRaises(ValueError):
                delivery.recover(RUN, Reads(state, 21160), [], capacity=CAPACITY)

        for state in (held, confirmed):
            for kind, changes in (
                ("DeliveryStatus", (
                    ((0,), 21159), ((1,), [19, "ask43", "s43"]), ((2,), 20), ((3, 1), "s40"),
                    ((4, 2, 1), "send41"), ((4, 3, 1, 1), 2), ((5, 1), "send41"),
                    ((5, -1), "s41"), ((5, -1), "peek-21180"), ((5, -1), win.job[1][6]),
                    ((5, -1), "pause42"), ((5, -1), "send43"))),
                ("RouteHistory", (
                    ((0,), 21160), ((1,), 18), ((2,), 20), ((3, 4, 2), "East1"),
                    ((4, 1, 2, 1), "send41"), ((4, 1, 1, 4, 6), "note41"))),
                ("ReleaseHistory", (((0,), 21160), ((1, 2), "s43"), ((2,), 20), ((7, -1, 2), "hold43"))),
                ("RoutePair", (((1, 3, 0), "s43"), ((2, 0, 5, 0), "other"))),
            ):
                for indices, wrong in changes:
                    def edit(command, reply):
                        if command[0] == kind:
                            replace(reply["details"][1], indices, wrong)

                    with self.subTest(kind=kind, indices=indices, wrong=wrong), self.assertRaises(ValueError):
                        delivery.recover(RUN, Reads(state, 21160, edit), [], capacity=CAPACITY)

            reads, heights = Reads(state, 21160), []

            def timeout(commands):
                if commands == [("runner", ["RouteHistory", 19])]:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                delivery.recover(RUN, timeout, heights, capacity=CAPACITY)
            self.assertEqual(len(heights), 1)
            with self.assertRaisesRegex(ValueError, "capacity"):
                delivery.recover(RUN, Reads(state, 21160), [], capacity=23476)
