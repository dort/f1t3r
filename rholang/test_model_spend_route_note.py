"""Observe both routes on either side of the helper Start for Note 41."""
import base64
from copy import deepcopy
import os
from pathlib import Path
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import model_body, model_flat, model_spend_route_pair as paired, model_spend_route_restart as restart
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_pair import replace
from .test_model_spend_route_restart import Reads, RestartFixture


def evidence(path, other, report, verdict, scheduled, state, view, proof):
    """The comparison also has both receipts, handler logs and the writers of Note and Start."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, fields):
        start, (_, n), event, step, (repair, recipe, route), client, at = fields
        return kind, str(n), event, step, start, atom(repair), recipe, route, client, str(at)

    def copy(kind, late):
        if not late:
            return kind, "Empty"
        writer, at, body = late
        return kind, "Late", writer, str(at), atom(model_body.response_bytes(body).hex())

    original, current, ((height, pin, head, _, entry, observed, late, phase), _) = view
    before, after = proof["first"], proof["second"]
    owner, closed, (action, (_, n), event, step, version, first, writer, role) = verdict
    _, (_, _, author, lost), _, ((outcome,), (source, used, cap, key, _)) = entry
    ref, when, who, win, ask, (result,) = report
    reporter, reported, (status,) = before["report"]
    kind, _, _, (input_id, spent, limit, grant, _), offer, prediction, noted, body, delivery, _ = phase
    _, _, _, _, (_, number), repair, note, value = offer
    job, (_, _, user, query, (_, question), program, applied, ids), *send = model_flat.pack(state[2])
    operation, tool, memory = model_flat.pack(state[0][3])[1][0]
    revision, rows, forecast, start, client = other.note
    response = after["client_response"]
    facts = [
        ("ModelReported", ref, str(when), who, win, ask, result),
        ("Report", source, str(used), str(cap), *key, author, str(lost), outcome),
        ("Superseded", atom(verdict), owner, str(closed), action, str(n), event, step, atom(version), first, writer, role),
        ("Snapshot", str(height), str(head), *map(str, pin), atom(observed)),
        ("Release", str(before["observed"]), str(before["position"]), before["status"], atom(before["decision"]),
         reporter, str(reported), status),
        copy("Schedule", scheduled), copy("Slot", late), copy("Copy", before["late"]),
        ("Note", "note41", "21121", atom(revision), atom(rows), atom(forecast), start, client),
        ("Past", operation, tool, atom(memory)),
        (kind, input_id, str(spent), str(limit), *grant, str(number), atom(repair), note, str(noted), atom(value),
         atom(prediction), atom(model_body.response_bytes(body).hex())),
        ("Answer", str(after["observed"]), str(after["position"]), after["status"], after["note"], str(after["noted"]),
         atom(after["value"]), atom(after["prediction"]), str(response["status"]), atom(response["body"]),
         after["destination"]),
        ("Job", job, user, query, str(question), atom(program), applied, atom(ids), *send),
        ("Claim", *map(str, delivery or ["Empty"])),
        ("Delivery", after["delivery_status"][0], *map(str, after["delivery"] or ["Empty"])),
    ]
    if send:
        facts.append(("Started", "helper", other.send, "21122"))
    for sent, saved, item in ((path, original, before), (other, current, after)):
        row = sent.row
        facts.extend([
            reservation(sent.receipt["kind"], sent.receipt["details"]), reservation("Reserved", saved),
            ("Rebuilt", str(item["number"]), item["event"], *item["key"], atom(item["repair"]), item["recipe"],
             item["model_route"], item["client"], str(item["started"]), str(item["spent"]), str(item["cap"]),
             atom(item["request_body"]), "Unknown" if item["provider"] is None else "Known"),
            ("Prepared", str(sent.answer[1][1]), sent.request["request_id"], sent.route,
             atom(sent.request["payload"].hex()), atom(sent.body.hex())),
            ("Arrival", sent.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
             str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
        ])
    yield facts, (job, first, path.route, scheduled[0] if scheduled else "Empty", start, other.route,
                  other.send if send else "Empty")
    yield from broken_relay_evidence(facts)
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in fact) for fact in facts], None


class NoteFixture(RestartFixture):
    def note41(self, path, client, who, style, late=None):
        released, verdict = self.release40(path, client, late)
        won, grant = self.win41(self.resume(released), who)
        other = self.warm41(path, won, grant, style)
        self.exchange41(other)
        kind, noted, effect, details = issue(self.model, won, who, other.answer, "note41", 21121)
        self.assertEqual((kind, effect), ("Note", ["Quiet"]))
        other.note = model_flat.pack(details)
        self.check_rules(SimpleNamespace(source=self.source, state=won), won, other.answer, noted)
        offer = model_flat.pack(noted[2][1])
        kind, started, effect, details = issue(self.model, noted, "helper", ["Start", offer], "send41", 21122)
        self.assertEqual((kind, effect, details), ("Started", ["Quiet"], ["send41"]))
        other.send, = details
        return verdict, other, won, noted, started


class NoteTests(NoteFixture):
    def peek(self, state, role="runner", at=21123):
        return issue(self.model, state, role, ["RouteNote"], "peek", at)

    def test_each_private_route_matches_its_own_receipt_and_in_memory_exchange(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            for at in (None, 21034, 21102):
                late = ["late40", at, path.answer[-1]] if at else []
                for who in (A, B):
                    verdict, other, won, noted, started = self.note41(path, client, who, 1 - style, at)
                    for state in (noted, started):
                        reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                                      recover=restart.recover_note, height=21123)
                        self.assertEqual((len(reads.commands), reads.commands[0]), (17, ["RouteNote"]))
                        saved, current, (release, prior) = reads.views[0]
                        self.assertEqual((saved, current), (path.receipt["details"], other.receipt["details"]))
                        self.assertEqual((release[2], prior[2], release[5]), (18, 18, verdict))
                        self.check_attempt(proof["first"], "40", path, "Released", late)
                        item = proof["second"]
                        self.assertEqual((item["context"], item["request_body"]), (other.warm, other.request["payload"].hex()))
                        self.assertEqual(item["client_response"], dict(status=200, body=other.body.hex()))
                        self.assertEqual(item["delivery_status"], ["Offered"] if state is noted else ["Started", "send41"])
                        self.assertEqual(item["delivery"], [] if state is noted else ["helper", "send41", 21122])
                        self.assertEqual((item["observed"], item["noted"], item["note"], item["value"]),
                                         (21123, 21121, "note41", ["Ids", ["A", "C", "D"]]))
                        self.assertEqual((item["provider"], item["destination"], item["following"]), (None, "Unknown", []))
                        self.assertTrue({"command", "relay", "offer", "report"}.isdisjoint(item))
                        self.assertEqual(state[4][3], won[4][3])
                        self.apply(state, client, path.command, "repeat40", 21142, "Ignored")
                        self.apply(state, who, other.answer, "again41", 21143, "Ignored")
                        cases.extend(evidence(path, other, self.reports["40"], verdict, late, state, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_note.mm2", cases)
            # 190 single changes and one route swap per case. A helper claim
            # and a late answer each add nine single changes.
            self.assertEqual(counts, dict(Offered=48, Started=48, withheld=96 * 191 + (48 + 64) * 9))

    def test_the_original_offer_survives_start_and_a_late_answer_in_either_order(self):
        for (mode, client, style), path in self.paths.items():
            if style:
                continue
            who = A if client == B else B
            _, _, _, noted, _ = self.note41(path, client, who, 1)
            start = ["Start", model_flat.pack(noted[2][1])]
            expected = restart.recover_note(RUN, Reads(noted, 21122), [], capacity=CAPACITY)
            self.assertEqual((expected["first"]["late"], expected["second"]["delivery_status"]), ([], ["Offered"]))
            actions = [("helper", start, "send41", "Started"), (client, path.answer, "late40", "LateAnswer")]
            for order in (actions, actions[::-1]):
                for gap in range(1, 17):
                    reads, heights = Reads(noted, 21122), []

                    def advance(commands):
                        if len(reads.commands) == gap:
                            for i, (role, command, writer, kind) in enumerate(order, 1):
                                reads.state = self.apply(reads.state, role, command, writer, heights[-1][2] + i, kind)
                            reads.height += 2
                        return reads(commands)

                    with self.subTest(mode=mode, client=client, first=order[0][2], gap=gap):
                        self.assertEqual(restart.recover_note(RUN, advance, heights, capacity=CAPACITY), expected)
                        self.assertEqual(heights[gap][2], heights[gap - 1][2] + 3)
                        self.assertEqual(reads.state[0], noted[0])
                        current = model_flat.pack(self.peek(reads.state, at=21142)[3][1])[2][0]
                        for i, (_, command, writer, kind) in enumerate(order, 1):
                            at = heights[gap - 1][2] + i
                            if kind == "Started":
                                self.assertEqual(current[7][8], ["helper", writer, at])
                            else:
                                self.assertEqual(current[6], [writer, at, command[-1]])

    def test_only_the_released_report_and_matching_live_note_can_answer(self):
        path = self.paths["Buffer", B, 1]
        _, other, won, noted, started = self.note41(path, B, B, 0, 21034)
        held = self.report41(won, other.receipt["details"], 21121)
        late = self.apply(held, B, other.answer, "late41", 21122, "LateAnswer")
        for state in (path.noted, won, held, late):
            self.assertEqual(self.peek(state)[3], ["peek", []])
        for state, at in ((noted, 21120), (started, 21121)):
            self.assertEqual(self.peek(state, at=at)[3], ["peek", []])
            self.assertTrue(self.peek(state, at=at + 1)[3][1])
            for role in ("agent", "owner", "helper", A, B):
                self.assertEqual(self.peek(state, role), ("Ignored", state, ["Quiet"], []))
            for indices, wrong in (
                ((3, state[1][2][0], 3, 1), "another"), ((4, 2, "s40", 1, 2, 6), "note41"),
                ((4, 2, "Route"), state[5]["routes"][17]), ((4, 1, 0), "ask40"), ((4, 3, 1), 1),
                ((5, "routes", 17), state[5]["routes"][18]), ((5, "routes", 18), state[5]["routes"][17]),
                ((5, "routes", 17, 4, 2), "East1"), ((5, "routes", 18, 4, 2), "East1"),
                ((5, "routes", 17, 6), 21031), ((5, "routes", 18, 6), 21111),
                ((5, 18, 1), state[5][17][1]), ((5, 18, 2, 2), "wrong-base"), ((5, 18, 3, 1, 1), 1),
                ((5, 18, 2, 4, 6), "wrong-note"), ((5, 18, 2, 5), ["other"]), ((5, 18, 2, 6), 21109),
                ((5, 18, 3, 0, 3), "s40"), ((2, 1, 7), ["Ids", ["A"]]),
                ((4, 2, "Send"), ["helper", "wrong", 21122]), ((0, 3, 1, 1, 2), ["Ids", ["A"]]),
            ):
                changed = deepcopy(state)
                changed[5] = deepcopy(changed[5])
                replace(changed, indices, wrong)
                with self.subTest(phase=state[2][0], indices=indices):
                    self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_both_private_reservations_are_needed_even_after_a_helper_claim(self):
        _, _, _, noted, started = self.note41(self.paths["Event", A, 0], A, B, 1)
        for state in (noted, started):
            previous = issue(self.model, state, "runner", ["SpendRoute"], "peek", 21123)
            self.assertTrue(previous[3][1])
            for table, position in ((None, 17), (None, 18), ("routes", 17), ("routes", 18), (None, 15), (None, 16),
                                    ("sends", 15), ("sends", 16), ("sends", 17)):
                changed = deepcopy(state)
                slots = changed[5]
                del (slots[table] if table else slots)[position]
                with self.subTest(phase=state[2][0], table=table, position=position):
                    self.assertIsNone(self.peek(changed))
                    if table == "routes":
                        self.assertEqual(issue(self.model, changed, "runner", ["SpendRoute"], "peek", 21123)[3],
                                         previous[3])
                    changed[4][2]["Route"] = state[5]["routes"][17]
                    self.assertIsNone(self.peek(changed))
                    del changed[4][2]["Route"]
                    self.assertEqual(self.peek(changed)[3], ["peek", []])
        heights = []

        def timeout(commands):
            self.assertEqual(commands, [("runner", ["RouteNote"])])
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            restart.recover_note(RUN, timeout, heights, capacity=CAPACITY)
        self.assertEqual(heights, [])

    def test_worker_checks_response_bytes_the_observation_and_both_grants(self):
        path = self.paths["Buffer", B, 1]
        _, other, _, _, state = self.note41(path, B, A, 0, 21102)
        for indices, wrong in (
            ((0, 4, 2), "East1"), ((1, 4, 2), "West1"), ((1, 6), 21111),
            ((2, 0, 0), 21122), ((2, 0, 2), 17), ((2, 1, 2), 17),
            ((2, 0, 5, 2, 6), "note41"), ((2, 0, 6, 2), other.answer[-1]),
            ((2, 0, 7, 0), "Reported"), ((2, 0, 7, 2, 1), 21104), ((2, 0, 7, 2, 2), []),
            ((2, 0, 7, 3, 1), True), ((2, 0, 7, 4, 4, 1), 38), ((2, 0, 7, 4, 6), "s40"),
            ((2, 0, 7, 4, 7), ["Ids", ["A", "D"]]), ((2, 0, 7, 5), ["wrong"]),
            ((2, 0, 7, 6), 21109), ((2, 0, 7, 6), 21123), ((2, 0, 7, 7), path.answer[-1]),
            ((2, 0, 7, 8, 0), "owner"), ((2, 0, 7, 8, 1), "note41"), ((2, 0, 7, 8, 2), 21124),
            ((2, 0, 7, 9), [["hold", 21120]]),
        ):
            def edit(command, reply):
                if command == ["RouteNote"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                restart.recover_note(RUN, Reads(state, 21123, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            restart.recover_note(RUN, Reads(state, 21123), [], capacity=len(path.request["payload"]))

    def test_the_next_pause_moves_the_pair_from_live_to_archived(self):
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                verdict, other, _, _, started = self.note41(path, client, who, 1 - style)
                offer = model_flat.pack(started[2][1])
                held = self.apply(started, "owner", ["Unknown", offer, "send41"], "hold41", 21123, "Held")
                command = ["Confirm", "hold41", [["Accepted", RUN, offer, "send41"]]]
                closed = self.apply(held, "owner", command, "confirm41", 21124, "Recorded")
                asked = self.apply(closed, "agent", ["Step"], "local42", 21125, "Ask")
                for state in (held, closed, asked):
                    item = restart.recover_note(RUN, Reads(state, 21126), [], capacity=CAPACITY)["second"]
                    status = ["Held", "send41", "hold41"] if state is held else [
                        "OwnerConfirmed", "send41", "hold41", "confirm41"]
                    self.assertEqual((item["delivery_status"], item["destination"]), (status, "Unknown"))
                    following = ["Ask", ["Number", 42], "local42", 21125] if state is asked else []
                    self.assertEqual(item["following"], following)
                pause = ["Answer", ["Number", 42], ["Rests"]]
                paused = self.apply(asked, "helper", pause, "pause42", 21126, "Pause")
                restored = self.apply(paused, "owner", ["Rollback", paused[1][1]], "rollback", 21127, "Restored")
                # RoutePair runs on a separate copy with the same writer layout.
                for state in (asked, paused, restored):
                    view = issue(paired.MODEL, state, "runner", ["RoutePair", 18], "pair", 21128)[3][1]
                    if state is asked:
                        self.assertEqual(view, [])
                        continue
                    self.assertEqual(self.peek(state, at=21128)[3], ["peek", []])
                    saved, current, (release, _) = model_flat.pack(view)
                    self.assertEqual((saved, current[3]), (path.receipt["details"], other.receipt["details"]))
                    self.assertEqual((release[5], release[7]), (verdict, ["Archived"]))

    def test_consistent_changes_still_need_independent_receipts_and_logs(self):
        cases = []
        for (_, client, style), path in self.paths.items():
            verdict, other, _, _, state = self.note41(path, client, client, 1 - style, 21102)
            late = ["late40", 21102, path.answer[-1]]
            for mutation in ("start40", "start41", "owner", "body40", "body41", "note", "time", "helper"):
                changed = deepcopy(state)
                job, records, slots = changed[2], changed[4][2], changed[5]
                if mutation == "start40":
                    slots["routes"][17][6] = slots[17][2][1][0][2][2] = 21031
                elif mutation == "start41":
                    slots["routes"][18][6] = slots[18][2][1][2][2] = records["Route"][6] = 21111
                elif mutation == "owner":
                    records["s40"][1][0] = "another"
                elif mutation == "body40":
                    records["s40"][2][2] = model_body.reports("s40")[1 - style]
                elif mutation == "body41":
                    slots[18][3][0] = model_body.reports("s41")[style]
                elif mutation == "note":
                    job[1][6] = slots[18][2][4][6] = "another"
                elif mutation == "time":
                    slots[18][2][6] = 21120
                else:
                    job[2] = records["Send"][1] = "another"
                with self.subTest(mutation=mutation):
                    reads = Reads(changed, 21123)
                    proof = restart.recover_note(RUN, reads, [], capacity=CAPACITY)
                    facts, _ = next(evidence(path, other, self.reports["40"], verdict, late,
                                             changed, reads.views[0], proof))
                    cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_note.mm2", cases)
            self.assertEqual(counts, dict(withheld=64))
