"""Recover the first routed hold at 17 without treating a late answer as a Note."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_past,
               model_release_spend_worker as spend, model_spend_route_hold as hold)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_offer import OfferFixture, Reads as Original
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = hold.MODEL


def evidence(mode, path, late_recorded, view, proof):
    """Only the comparison sees the original verdict, report schedule and both handler counts."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, fields):
        writer, (_, n), event, step, (repair, recipe, route), who, at = fields
        return kind, writer, str(n), event, step, atom(repair), recipe, route, who, str(at)

    def copy(late):
        if not late:
            return ("Empty",)
        writer, at, body = late
        return "Late", writer, str(at), atom(model_body.response_bytes(body).hex())

    saved, height, count, (_, (_, (_, _, report, lost), _, ((kind,), debit))), late, _ = view
    source, spent, cap, key, _ = debit
    _, _, event, step, _, start, _, response = path.answer
    writer, at, (status,) = proof["report"]
    expected = ["late40", 21034, response] if late_recorded else []
    row = path.row
    facts = [
        ("Input", mode, "event40" if mode == "Event" else "input40"),
        reservation(path.receipt["kind"], path.receipt["details"]), reservation("Saved", saved),
        ("Prepared", path.request["request_id"], path.route, atom(path.request["payload"].hex())),
        ("Rebuilt", proof["status"], str(proof["number"]), proof["event"], *proof["key"], atom(proof["repair"]),
         proof["recipe"], proof["model_route"], proof["client"], str(proof["started"]), atom(proof["request_body"]),
         "Unknown" if proof["provider"] is None else "Known"),
        ("Counts", *map(str, path.counts)),
        ("Arrival", path.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
         str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
        ("Script", event, step, start, "lost40", "21033", atom(model_body.response_bytes(response).hex())),
        ("Head", str(height), str(count), source, str(spent), str(cap), *key, kind, report, str(lost)),
        ("Report", str(proof["observed"]), str(proof["position"]), writer, str(at), status),
        ("Schedule", "21100", *copy(expected)), ("Slot", *copy(late)), ("Copy", *copy(proof["late"])),
    ]
    yield facts, (("Late", path.route, start, "lost40", "late40") if late_recorded
                  else ("Held", path.route, start, "lost40"))
    yield from broken_relay_evidence(facts)


class HoldTests(OfferFixture):
    model = hold.MODEL
    pages = Reads

    def peek(self, state, role="runner", at=21100):
        return issue(self.model, state, role, ["RouteHold"], "peek", at)

    def release(self, path, state, at):
        _, n, event, step, (repair, _), start, *_ = path.answer
        command = ["SupersedeModel", n, event, step, repair, start, "lost40", "owner"]
        released = self.apply(state, "owner", command, "decide40", at, "Superseded")
        self.assertEqual(released[4][3], state[4][3])
        return released

    def test_report_and_late_copy_share_the_first_observation(self):
        cases = []
        for (mode, client, _), path in self.paths.items():
            held, late = self.report_first(path, client)
            self.assertEqual(held[0], path.won[0])
            self.assertEqual(late[0], held[0])
            self.assertNotEqual(late[0], path.noted[0])
            for state in (held, late):
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=hold.recover, height=21100)
                self.assertEqual(len(reads.commands), 17)
                self.assertEqual(reads.commands[:2], [["RouteHold"], ["SpendPrior", reads.views[0][5][1]]])
                self.assertEqual(reads.views[0][0], path.receipt["details"])
                self.assertEqual((proof["observed"], proof["status"], proof["position"], proof["number"]),
                                 (21100, "Held", 17, 40))
                self.assertEqual((proof["model_route"], proof["client"], proof["context"], proof["request_body"]),
                                 (path.route, client, path.warm, path.request["payload"].hex()))
                self.assertEqual((proof["spent"], proof["cap"], proof["provider"], proof["destination"]),
                                 (1, 2, None, "Unknown"))
                self.assertEqual(proof["report"], ["lost40", 21033, ["NoReply"]])
                self.assertEqual(proof["late"], ["late40", 21034, path.answer[-1]] if state is late else [])
                self.assertTrue({"command", "offer", "relay", "value", "delivery"}.isdisjoint(proof))
                for role in (A, B):
                    self.apply(state, role, path.command, "again", 21130, "Ignored")
                self.apply(state, "agent", ["Step"], "step", 21130, "Ignored")
                self.apply(state, "helper", ["Start", model_flat.pack(path.noted[2][1])], "stale", 21130, "Ignored")
                cases.extend(evidence(mode, path, state is late, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_hold.mm2", cases)
            # Each of the three late-answer facts adds three fields to the 80 basic controls.
            self.assertEqual(counts, dict(Held=8, Late=8, withheld=8 * (80 + 89)))

    def test_an_empty_late_field_does_not_distinguish_zero_arrivals_from_one(self):
        for mode, client in product(self.opened, (A, B)):
            path = self.paths[mode, client, 0]
            state = self.opened[mode]
            with closing(self.session(state, client, Reads(state, 21013))) as live:
                command = next(live)
                won, grant = self.win(state, client, command)
                route, request = live.send(grant)
                self.assertEqual((route, request), (path.route, path.request))
                # Discard the in-memory POST before handing it to either handler.
                with closing(helpers.send_request(**request)) as wire:
                    self.assertTrue(wire.sock.buffer.getvalue().endswith(request["payload"]))
            _, n, event, step, version = command
            report = ["ReportModel", n, event, step, version[:2], grant[0], ["NoReply"]]
            dropped = self.apply(won, client, report, "lost40", 21033, "ModelReported")
            served, _ = self.report_first(path, client)
            self.assertEqual(sum(path.counts), 1)
            self.assertEqual(dropped, served)
            self.assertEqual(self.peek(dropped), self.peek(served))

    def test_late_answer_during_the_walk_is_visible_only_to_a_fresh_read(self):
        for (_, client, _), path in self.paths.items():
            held, _ = self.report_first(path, client)
            reads = Reads(held, 21100)

            def advance(commands):
                if len(reads.commands) == 1:
                    reads.state = self.apply(held, client, path.answer, "late40", 21101, "LateAnswer")
                    reads.height += 1
                return reads(commands)

            first = hold.recover(RUN, advance, [], capacity=CAPACITY)
            later = hold.recover(RUN, reads, [], capacity=CAPACITY)
            self.assertEqual((first["observed"], first["late"]), (21100, []))
            self.assertEqual(later, dict(first, observed=21118, late=["late40", 21101, path.answer[-1]]))

    def test_release_between_separate_reads_loses_the_hold(self):
        for (_, client, _), path in self.paths.items():
            held, late = self.report_first(path, client)
            for first in (held, late):
                reads = Reads(first, 21100)
                read = model_past.verified_reader(reads, [])
                attempt, _ = read(["QueryAttempt"])
                job, _, position, _ = attempt["details"][2]
                _, event, step, start, report, lost, _ = job
                saved, at, count, slot, extra, latest = model_flat.pack(self.peek(first)[3][1])
                target = [count, step, start]
                self.assertEqual((at, count, saved[2:4], slot[1][1][2:]),
                                 (21100, position, [event, step], [report, lost]))
                self.assertEqual(extra, [] if first is held else ["late40", 21034, path.answer[-1]])
                # Compare separate readers on the very same state before letting the owner act.
                same, _ = model_past.verified_reader(Reads(first, at), [])(["ReleaseHistory", "Held", target])
                self.assertEqual(same["details"][1], ["Held", report, lost, extra, latest])
                reads.state = self.release(path, first, 21101)
                if first is held:
                    reads.state = self.apply(reads.state, client, path.answer, "late40", 21102, "LateAnswer")
                reads.height += 2
                claim, _ = read(["ModelClaim", step])
                self.assertEqual(claim["details"][1], ["Recorded", 21103, count, *slot])
                self.assertEqual(self.peek(reads.state, at=21104)[3], ["peek", []])
                history, _ = read(["ReleaseHistory", target])
                decision, updated, phase = history["details"][1][-3:]
                self.assertEqual((decision[:2], phase), (["decide40", 21101], ["Released"]))
                self.assertEqual(updated, ["late40", 21102 if first is held else 21034, path.answer[-1]])
                # Even without that saved target, two reads can still identify the decision.
                cold = Reads(reads.state, 21105)
                released, _ = spend.discover(RUN, cold, [])
                self.assertEqual(cold.commands, [["ModelHistory", []], ["ReleaseHistory", target]])
                self.assertEqual(released, [21106, target, count, *slot, decision, updated, phase])
                after = model_past.verified_reader(cold, [])
                for command in (["ReleaseHistory", "Held", target], ["RouteHistory", count], ["SpendRoute"]):
                    reply, _ = after(command)
                    self.assertEqual(reply["details"][1], [])

    def test_release_in_every_gap_preserves_the_observed_hold(self):
        for mode, client in product(self.opened, (A, B)):
            path = self.paths[mode, client, 0]
            held, late = self.report_first(path, client)
            for first in (held, late):
                expected = hold.recover(RUN, Reads(first, 21100), [], capacity=CAPACITY)
                for gap in range(1, 17):
                    reads = Reads(first, 21100)
                    heights = []

                    def advance(commands):
                        if len(reads.commands) == gap:
                            at = heights[-1][2] + 1
                            reads.state = self.release(path, first, at)
                            reads.height += 1
                            if first is held:
                                reads.state = self.apply(reads.state, client, path.answer, "late40", at + 1, "LateAnswer")
                                reads.height += 1
                        return reads(commands)

                    with self.subTest(mode=mode, client=client, gap=gap, late=first is late):
                        self.assertEqual(hold.recover(RUN, advance, heights, capacity=CAPACITY), expected)
                        self.assertEqual(heights[gap - 1][2], 21100 + gap - 1)
                        self.assertEqual(heights[gap][2], 21100 + gap + (2 if first is held else 1))
                        self.assertEqual(self.peek(reads.state, at=heights[-1][2] + 1)[3], ["peek", []])

    def test_live_report_private_route_and_adoption_have_to_agree(self):
        path = self.paths["Event", A, 0]
        held, late = self.report_first(path, A)
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(self.peek(held, role), ("Ignored", held, ["Quiet"], []))
        for state in (self.opened["Event"], path.won, path.noted, self.release(path, late, 21035)):
            self.assertEqual(self.peek(state)[3], ["peek", []])
            with self.assertRaisesRegex(ValueError, "missing RouteHold evidence"):
                hold.recover(RUN, Reads(state, 21100), [], capacity=CAPACITY)
        self.assertEqual(self.peek(held, at=21032)[3], ["peek", []])
        for indices, wrong in (
            ((0, 1), ["Rest"]), ((1, 1), "other"), ((2, 4), "another"), ((2, 7, 1), 21010),
            ((3, held[1][2][0], 2), "Rollback"), ((4, 1, 0), "other"), ((4, 2, "s40"), ["decided"]),
            ((4, 2, "Route", 6), 21031), ((4, 2, "Send"), ["helper", "stale", 21034]), ((4, 3, 1), 2),
            ((5, "routes", 17), held[5]["routes"][16]), ((5, "routes", 17, 4, 2), "West1"),
            ((5, 17, 2, 1, 1), "other"), ((5, 17, 2, 1, 0, 2, 2), 21031), ((5, 17, 2, 3), 21034),
            ((5, 17, 1), held[5][15][0]), ((5, 16, 1), held[5][14][0]),
        ):
            changed = deepcopy(held)
            changed[5] = deepcopy(held[5])
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_missing_records_suspend_only_the_selected_lookups(self):
        held, _ = self.report_first(self.paths["Buffer", B, 0], B)
        note = held[5][16][2][4][6]
        winner = held[5]["sends"][16][1][1]
        for table, key in (((5,), 17), ((5, "routes"), 17), ((5,), 16), ((5,), 15),
                           ((5, "sends"), 16), ((5, "sends"), 15), ((8,), (note, winner))):
            changed = deepcopy(held)
            records = changed
            for index in table:
                records = records[index]
            del records[key]
            with self.subTest(table=table, key=key):
                self.assertIsNone(self.peek(changed))
                # Both parallel reads must answer. The prior turn is read only on agreement.
                changed[0][1] = ["Rest"]
                if key == 17:
                    self.assertIsNone(self.peek(changed))
                else:
                    self.assertEqual(self.peek(changed)[3], ["peek", []])
                changed[4][2]["s40"] = ["decided"]
                self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_worker_rejects_wrong_writers_bytes_and_heights(self):
        _, late = self.report_first(self.paths["Buffer", B, 1], B)
        for indices, wrong in (
            ((0, 2), "event40"), ((0, 4, 2), "East1"), ((0, 6), 21031), ((1,), 21101), ((2,), 16),
            ((3, 0, 0), "other"), ((3, 1, 1, 1, 0, 1), True), ((3, 1, 1, 2), "ask40"),
            ((3, 1, 1, 3), 21029), ((3, 1, 3, 1, 1), True), ((3, 1, 2), ["helper", "send", 21040]),
            ((4, 0), "lost40"), ((4, 0), "peek-21101"), ((4, 1), 21032), ((4, 1), 21101),
            ((4, 2, 3), "other"), ((5, 0), 21099), ((5, 1, 0), 13), ((5, 5, 0), "lost40"),
        ):
            def edit(command, reply):
                if command == ["RouteHold"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices, wrong=wrong), self.assertRaises(ValueError):
                hold.recover(RUN, Reads(late, 21100, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            hold.recover(RUN, Reads(late, 21100), [], capacity=100)

    def test_a_valid_alternate_response_or_writer_requires_independent_evidence(self):
        cases = []
        for (mode, client, style), path in self.paths.items():
            _, late = self.report_first(path, client)
            for index, replacement in ((0, "another"), (2, model_body.reports("s40")[1 - style])):
                changed = deepcopy(late)
                changed[2][-1][index] = replacement
                reads = Reads(changed, 21100)
                proof = hold.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(proof["late"][index], replacement)
                self.assertEqual(proof["request_body"], path.request["payload"].hex())
                facts, _ = next(evidence(mode, path, True, reads.views[0], proof))
                cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_hold.mm2", cases),
                             dict(withheld=16))

    def test_emitted_peek_and_guard(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteHold"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteHold"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteHold"]]', 'index, height, *result', 'index, 0, *result'),
            ('["RouteHold"]]', '*actual.toString(), record', '*actual.toString(), []'),
            ("contract routeHold(", 'not (records.contains(start))', 'true'),
            ("contract routeHold(", 'selected!([count])', 'selected!([1])'),
            ("contract routeHold(", 'journal.nth(0)', 'journal.nth(1)'),
            ("contract routeHold(", '@saved <<-', '@saved <-'),
            ("contract routeHold(", 'saved == records.get("Route")', 'true'),
            ("contract routeHold(", '[client, start, called]', '[client, step, called]'),
            ("contract routeHold(", 'count - 1, old', 'count, old'),
            ("contract routeHold(", 'position == (count - 2)', 'true'),
            ("contract routeHold(", 'slot, late, latest', 'slot, [], latest'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
