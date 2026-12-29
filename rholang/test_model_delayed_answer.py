"""A conflicting NoReply on the last unit, followed by a saved return and an owner decision."""
import base64
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_clients, model_counted, model_delayed_answer_worker as worker,
               model_flat, model_outage, model_saved_answer)
from .model_delayed_answer import DelayedAnswer
from .test_model_handover import CUTOFF
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_model_saved_answer import SavedAnswerScenario
from .test_query_start import fresh


class Delayed(SavedAnswerScenario, unittest.TestCase):
    controller = DelayedAnswer(A, CUTOFF)

    def conflict(self, holder=A, peer=B, at=CUTOFF, compact=False):
        claimed, cmd, saved = self.stop(holder, peer, at, compact)
        original = json.loads(saved["prepared"])
        self.assertEqual(original, dict(deploy=NOTE, signer=peer,
                                        term=model_counted.command_term(self.run_id, URI, cmd)))
        # Inject a conflicting report by the same signer. The replacement
        # never prepares or forwards an answer from this reported state.
        report = ["ReportModel", *cmd[1:6], ["NoReply"]]
        held = self.lose_receipt(claimed, peer, report, "observed", 1040)
        self.assertEqual(held[0], claimed[0])
        self.assertEqual(held[4][3], claimed[4][3])
        self.assertEqual(held[4][0], claimed[4][0] + 1)
        with self.assertRaises(ValueError):
            model_saved_answer.recover(**dict(saved, **self.snapshot(held, 1040)))
        close = ["SupersedeModel", *cmd[1:4], cmd[4][0], cmd[5], "observed", "owner"]
        return held, cmd, close, saved["records"]

    def observe(self, state, when=1050, target=None, isolated=False):
        latest = self.history(state, target or [], "head", when)
        pointer = fresh(dict(latest=latest), worker.__name__) if isolated else worker.follow(latest)
        self.assertEqual(pointer, [1, STEP, START])
        earlier = self.history(state, pointer, "first", when + 1)
        return dict(latest=latest, earlier=earlier, retiring=self.controller.client, cutoff=CUTOFF, preferred=A)

    def check_pair(self, payload, rows):
        evidence = fresh(payload, worker.__name__)
        first, second = evidence["first"], evidence["second"]
        self.assertEqual((first["spent"], first["recipe"], first["status"], first["writer"]),
                         (1, "Spaced1", "Refused", "refusal"))
        self.assertEqual((second["spent"], second["cap"], second["recipe"], second["report"]),
                         (2, 2, "Compact1", ["observed", 1040, ["NoReply"]]))
        for record, row in zip((first, second), rows, strict=True):
            self.assertIsNone(record["provider"])
            self.assertEqual(bytes.fromhex(record["request_body"]), base64.b64decode(row["body"]))
        self.assertFalse({"command", "relay"} & evidence.keys())
        proof = worker.recover(**payload, records=rows)
        self.assertEqual(proof, dict(evidence, first=dict(first, provider=402), second=dict(second, provider=200)))
        return evidence

    def test_all_orders_with_a_racing_read_and_both_receipts_lost(self):
        for (old, peer), at, compact in product(permutations((A, B)), (CUTOFF, CUTOFF + 1), (False, True)):
            held, answer, close, rows = self.conflict(old, peer, at, compact)
            commands = dict(answer=(peer, answer, NOTE), owner=("owner", close, "owner-close"))
            for order in permutations(("answer", "owner", "read")):
                state = held
                for name in order:
                    if name == "read":
                        delayed = self.history(state, [], "racing", 1041)
                    else:
                        actor, cmd, writer = commands[name]
                        term = model_counted.command_term(self.run_id, URI, cmd)
                        state, missing = Queue(self).submit(state, actor, cmd, writer, term, 1041, "lost")
                        self.assertIsNone(missing)
                applied = order.index("answer") < order.index("owner")
                final = "Applied" if applied else "Superseded"
                self.assertIs(state[5], held[5])
                self.assertEqual(state[4][:2], held[4][:2])
                self.assertEqual(state[4][3], held[4][3])
                before = self.observe(state)
                # Deliver the earlier read only after the writers finish.
                past = worker.recover(**dict(before, latest=delayed))
                self.assertEqual(past["status"], "Held" if order[0] == "read" else final)
                self.assertEqual(bool(past["late"]), order == ("owner", "answer", "read"))
                proof = self.check_pair(before, rows)
                self.assertEqual(proof["status"], final)
                self.assertEqual(proof["client_response"]["body"], model_body.response_bytes(answer[7]).hex())
                self.assertEqual(proof["delivery"], [])
                self.refused(state, peer, answer, 1052)
                self.refused(state, "owner", close, 1052)
                for role in (A, B):
                    self.refused(state, role, ["StartModel", *answer[1:5]], 1052)
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(state, role, "restart", 1052)))
                offer = ["send.0", "fixture", *answer[2:4], answer[1], answer[4][0], NOTE, ["Ids", ["A", "C"]]]
                if applied:
                    self.assertEqual((proof["offer"], proof["decision"], proof["late"]), (offer, [], []))
                    self.assertEqual(state[0][3], ["Past", ["Add", ["Did", "open_tasks", offer[7]], held[0][3][1]]])
                    sent = self.lose_receipt(state, "helper", ["Start", offer], "delivery", 1053)
                    read = worker.recover(**self.observe(sent, 1054))
                    self.assertEqual(read, dict(proof, delivery=["helper", "delivery", 1053]))
                else:
                    self.assertEqual(state[:2], held[:2])
                    self.assertEqual(proof["decision"], ["owner-close", 1041, close])
                    self.assertEqual(proof["late"], [NOTE, 1041, peer, answer])
                    self.assertEqual(proof["offer"], [])
                    self.refused(state, "helper", ["Start", offer], 1052)
                    self.refused(state, "agent", ["Step"], 1052)
                self.assertEqual((self.handler.served, helpers.read(self.log)), (2, rows))

    def test_an_early_owner_command_cannot_close_a_future_report(self):
        claimed, answer, _ = self.stop()
        close = ["SupersedeModel", *answer[1:4], answer[4][0], answer[5], "observed", "owner"]
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        self.refused(claimed, "owner", close, 1040)
        for first, last in permutations(((answer, NOTE), (report, "observed"))):
            state = self.lose_receipt(claimed, B, *first, 1041)
            state, _ = self.apply(state, B, *last, 1042)
            self.refused(state, "owner", close, 1043)
            self.assertEqual((state[2][0], state[4][0], state[4][3][1]), ("Offered", 2, 2))
            if first[0] == report:
                self.assertEqual(worker.recover(**self.observe(state))["status"], "Applied")
            else:
                latest = self.history(state, [], "head", 1044)
                self.assertEqual(model_flat.recover(**latest)["note"], NOTE)
                with self.assertRaises(ValueError):
                    worker.follow(latest)

    def test_replacement_after_rollback_reads_the_original_report_and_the_delivery(self):
        held, answer, close, rows = self.conflict()
        noted = self.lose_receipt(held, B, answer, NOTE, 1041)
        offer = model_flat.pack(noted[2][1])
        sent = self.lose_receipt(noted, "helper", ["Start", offer], "delivery", 1042)
        state = sent
        for when, (role, command, writer, expected) in enumerate((
            ("owner", ["Unknown", offer, "delivery"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", self.run_id, offer, "delivery"]]], "ok", "Recorded"),
            ("agent", ["Step"], "pause", "Ask"),
            ("helper", ["Answer", model_flat.pack(sent[0][2][1]), ["Rests"]], "rest", "Pause"),
            ("owner", ["Rollback", answer[4][0]], "rollback", "Restored"),
        ), 1043):
            if expected == "Restored":
                paused = state
            state, reply = self.apply(state, role, command, writer, when)
            self.assertEqual(reply["kind"], expected)
        self.assertEqual(state[1][:2], [3, "rollback"])
        for who, signal in ((B, answer), ("owner", close), ("helper", ["Start", offer])):
            self.refused(state, who, signal, 1049)
        proof = self.check_pair(self.observe(state, target=[2, answer[3], answer[5]], isolated=True), rows)
        self.assertEqual(proof["second"]["context"][1][:2], [2, answer[4][0]])
        self.assertEqual((proof["delivery"], proof["offer"]), (["helper", "delivery", 1042], offer))
        _, transcript = self.apply(state, "runner", ["ModelTranscript", answer[3]], "transcript", 1052)
        self.assertEqual(transcript["details"][1][1][4], offer)
        self.assertEqual(transcript["details"][1][2:], [proof["delivery"], answer[7]])
        self.assertEqual(self.handler.served, 2)

        # On a separate branch, let a different input move the archive
        # head. The old Step still locates its own Start and resolution.
        event = ["Event", model_flat.pack(paused[0][2][1]), paused[1][1], "query-send"]
        heard, _ = self.apply(paused, "agent", event, "new-input", 1053)
        asked, _ = self.apply(heard, "agent", ["Step"], "new-step", 1054)
        grant, _, refusal = self.exchange(asked, B, "new-start", 1055, 402)
        moved = self.lose_receipt(grant, B, refusal, "new-report", 1057)
        self.refused(moved, B, answer, 1058)
        self.refused(moved, "owner", close, 1058)
        head = model_flat.recover(**self.history(moved, [], "third", 1059))
        self.assertEqual((head["event"], head["position"], head["spent"]), ("new-input", 3, 1))
        old = self.observe(moved, when=1060, target=head["earlier"])
        self.assertEqual(worker.recover(**old), proof)
        self.assertEqual([r["request_deploy_id"] for r in helpers.read(self.log)], [STEP, "next-step", "new-step"])

    def test_only_the_exact_owner_decision_and_the_winning_client(self):
        held, answer, close, rows = self.conflict()
        closed = self.lose_receipt(held, "owner", close, "owner-close", 1043)
        for state, height in ((held, 1040), (closed, 1043)):
            self.refused(state, B, answer, height - 1)
            for role in model_clients.KEYS:
                if role != B:
                    self.refused(state, role, answer, height)
                if role != "owner" or state is closed:
                    self.refused(state, role, close, height)
            for who, original in (("owner", close), (B, answer)):
                for i in range(1, len(original)):
                    self.refused(state, who, [*original[:i], "other", *original[i+1:]], height)
            for wrong in ([answer[4][0], "Spaced1"], ["old", "Compact1"]):
                self.refused(state, B, [*answer[:4], wrong, *answer[5:]], height)
            for wrong in model_body.reports(START) + [[*answer[7][:-1], "edited"]]:
                self.refused(state, B, [*answer[:-1], wrong], height)
            self.refused(state, B, ["ReportModel", *answer[1:6], model_outage.REFUSED], height)
            self.refused(state, "agent", ["ResumeModel", *held[2][1:5]], height + 1000)
            proof = self.check_pair(self.observe(state, isolated=True), rows)
            self.assertEqual(proof["status"], "Held" if state is held else "Superseded")
            self.assertEqual((proof["late"], proof["offer"], proof["client_response"]), ([], [], None))
        self.refused(held, "owner", close, 1039)
        late = self.lose_receipt(closed, B, answer, NOTE, 1043)
        for body in model_body.reports("last"):
            self.refused(late, B, [*answer[:-1], body], 1044)
        self.assertEqual(worker.recover(**self.observe(late))["late"], [NOTE, 1043, B, answer])

    def test_no_closure_on_the_first_unit_or_a_second_402(self):
        self.provider()
        first, _, report = self.exchange(self.ask_flat(A), A, START, 1016, None, lost=True)
        again, _, win = self.wake(A, B, CUTOFF)
        second, _, refusal = self.exchange(again, B, "last", win, 402)
        for state, role, cmd in ((first, A, report), (second, B, refusal)):
            stopped = self.lose_receipt(state, role, cmd, "observed", 1040)
            close = ["SupersedeModel", *cmd[1:4], cmd[4][0], cmd[5], "observed", "owner"]
            answer = ["AnswerModel", *cmd[1:6], ["Wants", "open_tasks"], model_body.reports(cmd[5])[0]]
            self.refused(stopped, "owner", close, 1041)
            self.refused(stopped, role, answer, 1041)
            with self.assertRaises(ValueError):
                worker.follow(self.history(stopped, [], "head", 1042))

    def test_no_log_and_a_different_log_are_distinct(self):
        held, answer, close, rows = self.conflict()
        _, _, _, alternate = self.conflict(compact=True)
        # On this copy the handler never receives the peer's payload.
        # Supply the very same client statement as a negative control.
        again, _, win = self.wake(A, B, CUTOFF)
        claimed, _, report = self.exchange(again, B, "last", win, None, lost=True)
        lost = self.lose_receipt(claimed, B, report, "observed", 1040)
        self.assertEqual(held, lost)
        first_only = helpers.read(self.log)
        self.assertEqual((self.handler.served, len(first_only)), (1, 1))
        # These are separate handler runs. Only the wall clock differs.
        self.assertEqual(first_only[0], dict(rows[0], time=first_only[0]["time"]))
        closed = self.lose_receipt(lost, "owner", close, "owner-close", 1041)
        late = self.lose_receipt(closed, B, answer, NOTE, 1042)
        applied = self.lose_receipt(lost, B, answer, NOTE, 1042)
        for state in (applied, late):
            read = self.observe(state)
            view = worker.recover(**read, records=first_only)
            self.assertIsNone(view["second"]["provider"])
            self.assertEqual(view["client_response"]["status"], 200)
            for invalid in (alternate, rows[::-1], rows * 2):
                with self.assertRaises(ValueError):
                    worker.recover(**read, records=invalid)
            self.assertEqual(worker.recover(**read, records=rows)["second"]["provider"], 200)
        self.assertEqual(self.handler.served, 1)

    def test_mixed_reports_wrong_times_or_reattributed_writers_fail(self):
        held, answer, close, rows = self.conflict()
        closed = self.lose_receipt(held, "owner", close, "owner-close", 1041)
        late = self.lose_receipt(closed, B, answer, NOTE, 1042)
        applied = self.lose_receipt(held, B, answer, NOTE, 1042)
        offer = model_flat.pack(applied[2][1])
        sent = self.lose_receipt(applied, "helper", ["Start", offer], "delivery", 1043)
        for state, edits in (
            (late, (((1, 2), "refusal"), ((2,), ["helper", "delivery", 1043]),
                    ((3, 2, 1, 0), "observed"), ((3, 2, 1, 1), 1039),
                    ((3, 2, 1, 2, 6), "refusal"), ((3, 2, 2, 0), "owner-close"),
                    ((3, 2, 2, 1), 1040), ((3, 2, 2, 1), 1060), ((3, 2, 2, 2), A),
                    ((3, 2, 2, 3, 4), [answer[4][0], "Spaced1"]), ((3, 2, 2, 3, 5), START))),
            (sent, (((1, 4, 6), "observed"), ((1, 4, 7), ["Ids", ["A"]]),
                    ((2, 1), "observed"), ((3, 2, 1), "refusal"), ((3, 2, 2), 1043),
                    ((3, 2, 3), model_outage.REFUSED), ((3, 0, 3), START))),
        ):
            payload = self.observe(state)
            for path, value in (*edits, ((3, 1, 1), 1), ((3, 1, 3, 1), START), ((3, 1, 4, 1, 1), "other")):
                bad = deepcopy(payload)
                item = bad["latest"]["receipt"]["details"][1][-1]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
                with self.subTest(path=path), self.assertRaises(ValueError):
                    worker.recover(**bad, records=rows)
            for fields in (dict(preferred=B), dict(retiring=B), dict(cutoff=1040),
                           dict(earlier=self.history(state, [], "different", 1051))):
                with self.assertRaises(ValueError):
                    worker.recover(**dict(payload, **fields))

    def test_changed_predecessor_blocks_either_resolution(self):
        held, answer, close, _ = self.conflict()
        for field in ("history", "number", "debit", "report", "grant"):
            changed = deepcopy(held)
            previous, current = changed[5][1], changed[5][2]
            if field == "history":
                wait = previous[2][1][2]
                wait[2] = deepcopy(wait[2])
                wait[2][3][2][1] = ["User", "edited"]
            elif field == "number":
                previous[2][1][2][1] = ["Zero"]
            elif field == "debit":
                previous[3][1][1] = 2
            elif field == "report":
                previous[3][0] = ["NoReply"]
            else:
                current[3] = deepcopy(current[3])
                current[3][1][3][1] = START
            self.assertEqual(changed[:5], held[:5])
            self.refused(changed, "owner", close, 1042)
            self.refused(changed, B, answer, 1042)

    def test_neither_half_of_a_mixed_closure_can_change_the_winner(self):
        held, answer, close, _ = self.conflict()
        closed = self.lose_receipt(held, "owner", close, "owner-close", 1041)
        noted = self.lose_receipt(held, B, answer, NOTE, 1041)
        late = self.lose_receipt(closed, B, answer, NOTE, 1042)
        for cell, archive in ((held, closed), (closed, held), (held, noted), (closed, noted), (closed, late)):
            mixed = [*cell[:4], *archive[4:]]
            self.refused(mixed, B, answer, 1043)
            self.refused(mixed, "owner", close, 1043)

    def test_rendered_reads_and_only_one_new_index_write(self):
        for old, preferred in product((A, B), (A, B, "Either")):
            variant = DelayedAnswer(old, CUTOFF)
            source = variant.install(self.run_id, model_clients.KEYS, preferred=preferred)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertEqual(source.count("resolvedNote!(index,"), 3)
            self.assertIn('["SharedContext", [assignment, _, _]', source)
            self.assertIn('index.nth(0) - 1, previous, index.nth(2), debit', source)
            self.assertIn(f'[_, _, ["{variant.peer}", start, _], _]', source)
            self.assertEqual(source.count('signal == ["AnswerModel", n, input, ask,'), 4)
            self.assertEqual(source.count('set(start, outcome)'), 1)
            self.assertEqual(source.count('@[*notes, pair]!'), 1)
            with self.assertRaisesRegex(ValueError, "unexpected Note index write"):
                check_replies.check(source.replace("set(start, outcome)", "set(step, outcome)"))

    def block_views(self, holder=A, peer=B, compact=False):
        # Replay only the seven actual command inputs through NoReply.
        # Read no write receipts and perform no dispatch during replay.
        with patch.object(self, "issue", wraps=self.issue) as trace:
            held, answer, close, rows = self.conflict(holder, peer, compact=compact)
        ids = ["local-100", STEP, START, "refusal", "next-step", "last", "observed"]
        blocks = {}

        def submit(before, role, cmd, writer, height):
            term = model_counted.command_term(self.run_id, URI, cmd)
            after, blocks[writer] = Queue(self).submit(before, role, cmd, writer, term, height, "block-only")
            return after

        state = self.before
        for call in trace.call_args_list:
            _, actor, signal, writer, at = call.args
            if writer in ids:
                state = submit(state, actor, signal, writer, at)
        self.assertEqual(list(blocks), ids)
        self.assertEqual(state, held)

        def view(current):
            return dict(self.observe(current), uri=URI, inclusions=blocks.copy())

        reported = view(state)
        closed = submit(state, "owner", close, "owner-close", 1041)
        decision = view(closed)
        late = view(submit(closed, peer, answer, NOTE, 1042))
        blocks.pop("owner-close")
        applied = submit(state, peer, answer, NOTE, 1042)
        noted = view(applied)
        sent = view(submit(applied, "helper", ["Start", model_flat.pack(applied[2][1])], "delivery", 1043))
        self.assertEqual((self.handler.served, helpers.read(self.log)), (2, rows))
        return (reported, decision, late, noted, sent), rows

    def test_block_terms_from_event_through_delivery_or_late_evidence(self):
        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            views, rows = self.block_views(old, peer, compact)
            for view, count in zip(views, (7, 8, 9, 8, 9), strict=True):
                blocks = view["inclusions"]
                result = fresh(dict(view, inclusions=dict(reversed(blocks.items()))), worker.__name__)
                self.assertEqual(result["checked_inclusions"], list(blocks))
                self.assertEqual(len(blocks), count)
                self.assertIsNone(result["second"]["provider"])
                self.assertEqual(worker.recover(**view, records=rows)["second"]["provider"], 200)

    def test_two_changed_report_ids_and_missing_block_evidence(self):
        views, rows = self.block_views()
        for view in (views[2], views[4]):
            blocks = view["inclusions"]
            for writer in blocks:
                partial = blocks.copy()
                del partial[writer]
                with self.assertRaisesRegex(ValueError, "exactly"):
                    worker.recover(**dict(view, inclusions=partial))
                missing = deepcopy(blocks)
                del missing[writer]["views"]["observer"]
                with self.assertRaisesRegex(ValueError, "observer"):
                    worker.recover(**dict(view, inclusions=missing))
                for field in ("term_sha256", "signer"):
                    wrong = deepcopy(blocks)
                    for node in wrong[writer]["views"].values():
                        node[field] = "other"
                    with self.assertRaisesRegex(ValueError, f"signed term for {writer}"):
                        worker.recover(**dict(view, inclusions=wrong))
            for changes in (dict(uri=None), dict(inclusions=None), dict(inclusions=dict(blocks, extra={})),
                            dict(inclusions=dict(blocks, refusal=blocks["observed"]))):
                with self.assertRaises(ValueError):
                    worker.recover(**dict(view, **changes))

        # A consistent change to both report references survives the
        # independent HTTP log. Even supplying a matching report under
        # the other ID cannot change the original owner's submitted term.
        changed = deepcopy(views[2])
        entry = changed["latest"]["receipt"]["details"][1][-1]
        entry[1][2] = entry[3][2][1][2][6] = "alternate"
        raw = dict(changed, uri=None, inclusions=None, records=rows)
        proof = worker.recover(**raw)
        self.assertEqual((proof["second"]["writer"], proof["checked_inclusions"]), ("alternate", []))
        blocks = changed["inclusions"]
        alternate = blocks["alternate"] = blocks.pop("observed")
        alternate["deploy"] = "alternate"
        for node in alternate["views"].values():
            node["deploy"] = "alternate"
        with self.assertRaisesRegex(ValueError, "signed term for owner-close"):
            worker.recover(**changed, records=rows)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_mork_matches_the_two_dispositions_and_withholds_partial_joins(self):
        cases, atoms = [], {}

        def atom(data):
            return atoms.setdefault(data, f"bytes{len(atoms)}")

        for (old, peer), compact in product(permutations((A, B)), (False, True)):
            held, answer, close, rows = self.conflict(old, peer, compact=compact)
            row = rows[1]
            request = base64.b64decode(row["body"])
            meta = json.loads(request)["metadata"]
            logged = ("Logged", row["request_deploy_id"], meta["start"], meta["assignment"][2][0],
                      atom(request), str(row["status"]), atom(base64.b64decode(row["response_body"])))
            original = ("Original", peer, answer[2], answer[3], answer[5], *answer[4], str(answer[1][1]),
                        atom(model_body.response_bytes(answer[7])), NOTE)
            closed = self.lose_receipt(held, "owner", close, "owner-close", 1041)
            for before in (held, closed):
                state = self.lose_receipt(before, peer, answer, NOTE, 1042)
                proof = worker.recover(**self.observe(state), records=rows)
                first, second = proof["first"], proof["second"]
                report = second["writer"]
                body = atom(bytes.fromhex(proof["client_response"]["body"]))
                facts = [
                    ("Retires", old),
                    (first["status"], first["client"], first["event"], *first["key"], first["writer"],
                     first["repair"], str(first["spent"]), str(first["cap"])),
                    ("Prior", *second["key"], *second["prior"][1][0], second["prior"][1][1]),
                    (second["status"], second["client"], second["event"], *second["key"], second["repair"],
                     second["recipe"], str(second["number"]), report, atom(bytes.fromhex(second["request_body"])),
                     str(second["spent"]), str(second["cap"])),
                    logged, original,
                ]
                if proof["status"] == "Applied":
                    offer = proof["offer"]
                    writer = offer[6]
                    facts.extend([("Applied", *second["key"], report, writer, body),
                                  ("Offer", *offer[2:4], offer[5], str(offer[4][1]), writer, *offer[7][1])])
                    decision = "Applied", writer
                else:
                    owner, _, command = proof["decision"]
                    writer, _, _, command_late = proof["late"]
                    facts.extend([("Closed", command[7], *command[2:5], str(command[1][1]), *command[5:7], owner),
                                  ("Late", command_late[3], command_late[5], owner, writer, body)])
                    decision = "LateAnswer", writer
                cases.append((facts, decision))
                cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_delayed_answer.mm2", cases)
        # One deletion per premise and one edit per argument.
        self.assertEqual(counts, dict(Applied=4, LateAnswer=4, withheld=4 * (60 + 61)))
