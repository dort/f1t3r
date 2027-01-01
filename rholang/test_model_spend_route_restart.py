"""A runner starting at 18 has no receipt, lookup key, local history or handler log."""
import base64
from contextlib import closing
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_allowance, model_body, model_encoding_worker, model_flat,
               model_fresh_outcome, model_past, model_release_refusal,
               model_spend_route_restart as restart, query_start_worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_decision import DecisionFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = restart.MODEL


def evidence(path, other, verdict, reports, schedule, view, proof):
    """Compare each report with the actual winners and the independent in-memory exchanges."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, fields):
        start, (_, n), event, step, (repair, recipe, route), client, at = fields
        return kind, str(n), event, step, start, atom(repair), recipe, route, client, str(at)

    def copy(kind, n, late):
        if not late:
            return kind, n, "Empty"
        writer, at, body = late
        return kind, n, "Late", writer, str(at), atom(model_body.response_bytes(body).hex())

    original, current, ((height, pin, head, _, entry, observed, late, phase), _) = view
    _, (_, _, reporter40, lost40), _, (_, debit) = entry
    kind, ask, (_, _, (_, start, _), _), spent, reporter41, lost41, following = phase
    owner, closed, (action, (_, n), event, step, version, first, report, role) = verdict
    before, after = proof["first"], proof["second"]
    facts = [
        ("Superseded", atom(verdict), owner, str(closed), action, str(n), event, step, atom(version), first, report, role),
        ("Snapshot", str(height), str(head), *map(str, pin), atom(observed), kind, ask, start),
        ("Release", str(before["observed"]), str(before["position"]), before["status"], atom(before["decision"])),
        ("Hold", str(after["observed"]), str(after["position"]), after["status"], after["report"][0]),
    ]
    for number, sent, saved, budget, author, stamp, slot, item in (
            ("40", path, original, debit, reporter40, lost40, late, before),
            ("41", other, current, spent, reporter41, lost41, following, after)):
        source, used, cap, key, _ = budget
        ref, when, client, winner, question, (outcome,) = reports[number]
        reporter, reported, (status,) = item["report"]
        row = sent.row
        facts.extend([
            reservation(sent.receipt["kind"], sent.receipt["details"]), reservation("Reserved", saved),
            ("ModelReported", ref, str(when), client, winner, question, outcome),
            ("Debit", number, source, *key, str(used), str(cap), author, str(stamp)),
            ("Rebuilt", str(item["number"]), item["event"], *item["key"], atom(item["repair"]), item["recipe"],
             item["model_route"], item["client"], str(item["started"]), str(item["spent"]), str(item["cap"]),
             reporter, str(reported), status, atom(item["request_body"]), "Unknown" if item["provider"] is None else "Known"),
            ("Prepared", number, sent.request["request_id"], sent.route, atom(sent.request["payload"].hex()),
             atom(sent.body.hex())),
            ("Arrival", sent.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
             str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
            copy("Schedule", number, schedule[number]), copy("Slot", number, slot), copy("Copy", number, item["late"]),
        ])
    expected = ["Held"]
    for number, sent in (("40", path), ("41", other)):
        expected.extend([sent.receipt["details"][0], sent.route, schedule[number][0] if schedule[number] else "Empty"])
    yield facts, tuple(expected)
    yield from broken_relay_evidence(facts)
    # Even agreement across both reports and both logs cannot exchange the signer routes.
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in fact) for fact in facts], None


class RestartFixture(DecisionFixture):
    model = restart.MODEL
    pages = Reads

    def setUp(self):
        self.reports = {}

    def apply(self, state, role, command, writer, at, expected):
        if expected != "ModelReported":
            return super().apply(state, role, command, writer, at, expected)
        kind, after, effect, details = issue(self.model, state, role, command, writer, at)
        self.assertEqual((kind, effect, details),
                         (expected, ["Quiet"], [writer, at, role, command[5], command[3], ["NoReply"]]))
        self.reports[str(command[1][1])] = details
        return after

    def peek(self, state, role="runner", at=21123):
        return issue(self.model, state, role, ["RouteRestart"], "peek", at)

    def warm41(self, path, won, grant, style):
        """Before reporting, reconstruct from the winning client's confirmation and the original Pause rows."""
        start, number, event, step, version, who, called = grant
        fields, _, wait = self.observe(won, who, "confirm41", 21111)["receipt"]["details"][2]
        self.assertEqual((fields[2], fields[3], wait[1], wait[2][2]),
                         ([who, start, called], version[1], number, ["Question", event, step]))
        warm = [*wait[2][:3], path.warm[3]]
        request = model_encoding_worker.reconstruct(RUN, linked([*wait[:2], warm]), fields[:3], fields[3])
        answer = ["AnswerModel", number, event, step, version[:2], start,
                  ["Wants", "open_tasks"], model_body.reports(start)[style]]
        return SimpleNamespace(request=request, answer=answer, body=model_body.response_bytes(answer[-1]),
                               receipt=dict(kind="ModelStarted", details=grant), route=version[2], warm=warm)

    def exchange41(self, other):
        handler = helpers.provider_handler(CHECKOUT)
        with TemporaryDirectory() as root, closing(helpers.send_request(**other.request)) as wire:
            log = Path(root) / other.route
            self.assertEqual(helpers.finish_exchange(handler, log, wire, other.body), (200, other.body))
            other.row, = helpers.read(log)
            self.assertTrue(query_start_worker.matches_bytes([other.row], other.request, other.body, status=200))
        self.assertEqual(handler.served, 1)

    def check_attempt(self, item, number, sent, status, late):
        report, lost, signer, start, step, outcome = self.reports[number]
        self.assertEqual(item["context"], sent.warm)
        self.assertEqual(item["request_body"], sent.request["payload"].hex())
        self.assertEqual((item["key"], item["client"], item["model_route"]), ([step, start], signer, sent.route))
        self.assertEqual((item["report"], item["late"]), ([report, lost, outcome], late))
        self.assertEqual((item["observed"], item["status"], item["provider"]), (21123, status, None))
        self.assertTrue({"command", "offer", "relay", "value", "delivery"}.isdisjoint(item))


