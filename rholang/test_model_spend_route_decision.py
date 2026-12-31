"""Lose the owner receipt and both client journals while the released report is the head."""
import base64
from copy import deepcopy
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_past, model_release_spend_worker as spend,
               model_spend_route as routed, model_spend_route_decision as decision)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_offer import OfferFixture, Reads as Original
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = decision.MODEL


def evidence(path, verdict, expected_late, grant, view, proof):
    """Keep the winning receipts, expected publication order and handler log outside recovery."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, fields):
        writer, (_, n), event, step, (repair, recipe, route), client, at = fields
        return kind, writer, str(n), event, step, atom(repair), recipe, route, client, str(at)

    def copy(late):
        if not late:
            return ("Empty",)
        writer, at, body = late
        return "Late", writer, str(at), atom(model_body.response_bytes(body).hex())

    saved, live, ((at, _, count, _, entry, observed, late, phase), _) = view
    _, (_, _, report, lost), _, ((outcome,), (source, used, cap, key, _)) = entry
    owner, closed, (action, (_, n), event, step, repair, first, writer, role) = verdict
    _, _, original, ask, (version, _), winner, _, body = path.answer
    author, when, (kind,) = proof["report"]
    row = path.row
    facts = [
        reservation(path.receipt["kind"], path.receipt["details"]),
        reservation("Saved", saved), reservation("Live", live),
        ("Prepared", path.request["request_id"], path.route, atom(path.request["payload"].hex())),
        ("Rebuilt", proof["status"], str(proof["number"]), proof["event"], *proof["key"], atom(proof["repair"]),
         proof["recipe"], proof["model_route"], proof["client"], str(proof["started"]), atom(proof["request_body"]),
         "Unknown" if proof["provider"] is None else "Known"),
        ("Counts", *map(str, path.counts)),
        ("Arrival", path.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
         str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
        ("Script", original, ask, winner, atom(version), atom(model_body.response_bytes(body).hex())),
        ("Superseded", atom(verdict), owner, str(closed), action, str(n), event, step, atom(repair), first, writer, role),
        ("Head", str(at), str(count), source, str(used), str(cap), *key, outcome, report, str(lost), atom(observed)),
        ("Report", str(proof["observed"]), str(proof["position"]), author, str(when), kind, atom(proof["decision"])),
        ("Schedule", *copy(expected_late)), ("Slot", *copy(late)), ("Copy", *copy(proof["late"])),
    ]
    base = (winner, path.route, "late40" if expected_late else "Empty")
    current = proof["successor"]
    if current is None:
        facts.extend([tuple(phase), ("Next", "None")])
        expected = ("Rest", *base)
    else:
        name, ref, (_, _, claim, _), (event, spent, limit, key, _) = phase
        facts.append((name, ref, *map(str, claim or ["Open"]), event, str(spent), str(limit), *key))
        following = ("Next", current["status"], str(current["number"]), current["step"])
        if grant:
            facts.append(reservation("ModelStarted", grant))
            following += (current["start"], current["client"], current["model_route"], str(current["started"]),
                          "Unknown" if current["provider"] is None else "Known")
            expected = ("Spent", *base, grant[0], grant[4][2])
        else:
            expected = ("Open", *base, "ask41")
        facts.append(following)
    yield facts, expected
    yield from broken_relay_evidence(facts)


class DecisionFixture(OfferFixture):
    model = decision.MODEL
    pages = Reads

    def peek(self, state, role="runner", at=21120):
        return issue(self.model, state, role, ["RouteDecision"], "peek", at)

    def release40(self, path, client, at):
        held, late = self.report_first(path, client)
        _, n, event, step, (repair, _), first, *_ = path.answer
        command = ["SupersedeModel", n, event, step, repair, first, "lost40", "owner"]
        before = late if at == 21034 else held
        kind, state, effect, verdict = issue(self.model, before, "owner", command, "decide40", 21101)
        self.assertEqual((kind, effect, model_flat.pack(verdict)),
                         ("Superseded", ["Quiet"], ["decide40", 21101, command]))
        if at == 21102:
            state = self.apply(state, client, path.answer, "late40", at, "LateAnswer")
        self.assertEqual(state[4][3], held[4][3])
        self.assertEqual(state[0][3], held[0][3])
        return state, model_flat.pack(verdict)

    def resume(self, released, at=21103):
        command = ["ResumeModel", *released[2][1:]]
        opened = self.apply(released, "agent", command, "ask41", at, "Ask")
        self.assertEqual(opened[4], released[4])
        return opened

    def win41(self, opened, who, at=21110):
        command = tagged(start(opened), routed.ROUTES[who])
        kind, won, effect, grant = issue(self.model, opened, who, command, "s41", at)
        self.assertEqual((kind, effect, won[4][0], won[4][3]), (
            "ModelStarted", ["Quiet"], 17, [command[2], 2, 2, ["ask41", "s41"], []]))
        self.assertEqual(won[5]["routes"][17], opened[5]["routes"][17])
        self.assertEqual(model_flat.pack(grant), ["s41", *command[1:], who, at])
        return won, model_flat.pack(grant)

    def report41(self, won, grant, at):
        first, n, event, step, version, client, _ = grant
        report = ["ReportModel", n, event, step, version[:2], first, ["NoReply"]]
        second = self.apply(won, client, report, "lost41", at, "ModelReported")
        self.assertEqual(second[4][0], 18)
        self.assertEqual(won[0], second[0])
        return second


class DecisionTests(DecisionFixture):
    def test_decision_and_original_route_survive_either_winner(self):
        cases = []
        for (_, client, _), path in self.paths.items():
            for at in (None, 21034, 21102):
                released, verdict = self.release40(path, client, at)
                late = ["late40", at, path.answer[-1]] if at else []
                opened = self.resume(released)
                for state, grant in ((released, None), (opened, None), self.win41(opened, A), self.win41(opened, B)):
                    reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=decision.recover, height=21120)
                    self.assertEqual(len(reads.commands), 17)
                    self.assertEqual(reads.commands[0], ["RouteDecision"])
                    saved, live, (release, latest) = reads.views[0]
                    self.assertEqual((saved, live), (path.receipt["details"], grant or saved))
                    # Independently discover the report, then read it at the same height as the joint peek.
                    separate, _ = spend.discover(RUN, Reads(state, 21119), [])
                    self.assertEqual(release, separate)
                    self.assertEqual(latest[1][0], 15)
                    self.assertEqual((proof["observed"], proof["status"], proof["position"], proof["number"]),
                                     (21120, "Released", 17, 40))
                    self.assertEqual((proof["model_route"], proof["client"], proof["context"], proof["request_body"]),
                                     (path.route, client, path.warm, path.request["payload"].hex()))
                    self.assertEqual((proof["report"], proof["late"], proof["decision"]),
                                     (["lost40", 21033, ["NoReply"]], late, verdict))
                    self.assertEqual((proof["spent"], proof["cap"], proof["provider"]), (1, 2, None))
                    following = None
                    if state is opened:
                        following = dict(status="Open", number=41, step="ask41")
                    if grant:
                        following = dict(status="Unreported", number=41, step="ask41", start=grant[0],
                                         client=grant[5], model_route=grant[4][2], started=21110, provider=None)
                        self.apply(state, client, path.command, "repeat40", 21140, "Ignored")
                    self.assertEqual(proof["successor"], following)
                    self.assertTrue({"command", "offer", "relay", "value", "delivery"}.isdisjoint(proof))
                    cases.extend(evidence(path, verdict, late, grant, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_decision.mm2", cases)
            # Each schedule changes or drops 102, 111 or 128 premises and fields.
            # Each nonempty late field adds nine controls across the three copies.
            self.assertEqual(counts, dict(Rest=24, Open=24, Spent=48, withheld=11832))

    def test_replacement_during_any_later_read_cannot_rewrite_the_first(self):
        for (mode, client, style), path in self.paths.items():
            if style:
                continue
            released, _ = self.release40(path, client, None)
            opened = self.resume(released)
            original = decision.recover(RUN, Reads(opened, 21120), [], capacity=CAPACITY)
            peer = B if client == A else A
            for gap in range(1, 17):
                reads, heights = Reads(opened, 21120), []

                def advance(commands):
                    if len(reads.commands) == gap:
                        at = heights[-1][2] + 1
                        won, _ = self.win41(opened, peer, at)
                        reads.state = self.apply(won, client, path.answer, "late40", at + 1, "LateAnswer")
                        reads.height += 2
                    return reads(commands)

                with self.subTest(mode=mode, client=client, gap=gap):
                    self.assertEqual(decision.recover(RUN, advance, heights, capacity=CAPACITY), original)
                    self.assertEqual(heights[gap][2], 21122 + gap)
                    self.assertEqual((original["late"], original["successor"]["status"]), ([], "Open"))
                    saved, live, (now, _) = model_flat.pack(self.peek(reads.state, at=21140)[3][1])
                    self.assertEqual((saved[0], live[0], now[6][:2]), ("s40", "s41", ["late40", 21121 + gap]))

    def test_second_report_in_any_gap_preserves_the_first_observation(self):
        for (mode, client, style), path in self.paths.items():
            if style:
                continue
            released, _ = self.release40(path, client, None)
            won, grant = self.win41(self.resume(released), B if client == A else A)
            expected = decision.recover(RUN, Reads(won, 21120), [], capacity=CAPACITY)
            self.assertEqual(expected["successor"]["status"], "Unreported")
            for gap in range(1, 17):
                reads = Reads(won, 21120)

                def advance(commands):
                    if len(reads.commands) == gap:
                        reads.state = self.report41(won, grant, 21120 + gap)
                        reads.height += 1
                    return reads(commands)

                with self.subTest(mode=mode, client=client, gap=gap):
                    self.assertEqual(decision.recover(RUN, advance, [], capacity=CAPACITY), expected)
                    self.assertEqual(reads.views[0][2][1][2], 17)
                    self.assertEqual([item[2] for item in reads.views[1]], [18, 18] if gap == 1 else [17, 17])
                    self.assertEqual(self.peek(reads.state, at=21140)[3], ["peek", []])

    def test_a_new_count_is_local_to_the_later_pair_and_cannot_go_backwards(self):
        released, _ = self.release40(self.paths["Buffer", B, 1], B, 21034)
        won, _ = self.win41(self.resume(released), A)
        for first, older, earlier in ((18, 17, 17), (17, 18, 17), (17, 17, 18),
                                      (17, 16, 16), (17, 19, 19), (17, 18, 18)):
            def edit(command, reply):
                view = reply["details"][1]
                if command == ["RouteDecision"]:
                    view[2][1][2] = first
                if command[0] == "SpendPrior":
                    view[0][2], view[1][2] = older, earlier

            reads = Reads(won, 21120, edit)
            with self.subTest(counts=(first, older, earlier)), self.assertRaises(ValueError):
                decision.recover(RUN, reads, [], capacity=CAPACITY)
            if older == earlier == 18:
                # The next archive lookup correctly reports 17. Reject that regression.
                self.assertEqual(reads.commands[-1][0], "RepairPage")

    def test_no_report_or_release_for_this_head_gives_no_evidence(self):
        path = self.paths["Event", A, 0]
        held, late = self.report_first(path, A)
        released, _ = self.release40(path, A, 21102)
        opened = self.resume(released)
        won, grant = self.win41(opened, B)
        second = self.report41(won, grant, 21111)
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(self.peek(won, role), ("Ignored", won, ["Quiet"], []))
        for state in (self.opened["Event"], path.won, path.noted, held, late, second):
            self.assertEqual(self.peek(state)[3], ["peek", []])
            with self.assertRaisesRegex(ValueError, "missing RouteDecision"):
                decision.recover(RUN, Reads(state, 21120), [], capacity=CAPACITY)
        self.assertEqual(self.peek(released, at=21100)[3], ["peek", []])
        self.assertEqual(self.peek(opened, at=21102)[3], ["peek", []])
        self.assertEqual(self.peek(won, at=21109)[3], ["peek", []])
        self.apply(second, "agent", ["ResumeModel", *released[2][1:]], "again", 21112, "Ignored")
        self.apply(second, A, path.command, "retry", 21113, "Ignored")

    def test_restart_at_18_finds_the_decision_but_only_the_second_route(self):
        for (mode, client, style), path in self.paths.items():
            for at in (None, 21034, 21102):
                released, verdict = self.release40(path, client, at)
                opened = self.resume(released)
                late = ["late40", at, path.answer[-1]] if at else []
                for who in (A, B):
                    with self.subTest(mode=mode, client=client, style=style, late=at, winner=who):
                        won, grant = self.win41(opened, who)
                        second = self.report41(won, grant, 21121)
                        read = model_past.verified_reader(Reads(second, 21122), [])

                        # Derive the target from the head before consulting either winning receipt.
                        history, _ = read(["ModelHistory", []])
                        observed, key, count, previous, entry = history["details"][1]
                        target = [count - 1, *previous]
                        prior, _ = read(["ReleaseHistory", target])
                        release = prior["details"][1]
                        route, _ = read(["SpendRoute"])
                        live, (linked, _) = route["details"][1]
                        self.assertEqual((observed, key, count, target), (21122, [], 18, [17, "ask40", "s40"]))
                        self.assertEqual(release[1:3], [target, count])
                        self.assertEqual(release[5:7], [verdict, late])
                        self.assertEqual(linked[1:], release[1:])
                        step, (_, (assignment, _, _), writer, when), _, (outcome, debit) = entry
                        self.assertEqual(release[7], ["Reported", step, assignment, debit, writer, when, []])
                        self.assertEqual((outcome, writer, when), (["NoReply"], "lost41", 21121))
                        self.assertEqual(debit, [grant[2], 2, 2, [grant[3], grant[0]], []])
                        self.assertEqual(live, grant)
                        for signal in (["RouteDecision"], ["RouteHold"], ["RouteHistory", target[0]]):
                            reply, _ = read(signal)
                            self.assertEqual(reply["details"][1], [])
                        # Only the fixture can inspect both private reservations here.
                        for position, receipt in ((17, path.receipt["details"]), (18, grant)):
                            self.assertEqual(model_flat.pack(second[5]["routes"][position]), receipt)

    def test_missing_private_evidence_suspends_only_after_selection(self):
        released, _ = self.release40(self.paths["Buffer", B, 1], B, None)
        won, _ = self.win41(self.resume(released), A)
        note = won[5][16][2][4][6]
        winner = won[5]["sends"][16][1][1]
        for table, key in (((5,), 17), ((5, "routes"), 17), ((5,), 16), ((5,), 15),
                           ((5, "sends"), 16), ((5, "sends"), 15), ((8,), (note, winner))):
            changed = deepcopy(won)
            records = changed
            for index in table:
                records = records[index]
            del records[key]
            with self.subTest(table=table, key=key):
                self.assertIsNone(self.peek(changed))
                changed[4][2]["Route"] = changed[5]["routes"][16]
                self.assertIsNone(self.peek(changed))
                del changed[4][2]["s40"]
                self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_the_snapshot_checks_both_routes_and_the_exact_owner_target(self):
        released, _ = self.release40(self.paths["Event", A, 0], A, 21034)
        opened = self.resume(released)
        won, _ = self.win41(opened, B)
        for state in (released, opened, won):
            for indices, wrong in (
                ((3, state[1][2][0], 2), "Rollback"), ((3, state[1][2][0], 3, 1), "another"),
                ((4, 0), 3), ((4, 1, 0), "another"), ((4, 2, "s40", 1, 2, 6), "lost37"),
                ((4, 2, "s40", 1, 1), 21032), ((4, 2, "s40", 3, 0), B),
                ((4, 2, "Route"), state[5]["routes"][16]), ((4, 3, 1), 0),
                ((5, "routes", 17), won[4][2]["Route"]), ((5, "routes", 17, 6), 21031),
                ((5, "routes", 17, 4, 2), "West1"), ((5, 17, 1), state[5][15][0]),
                ((5, 17, 2, 1, 0, 2, 2), 21031), ((5, 17, 2, 1, 1), "another"),
            ):
                changed = deepcopy(state)
                changed[5] = deepcopy(state[5])
                replace(changed, indices, wrong)
                with self.subTest(phase=state[2][0], indices=indices):
                    self.assertEqual(self.peek(changed)[3], ["peek", []])
        for indices, wrong in (((4, 2, "Route"), released[4][2]["Route"]),
                               ((4, 2, "Route", 4, 2), "East1"), ((2, 4, 2), 21111)):
            changed = deepcopy(won)
            replace(changed, indices, wrong)
            self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_worker_rejects_changed_heights_grants_and_late_evidence(self):
        released, _ = self.release40(self.paths["Buffer", B, 1], B, 21102)
        opened = self.resume(released)
        won, _ = self.win41(opened, A)
        for indices, wrong in (
            ((0, 2), "event40"), ((0, 4, 2), "East1"), ((1, 4, 2), "West1"), ((1, 6), 21111),
            ((2, 0, 0), 21119), ((2, 0, 1, 0), 16), ((2, 0, 2), 18), ((2, 0, 3, 1), "another"),
            ((2, 0, 4, 3, 1, 1), True), ((2, 0, 5, 1), 21032), ((2, 0, 5, 2, 6), "lost37"),
            ((2, 0, 6, 0), "decide40"), ((2, 0, 6, 1), 21121), ((2, 0, 6, 2, 3), "s41"),
            ((2, 0, 7), ["Archived"]), ((2, 0, 7, 2, 1), 21101), ((2, 0, 7, 3, 1), 1),
            ((2, 1, 0), 21119), ((2, 1, 1, 0), 13), ((2, 1, 5, 0), "decide40"),
        ):
            def edit(command, reply):
                if command == ["RouteDecision"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                decision.recover(RUN, Reads(won, 21120, edit), [], capacity=CAPACITY)
        for state in (released, opened):
            def stale(command, reply):
                if command == ["RouteDecision"]:
                    reply["details"][1][1] = model_flat.pack(won[4][2]["Route"])

            with self.assertRaises(ValueError):
                decision.recover(RUN, Reads(state, 21120, stale), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            decision.recover(RUN, Reads(won, 21120), [], capacity=1)

    def test_consistent_edits_still_need_the_independent_verdicts_and_bytes(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            released, verdict = self.release40(path, client, 21102)
            won, grant = self.win41(self.resume(released), B if client == A else A)
            expected = ["late40", 21102, path.answer[-1]]
            for change in ("owner", "start", "body"):
                changed = deepcopy(won)
                records = changed[4][2]
                if change == "owner":
                    records["s40"][1][0] = "different"
                elif change == "start":
                    changed[2][4][2] = records["Route"][6] = 21111
                else:
                    records["s40"][2][2] = model_body.reports("s40")[1 - style]
                reads = Reads(changed, 21120)
                proof = decision.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(proof["request_body"], path.request["payload"].hex())
                facts, _ = next(evidence(path, verdict, expected, grant, reads.views[0], proof))
                cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_decision.mm2", cases)
            self.assertEqual(counts, dict(withheld=24))

    def test_one_shared_lookup_and_the_two_route_checks_in_the_emitted_reader(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        self.assertEqual(self.source.count("withPrior!("), 3)
        for anchor, old, new in (
            ('["RouteDecision"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteDecision"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteDecision"]]', 'index, height, *result', 'index, 0, *result'),
            ('["RouteDecision"]]', '*actual.toString(), record', '*actual.toString(), []'),
            ("contract withPrior(", 'position - 1, step, start', 'position, step, start'),
            ("contract withPrior(", 'key == [step, start]', 'true'),
            ("contract spendPrior(", 'index, release, height', 'index, target, height'),
            ("contract routeFresh(", '["Archived" ...answer]', '_'),
            ("contract routeFresh(", 'view.nth(2)', 'view.nth(1)'),
            ("contract checkedRelease(", 'attempt == [[], base, wait]', 'true'),
            ("contract checkedRelease(", 'origin == base and step != old', 'step != old'),
            ("contract routeDecision(", 'records.contains(start)', 'true'),
            ("contract routeDecision(", 'selected!([count])', 'selected!([1])'),
            ("contract routeDecision(", '[count, step, start]', '[count, start, step]'),
            ("contract routeDecision(", 'height, journal, *checked', 'height, [], *checked'),
            ("contract routeDecision(", 'index, release, height', 'index, [], height'),
            ("contract routeDecision(", '@saved <<-', '@saved <-'),
            ("contract routeDecision(", 'recipe, route], client, called', 'recipe, current], client, called'),
            ("contract routeDecision(", 'records.get("Route") == saved', 'true'),
            ("contract routeDecision(", 'winner != start', 'true'),
            ("contract routeDecision(", 'encoding, current], who, at', 'encoding, route], who, at'),
            ("contract routeDecision(", 'saved, records.get("Route"), result])', 'saved, saved, result])'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
