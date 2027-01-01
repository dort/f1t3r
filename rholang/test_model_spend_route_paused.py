"""Compare a confirmed delivery and a mistaken confirmation through Pause and rollback."""
import base64
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, helpers, model_body, model_flat, model_spend_route_paused as paused
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_note import NoteFixture, Reads as Original
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = paused.MODEL


def evidence(path, other, report, verdict, scheduled, end, view, proof):
    """Only MM2 sees the actual writes, handler exchanges and complete destination log."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(tag, fields):
        start, (_, n), event, step, (repair, recipe, route), who, at = fields
        return tag, str(n), event, step, start, atom(repair), recipe, who, route, str(at)

    def copy(tag, late):
        if not late:
            return tag, "Empty"
        writer, at, body = late
        return tag, writer, str(at), atom(model_body.response_bytes(body).hex())

    (cursor, rows), original, history, (release, _) = view
    height, pin, count, _, entry, decision, late, (phase,) = release
    _, (_, _, writer, lost), _, ((outcome,), first_debit) = entry
    at, pos, head, current, (previous, slot) = history
    _, (_, _, _, _, offer, prediction, noted), delivery, (body, second_debit) = slot
    before, after = proof["first"], proof["second"]
    ref, when, who, start, step, (status,) = report
    op, (_, n), event, ask, version, won, author, role = verdict[2]
    revision, value, forecast, winner, client = other.note
    _, _, source, query, (_, m), repair, note, result = end.offer
    (rest,), (_, send, (kind, accepted, hold, owner)), (_, tool, answer), _, _ = rows
    facts = [
        ("ModelReported", ref, str(when), who, start, step, status),
        ("Superseded", atom(verdict), op, str(n), event, ask, atom(version), won, author, role),
        ("Report", str(height), str(count), *map(str, pin), writer, str(lost), outcome, atom(decision), phase),
        (before["status"], str(before["observed"]), str(before["position"]), before["report"][0],
         str(before["report"][1]), before["report"][2][0], atom(before["decision"])),
        copy("Scheduled", scheduled), copy("Saved", late), copy("Recovered", before["late"]),
        ("Note", "note41", "21121", atom(revision), atom(value), atom(forecast), winner, client),
        ("Slot", str(at), str(pos), str(head), *previous, atom(offer), offer[6], str(noted), atom(offer[7]),
         atom(prediction), atom(model_body.response_bytes(body).hex()), *map(str, delivery)),
        (after["status"], str(after["observed"]), str(after["position"]), after["note"], str(after["noted"]),
         atom(after["value"]), atom(after["prediction"]), str(after["client_response"]["status"]),
         atom(after["client_response"]["body"]), *map(str, after["delivery"]), after["destination"]),
        ("Started", atom(end.offer), source, query, str(m), atom(repair), note, atom(result), other.send, "21122"),
        ("Recorded", *end.recorded, atom(end.statement)),
        ("Pause", atom(end.page[0]), atom(end.page[1])),
        ("Sealed", atom(cursor), atom(rows), rest, send, kind, atom(accepted), atom(accepted[2]), accepted[3],
         hold, owner, tool, atom(answer)),
        ("Confirmation", atom(after["checkpoint"]), *after["delivery_status"]),
        ("Destination", str(len(end.log)), atom(end.log[0]) if end.log else "Empty"),
    ]
    for sent, saved, item, debit in ((path, original, before, first_debit), (other, current, after, second_debit)):
        row = sent.row
        input_id, spent, cap, key, _ = debit
        facts.extend([
            reservation("Won", sent.receipt["details"]), reservation("Reserved", saved),
            ("Rebuilt", str(item["number"]), item["event"], *item["key"], atom(item["repair"]), item["recipe"],
             item["client"], item["model_route"], str(item["started"]), str(item["spent"]), str(item["cap"]),
             atom(item["request_body"]), "Unknown" if item["provider"] is None else "Known"),
            ("Debit", input_id, str(spent), str(cap), *key),
            ("Prepared", str(sent.answer[1][1]), sent.request["request_id"], sent.route,
             atom(sent.request["payload"].hex()), atom(sent.body.hex())),
            ("Handler", sent.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
             str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
        ])
    yield facts, ("Received" if end.log else "NoArrival", won, path.route, scheduled[0] if scheduled else "Empty",
                  winner, other.route, atom(end.page[0]), end.recorded[2])
    yield from broken_relay_evidence(facts)
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(v, v) for v in fact) for fact in facts], None


class PausedTests(NoteFixture):
    model = paused.MODEL
    pages = Reads

    def finish(self, started, *, delivered=False, local="local42"):
        offer = model_flat.pack(started[2][1])
        statement = ["Accepted", RUN, offer, "send41"]
        with TemporaryDirectory() as root:
            log = Path(root) / "destination"
            log.touch()
            if delivered:
                helpers.append(log, statement)
            arrivals = helpers.read(log)
        held = self.apply(started, "owner", ["Unknown", offer, "send41"], "hold41", 21123, "Held")
        command = ["Confirm", "hold41", [statement]]
        kind, closed, effect, recorded = issue(self.model, held, "owner", command, "confirm41", 21124)
        self.assertEqual((kind, effect, recorded), ("Recorded", ["Quiet"], ["send41", "hold41", "confirm41"]))
        asked = self.apply(closed, "agent", ["Step"], local, 21125, "Ask")
        pause = ["Answer", ["Number", 42], ["Rests"]]
        kind, state, effect, details = issue(self.model, asked, "helper", pause, "pause42", 21126)
        self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
        restored = self.apply(state, "owner", ["Rollback", state[1][1]], "rollback", 21127, "Restored")
        self.assertNotEqual(restored[1][1], state[1][1])
        return SimpleNamespace(offer=offer, log=arrivals, statement=statement, recorded=recorded,
                               page=model_flat.pack(details), held=held, closed=closed, asked=asked,
                               state=state, restored=restored)

    def peek(self, state, role="runner", at=21128, kind="RoutePaused"):
        return issue(self.model, state, role, [kind], "peek", at)

    def test_the_same_sealed_history_fits_zero_or_one_delivery(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                for at in (None, 21034, 21102):
                    late = ["late40", at, path.answer[-1]] if at else []
                    verdict, other, _, _, started = self.note41(path, client, who, 1 - style, at)
                    lost = self.finish(started)
                    sent = self.finish(started, delivered=True)
                    self.assertEqual((lost.log, sent.log), ([], [lost.statement]))
                    self.assertEqual(lost.restored, sent.restored)
                    reads, proof = fresh_recovery(lost.restored, dict(capacity=CAPACITY), pages=Reads,
                                                  recover=paused.recover, height=21128)
                    self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RoutePaused"]))
                    intact = Reads(sent.state, 21128)
                    self.assertEqual(paused.recover(RUN, intact, [], capacity=CAPACITY), proof)
                    self.assertEqual(intact.views, reads.views)
                    self.assertEqual(reads.views[0][0], sent.page)
                    before, after = proof["first"], proof["second"]
                    self.assertEqual((before["status"], before["decision"], before["late"]), ("Released", verdict, late))
                    for item, grant in ((before, path), (after, other)):
                        self.assertEqual((item["context"], item["request_body"]), (grant.warm, grant.request["payload"].hex()))
                        self.assertEqual((item["observed"], item["provider"], item["destination"]), (21128, None, "Unknown"))
                        self.assertTrue({"command", "offer", "relay", "following"}.isdisjoint(item))
                    self.assertEqual((before["spent"], after["spent"], after["cap"]), (1, 2, 2))
                    self.assertEqual(after["client_response"], dict(status=200, body=other.body.hex()))
                    self.assertEqual((after["status"], after["value"]), ("Archived", ["Ids", ["A", "C", "D"]]))
                    self.assertEqual(after["delivery_status"], ["OwnerConfirmed", *sent.recorded])
                    self.assertEqual(after["checkpoint"], ["Checkpoint", 15, 70, "pause42"])
                    self.apply(sent.restored, who, other.answer, "repeat41", 21148, "Ignored")
                    self.apply(sent.restored, "helper", ["Start", sent.offer], "retry", 21149, "Ignored")
                    for end in (lost, sent):
                        cases.extend(evidence(path, other, self.reports["40"], verdict, late, end, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_paused.mm2", cases)
            # 219 single changes and one route swap per history. A late
            # answer adds three fields on each of the three late records.
            self.assertEqual(counts, dict(Received=48, NoArrival=48, withheld=96 * 220 + 64 * 9))

    def test_the_step_writer_disappears_at_pause_but_the_statement_and_pause_writer_remain(self):
        path = self.paths["Buffer", B, 1]
        _, _, won, noted, started = self.note41(path, B, A, 0)
        one, two = self.finish(started), self.finish(started, local="different")
        self.assertNotEqual(one.asked, two.asked)
        self.assertEqual(one.state, two.state)
        for state in (won, noted, started, one.held, one.closed, one.asked, two.asked):
            self.assertEqual(self.peek(state)[3], ["peek", []])
        for end, writer in ((one, "local42"), (two, "different")):
            live = self.peek(end.asked, kind="RouteNote")[3][1]
            self.assertEqual(live[2][0][-1][-1][-1], [writer, 21125])
            for state in (end.state, end.restored):
                self.assertEqual(self.peek(state, kind="RouteNote")[3], ["peek", []])
                result = self.peek(state)[3][1]
                self.assertEqual(model_flat.pack(result[0]), end.page)
                pair = issue(self.model, state, "runner", ["RoutePair", 18], "pair", 21128)
                self.assertEqual(result[1:], pair[3][1])
                for role in ("agent", "owner", A, B, "helper"):
                    self.assertEqual(self.peek(state, role), ("Ignored", state, ["Quiet"], []))
        with self.assertRaisesRegex(ValueError, "missing RoutePaused evidence"):
            paused.recover(RUN, Reads(one.asked, 21128), [], capacity=CAPACITY)

    def test_a_late_answer_and_the_next_input_cannot_change_the_first_peek(self):
        for (mode, client, style), path in self.paths.items():
            if style:
                continue
            _, _, _, _, started = self.note41(path, client, A if client == B else B, 1)
            state = self.finish(started).state
            expected = paused.recover(RUN, Reads(state, 21128), [], capacity=CAPACITY)
            self.assertEqual(expected["first"]["late"], [])
            for gap in range(1, 17):
                reads, heights = Reads(state, 21128), []

                def advance(commands):
                    if len(reads.commands) == gap:
                        at = heights[-1][2]
                        rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "rollback", at + 1, "Restored")
                        late = self.apply(rolled, client, path.answer, "late40", at + 2, "LateAnswer")
                        current = self.peek(late, at=at + 3)[3][1]
                        self.assertEqual(model_flat.pack(current[3][0][6]), ["late40", at + 2, path.answer[-1]])
                        event = ["Event", ["Number", 43], late[1][1], "query-send"]
                        reads.state = self.apply(late, "agent", event, "event43", at + 4, "Hear")
                        reads.height += 4
                    return reads(commands)

                with self.subTest(mode=mode, client=client, gap=gap):
                    self.assertEqual(paused.recover(RUN, advance, heights, capacity=CAPACITY), expected)
                    self.assertEqual(heights[gap][2], heights[gap - 1][2] + 5)
                    self.assertEqual(self.peek(reads.state, at=21150)[3], ["peek", []])
                    self.assertEqual(reads.state[4][3], state[4][3])

    def test_missing_and_conflicting_private_rows_are_distinct(self):
        _, _, _, _, started = self.note41(self.paths["Event", A, 0], A, B, 1)
        end = self.finish(started)
        state = end.restored
        for index, table, pos in ((9, None, 15), (8, None, ("note41", "send41")), (5, "routes", 17),
                                  (5, "routes", 18), (5, None, 17), (5, None, 18), (5, "sends", 17)):
            changed = deepcopy(state)
            rows = changed[index]
            del (rows[table] if table else rows)[pos]
            with self.subTest(table=table, position=pos):
                self.assertIsNone(self.peek(changed))
                if index == 9:
                    changed[5]["routes"][17] = state[5]["routes"][18]
                    self.assertIsNone(self.peek(changed))
                if index == 5:
                    changed[9][15][0] = state[9][14][0]
                    self.assertIsNone(self.peek(changed))
        for indices, wrong in (
            ((4, 1, 0), "ask40"), ((4, 3, 0), "other"), ((4, 3, 1), 1), ((4, 3, 3, 1), "s40"),
            ((4, 2, "Send", 1), "other"), ((4, 2, "Send", 2), 21120), ((4, 2, "Send", 2), 21129),
            ((5, "routes", 17, 6), 21031), ((5, "routes", 18, 6), 21111),
            ((8, ("note41", "send41"), 2, 3), "other"),
            ((9, 15, 0, 3), "other"), ((9, 15, 1, 1), ["Other"]),
            ((9, 15, 1, 2, 1, 2, 1, 1), "wrong-run"), ((9, 15, 1, 2, 1, 2, 1, 2, 6), "wrong-note"),
            ((9, 15, 1, 2, 1, 2, 1, 3), "other"), ((9, 15, 1, 2, 1, 2, 2), "other"),
            ((9, 15, 1, 2, 2, 1, 2), ["Ids", ["A", "D"]]), ((9, 15, 1, 2, 2, 2, 2, 1, 3), "other"),
        ):
            changed = [deepcopy(field) for field in state]
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.peek(changed)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RoutePaused"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            paused.recover(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_reconstruction_checks_the_pinned_page_both_routes_and_the_earlier_lesson(self):
        path = self.paths["Buffer", B, 0]
        _, other, _, _, started = self.note41(path, B, A, 1, 21102)
        state = self.finish(started).restored
        for indices, wrong in (
            ((0, 0, 1), 14), ((0, 0, 2), 69), ((0, 0, 3), "note41"),
            ((0, 1, 1, 2, 1, 3), "different"), ((0, 1, 1, 2, 2), "pause42"),
            ((0, 1, 1, 2, 3), "decide40"), ((0, 1, 2, 2), ["Ids", ["A"]]), ((0, 1, 4, 3), "other"),
            ((1, 4, 2), "East1"), ((2, 0), 21127), ((2, 1), 16), ((2, 2), 19),
            ((2, 3, 4, 2), "West1"), ((2, 3, 6), 21111), ((2, 4, 0, 1), "s41"),
            ((2, 4, 1, 1, 1, 1), 21104), ((2, 4, 1, 1, 2), "wrong-base"),
            ((2, 4, 1, 1, 3, 2, 2), "ask40"), ((2, 4, 1, 1, 4, 6), "send41"),
            ((2, 4, 1, 1, 4, 7), ["Ids", ["A"]]), ((2, 4, 1, 1, 5), ["other"]),
            ((2, 4, 1, 1, 6), 21109), ((2, 4, 1, 2, 2), 21129), ((2, 4, 1, 3, 0), path.answer[-1]),
            ((2, 4, 1, 3, 1, 1), 1), ((3, 0, 0), 21127), ((3, 0, 2), 17),
            ((3, 0, 6, 2), other.answer[-1]), ((3, 0, 7), ["Released"]), ((3, 1, 2), 19),
        ):
            def edit(command, reply):
                if command == ["RoutePaused"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                paused.recover(RUN, Reads(state, 21128, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            paused.recover(RUN, Reads(state, 21128), [], capacity=len(path.request["payload"]))

    def test_matching_wrong_results_fail_the_private_replay_even_after_rollback(self):
        _, _, _, _, started = self.note41(self.paths["Event", A, 0], A, B, 1)
        end = self.finish(started)
        for state in (end.state, end.restored):
            # Replace the result in the Note, the private confirmation and
            # both copies in the Pause page with the fallback's A and D.
            changed = [deepcopy(field) for field in state]
            fallback = ["Ids", ["A", "D"]]
            changed[5][18][2][4][7] = fallback
            changed[8]["note41", "send41"][2][1][2][7] = fallback
            rows = changed[9][15][1][2]
            rows[1][2][1][2][7] = fallback
            rows[2][1][2] = fallback
            self.assertTrue(issue(self.model, changed, "runner", ["RoutePair", 18], "pair", 21128)[3][1])
            self.assertEqual(self.peek(changed)[3], ["peek", []])
            for indices, wrong in (((3, end.state[1][2][0], 3, 1), "other"), ((5, 18, 2, 5), ["other"])):
                changed = deepcopy(state)
                replace(changed, indices, wrong)
                self.assertEqual(self.peek(changed)[3], ["peek", []])
                del changed[8]["note41", "send41"]
                self.assertIsNone(self.peek(changed))

    def test_consistent_changes_need_the_written_receipts(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            verdict, other, _, _, started = self.note41(path, client, client, 1 - style, 21102)
            end = self.finish(started, delivered=True)
            for change in ("pause", "hold", "owner", "decision", "body40", "body41", "time"):
                state = [deepcopy(field) for field in end.restored]
                index, slots, confirmation, page = state[4], state[5], state[8]["note41", "send41"], state[9][15]
                if change == "pause":
                    state[0][3][1][1][3] = page[0][3] = "another"
                elif change in ("hold", "owner"):
                    field = 2 if change == "hold" else 3
                    confirmation[2][field] = page[1][2][1][2][field] = "another"
                elif change == "decision":
                    index[2]["s40"][1][0] = "another"
                elif change == "body40":
                    index[2]["s40"][2][2] = model_body.reports("s40")[1 - style]
                elif change == "body41":
                    slots[18][3][0] = model_body.reports("s41")[style]
                else:
                    slots[18][2][6] = 21120
                with self.subTest(change=change):
                    reads = Reads(state, 21128)
                    proof = paused.recover(RUN, reads, [], capacity=CAPACITY)
                    facts, _ = next(evidence(path, other, self.reports["40"], verdict,
                                             ["late40", 21102, path.answer[-1]], end, reads.views[0], proof))
                    cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_paused.mm2", cases)
            self.assertEqual(counts, dict(withheld=56))

    def test_rendered_reader_preserves_the_joint_peek_private_checks_and_replay(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RoutePaused"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RoutePaused"]]', '@index <<- archive', '@index <- archive'),
            ('["RoutePaused"]]', 'index, height, *result', 'index, 0, *result'),
            ("contract routePaused(", '["Rest"]', '["Think"]'),
            ("contract routePaused(", 'key == [ask, start]', 'true'),
            ("contract routePaused(", 'readPage!([cursor], cursor', 'readPage!([cursor], []'),
            ("contract routePaused(", 'index, count, height', 'index, 16, height'),
            ("contract routePaused(", 'total == (size + 4)', 'true'),
            ("contract routePaused(", 'n == (answered + 2)', 'true'),
            ("contract routePaused(", 'debit == index.nth(3)', 'true'),
            ("contract routePaused(", 'result == value', 'true'),
            ("contract routePaused(", 'page.nth(1).nth(4)', 'page.nth(1).nth(3)'),
            ("contract routePaused(", '.nth(4), winner]', '.nth(4), start]'),
            ("contract routePaused(", 'replayPaused!(journal.nth(0)', 'replayPaused!(journal.nth(2)'),
            ("contract routePaused(", '@saved <<-', '@saved <-'),
            ("contract routePaused(", 'valid and saved', 'saved'),
            ("contract routePaused(", 'saved == page.nth(1).nth(1)', 'true'),
            ("contract routePaused(", 'out!([page] ++ pair)', 'out!(pair)'),
            ("contract replayPaused(", 'question, decisions, *adopted', 'question, {}, *adopted'),
            ("contract replayPaused(", 'offer.nth(6)', 'base'),
            ("contract replayPaused(", 'chosen == store', 'true'),
            ("contract replayPaused(", 'waiting == ["Offered", offer]', 'true'),
            ("contract replayPaused(", 'offer.nth(7), prediction]', 'offer.nth(7), []]'),
            ("contract replayPaused(", '++ past', '++ []'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(anchor=anchor, old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