class RestartTests(RestartFixture):
    def test_both_reservations_and_reports_survive_a_restart_at_18(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            for at in (None, 21034, 21102):
                released, verdict = self.release40(path, client, at)
                opened = self.resume(released)
                for who in (A, B):
                    won, grant = self.win41(opened, who)
                    other = self.warm41(path, won, grant, 1 - style)
                    # Lose the POST before the handler. The same report after a logged
                    # arrival must not let the worker distinguish those two outcomes.
                    with closing(helpers.send_request(**other.request)):
                        pass
                    absent = self.report41(won, grant, 21121)
                    unseen = restart.recover(RUN, Reads(absent, 21123), [], capacity=CAPACITY)
                    self.exchange41(other)
                    held = self.report41(won, grant, 21121)
                    self.assertEqual(absent, held)
                    answered = self.apply(held, who, other.answer, "late41", 21122, "LateAnswer")
                    for state in (held, answered):
                        schedule = {"40": ["late40", at, path.answer[-1]] if at else [],
                                    "41": ["late41", 21122, other.answer[-1]] if state is answered else []}
                        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=restart.recover, height=21123)
                        if state is held:
                            self.assertEqual(proof, unseen)
                        self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteRestart"]))
                        original, current, (release, prior) = reads.views[0]
                        self.assertEqual((original, current), (path.receipt["details"], grant))
                        self.assertEqual((release[2], prior[2], release[5]), (18, 18, verdict))
                        # Independently derive the link from the second report, without the saved keys.
                        read = model_past.verified_reader(Reads(state, 21122), [])
                        history = read(["ModelHistory", []])[0]["details"][1]
                        pin = [history[2] - 1, *history[3]]
                        self.assertEqual(read(["ReleaseHistory", pin])[0]["details"][1], release)
                        self.assertEqual(proof["first"]["decision"], verdict)
                        self.check_attempt(proof["first"], "40", path, "Released", schedule["40"])
                        self.check_attempt(proof["second"], "41", other, "Held", schedule["41"])
                        self.assertEqual(state[0], won[0])
                        self.assertEqual(state[4][3], [grant[2], 2, 2, [grant[3], grant[0]], []])
                        self.apply(state, client, path.command, "repeat40", 21142, "Ignored")
                        self.apply(state, who, ["StartModel", *grant[1:5]], "repeat41", 21143, "Ignored")
                        cases.extend(evidence(path, other, verdict, self.reports, schedule, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_restart.mm2", cases)
            # 180 single changes per case, nine more per late answer and one route swap.
            self.assertEqual(counts, dict(Held=96, withheld=96 * 181 + (64 + 48) * 9))

    def test_late_writes_in_either_order_during_the_walk_are_visible_only_on_restart(self):
        for (mode, client, style), path in self.paths.items():
            if style:
                continue
            released, _ = self.release40(path, client, None)
            who = B if client == A else A
            won, grant = self.win41(self.resume(released), who)
            other = self.warm41(path, won, grant, 1)
            self.exchange41(other)
            held = self.report41(won, grant, 21121)
            expected = restart.recover(RUN, Reads(held, 21122), [], capacity=CAPACITY)
            self.assertEqual([item["late"] for item in expected.values()], [[], []])
            actions = [(client, path.answer, "late40"), (who, other.answer, "late41")]
            for order in (actions, actions[::-1]):
                for gap in range(1, 17):
                    reads, heights = Reads(held, 21122), []

                    def advance(commands):
                        if len(reads.commands) == gap:
                            for i, (actor, command, writer) in enumerate(order, 1):
                                reads.state = self.apply(reads.state, actor, command, writer, heights[-1][2] + i,
                                                         "LateAnswer")
                            reads.height += 2
                        return reads(commands)

                    with self.subTest(mode=mode, client=client, first=order[0][2], gap=gap):
                        self.assertEqual(restart.recover(RUN, advance, heights, capacity=CAPACITY), expected)
                        self.assertEqual(heights[gap][2], heights[gap - 1][2] + 3)
                        self.assertEqual(reads.state[0], held[0])
                        self.assertEqual(reads.state[4][3], held[4][3])
                        current = model_flat.pack(self.peek(reads.state, at=21142)[3][1])[2][0]
                        for i, (_, command, writer) in enumerate(order, 1):
                            observed = current[6] if writer == "late40" else current[7][6]
                            self.assertEqual(observed, [writer, heights[gap - 1][2] + i, command[-1]])

    def test_snapshot_selects_only_two_linked_reports_and_their_own_routes(self):
        path = self.paths["Buffer", B, 1]
        released, _ = self.release40(path, B, 21034)
        opened = self.resume(released)
        won, grant = self.win41(opened, B)
        held = self.report41(won, grant, 21121)
        for role in ("agent", "owner", "helper", A, B):
            self.assertEqual(self.peek(held, role), ("Ignored", held, ["Quiet"], []))
        for state in (path.won, path.noted, *self.report_first(path, B), released, opened, won):
            self.assertEqual(self.peek(state)[3], ["peek", []])
        self.assertEqual(self.peek(held, at=21120)[3], ["peek", []])
        for indices, wrong in (
            ((3, held[1][2][0], 3, 1), "another"), ((4, 2, "s40", 1, 2, 6), "lost41"),
            ((4, 2, "Route"), held[5]["routes"][17]), ((4, 1, 0), "ask40"), ((4, 3, 1), 1),
            ((5, "routes", 17), held[5]["routes"][18]), ((5, "routes", 18), held[5]["routes"][17]),
            ((5, "routes", 17, 4, 2), "East1"), ((5, "routes", 18, 4, 2), "East1"),
            ((5, "routes", 17, 6), 21031), ((5, "routes", 18, 6), 21111),
            ((5, 18, 1), held[5][17][1]), ((5, 18, 2, 2), "lost40"), ((5, 18, 3, 1, 1), 1),
            ((2, 4), "lost40"), ((2, 5), 21122), ((4, 2, "Send"), ["helper", "impossible", 21122]),
        ):
            changed = deepcopy(held)
            changed[5] = deepcopy(held[5])
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_a_routed_report_requires_an_explicit_empty_send_at_the_head(self):
        released, _ = self.release40(self.paths["Event", A, 0], A, None)
        held = self.report41(*self.win41(self.resume(released), B), 21121)
        index, slots = held[4:6]
        step = index[1][0]
        self.assertEqual(index[2]["Send"], [])
        self.assertTrue(model_release_refusal.read_release(held[:8], RUN, "NoReply", 21123))
        # Simulate a damaged index. The preceding slot must still use its
        # sealed Send, and no Step entry can stand in for the missing field.
        damaged = deepcopy(held)
        index = damaged[4]
        del index[2]["Send"]
        index[2][step] = []
        self.assertIsNone(model_allowance.lookup(index, slots, [])[1][2])
        self.assertFalse(model_fresh_outcome.matches_hold(damaged, step))
        self.assertEqual(model_release_refusal.read_release(damaged[:8], RUN, "NoReply", 21123), [])
        self.assertEqual(self.peek(damaged)[3], ["peek", []])
        del damaged[5]["sends"][17]
        self.assertIsNone(self.peek(damaged))

    def test_suspension_on_a_missing_record_is_not_an_empty_reply(self):
        released, _ = self.release40(self.paths["Event", A, 0], A, None)
        held = self.report41(*self.win41(self.resume(released), B), 21121)
        for table, position in ((None, 18), (None, 17), ("routes", 17), ("routes", 18),
                                (None, 16), (None, 15), ("sends", 17), ("sends", 16), ("sends", 15)):
            changed = deepcopy(held)
            slots = changed[5]
            del (slots if table is None else slots[table])[position]
            with self.subTest(table=table, position=position):
                self.assertIsNone(self.peek(changed))
                changed[4][2]["Route"] = held[5]["routes"][17]
                self.assertIsNone(self.peek(changed))
                del changed[4][2]["Route"]
                self.assertEqual(self.peek(changed)[3], ["peek", []])
        with self.assertRaises(ValueError):
            restart.recover(RUN, lambda _: [], [], capacity=CAPACITY)

    def test_worker_checks_the_report_order_writers_late_bytes_and_count_on_both_reads(self):
        path = self.paths["Buffer", B, 0]
        released, _ = self.release40(path, B, 21102)
        won, grant = self.win41(self.resume(released), A)
        other = self.warm41(path, won, grant, 1)
        held = self.report41(won, grant, 21121)
        state = self.apply(held, A, other.answer, "late41", 21122, "LateAnswer")
        for indices, wrong in (
            ((0, 4, 2), "East1"), ((1, 4, 2), "West1"), ((1, 0), "s40"), ((1, 6), 21111),
            ((2, 0, 0), 21122), ((2, 0, 1, 0), 16), ((2, 0, 2), 17), ((2, 1, 2), 17),
            ((2, 0, 5, 2, 6), "lost41"), ((2, 0, 6, 2), other.answer[-1]),
            ((2, 0, 7, 0), "Noted"), ((2, 0, 7, 2, 1), 21104), ((2, 0, 7, 2, 2), []),
            ((2, 0, 7, 3, 1), True), ((2, 0, 7, 4), "lost40"), ((2, 0, 7, 5), 21109),
            ((2, 0, 7, 6, 0), "late40"), ((2, 0, 7, 6, 1), 21124), ((2, 0, 7, 6, 2), path.answer[-1]),
        ):
            def edit(command, reply):
                if command == ["RouteRestart"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                restart.recover(RUN, Reads(state, 21123, edit), [], capacity=CAPACITY)
        for counts in ((17, 17), (17, 18), (18, 17), (19, 19)):
            def stale(command, reply):
                if command[0] == "SpendPrior":
                    release, pair = reply["details"][1]
                    release[2], pair[2] = counts

            with self.subTest(counts=counts), self.assertRaises(ValueError):
                restart.recover(RUN, Reads(state, 21123, stale), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            restart.recover(RUN, Reads(state, 21123), [], capacity=len(path.request["payload"]))

    def test_consistent_substitutions_need_the_original_verdicts_and_logs(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            released, verdict = self.release40(path, client, 21102)
            won, grant = self.win41(self.resume(released), client)
            other = self.warm41(path, won, grant, 1 - style)
            self.exchange41(other)
            held = self.report41(won, grant, 21121)
            state = self.apply(held, client, other.answer, "late41", 21122, "LateAnswer")
            schedule = {"40": ["late40", 21102, path.answer[-1]], "41": ["late41", 21122, other.answer[-1]]}
            for change in ("first", "second", "decision", "report", "body40", "body41"):
                changed = deepcopy(state)
                job, records, slots = changed[2], changed[4][2], changed[5]
                if change == "first":
                    slots["routes"][17][6] = slots[17][2][1][0][2][2] = 21031
                elif change == "second":
                    slots["routes"][18][6] = slots[18][2][1][0][2][2] = records["Route"][6] = 21111
                elif change == "decision":
                    records["s40"][1][0] = "another"
                elif change == "report":
                    job[4] = slots[18][2][2] = "another"
                elif change == "body40":
                    records["s40"][2][2] = model_body.reports("s40")[1 - style]
                else:
                    job[-1][2] = model_body.reports("s41")[style]
                reads = Reads(changed, 21123)
                proof = restart.recover(RUN, reads, [], capacity=CAPACITY)
                facts, _ = next(evidence(path, other, verdict, self.reports, schedule, reads.views[0], proof))
                cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_restart.mm2", cases)
            self.assertEqual(counts, dict(withheld=48))

    def test_rendered_joint_peek_binds_each_position_and_waits_for_all_three_results(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteRestart"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteRestart"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteRestart"]]', '"NoReply", height, *result', '"NoReply", 0, *result'),
            ('["RouteRestart"]]', '*actual.toString(), record', '*actual.toString(), []'),
            ("contract readRelease(", 'budget == [input, 2, 2, key, []]', 'true'),
            ("contract priorRelease(", 'count - 1, old, first', 'count, old, first'),
            ("contract checkedReport(", 'attempt == [[], base,', 'attempt == [[], store,'),
            ("contract reportedAgain(", 'link == previous', 'true'),
            ("contract reportRoute(", '@saved <<-', '@saved <-'),
            ("contract reportRoute(", 'client == "clientB"', 'client == "clientA"'),
            ("contract reportRoute(", 'recipe, route], client, at', 'recipe, route], client, 0'),
            ("contract routeRestart(", 'count > 4', 'count > 0'),
            ('["RouteRestart"]]', 'index, "NoReply"', 'index, "Noted"'),
            ('["RouteNote"]]', 'index, "Noted"', 'index, "NoReply"'),
            ('["RouteNote"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteNote"]]', '@index <<- archive', '@index <- archive'),
            ("contract routeRestart(", 'index, target, height', 'index, "Noted", height'),
            ("contract routeRestart(", 'kind == "Noted"', 'kind == "Reported"'),
            ("contract routeRestart(", 'rest.length() == 7', 'rest.length() == 4'),
            ("contract readRelease(", 'key == grant', 'true'),
            ("contract checkedRelease(", 'origin == base and chosen', 'true and chosen'),
            ("contract checkedRelease(", 'offer.nth(7), prediction]', 'offer.nth(7), []]'),
            ("contract afterDelivery(", 'not (sent < noted)', 'true'),
            ("contract checkedRelease(", 'not ((through - 4) < closed) and not (called < (through - 4))', 'true'),
            ("contract checkedRelease(", '["Question", offer.nth(2), step]', '["Question", offer.nth(2), old]'),
            ("contract readDelivery(", 'facts.nth(3) == ["Past", noted]', 'true'),
            ("contract readDelivery(", 'current == offer', 'true'),
            ("contract readDelivery(", 'current == offer and writer == winner', 'current == offer'),
            ("contract readDelivery(", 'phase!(["Started", winner])', 'phase!(["Started", writer])'),
            ("contract findConfirmation(", 'sent == offer and writer == winner', 'sent == offer'),
            ("contract routeRestart(", 'reportRoute!([position]', 'reportRoute!([count]'),
            ("contract routeRestart(", 'reportRoute!([count]', 'reportRoute!([position]'),
            ("contract routeRestart(", 'input, ask, store.nth(1), assignment', 'input, ask, store.nth(1), fields'),
            ("contract routeRestart(", 'index, release, height', 'index, [], height'),
            ("contract routeRestart(", 'current == records.get("Route")', 'true'),
            ("contract routeRestart(", 'original, current, result', 'current, original, result'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)

    def test_the_same_grant_at_18_cannot_turn_a_hold_into_an_offer_or_a_third_call(self):
        for (_, client, style), path in self.paths.items():
            released, _ = self.release40(path, client, None)
            opened = self.resume(released)
            for who in (A, B):
                won, grant = self.win41(opened, who)
                other = self.warm41(path, won, grant, style)
                self.exchange41(other)
                # Both branches write the same private reservation at 18.
                noted = self.apply(won, who, other.answer, "note41", 21121, "Note")
                held = self.report41(won, grant, 21121)
                late = self.apply(held, who, other.answer, "late41", 21122, "LateAnswer")
                self.assertEqual(noted[5]["routes"][18], late[5]["routes"][18])
                self.assertEqual(noted[4][3], late[4][3])
                self.assertEqual(self.peek(noted)[3], ["peek", []])
                self.assertEqual(noted[2][0], "Offered")
                self.assertNotEqual(noted[0][3], late[0][3])
                start, number, event, step, version, _, _ = grant
                close = ["SupersedeModel", number, event, step, version[0], start, "lost41", "owner"]
                for state in (held, late):
                    self.assertEqual(state[0], won[0])
                    self.assertEqual(self.peek(state)[3][1][2][0][7][0], "Reported")
                    self.apply(state, "helper", ["Start", model_flat.pack(noted[2][1])], "send41", 21124, "Ignored")
                    self.apply(state, "owner", close, "decide41", 21125, "Ignored")
                    self.apply(state, "agent", ["ResumeModel", event, step, start, "lost41", "decide41"],
                               "ask42", 21126, "Ignored")
                    self.apply(state, who, ["StartModel", ["Number", 42], event, "ask42", version],
                               "s42", 21132, "Ignored")
