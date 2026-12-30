"""Compare intentional repetition with a restart after the first fresh NoReply."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_fresh_release,
               model_fresh_release_worker as worker, model_fresh_relay)
from .test_model_claim import claim_orders
from .test_model_fresh_claim import InterruptedClaim
from .test_model_fresh_relay import RelayScenario, RETURN
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh
from .test_task_tool import SECOND


TARGET = [4, "question", "claim"]
WAKE = ["ResumeModel", "fresh", "question", "claim", "missing", "release"]


class ReleaseScenario(RelayScenario, InterruptedClaim):
    controller = model_fresh_release.FreshRelease(A, 2000)

    def held(self, config=(A, A, False), compact=False):
        state, log, _, data = self.stop(config, compact)
        client, answer, writer = self.decode(model_fresh_relay.recover(**data)["relay"])
        self.assertEqual((client, writer), (config[1], RETURN))
        payload = data["snapshot"]
        payload["outage"]["restored"] = 250
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        held, _ = self.issue_fresh(payload, state, client, report, "missing", 1128)
        decision = ["SupersedeModel", *answer[1:4], answer[4][0], answer[5], "missing", "owner"]
        return held, payload, log, answer, decision

    def observe_release(self, state, data, height):
        self.observe_pair(state, data, [data[k]["target"] for k in ("original", "reply")], height)
        read = f"release-{height}"
        same, result = self.submit(state, "runner", ["ReleaseHistory", TARGET], read, height + 2)
        self.assertEqual(same, state)
        data["latest"].update(read=read, result=result, target=TARGET)
        self.assertTrue(all("receipts" not in v for item in data["latest"]["inclusions"].values()
                            for v in item["views"].values()))
        return result["views"]["observer"]["receipts"][0]

    def repeat(self, config=(A, A, False), compact=False, placement=0, *, isolated=False):
        held, data, log, answer, decision = self.held(config, compact)
        client = config[1]

        def late(state, position, at):
            if placement != position:
                return state
            result, _ = self.issue_fresh(data, state, client, answer, RETURN, at)
            self.assertEqual(result[:2], state[:2])
            self.assertEqual(result[4][3], state[4][3])
            self.assertEqual(result[5:], state[5:])
            if position:
                self.assertEqual(result[2], state[2])
            return result

        before = late(held, 0, 1129)
        closed, _ = self.issue_fresh(data, before, "owner", decision, "release", 1130)
        closed = late(closed, 1, 1131)
        self.assertEqual(closed[0], ["State", ["Turn", ["Rest"]], *held[0][2:4], ["Ready"]])
        self.assertEqual(closed[2], ["Released", *WAKE[1:]])
        self.assertEqual(closed[4][3], held[4][3])
        self.assertEqual(closed[5:], held[5:])
        self.observe_release(closed, data, 1132)
        recover = (lambda: fresh(data, worker.__name__)) if isolated else (lambda: worker.recover(**data))
        release = recover()
        self.assertEqual((release["proposal"], release["spent"], release["successor"]), (WAKE, 1, None))
        self.assertEqual(release["decision"], ["release", 1130, decision])
        self.assertEqual(release["answer"], RETURN if placement < 2 else None)
        self.assertEqual(self.handler.served, 4)
        for who in (A, B):
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(closed, who, "restart-" + who, 1135)))

        asked, _ = self.issue_fresh(data, closed, "agent", release["proposal"], "awake", 1136)
        asked = late(asked, 2, 1137)
        self.assertEqual(asked[0][3], held[0][3])
        self.assertEqual(asked[4][3], held[4][3])
        self.assertEqual(asked[5:], held[5:])
        self.observe_release(asked, data, 1138)
        awake = recover()
        self.assertEqual((awake["phase"], awake["spent"], awake["proposal"]), ("Ask", 1, []))
        self.assertEqual(awake["decision"], release["decision"])
        self.assertEqual(awake["answer"], RETURN if placement < 3 else None)
        self.refused(asked, "agent", WAKE, 1141)
        self.refused(asked, client, ["StartModel", *answer[1:5]], 1141)

        # The claimant restarts from the new question. Its old grant
        # never carries over. A second client may now win after the window.
        other = B if client == A else A
        peer = client if config[2] else other
        if config[2]:
            with self.assertRaisesRegex(ValueError, "retired role"):
                next(model_flat.live_start(self.client_read(asked, other, "retired", 1142)))
        live = model_flat.live_start(self.client_read(asked, peer, "prepare", 1142))
        signal = next(live)
        self.assertEqual(signal, ["StartModel", ["Number", 13], "fresh", "awake", answer[4]])
        if config[2]:
            self.refused(asked, other, signal, 1143)
        claimed, won = self.issue_fresh(data, asked, peer, signal, "last", 1143, verdict=True)
        claimed = late(claimed, 3, 1144)
        self.assertEqual(claimed[4][3], ["fresh", 2, 2, ["awake", "last"], []])
        self.assertEqual(claimed[5:], held[5:])
        self.assertEqual(claimed[0][3], held[0][3])
        self.refused(claimed, client, answer, 1145)
        for who in (A, B):
            self.refused(claimed, who, signal, 1145)
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(claimed, who, "retry-" + who, 1145)))
        self.observe_release(claimed, data, 1146)
        blind = recover()
        self.assertEqual((blind["spent"], blind["proposal"], blind["successor"]["provider"]), (2, [], "Unknown"))
        self.assertEqual(blind["key"], TARGET[1:])
        self.assertEqual(blind["decision"], release["decision"])
        self.assertEqual((blind["answer"], blind["report"], blind["provider"]), (RETURN, "missing", "During"))
        self.assertEqual(bytes.fromhex(blind["response"]), model_body.response_bytes(answer[-1]))
        self.assertEqual(self.handler.served, 4)

        # Only the original live session still has its winning verdict.
        confirmed = self.client_read(claimed, peer, "confirm-second", 1149)
        request = live.send(("last", won, confirmed))
        live.close()
        self.assertEqual(request["payload"].hex(), blind["successor"]["request_body"])
        code, body = helpers.exchange_bytes(self.handler, self.log, **request,
                                            response_body=model_body.response_bytes(model_body.reports("last")[1]))
        records = helpers.read(self.log)
        self.assertEqual((self.handler.served, len(records)), (5, 5))
        self.assertEqual([row["request_deploy_id"] for row in records[3:]], ["question", "awake"])
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        self.assertTrue(self.primary.stopped)
        self.assertEqual(self.primary.accepted, [])
        data["provider"].append([236, records[-1]])
        proof = recover()
        self.assertEqual(proof, dict(blind, successor=dict(blind["successor"], provider="During")))
        result = model_flat.answer(**self.read_flat(claimed, peer, "second-result", 1150),
                                   client=peer, status=code, data=body)
        return data, claimed, result, proof


class ReleaseTests(ReleaseScenario, unittest.TestCase):
    def test_saved_return_on_either_side_of_closure_ask_and_start(self):
        for config, compact, placement in product(claim_orders(), (False, True), range(4)):
            with self.subTest(config=config, compact=compact, placement=placement):
                data, _, _, proof = self.repeat(config, compact, placement, isolated=True)
                self.assertEqual(proof["writers"].index(RETURN), 5 + placement)
                self.assertEqual(proof["successor"]["key"], ["awake", "last"])
                self.assertEqual(proof["timing"], ["During"] * 9)
                rows = data["provider"]
                second = worker.recover(**dict(data, provider=[rows[0], rows[2]]))
                self.assertEqual(second, dict(proof, provider="Unknown"))

    def test_stale_owner_and_wake_do_not_spend_or_replace_the_hold(self):
        held, data, _, answer, decision = self.held()
        for who in (A, B):
            reading = self.read_flat(held, who, "restart-" + who, 1130)
            proof = fresh(dict(reading, limit=2), model_flat.__name__)
            self.assertEqual((proof["reason"], proof["remaining"], proof["command"]), ("NoReply", 1, []))
        base = held[1][1]
        self.refused(held, "helper", ["Answer", answer[1], ["Define", base, held[1][2], SECOND]], 1130)
        self.refused(held, "owner", ["Rollback", base], 1130)
        self.refused(held, "owner", ["Decide", "draft", "check", "Replace"], 1130)
        self.refused(held, "owner", decision, 1127)
        self.refused(held, "agent", WAKE, 1130)
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1131)
        self.refused(closed, "agent", WAKE, 1130)
        self.refused(closed, "agent", WAKE[:-1], 1132)
        for state, role, command in ((held, "owner", decision), (closed, "agent", WAKE)):
            for who in model_clients.KEYS:
                if who != role:
                    self.refused(state, who, command, 1132)
            for i in range(len(command)):
                self.refused(state, role, [*command[:i], "old", *command[i+1:]], 1132)
            self.refused(state, "agent", ["Step"], 1132)
            self.refused(state, A, ["StartModel", *answer[1:5]], 1132)
            for field, value in ((1, ["next", "model"]), (3, ["fresh", 2, 2, TARGET[1:], []])):
                changed = deepcopy(state)
                changed[4][field] = value
                self.refused(changed, role, command, 1132)
        self.refused([*closed[:4], *held[4:]], "agent", WAKE, 1132)
        self.assertEqual(self.handler.served, 4)

    def test_empty_late_slot_and_lost_second_start_verdict(self):
        data, first = self.interrupt_fresh(accepted=True)
        report = ["ReportModel", ["Number", 12], "fresh", "question", [first[1][1], "Compact1"], "claim", ["NoReply"]]
        held, _ = self.issue_fresh(data, first, A, report, "missing", 1128)
        decision = ["SupersedeModel", *report[1:4], first[1][1], "claim", "missing", "owner"]
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        asked, _ = self.issue_fresh(data, closed, "agent", WAKE, "awake", 1136)
        live = model_flat.live_start(self.client_read(asked, A, "prepare", 1142))
        claimed, won = self.issue_fresh(data, asked, A, next(live), "last", 1143)
        self.assertIsNone(won)
        live.close()
        self.observe_release(claimed, data, 1146)
        proof = fresh(data, worker.__name__)
        self.assertIsNone(proof["answer"])
        self.assertIsNone(proof["response"])
        self.assertEqual((proof["spent"], proof["successor"]["provider"]), (2, "Unknown"))
        for who in (A, B):
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(claimed, who, "lost-" + who, 1150)))
        self.assertEqual(self.handler.served, 4)

    def test_old_slot_with_a_new_head_and_no_permission_to_wake(self):
        data, claimed, result, proof = self.repeat(placement=3)
        answered = self.lose_receipt(claimed, proof["successor"]["client"], result, "second-note", 1151)
        self.assertEqual(answered[2][1][2:4], ["fresh", "awake"])
        self.assertEqual(answered[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], claimed[0][3][1]])
        self.assertEqual(answered[4][3], claimed[4][3])
        self.assertEqual(answered[5][4], claimed[5][4])
        self.assertEqual(answered[5][5][1], TARGET[1:])
        receipt = self.observe_release(answered, data, 1152)
        old, decision, late, phase = worker.released(receipt, self.run_id, data["latest"]["read"], TARGET)
        self.assertEqual((old["key"], decision, late[0], phase), (TARGET[1:], proof["decision"], RETURN, ["Archived"]))
        with self.assertRaisesRegex(ValueError, "current release"):
            worker.recover(**data)
        self.refused(answered, "agent", WAKE, 1155)
        self.refused(answered, "owner", decision[-1], 1155)
        self.assertEqual(self.handler.served, 5)

    def test_stale_position_wrong_report_missing_slot_and_wrong_client(self):
        held, data, _, answer, decision = self.held()
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        query = ["ReleaseHistory", TARGET]
        for target in ([], [3, *TARGET[1:]], [4, "next", "claim"], [4, "question", "last"], [5, *TARGET[1:]]):
            _, receipt = self.apply(closed, "runner", ["ReleaseHistory", target], "read", 1131)
            self.assertEqual(receipt["details"], ["read", []])
        for role in (A, B, "helper", "owner", "agent"):
            self.refused(closed, role, query, 1131)
        self.refused(closed, B, answer, 1131)
        self.refused(closed, A, answer, 1129)
        self.refused(closed, A, [*answer[:-1], model_body.reports("last")[0]], 1131)
        self.refused(closed, A, [*answer[:4], [answer[4][0], "Spaced1"], *answer[5:]], 1131)
        for path in ((5, 4, 2, 2), (4, 2, "claim", 1, 2, 6), (4, 2, "claim", 3, 0), (2, 5), (4, 3, 3, 1)):
            changed = deepcopy(closed)
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = "wrong"
            _, receipt = self.apply(changed, "runner", query, "read", 1131)
            self.assertEqual(receipt["details"], ["read", []])
        partial = deepcopy(held)
        del partial[5][4]
        released, _ = self.apply(partial, "owner", decision, "release", 1130)
        self.assertEqual(released[2], closed[2])
        self.assertIsNone(self.issue(released, "runner", query, "missing-slot", 1131))
        after, _ = self.apply(released, A, answer, RETURN, 1132)
        self.assertEqual(after[4][2]["claim"][2], [RETURN, 1132, answer[-1]])
        self.assertIsNone(self.issue(after, "runner", query, "missing-slot", 1133))
        self.assertEqual(self.handler.served, 4)

    def test_swapped_submissions_debits_or_exchanges_cannot_support_the_second_call(self):
        data, _, _, _ = self.repeat()
        for writer in ("release", "missing", RETURN, "awake", "last"):
            changed = deepcopy(data)
            for view in changed["latest"]["inclusions"][writer]["views"].values():
                view["term_sha256"] = "other"
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                worker.recover(**changed)
        for path, value in (((1, 1), "next"), ((2,), 5), ((5, 0), "decision"), ((5, 1), 1127),
                            ((5, 2, 6), "other"), ((6,), []), ((6, 1), 1127), ((6, 0), "missing"),
                            ((6, 2), model_body.reports("claim")[1]), ((7,), ["Released"]),
                            ((7, 1), "question"), ((7, 2, 1), 1133), ((7, 2, 2, 0), A),
                            ((7, 2, 2, 1), "claim"), ((7, 3, 1), True), ((7, 3, 3, 0), "next")):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        old, first, second = data["provider"]
        for rows in ([old, second, first], [old, first, first], [old, first, [220, second[1]]],
                     [old, first, [236, dict(second[1], body=first[1]["body"])]]):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, provider=rows))

    def test_rendered_release_has_one_successor_and_keeps_the_budget(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        self.assertIn("[event, 1, 2, grant, []]", source)
        self.assertEqual(source.count('signal == ["AnswerModel",'), 6)
        for call in ('out!(["Ask", step, [priority, through, claim, recipe], budget])',
                     'out!(["Released"])', 'out!(["Archived"])'):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))
        with self.assertRaisesRegex(ValueError, "index write"):
            check_replies.check(source.replace(".set(start, outcome), index.nth(3)", ".set(start, outcome), []"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both fresh exchanges")
    def test_mm2_requires_the_owner_the_wake_and_both_exchanges(self):
        cases, atoms = [], {}

        def atom(raw):
            return atoms.setdefault(raw, f"bytes{len(atoms)}")

        for config, compact, placement in product(claim_orders(), (False, True), range(4)):
            data, _, _, proof = self.repeat(config, compact, placement)
            receipt, = data["latest"]["result"]["views"]["observer"]["receipts"]
            _, _, _, _, entry, decision, late, phase = receipt["details"][1]
            old, (_, (fields, _, (_, n, context)), report, _), _, (status, debit) = entry
            client, start, _ = fields[2]
            event, spent, limit, grant, _ = debit
            owner, _, (_, number, source, step, repair, original, target, role) = decision
            _, following, (_, _, (holder, claim, _), _), (input_id, used, cap, key, _) = phase
            first, second = (row for _, row in data["provider"][1:])
            raw = base64.b64decode(second["body"])
            left = json.loads(base64.b64decode(first["body"]))["metadata"]
            right = json.loads(raw)["metadata"]
            successor = proof["successor"]
            facts = [
                ("Report", client, context[2][1], old, start, context[1][1], str(n[1]), report, *status),
                ("FirstDebit", event, str(spent), str(limit), *grant),
                ("Owner", owner, role, str(number[1]), source, step, repair, original, target),
                ("Late", *data["latest"]["target"][1:], config[1], late[0], atom(model_body.response_bytes(late[2]))),
                ("Published", config[1], data["latest"]["inclusions"][RETURN]["deploy"]),
                ("FirstLog", first["request_deploy_id"], left["start"], left["assignment"][2][0],
                 str(first["status"]), atom(base64.b64decode(first["response_body"]))),
                ("Resume", *WAKE[1:], following),
                ("Assigned", following, holder, claim, atom(bytes.fromhex(successor["request_body"]))),
                ("LastDebit", input_id, str(used), str(cap), *key),
                ("SecondLog", second["request_deploy_id"], right["start"], right["assignment"][2][0],
                 str(second["status"]), atom(raw)),
            ]
            cases.append((facts, ("Repeated", proof["decision"][0], proof["answer"], successor["key"][0],
                                  successor["client"], successor["key"][1])))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Repeated=48, withheld=48 * 63))


class TwoReports(ReleaseScenario, unittest.TestCase):
    def missing_again(self, config=(A, A, False), compact=False, *, lost=False):
        held, data, log, first, decision = self.held(config, compact)
        original = config[1]
        client = original if config[2] else B if original == A else A
        released, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        asked, _ = self.issue_fresh(data, released, "agent", WAKE, "awake", 1136)
        live = model_flat.live_start(self.client_read(asked, client, "prepare", 1142))
        claimed, won = self.issue_fresh(data, asked, client, next(live), "last", 1143, verdict=True)
        confirmed = self.client_read(claimed, client, "confirm-second", 1144)
        request = live.send(("last", won, confirmed))
        live.close()
        response = model_body.response_bytes(model_body.reports("last")[int(not compact)])
        second = None
        if lost:
            with patch.object(self.handler, "send_response", side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
        else:
            status, body = helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
            second = model_flat.answer(**self.read_flat(claimed, client, "save", 1145),
                                       client=client, status=status, data=body)
        data["provider"].append([216, helpers.read(self.log)[-1]])
        report = model_flat.report(**self.read_flat(claimed, client, "lost", 1146),
                                   client=client, request=request, status=None, data=None)
        again, _ = self.issue_fresh(data, claimed, client, report, "unknown", 1147)
        self.assertEqual(again[0], claimed[0])
        self.assertEqual(again[4][3], ["fresh", 2, 2, ["awake", "last"], []])
        self.assertEqual(again[5][4], held[5][4])
        self.assertEqual(again[5][5][1], TARGET[1:])
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        return data, again, [(original, first, RETURN), (client, second, "second-late")]

    def test_each_late_slot_stays_with_its_own_grant_after_both_reports(self):
        for config, compact, reverse in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, reverse=reverse):
                data, held, arrivals = self.missing_again(config, compact)
                if reverse:
                    arrivals.reverse()
                state = held
                for i, (role, command, ref) in enumerate(arrivals):
                    state, _ = self.issue_fresh(data, state, role, command, ref, 1148 + i)
                    self.assertEqual(state[:2], held[:2])
                    self.assertEqual(state[4][3], held[4][3])
                    self.assertEqual(state[5:], held[5:])
                    self.observe_release(state, data, 1150 + i * 3)
                    proof = fresh(data, worker.__name__)
                    later = proof["successor"]
                    self.assertEqual((proof["report"], later["report"]), ("missing", "unknown"))
                    self.assertEqual((proof["phase"], proof["spent"], proof["proposal"]), ("Reported", 2, []))
                    self.assertEqual((proof["provider"], later["provider"]), ("During", "During"))
                    for view, row, writer in zip((proof, later), data["provider"][1:], (RETURN, "second-late")):
                        arrived = i or ref == writer
                        self.assertEqual(view["answer"], writer if arrived else None)
                        raw = base64.b64decode(row[1]["response_body"])
                        self.assertEqual(view["response"], raw.hex() if arrived else None)
                self.refused(state, "owner", ["SupersedeModel", ["Number", 13], "fresh", "awake",
                                              state[1][1], "last", "unknown", "owner"], 1156)
                self.refused(state, "agent", WAKE, 1156)
                self.refused(state, "agent", ["Step"], 1156)
                self.refused(state, "owner", ["Rollback", state[1][1]], 1156)
                for role in (A, B):
                    with self.assertRaises(ValueError):
                        next(model_flat.live_start(self.client_read(state, role, "restart-" + role, 1156)))
                self.assertEqual(self.handler.served, 5)

    def test_logged_second_exchange_cannot_supply_lost_bytes(self):
        data, held, _ = self.missing_again(lost=True)
        self.observe_release(held, data, 1150)
        proof = fresh(data, worker.__name__)
        later = proof["successor"]
        self.assertEqual((later["provider"], later["report"], later["answer"], later["response"]),
                         ("During", "unknown", None, None))
        blind = worker.recover(**dict(data, provider=data["provider"][:1]))
        self.assertEqual(blind, dict(proof, provider="Unknown", successor=dict(later, provider="Unknown")))
        self.assertEqual(self.handler.served, 5)

    def test_both_slots_are_needed_and_crossed_copies_fail(self):
        data, state, arrivals = self.missing_again()
        for i, (role, command, ref) in enumerate(arrivals):
            state, _ = self.issue_fresh(data, state, role, command, ref, 1148 + i)
        self.observe_release(state, data, 1150)
        query = ["ReleaseHistory", TARGET]
        for pos in (4, 5):
            partial = deepcopy(state)
            del partial[5][pos]
            self.assertIsNone(self.issue(partial, "runner", query, "read", 1154))
        for path in ((5, 5, 1, 0), (5, 5, 2, 1, 1), (5, 5, 2, 1, 2, 2, 3), (5, 5, 2, 2),
                     (5, 5, 3, 1, 1), (4, 3, 3, 1), (2, 4)):
            changed = deepcopy(state)
            part = changed
            for k in path[:-1]:
                part = part[k]
            part[path[-1]] = ["Nil"] if path[-1] == 3 else "changed"
            self.assertEqual(self.issue(changed, "runner", query, "read", 1154)[3], ["read", []])
        for path, value in (((2,), 4), ((7, 4), "missing"), ((7, 5), 1142), ((7, 6, 0), RETURN),
                            ((7, 6, 1), 1146), ((7, 6, 2), arrivals[0][1][-1]),
                            ((7, 6, 2), model_body.reports("last")[0])):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                item = view["receipts"][0]["details"][1]
                for k in path[:-1]:
                    item = item[k]
                item[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
