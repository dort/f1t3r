"""Compare intentional repetition with a restart after the first fresh NoReply."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
import re
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_claim, model_clients, model_counted,
               model_delivery, model_delivery_status, model_encoding_worker, model_flat, model_fresh_release,
               model_fresh_release_worker as worker, model_fresh_relay)
from .test_model_claim import claim_orders
from .test_model_fresh_claim import InterruptedClaim
from .test_model_fresh_relay import RelayScenario, RETURN
from .test_model_refusal import ERROR
from .test_model_return import broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh
from .test_task_package import control
from .test_task_tool import SECOND


TARGET = [4, "question", "claim"]
SUCCESSOR = [5, "awake", "last"]
WAKE = ["ResumeModel", "fresh", "question", "claim", "missing", "release"]


def without_exchanges(proof):
    """Removing both handler rows must leave every other observation intact."""
    unknown = dict(provider="Unknown", provider_status=None)
    return dict(proof, **unknown, successor=dict(proof["successor"], **unknown))


def debit_facts(entry, decision, phase):
    """Both Starts and the intervening release are visible before either response."""
    old, (_, (fields, _, (_, n, context)), report, _), _, (status, debit) = entry
    client, start, _ = fields[2]
    event, spent, limit, grant, _ = debit
    owner, _, (_, number, source, step, repair, original, target, role) = decision
    _, following, _, (input_id, used, cap, key, _) = phase[:4]
    return [
        ("Report", client, context[2][1], old, start, context[1][1], str(n[1]), report, *status),
        ("FirstDebit", event, str(spent), str(limit), *grant),
        ("Owner", owner, role, str(number[1]), source, step, repair, original, target),
        ("Resume", *WAKE[1:], following),
        ("LastDebit", input_id, str(used), str(cap), *key),
    ]


def release_facts(config, data, proof, atoms, *, statement=None, lookup=None):
    """Keep an owner statement separate from an independent destination record."""
    def atom(raw):
        return atoms.setdefault(raw, f"bytes{len(atoms)}")

    receipt, = data["latest"]["result"]["views"]["observer"]["receipts"]
    page = receipt["details"][1]
    view = page[-1] if page[0] == "Held" else page
    path = []
    if view[0] == "Via":
        _, path, view = view
    _, query, count, _, entry, decision, late, phase = view
    old, (_, (fields, _, wait), _, _), _, _ = entry
    _, _, context = wait
    client, start, _ = fields[2]
    _, following, (_, _, (holder, claim, _), _), _ = phase[:4]
    frozen = model_counted.convert(model_flat.restore(wait), expand=True)
    intended = model_encoding_worker.reconstruct(data["run"], frozen, fields[:3], fields[3])
    successor = proof["successor"]
    target = data["latest"].get("target")
    first_key = target if isinstance(target, list) and target else query
    facts = [
        *debit_facts(entry, decision, phase),
        ("Late", *first_key[1:], config[1], late[0], atom(model_body.response_bytes(late[2]))),
        ("Published", config[1], data["latest"]["inclusions"][RETURN]["deploy"]),
        ("Assigned", old, client, start, atom(intended["payload"])),
        ("Assigned", following, holder, claim, atom(bytes.fromhex(successor["request_body"]))),
    ]
    # Require two arrivals before projecting to a set of MM2 facts.
    # At Ask only the successor's request is available for comparison.
    _, earlier_row, later_row = data["provider"]
    for _, row in (earlier_row, later_row):
        raw = base64.b64decode(row["body"])
        meta = json.loads(raw)["metadata"]
        logged = (row["request_deploy_id"], meta["start"], meta["assignment"][2][0], str(row["status"]), atom(raw))
        if phase[0] == "Ask" and row["request_deploy_id"] == following:
            facts.append(("SecondLog", *logged))
        else:
            facts.append(("Returned", *logged, atom(base64.b64decode(row["response_body"]))))
    if phase[0] == "Ask":
        return facts
    if phase[0] == "Refused":
        writer, at, (protocol, code, body), (count, left, right) = phase[4:]
        return [*facts, ("Refusal", following, claim, holder, writer, str(at), protocol, code, atom(bytes.fromhex(body))),
                ("Interval", str(count), *left[0], left[1], str(left[2]), *right[0], right[1], str(right[2]))]

    def offered(row):
        return (*row[2:4], str(row[4][1]), *row[5:7], *row[7][1])

    offer, _, _, body, (helper, send, _), steps = phase[4:]
    facts.extend([
        ("Note", old, start, following, claim, holder, offer[6], atom(model_body.response_bytes(body))),
        ("Offer", *offered(offer)),
        ("Start", helper, successor["answer"], send),
    ])
    for _, (_, _, row, accepted) in data["destination"][2:]:
        facts.append(("Accepted", *offered(row), accepted))
    if statement is None:
        return [*facts, ("CheckDelivery",)]
    _, _, claimed, reported = statement
    _, _, hold, confirmed = successor["status"]
    facts.extend([("Unknown", "owner", offer[6], send, hold),
                  ("Confirm", "owner", *offered(claimed), reported, hold, confirmed)])
    if lookup is not None:
        head, = data["head"]["result"]["views"]["observer"]["receipts"]
        _, _, position, previous, (ask, record, _, (body, debit)) = head["details"][1]

        def summary(reservation):
            source, units, limit, pair, (n, left, right) = reservation
            return ("Summary", source, str(units), str(limit), *pair, str(n),
                    *left[0], left[1], str(left[2]), *right[0], right[1], str(right[2]))

        if record[0] == "ModelReport":
            fields, _, (_, _, current) = record[1]
        else:
            fields, current = record[1], record[3]
        anchor = (str(position), ask, fields[2][1], *previous)
        if debit[4]:
            facts.extend([("LastUnit", *anchor, current[2][1], record[0], *body[:2]), summary(debit)])
        elif page[0] == "Held":
            _, held_report, held_at, _, _ = page
            facts.extend([
                ("HeadGap", *anchor, record[2], str(record[3]), *body, str(debit[1]), str(debit[2]), *debit[3]),
                ("HeldAt", str(lookup[2][0]), *lookup[2][1:], held_report, str(held_at)),
            ])
        elif record[0] == "ModelReport":
            facts.append(("Head402", *anchor, *body[:2], str(debit[1]), str(debit[2]), *debit[3]))
        else:
            facts.append(("Head", *anchor))
        _, _, (_, (_, _, sent, sender), held, decision) = current[3][-len(context[3]) - 2]
        facts.extend([
            ("InPast", *offered(sent), sender, held, decision),
            ("Before", str(lookup[2][0]), *lookup[2][1:], str(query[0]), *query[1:],
             str(count - len(path) - 1), following, claim, *steps[2:]),
        ])
        for item in path:
            if len(item) == 8:
                key, link, _, _, writer, at, (protocol, code, _), (event, used, cap, grant, _) = item
                facts.append(("Refused", str(key[0]), *key[1:], *link, writer, str(at), protocol, code,
                              event, str(used), str(cap), *grant))
                continue
            key, link, _, _, _, _, length, middle, _, _, _, (_, debit), status = item
            _, _, (_, (_, _, row, writer), stop, confirmation) = current[3][-length - 2]
            facts.extend([("Via", str(key[0]), *key[1:], *link, *offered(middle), *status[1:]),
                          ("Between", *offered(row), writer, stop, confirmation)])
            if debit[4]:
                facts.append(summary(debit))
        return facts
    if phase[0] == "Archived":
        earlier, later = data["latest"]["target"], data["latest"]["paired"]
        return [*facts, ("ArchivedPair", str(earlier[0]), *earlier[1:], str(later[0]), *later[1:], *steps[2:])]
    return [*facts, ("Following", *(writer for writer, _ in steps)),
            ("Included", "agent", "Step", data["latest"]["inclusions"]["following"]["deploy"])]


class ReleaseScenario(RelayScenario, InterruptedClaim):
    controller = model_fresh_release.FreshRelease(A, 2000)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.before = [*cls.before[:6], [], cls.before[-1]]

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

    def released_after_reset(self, *, refusal=False):
        data, first = self.interrupt_fresh(accepted=True, refusal=refusal)
        report = ["ReportModel", ["Number", 12], "fresh", "question", [first[1][1], "Compact1"], "claim", ["NoReply"]]
        held, _ = self.issue_fresh(data, first, A, report, "missing", 1128)
        self.refused(held, "helper", ["Answer", report[1], ["Define", held[1][1], held[1][2], SECOND]], 1129)
        self.refused(held, "owner", ["Rollback", held[1][1]], 1129)
        for who in (A, B):
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(held, who, "blocked-" + who, 1129)))
        self.assertEqual(self.handler.served, 4)
        decision = ["SupersedeModel", *report[1:4], first[1][1], "claim", "missing", "owner"]
        closed, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        asked, _ = self.issue_fresh(data, closed, "agent", WAKE, "awake", 1136)
        return data, asked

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
        data["provider"].append([226, records[-1]])
        proof = recover()
        self.assertEqual(proof, dict(blind, successor=dict(blind["successor"], provider="During", provider_status=200)))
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
                self.assertEqual(second, dict(proof, provider="Unknown", provider_status=None))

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
        data, asked = self.released_after_reset()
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
        answered, _ = self.issue_fresh(data, claimed, proof["successor"]["client"], result, "second-note", 1151)
        self.assertEqual(answered[2][1][2:4], ["fresh", "awake"])
        self.assertEqual(answered[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], claimed[0][3][1]])
        self.assertEqual(answered[4][3], claimed[4][3])
        self.assertEqual(answered[5][4], claimed[5][4])
        self.assertEqual(answered[5][5][1], TARGET[1:])
        receipt = self.observe_release(answered, data, 1152)
        old, decision, late, phase = worker.released(receipt, self.run_id, data["latest"]["read"], TARGET)
        self.assertEqual((old["key"], decision, late[0], phase[0]), (TARGET[1:], proof["decision"], RETURN, "Noted"))
        found = worker.recover(**data)
        self.assertEqual((found["successor"]["answer"], found["proposal"]), ("second-note", []))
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
        refusal_calls = list(re.finditer(r'priorRefusal!\([^|]*?\*checked\)', source))
        self.assertEqual([" ".join(call.group().split()) for call in refusal_calls], [
            'priorRefusal!(index, [target.nth(0) - 1, nextStep, first], debit, '
            '[step, start, through, called, base, original, event, past, number], *checked)'] * 2 + [
            'priorRefusal!(index, [position - 1, old, first], debit, '
            '[step, start, through, called, base, original, input, past, offer.nth(4)], *checked)'])
        for call in refusal_calls:
            with self.assertRaises(ValueError):
                check_replies.check(source[:call.start()] + "Nil" + source[call.end():])
        for call in ('out!(["Ask", step, [priority, through, claim, recipe], budget])',
                     'out!(["Held", report, lost, late, result])',
                     'heldBefore!(facts, store, job, index, anchor, height, journal.nth(2), *result)',
                     'out!(["Released"])', 'out!(["Archived"])',
                     'out!([[writer, height]])',
                     'lookupNote!(index, target, *head)',
                     'out!(["TooFar", height, index.nth(0), path])',
                     'readDelivery!(facts, store, job, index, [position, step, start], height, *found)',
                     'resolvedNote!(facts, store, job, index, [position - 1, old, first], height, steps, *prior)',
                     'readDelivery!(facts, store, job, index, nextNote, height, *second)',
                     'resolvedNote!(facts, store, job, index, target, height, steps, *first)',
                     'trackDelivery!(decisions.nth(2), kind, *actual.toString(), height, *tracked)',
                     'readDelivery!(facts, store, job, index, [], height, *found)'):
            self.assertEqual(source.count(call), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(call, "Nil"))
        with self.assertRaisesRegex(ValueError, "index write"):
            check_replies.check(source.replace(".set(start, outcome), index.nth(3)", ".set(start, outcome), []"))
        for exchanged in ("position", "position - 2", "position + 1"):
            with self.assertRaisesRegex(ValueError, "preceding delivery"):
                check_replies.check(source.replace("position - 1, old, first, called", f"{exchanged}, old, first, called"))
        self.assertIn("if (path.length() < 5)", source)
        for before, after in (("position - 2, earlier", "position - 1, earlier"),
                              ("earlier, prior, began", "earlier, first, began"),
                              ("path ++ [row, refusal]", "path ++ [row]"), ("path ++ [row]", "path")):
            with self.assertRaisesRegex(ValueError, "preceding delivery"):
                check_replies.check(source.replace(before, after))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both fresh exchanges")
    def test_mm2_requires_the_owner_the_wake_and_both_exchanges(self):
        cases, atoms = [], {}
        for config, compact, placement in product(claim_orders(), (False, True), range(4)):
            data, _, _, proof = self.repeat(config, compact, placement)
            successor = proof["successor"]
            facts = release_facts(config, data, proof, atoms)
            cases.append((facts, ("Repeated", proof["decision"][0], proof["answer"], successor["key"][0],
                                  successor["client"], successor["key"][1])))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Repeated=48, withheld=48 * 69))


class SecondCall(ReleaseScenario):
    def second_call(self, config, compact, *, lost=False, refusal=False):
        held, data, log, first, decision = self.held(config, compact)
        original = config[1]
        client = original if config[2] else B if original == A else A
        released, _ = self.issue_fresh(data, held, "owner", decision, "release", 1130)
        asked, _ = self.issue_fresh(data, released, "agent", WAKE, "awake", 1136)
        claimed, request, second = self.take_last_unit(data, asked, client, compact, lost, refusal=refusal)
        return data, claimed, log, request, (original, first, RETURN), (client, second, "second-note")

    def start_last(self, data, asked, client):
        live = model_flat.live_start(self.client_read(asked, client, "prepare", 1142))
        claimed, won = self.issue_fresh(data, asked, client, next(live), "last", 1143, verdict=True)
        confirmed = self.client_read(claimed, client, "confirm-second", 1144)
        request = live.send(("last", won, confirmed))
        live.close()
        return claimed, request

    def take_last_unit(self, data, asked, client, compact, lost, *, refusal=False):
        claimed, request = self.start_last(data, asked, client)
        self.handler.status = 402 if refusal else 200
        response = ERROR if refusal else model_body.response_bytes(model_body.reports("last")[int(not compact)])
        second = None
        if lost:
            with patch.object(self.handler, "send_response", side_effect=ConnectionResetError), \
                    self.assertRaises(ConnectionResetError):
                helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
        else:
            status, body = helpers.exchange_bytes(self.handler, self.log, **request, response_body=response)
            fields = dict(self.read_flat(claimed, client, "save", 1145), client=client, status=status, data=body)
            second = model_flat.report(**fields, request=request) if refusal else model_flat.answer(**fields)
        data["provider"].append([216, helpers.read(self.log)[-1]])
        return claimed, request, second

    def missing_again(self, config=(A, A, False), compact=False, *, lost=False):
        data, claimed, log, request, first, (client, second, _) = self.second_call(config, compact, lost=lost)
        report = model_flat.report(**self.read_flat(claimed, client, "lost", 1146),
                                   client=client, request=request, status=None, data=None)
        again, _ = self.issue_fresh(data, claimed, client, report, "unknown", 1147)
        self.assertEqual(again[0], claimed[0])
        self.assertEqual(again[4][3], ["fresh", 2, 2, ["awake", "last"], []])
        self.assertEqual(again[5][4], claimed[5][4])
        self.assertEqual(again[5][5][1], TARGET[1:])
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        return data, again, [first, (client, second, "second-late")]


class TwoReports(SecondCall, unittest.TestCase):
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
        self.assertEqual(blind, without_exchanges(proof))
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


class SuccessorNote(SecondCall, unittest.TestCase):
    def finish(self, config=(A, A, False), compact=False, late_first=False, *, lost=False):
        data, claimed, log, _, first, second = self.second_call(config, compact)
        state = claimed
        for i, (role, command, ref) in enumerate((first, second) if late_first else (second, first)):
            prior = state
            state, _ = self.issue_fresh(data, state, role, command, ref, 1147 + 4 * i)
            if ref == RETURN:
                self.assertEqual(state[:4], prior[:4])
                self.assertEqual(state[5:], prior[5:])
            self.assertEqual(state[4][3], claimed[4][3])
            self.assertEqual(state[5][4], claimed[5][4])
            self.observe_release(state, data, 1148 + 4 * i)
            proof = worker.recover(**data)
            self.assertEqual(proof["answer"], RETURN if i or late_first else None)
            self.assertEqual(proof["phase"], "Noted" if i or not late_first else "Ask")
            self.assertEqual((proof["spent"], proof["proposal"]), (2, []))
            if proof["phase"] == "Noted":
                successor = proof["successor"]
                self.assertEqual((successor["answer"], successor["delivery"]), ("second-note", []))
                self.assertEqual(successor["value"], ["Ids", ["A", "C"]])
                self.assertEqual(state[0][3][1], ["Add", ["Did", "open_tasks", successor["value"]], claimed[0][3][1]])
        offer = model_flat.pack(state[2][1])
        self.assertEqual(offer, ["send.0", "fixture", "fresh", "awake", ["Number", 13],
                                 state[1][1], "second-note", ["Ids", ["A", "C"]]])
        self.refused(state, "helper", ["Start", [*offer[:6], RETURN, offer[7]]], 1155)
        sent, won = self.issue_fresh(data, state, "helper", ["Start", offer], "sent", 1156, verdict=not lost)
        if won:
            self.assertEqual((won["kind"], won["details"]), ("Started", ["sent"]))
            helpers.append(log, ["Accepted", self.run_id, offer, "sent"])
        rows = helpers.read(log)
        self.assertEqual(len(rows), 2 if lost else 3)
        self.assertEqual(rows[:2], [row for _, row in data["destination"]])
        if not lost:
            data["destination"].append([246, rows[-1]])
        self.observe_release(sent, data, 1157)
        self.assertEqual((self.handler.served, len(helpers.read(self.log))), (5, 5))
        self.assertEqual([row["request_deploy_id"] for row in helpers.read(self.log)[3:]], ["question", "awake"])
        self.assertTrue(self.primary.stopped)
        self.assertEqual(self.primary.accepted, [])
        self.assertEqual(self.alternate.accepted.count(("helper", "sent")), 1)
        self.refused(sent, "agent", WAKE, 1160)
        for role in (A, B):
            self.refused(sent, role, ["StartModel", *second[1][1:5]], 1160)
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(sent, role, "restart-" + role, 1160)))
        return data, sent

    def test_both_orders_and_lost_delivery_verdict(self):
        for config, compact, late_first in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, late_first=late_first):
                data, sent = self.finish(config, compact, late_first)
                lost, other = self.finish(config, compact, late_first, lost=True)
                self.assertEqual(sent, other)
                for field in ("original", "reply", "latest", "outage"):
                    self.assertEqual(lost[field], data[field])
                self.assertEqual(lost["destination"], data["destination"][:2])
                proof = fresh(data, worker.__name__)
                second = proof["successor"]
                self.assertEqual(proof["decision"][0], "release")
                self.assertEqual(proof["report"], "missing")
                self.assertEqual(second["key"], ["awake", "last"])
                self.assertEqual(second["delivery"], ["helper", "sent", 1156])
                self.assertEqual(second["destination"], "During")
                self.assertEqual(proof["timing"], ["During"] * 11)
                self.assertEqual(proof["writers"][-3:], [RETURN, "second-note", "sent"] if late_first
                                 else ["second-note", RETURN, "sent"])
                for view, writer, (_, row) in zip((proof, second), (RETURN, "second-note"), data["provider"][1:]):
                    self.assertEqual((view["answer"], view["provider"]), (writer, "During"))
                    self.assertEqual(bytes.fromhex(view["response"]), base64.b64decode(row["response_body"]))
                self.assertEqual(fresh(lost, worker.__name__), dict(proof, successor=dict(second, destination="Unknown")))
                blind = worker.recover(**dict(data, provider=data["provider"][:1]))
                self.assertEqual(blind, without_exchanges(proof))

    def test_first_connection_reset_leaves_only_the_second_response(self):
        data, asked = self.released_after_reset()
        data["outage"]["restored"] = 250
        claimed, _, second = self.take_last_unit(data, asked, B, compact=False, lost=False)
        offered, _ = self.issue_fresh(data, claimed, B, second, "second-note", 1147)
        self.observe_release(offered, data, 1148)
        proof = fresh(data, worker.__name__)
        self.assertEqual((proof["provider"], proof["answer"], proof["response"]), ("During", None, None))
        successor = proof["successor"]
        self.assertEqual((proof["spent"], successor["client"], successor["provider"]), (2, B, "During"))
        self.assertEqual(successor["response"], base64.b64decode(data["provider"][-1][1]["response_body"]).hex())
        self.assertEqual((successor["value"], successor["delivery"]), (["Ids", ["A", "C"]], []))
        self.assertEqual(self.handler.served, 5)

    def test_late_return_between_delivery_peek_and_take_invalidates_the_snapshot(self):
        data, claimed, log, _, first, second = self.second_call((A, A, False), False)
        peek, _ = self.issue_fresh(data, claimed, *second, 1147)
        current, _ = self.issue_fresh(data, peek, *first, 1148)
        signal = ["Start", peek[2][1]]
        result = model_delivery.delivery(peek[:6], current[:6], "helper", signal, "stale",
                                         run=self.run_id, height=1148, preferred=A)
        self.assertEqual(result, ("Ignored", current[:6], ["Quiet"], []))
        # A complete late write before the peek already appears in both
        # snapshots. Both serial orders allow Start, even at one height.
        start = ["Start", model_flat.pack(signal[1])]
        after, left = self.apply(current, "helper", start, "sent", 1148)
        started, right = self.apply(peek, "helper", start, "sent", 1148)
        before, _ = self.apply(started, *first, 1148)
        self.assertEqual((left["kind"], right["kind"]), ("Started", "Started"))
        self.assertEqual(after, before)
        self.observe_release(current, data, 1149)
        proof = worker.recover(**data)
        self.assertEqual((proof["answer"], proof["successor"]["delivery"]), (RETURN, []))
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])

    def test_both_private_slots_and_the_live_delivery_must_agree(self):
        _, state = self.finish()
        query = ["ReleaseHistory", TARGET]
        for position in (4, 5):
            partial = deepcopy(state)
            del partial[5][position]
            self.assertIsNone(self.issue(partial, "runner", query, "read", 1161))
        for path, value in (
                ((5, 5, 1, 0), "previous"), ((5, 5, 2, 2), "other-base"), ((5, 5, 2, 3, 3), ["Nil"]),
                ((5, 5, 2, 4, 4), ["Zero"]), ((5, 5, 2, 6), 1142), ((5, 5, 3, 0, 3), "claim"),
                ((5, 5, 3, 1, 1), 1), ((4, 3, 3, 1), "claim"), ((2, 1, 6), RETURN),
                ((2, 2), "new-send"), ((0, 3, 1, 2), ["Nil"])):
            with self.subTest(path=path):
                changed = deepcopy(state)
                # The table may share immutable terms between the job and the archive.
                changed[path[0]] = deepcopy(changed[path[0]])
                part = changed
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
                self.assertEqual(self.issue(changed, "runner", query, "read", 1161)[3], ["read", []])

    def test_substitutions_fail_even_with_matching_reader_copies(self):
        data, _ = self.finish()
        for path, value in (
                ((2,), 6), ((5, 0), "decision"), ((7, 1), "question"), ((7, 2, 2, 1), "claim"),
                ((7, 3, 1), 1), ((7, 3, 4), ["refusal"]), ((7, 4, 4), ["Number", 12]),
                ((7, 4, 6), RETURN), ((7, 4, 7), ["Ids", ["A"]]), ((7, 5), ["Ids", ["A", "C"]]),
                ((7, 6), 1142), ((7, 7), model_body.reports("last")[0]), ((7, 7, 3), "claim"),
                ((7, 8, 1), "new-send"), ((7, 8, 2), 1146)):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        for writer in ("last", RETURN, "second-note", "sent"):
            changed = deepcopy(data)
            for view in changed["latest"]["inclusions"][writer]["views"].values():
                view["term_sha256"] = "other"
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                worker.recover(**changed)
        first, second, last = data["destination"]
        for rows in ([first, second, last, last], [first, second, [244, last[1]]],
                     [first, second, [246, second[1]]], [first, second, [246, [*last[1][:-1], "new-send"]]]):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, destination=rows))

    def test_the_local_ask_is_identifiable_until_pause(self):
        data, sent = self.finish()
        row = data["destination"][-1][1]
        held, _ = self.apply(sent, "owner", ["Unknown", row[2], "sent"], "hold-fresh", 1161)
        done, _ = self.apply(held, "owner", ["Confirm", "hold-fresh", [row]], "confirmed", 1162)
        asked, result = self.apply(done, "agent", ["Step"], "following", 1163)
        self.assertEqual((result["kind"], result["state"][0][4], asked[2]), ("Ask", ["Model", ["Number", 14]], []))
        self.assertEqual(asked[4][3], sent[4][3])
        receipt = self.observe_release(asked, data, 1164)
        _, _, _, phase = worker.released(receipt, self.run_id, data["latest"]["read"], TARGET)
        self.assertEqual(phase[-1], [["hold-fresh", 1161], ["confirmed", 1162], ["following", 1163]])
        self.refused(asked, "agent", WAKE, 1167)
        rested, _ = self.apply(asked, "helper", ["Answer", ["Number", 14], ["Rests"]], "pause-fresh", 1168)
        receipt = self.observe_release(rested, data, 1169)
        old, decision, late, phase = worker.released(receipt, self.run_id, data["latest"]["read"], TARGET)
        self.assertEqual((old["key"], decision[0], late[0], phase), (TARGET[1:], "release", RETURN, ["Archived"]))
        with self.assertRaisesRegex(ValueError, "current release"):
            worker.recover(**data)
        self.refused(rested, "agent", WAKE, 1172)
        self.assertEqual(self.handler.served, 5)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the delivery evidence")
    def test_mm2_links_the_successor_and_destination_to_the_same_release(self):
        cases, atoms = [], {}
        for config, compact, late_first in product(claim_orders(), (False, True), (False, True)):
            data, _ = self.finish(config, compact, late_first)
            proof = worker.recover(**data)
            facts = release_facts(config, data, proof, atoms)
            cases.append((facts, ("Delivered", "release", RETURN, "second-note", "sent")))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Delivered=24, withheld=24 * sum(map(len, facts))))


class ConfirmationScenario(SecondCall):
    def through_ask(self, config=(A, A, False), compact=False, during=True, *, lost=False, same_height=False):
        data, claimed, log, _, first, second = self.second_call(config, compact)
        data["outage"]["restored"] = 300
        offered, _ = self.issue_fresh(data, claimed, *second, 1147)
        offer = model_flat.pack(offered[2][1])
        sent, verdict = self.issue_fresh(data, offered, "helper", ["Start", offer], "sent", 1148, verdict=not lost)
        # Construct the owner's statement independently, even when the
        # original helper never saw Started and made no delivery.
        statement = ["Accepted", self.run_id, offer, "sent"]
        if verdict:
            self.assertEqual((verdict["kind"], verdict["details"]), ("Started", ["sent"]))
            helpers.append(log, statement)
            data["destination"].append([236, helpers.read(log)[-1]])
        unknown = ["Unknown", offer, "sent"]
        confirm = ["Confirm", "hold-fresh", [statement]]
        held, _ = self.issue_fresh(data, sent, "owner", unknown, "hold-fresh", 1149)
        self.refused(held, "agent", ["Step"], 1150)
        self.refused(held, "owner", ["Confirm", "new-hold", [statement]], 1150)
        self.refused(held, "owner", ["Confirm", "hold-fresh", [data["destination"][1][1]]], 1150)
        self.refused(held, "helper", confirm, 1150)
        self.observe_release(held, data, 1150)
        prior = worker.recover(**data)
        self.assertIsNone(prior["answer"])
        self.assertEqual(prior["successor"]["status"], ["Held", "sent", "hold-fresh"])
        self.assertEqual(prior["successor"]["following"], [])
        state = held
        owner = ("owner", confirm, "confirmed")
        for i, command in enumerate((first, owner) if during else (owner, first)):
            at = 1153 if same_height else 1153 + 4 * i
            state, _ = self.issue_fresh(data, state, *command, at)
            if not same_height or i:
                self.observe_release(state, data, at + 1)
                current = worker.recover(**data)
                self.assertEqual(current["answer"], RETURN if i or during else None)
                self.assertEqual(current["successor"]["following"], [])
                expected = (["OwnerConfirmed", "sent", "hold-fresh", "confirmed"]
                            if i or not during else prior["successor"]["status"])
                self.assertEqual(current["successor"]["status"], expected)
                self.assertEqual((current["decision"], current["proposal"]), (prior["decision"], []))
        self.assertEqual(model_flat.pack(state[0][3])[1],
                         [["Did", "send.0", ["OwnerConfirmed", statement, "hold-fresh", "confirmed"]],
                          ["Did", "open_tasks", ["Ids", ["A", "C"]]], *model_flat.pack(claimed[0][3])[1]])
        asked, _ = self.issue_fresh(data, state, "agent", ["Step"], "following", 1161)
        self.assertEqual(asked[0][3], state[0][3])
        self.assertEqual((model_flat.pack(asked[0][4]), asked[2]), (["Model", ["Number", 14]], []))
        self.assertEqual(asked[4][3], ["fresh", 2, 2, ["awake", "last"], []])
        self.assertEqual((asked[5], asked[7]), (sent[5], sent[7]))
        self.observe_release(asked, data, 1162)
        for role, cmd in (("helper", ["Start", offer]), ("owner", unknown), ("owner", confirm),
                          ("agent", WAKE), ("agent", ["Step"]), first[:2], second[:2]):
            self.refused(asked, role, cmd, 1165)
        for role in (A, B):
            with self.assertRaises(ValueError):
                next(model_flat.live_start(self.client_read(asked, role, "restart-" + role, 1165)))
        self.assertEqual(self.handler.served, 5)
        self.assertEqual([row["request_deploy_id"] for row in helpers.read(self.log)[3:]], ["question", "awake"])
        self.assertEqual(helpers.read(log), [row for _, row in data["destination"]])
        self.assertEqual(len(data["destination"]), 2 if lost else 3)
        self.assertTrue(self.primary.stopped)
        self.assertEqual(self.primary.accepted, [])
        self.assertEqual(self.alternate.accepted.count(("helper", "sent")), 1)
        return data, asked, statement


class ConfirmedDelivery(ConfirmationScenario, unittest.TestCase):
    def test_owner_statement_and_local_step_cannot_prove_delivery(self):
        for config, compact, during in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, during=during):
                data, asked, statement = self.through_ask(config, compact, during)
                missed, other, claim = self.through_ask(config, compact, during, lost=True)
                self.assertEqual((asked, statement), (other, claim))
                for k in ("original", "reply", "latest", "outage"):
                    self.assertEqual(missed[k], data[k])
                self.assertEqual(missed["destination"], data["destination"][:2])
                proof = fresh(data, worker.__name__)
                later = proof["successor"]
                self.assertEqual((proof["spent"], proof["proposal"], proof["answer"]), (2, [], RETURN))
                self.assertEqual((proof["decision"][0], later["answer"]), ("release", "second-note"))
                self.assertEqual(later["status"], ["OwnerConfirmed", "sent", "hold-fresh", "confirmed"])
                self.assertEqual(later["following"], ["Ask", ["Number", 14], "following", 1161])
                self.assertEqual([proof["provider"], later["provider"], later["destination"]], ["During"] * 3)
                self.assertEqual(proof["timing"], ["During"] * 14)
                self.assertEqual(proof["writers"][-4:], ["hold-fresh", RETURN, "confirmed", "following"] if during
                                 else ["hold-fresh", "confirmed", RETURN, "following"])
                self.assertEqual(fresh(missed, worker.__name__), dict(proof, successor=dict(later, destination="Unknown")))

    def test_equal_heights_allow_the_late_answer_on_either_side_of_confirmation(self):
        for during in (False, True):
            data, _, _ = self.through_ask(during=during, same_height=True)
            proof = worker.recover(**data)
            self.assertEqual(proof["writers"].index(RETURN) < proof["writers"].index("confirmed"), during)
            self.assertEqual(proof["successor"]["status"][0], "OwnerConfirmed")

    def test_after_rollback_the_confirmation_survives_but_the_step_is_gone(self):
        for lost in (True, False):
            data, asked, statement = self.through_ask(lost=lost)
            proof = worker.recover(**data)
            rollback = ["Rollback", asked[1][1]]
            self.refused(asked, "owner", rollback, 1165)
            rested, _ = self.apply(asked, "helper", ["Answer", ["Number", 14], ["Rests"]], "paused", 1166)
            rolled, reply = self.apply(rested, "owner", rollback, "restored", 1167)
            self.assertEqual((reply["kind"], rolled[1][1], rolled[6]), ("Restored", "restored", []))
            self.assertEqual(rolled[0], rested[0])
            self.assertEqual(rolled[4:6], asked[4:6])
            self.refused(rolled, "agent", WAKE, 1168)
            self.refused(rolled, "helper", ["Start", statement[2]], 1168)
            _, receipt = self.apply(rolled, "runner", ["ReleaseHistory", TARGET], "after", 1168)
            _, decision, late, phase = worker.released(receipt, self.run_id, "after", TARGET)
            self.assertEqual((decision, late[0], phase), (proof["decision"], RETURN, ["Archived"]))
            view = self.read_status(rolled, 1169, [5, "awake", "last"])
            receipt = model_delivery_status.observation(view["result"], self.run_id, view["uri"],
                                                        view["read"], view["target"], "DeliveryStatus")
            self.assertEqual(receipt["details"][1][-1], proof["successor"]["status"])
            # The 402 reader cannot certify a second debit following a release.
            with self.assertRaisesRegex(ValueError, "first refusal"):
                model_delivery_status.recover(**view)

    def test_a_missing_note_stalls_only_the_reader_during_confirmation(self):
        data, claimed, _, _, first, second = self.second_call((A, A, False), False)
        offered, _ = self.issue_fresh(data, claimed, *second, 1147)
        offer = model_flat.pack(offered[2][1])
        started, _ = self.issue_fresh(data, offered, "helper", ["Start", offer], "sent", 1148)
        statement = ["Accepted", self.run_id, offer, "sent"]
        for pos in (4, 5):
            partial = deepcopy(started)
            saved = partial[5].pop(pos)
            for i, command in enumerate((
                    ("owner", ["Unknown", offer, "sent"], "hold-fresh"), first,
                    ("owner", ["Confirm", "hold-fresh", [statement]], "confirmed"),
                    ("agent", ["Step"], "following"))):
                partial, _ = self.apply(partial, *command, 1150 + i)
                self.assertIsNone(self.issue(partial, "runner", ["ReleaseHistory", TARGET], "read", 1154))
                self.assertNotIn(pos, partial[5])
                self.assertEqual(partial[4][3], started[4][3])
            restored = deepcopy(partial)
            restored[5][pos] = saved
            _, reply = self.apply(restored, "runner", ["ReleaseHistory", TARGET], "restored", 1155)
            _, _, late, phase = worker.released(reply, self.run_id, "restored", TARGET)
            self.assertEqual(late[0], RETURN)
            self.assertEqual(phase[-1], [["hold-fresh", 1150], ["confirmed", 1152], ["following", 1153]])
            rested, _ = self.apply(partial, "helper", ["Answer", ["Number", 14], ["Rests"]], "pause", 1156)
            self.assertNotIn(pos, rested[5])
            self.assertEqual(rested[6], [])

    def test_confirmation_must_immediately_follow_its_own_tool_result(self):
        _, asked, _ = self.through_ask()
        query = ["ReleaseHistory", TARGET]
        for pos in (4, 5):
            partial = deepcopy(asked)
            del partial[5][pos]
            self.assertIsNone(self.issue(partial, "runner", query, "read", 1165))
        for path, value in (
                ((0, 3, 1, 1, 2, 1, 1), "other-run"), ((0, 3, 1, 1, 2, 1, 3), "new-send"),
                ((0, 3, 1, 1, 2, 1, 2, 6), "new-note"), ((0, 3, 1, 1, 2, 2), "new-hold"),
                ((0, 3, 1, 1, 2, 3), "decision"), ((0, 3, 1, 2, 1, 2), ["Ids", ["A"]]),
                ((0, 3, 1, 2), asked[0][3][1]), ((0, 3, 1), ["Add", ["Rested"], asked[0][3][1]]),
                ((0, 2), ["At", ["Zero"]]), ((0, 4), ["Ready"]), ((4, 3, 1), 1), ((4, 2, "awake", 2), 1146),
                ((6, 0, 1), 1147), ((6, 1, 1), 1148), ((6, 2, 1), 1166), ((6,), asked[6][:2])):
            changed = deepcopy(asked)
            changed[path[0]] = deepcopy(changed[path[0]])
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(self.issue(changed, "runner", query, "read", 1165)[3], ["read", []])

    def test_a_relabelled_command_cannot_identify_the_continuation(self):
        data, _, _ = self.through_ask()
        for i, field, value in ((0, 0, "new-hold"), (1, 0, "release"), (2, 0, "left"),
                                (0, 1, 1147), (1, 1, True), (2, 1, 1156), (2, 1, 1165)):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                view["receipts"][0]["details"][1][7][9][i][field] = value
            with self.subTest(i=i, field=field), self.assertRaises(ValueError):
                worker.recover(**changed)
        for writer in ("hold-fresh", "confirmed", "following"):
            changed = deepcopy(data)
            for view in changed["latest"]["inclusions"][writer]["views"].values():
                view["term_sha256"] = "wrong"
            with self.subTest(writer=writer), self.assertRaises(ValueError):
                worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for independent confirmation checks")
    def test_mm2_requires_destination_and_confirmation_for_the_same_release(self):
        cases, atoms = [], {}
        for config, compact, during in product(claim_orders(), (False, True), (False, True)):
            data, _, statement = self.through_ask(config, compact, during)
            facts = release_facts(config, data, worker.recover(**data), atoms, statement=statement)
            cases.append((facts, ("Corroborated", "release", RETURN, "second-note", "sent",
                                  "hold-fresh", "confirmed", "following")))
            cases.extend(broken_relay_evidence(facts))
            missed, _, statement = self.through_ask(config, compact, during, lost=True)
            absent = release_facts(config, missed, worker.recover(**missed), atoms, statement=statement)
            self.assertEqual(absent, [fact for fact in facts if fact[0] != "Accepted"])
            cases.append((absent, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Corroborated=24, withheld=24 * (1 + sum(map(len, facts)))))


class ArchiveScenario(ConfirmationScenario):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _, _, _, cls.actors, cls.rows = control()

    def historical(self, state, data, at):
        """Ask separately, then name both positions to the runner in one command."""
        self.observe_release(state, data, at)
        view = self.read_status(state, at + 3, SUCCESSOR)
        separate = dict(data, delivery={k: view[k] for k in ("read", "result", "target")})
        same, result = self.submit(state, "runner", ["ReleaseHistory", TARGET, SUCCESSOR], "pair", at + 4)
        self.assertEqual(state, same)
        joint = dict(data, latest=dict(data["latest"], read="pair", result=result, paired=SUCCESSOR))
        return separate, joint

    def rollback(self, config=(A, A, False), compact=False, during=True, *, lost=False, add_task=False):
        data, asked, statement = self.through_ask(config, compact, during, lost=lost)
        live = worker.recover(**data)
        rested, _ = self.apply(asked, "helper", ["Answer", ["Number", 14], ["Rests"]], "paused", 1166)
        revision = "restored"
        if add_task:
            rested, added = self.apply(rested, "agent", ["AddD", asked[1][1]], "new-task", 1167)
            self.assertEqual(added["kind"], "Added")
            revision = "local-134"  # The next repair in the existing MM2 lesson names this writer.
        rolled, result = self.apply(rested, "owner", ["Rollback", asked[1][1]], revision, 1168)
        self.assertEqual((result["kind"], rolled[1][1], rolled[6]), ("Restored", revision, []))
        self.assertEqual(rolled[4:6], asked[4:6])
        self.refused(rolled, "agent", WAKE, 1168)
        self.refused(rolled, "helper", ["Start", statement[2]], 1168)
        # Neither the winning Step nor its finalization is in the surviving path.
        del data["latest"]["inclusions"]["following"], data["outage"]["observations"]["following"]
        separate, joint = self.historical(rolled, data, 1169)
        self.assertEqual(self.handler.served, 5)
        return rolled, separate, joint, statement, live

    def later_note(self, state):
        # The buffered turn and the two fresh attempts put this copy
        # six question numbers ahead of the original second lesson.
        for i, row in enumerate(self.rows[134:178], 135):
            command = model_flat.pack(row["signal"])
            if command[0] in ("Event", "Answer"):
                command[1][1] += 6
            kind, state, *_ = self.issue(state, self.actors[row["signer"]], command, row["deploy"], i * 10)
            self.assertEqual(kind, row["receipt"]["kind"], i)
        published = self.publish(state, 1790)
        decision = ["Decide", *published[2][2][1:3], "Augment"]
        active, _ = self.apply(published, "owner", decision, "adoption", 1800)
        self.assertEqual(active[1][:2], [4, "adoption"])
        event = ["Event", model_flat.pack(active[0][2][1]), "adoption", "query-send"]
        heard, _ = self.apply(active, "agent", event, "new-input", 1810)
        asked, _ = self.apply(heard, "agent", ["Step"], "new-step", 1820)
        client = B if self.controller.client == A else A  # The other role can already be retired.
        claimed, _, answer = self.exchange(asked, client, "new-start", 1831, 200)
        noted = self.lose_receipt(claimed, client, answer, "later-note", 1834)
        self.assertEqual(self.handler.served, 6)
        self.assertEqual(noted[4][3], ["new-input", 1, 2, ["new-step", "new-start"], []])
        return noted


class ArchivedDelivery(ArchiveScenario, unittest.TestCase):
    def test_independent_worker_checks_both_attempts_without_the_step(self):
        for config, compact, during in product(claim_orders(), (False, True), (False, True)):
            with self.subTest(config=config, compact=compact, during=during):
                rolled, separate, joint, statement, live = self.rollback(config, compact, during)
                other, missing, lost, claim, _ = self.rollback(config, compact, during, lost=True)
                self.assertEqual((rolled, statement), (other, claim))
                for name in ("original", "reply", "latest", "delivery", "outage"):
                    self.assertEqual(missing[name], separate[name])
                self.assertEqual(lost["latest"], joint["latest"])
                self.assertEqual(lost["destination"], joint["destination"][:2])
                # The in-memory handler timestamps each independent exchange.
                for a, b in zip(lost["provider"], joint["provider"], strict=True):
                    self.assertEqual((a[0], dict(a[1], time=None)), (b[0], dict(b[1], time=None)))
                expected = dict(live, phase="Archived", writers=live["writers"][:-1], timing=live["timing"][:-1],
                                successor=dict(live["successor"], following=None))
                self.assertEqual((expected["proposal"], expected["spent"], expected["answer"]), ([], 2, RETURN))
                self.assertEqual(expected["successor"]["status"], ["OwnerConfirmed", "sent", "hold-fresh", "confirmed"])
                absent = dict(expected, successor=dict(expected["successor"], destination="Unknown"))
                for sample, want in ((joint, expected), (separate, expected), (lost, absent), (missing, absent)):
                    self.assertEqual(fresh(sample, worker.__name__), want)
                blind = dict(joint, provider=joint["provider"][:1])
                self.assertEqual(worker.recover(**blind), without_exchanges(expected))

    def test_a_new_repair_and_new_debit_do_not_replace_either_archived_attempt(self):
        state, separate, joint, _, _ = self.rollback(add_task=True)
        proof = worker.recover(**joint)
        noted = self.later_note(state)
        head = model_flat.recover(**self.history(noted, [], "head", 1835), records=helpers.read(self.log)[5:])
        self.assertEqual((head["position"], head["earlier"], head["value"]), (6, SUCCESSOR, ["Ids", ["A", "D"]]))
        self.assertEqual(proof["successor"]["value"], ["Ids", ["A", "C"]])
        # Recover only the old input. Even the two separate reads can
        # straddle the newer Note. Its exchange belongs to the new input.
        refreshed = deepcopy(separate)
        del refreshed["delivery"]
        later, pair = self.historical(noted, refreshed, 1836)
        for sample in (pair, later, dict(separate, delivery=later["delivery"]),
                       dict(later, delivery=separate["delivery"])):
            self.assertEqual(fresh(sample, worker.__name__), proof)
        self.refused(noted, "agent", WAKE, 1841)

    def test_late_answer_between_reads_belongs_only_to_the_release_snapshot(self):
        data, state, _, _, first, second = self.second_call((A, A, False), False)
        data["outage"]["restored"] = 300
        state, _ = self.issue_fresh(data, state, *second, 1147)
        offer = model_flat.pack(state[2][1])
        row = ["Accepted", self.run_id, offer, "sent"]
        for i, command in enumerate((("helper", ["Start", offer], "sent"),
                                     ("owner", ["Unknown", offer, "sent"], "hold-fresh"),
                                     ("owner", ["Confirm", "hold-fresh", [row]], "confirmed"))):
            state, _ = self.issue_fresh(data, state, *command, 1148 + i)
        asked, _ = self.apply(state, "agent", ["Step"], "following", 1151)
        paused, _ = self.apply(asked, "helper", ["Answer", ["Number", 14], ["Rests"]], "pause", 1152)
        before, pair = self.historical(paused, deepcopy(data), 1153)
        proof = worker.recover(**before)
        self.assertEqual(proof, worker.recover(**pair))
        self.assertEqual((proof["answer"], proof["provider"]), (None, "During"))
        inconsistent = deepcopy(before)
        for view in inconsistent["latest"]["result"]["views"].values():
            view["receipts"][0]["details"][1][0] = 1146
        with self.assertRaisesRegex(ValueError, "predates"):
            worker.recover(**inconsistent)
        partial = deepcopy(paused)
        del partial[5][5]
        changed, result = self.apply(partial, "owner", ["Rollback", paused[1][1]], "restored", 1158)
        self.assertEqual((result["kind"], changed[1][1]), ("Restored", "restored"))
        self.assertNotIn(5, changed[5])
        rolled, _ = self.apply(paused, "owner", ["Rollback", paused[1][1]], "restored", 1158)
        late, _ = self.issue_fresh(data, rolled, *first, 1159)
        self.assertEqual((late[:4], late[5:]), (rolled[:4], rolled[5:]))
        after, joint = self.historical(late, data, 1160)
        updated = worker.recover(**joint)
        self.assertEqual((updated["answer"], updated["proposal"], updated["spent"]), (RETURN, [], 2))
        self.assertEqual(updated["successor"], proof["successor"])
        self.assertEqual(worker.recover(**dict(after, delivery=before["delivery"])), updated)
        self.assertEqual(worker.recover(**dict(before, delivery=after["delivery"])), proof)
        self.assertEqual(self.handler.served, 5)

    def test_both_reads_are_pinned_and_neither_can_supply_a_wake(self):
        state, separate, joint, _, _ = self.rollback()
        query = ["ReleaseHistory", TARGET, SUCCESSOR]
        self.refused(state, "helper", query, 1174)
        for position in (4, 5):
            partial = deepcopy(state)
            del partial[5][position]
            self.assertIsNone(self.issue(partial, "runner", query, "waiting", 1174))
            self.refused(partial, "agent", WAKE, 1174)
        for left, right in (([], SUCCESSOR), (TARGET, []), (TARGET, [5, "awake", "claim"]),
                            ([4, "question", "last"], SUCCESSOR), (TARGET, TARGET), (SUCCESSOR, TARGET)):
            self.assertEqual(self.issue(state, "runner", ["ReleaseHistory", left, right], "wrong", 1174)[3],
                             ["wrong", []])
        with self.assertRaises(ValueError):
            worker.recover(**dict(joint, delivery=separate["delivery"]))
        with self.assertRaises(ValueError):
            worker.recover(**dict(joint, latest=dict(joint["latest"], paired=[5, "awake", "claim"])))
        with self.assertRaises(ValueError):
            worker.recover(**dict(separate, delivery=dict(separate["delivery"], read="confirmed")))
        with self.assertRaises(ValueError):
            worker.recover(**dict(separate, delivery=joint["reply"]))
        for sample in (separate, joint):
            for writer in ("claim", "release", "last", "second-note", "sent", "hold-fresh", "confirmed"):
                bad = deepcopy(sample)
                for view in bad["latest"]["inclusions"][writer]["views"].values():
                    view["term_sha256"] = "wrong"
                with self.subTest(writer=writer), self.assertRaises(ValueError):
                    worker.recover(**bad)

    def test_substitution_in_all_four_copies_still_fails(self):
        _, separate, joint, _, _ = self.rollback()
        for sample, section, cases in (
                (separate, "delivery", (
                    ((0,), 1147), ((1, 2), "claim"), ((2,), 4), ((3, 0), "next"), ((3, 1), "last"),
                    ((4, 0), "question"), ((4, 1, 2), "other"), ((4, 1, 3, 1, 1), "restored"),
                    ((4, 1, 3, 3), []), ((4, 1, 3, 2, 1), "new-input"), ((4, 1, 4, 4), ["Number", 12]),
                    ((4, 1, 4, 7), ["Ids", ["A"]]), ((4, 3, 0, 3), "claim"), ((4, 3, 1, 3, 1), "claim"),
                    ((4, 3, 1, 4), ["refused"]), ((5, 1), "hold-fresh"), ((5, 2), "hold"), ((5, 3), "release"))),
                (joint, "latest", (
                    ((5, 2, 5), "last"), ((5, 2, 6), "unknown"), ((7, 1), "question"), ((7, 2, 2, 1), "claim"),
                    ((7, 3, 1), True), ((7, 4, 6), RETURN), ((7, 7, 3), "claim"), ((7, 8, 1), "other"),
                    ((7, 9, 0), "Held"), ((7, 9, 1), "new-send"), ((7, 9, 2), "hold"), ((7, 9, 3), "release")))):
            for path, value in cases:
                bad = deepcopy(sample)
                for view in bad[section]["result"]["views"].values():
                    part = view["receipts"][0]["details"][1]
                    for key in path[:-1]:
                        part = part[key]
                    part[path[-1]] = value
                with self.subTest(section=section, path=path), self.assertRaises(ValueError):
                    worker.recover(**bad)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the archived pair check")
    def test_mm2_corroborates_the_archived_pair_without_inventing_a_step(self):
        cases, atoms = [], {}
        for config, compact, during in product(claim_orders(), (False, True), (False, True)):
            _, _, joint, statement, _ = self.rollback(config, compact, during)
            facts = release_facts(config, joint, worker.recover(**joint), atoms, statement=statement)
            cases.append((facts, ("Archived", "release", RETURN, "second-note", "sent", "hold-fresh", "confirmed")))
            cases.extend(broken_relay_evidence(facts))
            _, _, missed, statement, _ = self.rollback(config, compact, during, lost=True)
            absent = release_facts(config, missed, worker.recover(**missed), atoms, statement=statement)
            self.assertEqual(absent, [fact for fact in facts if fact[0] != "Accepted"])
            cases.append((absent, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Archived=24, withheld=24 * (1 + sum(map(len, facts)))))


class HeadScenario(ArchiveScenario):
    def finish_head(self, state, tag, at):
        offer = model_flat.pack(state[2][1])
        started, _ = self.apply(state, "helper", ["Start", offer], tag + "-send", at)
        held, _ = self.apply(started, "owner", ["Unknown", offer, tag + "-send"], tag + "-hold", at + 1)
        statement = ["Accepted", self.run_id, offer, tag + "-send"]
        done, _ = self.apply(held, "owner", ["Confirm", tag + "-hold", [statement]], tag + "-owner", at + 2)
        return started, self.pause(done, tag, at + 3)

    def advance_head(self, state, offset=0, *, exchange=(200, False)):
        at = 1840 + 24 * offset
        started, paused = self.finish_head(state, "later" if not offset else f"later-{offset}", at)
        event = ["Event", model_flat.pack(paused[0][2][1]), "adoption", "query-send"]
        new = "another" if not offset else f"another-{offset}"
        heard, _ = self.apply(paused, "agent", event, new + "-input", at + 5)
        asked, _ = self.apply(heard, "agent", ["Step"], new + "-step", at + 6)
        client = B if self.controller.client == A else A
        claimed, _, answer = self.exchange(asked, client, new + "-start", at + 17, *exchange)
        noted = self.lose_receipt(claimed, client, answer, new + "-note", at + 20)
        return started, claimed, noted

    def after_refusal(self, refused, position, exchange):
        at = 1860 + 24 * (position - 7)
        proof = model_flat.recover(**self.history(refused, [], "refusal", at + 1))
        self.assertEqual((proof["position"], proof["status"]), (position, "Refused"))
        wake = ["ResumeModel", proof["event"], *proof["key"], proof["writer"]]
        asked, result = self.apply(refused, "agent", wake, "after-refusal", at + 8)
        self.assertEqual(result["kind"], "Ask")
        client = B if self.controller.client == A else A
        claimed, _, answer = self.exchange(asked, client, "after-start", at + 15, *exchange)
        return self.lose_receipt(claimed, client, answer, "after-note", at + 17)

    def discover(self, config=(A, A, False), compact=False, during=True, *, lost=False, isolated=False,
                 extra=0, refusal_at=None, exchange=(200, False)):
        rolled, _, explicit, statement, _ = self.rollback(config, compact, during, lost=lost, add_task=True)
        state = self.later_note(rolled)
        for offset in range(extra):
            position = 7 + offset
            if refusal_at == position - 1:
                state = self.after_refusal(state, refusal_at, exchange)
            else:
                outcome = (402, False) if refusal_at == position else (200, False)
                if refusal_at is None and offset == extra - 1:
                    outcome = exchange
                _, _, state = self.advance_head(state, offset, exchange=outcome)
        at = 1835 if not extra else 1861 + (extra - 1) * 24
        same, result = self.submit(state, "runner", ["ModelHistory", []], "head", at)
        self.assertEqual(same, state)
        head = dict(read="head", result=result)
        initial = dict(run=self.run_id, uri=explicit["uri"], head=head)
        command = fresh(initial, worker.__name__) if isolated else worker.head_lookup(**initial)[0]
        held = refusal_at is None and exchange[1]
        self.assertEqual(command, ["ReleaseHistory", "Held" if held else "Before", [6 + extra, *state[4][1]]])
        pages = []
        while True:
            read = "links" if not pages else f"links-{len(pages)}"
            same, linked = self.submit(state, "runner", command, read, at + 1)
            self.assertEqual(same, state)
            page = linked["views"]["observer"]["receipts"][0]["details"][1]
            if command[1] == "Held":
                self.assertEqual(page[0], "Held")
                page = page[-1]
            if page[:1] != ["TooFar"]:
                break
            pages.append(dict(read=read, result=linked))
            initial["pages"] = pages
            command = fresh(initial, worker.__name__) if isolated else worker.head_lookup(**initial)[0]
            at += 1
        # Only the submission evidence, timing and service observations
        # survive. Follow the returned keys for the two earlier reads too.
        latest = dict(read=read, result=linked, inclusions=explicit["latest"]["inclusions"])
        receipt, target, newer = worker.linked_pair(**initial, latest=latest)
        old, *_ = worker.released(receipt, self.run_id, read, target, paired=newer["earlier"])
        reply = self.read_status(state, at + 2, old["earlier"])
        value = model_delivery_status.observation(reply["result"], self.run_id, initial["uri"], reply["read"],
                                                  reply["target"], "DeliveryStatus")
        previous = [old["earlier"][0] - 1, *value["details"][1][3]]
        original = self.lookup(state, previous, writer=explicit["buffer"], height=at + 3)
        data = dict(explicit, head=head, latest=latest)
        if pages:
            data["pages"] = pages
        for name, view in (("reply", reply), ("original", original)):
            data[name] = dict(inclusions=explicit[name]["inclusions"],
                              **{key: view[key] for key in ("read", "target", "result")})
        return state, data, command, explicit, statement

    def compare_linked_histories(self, extra, action, *, refusal_at=None, exchange=(200, False)):
        cases, atoms = [], {}
        history = dict(extra=extra, refusal_at=refusal_at, exchange=exchange)
        for config, compact, during in product(claim_orders(), (False, True), (False, True)):
            state, data, command, explicit, statement = self.discover(config, compact, during, **history)
            proof = worker.recover(**data)
            previous = dict(proof)
            if command[1] == "Held":
                self.assertEqual(previous.pop("held")["key"], command[2][1:])
            self.assertEqual(previous, worker.recover(**explicit))
            facts = release_facts(config, data, proof, atoms, statement=statement, lookup=command)
            cases.append((facts, (action, "release", RETURN, "second-note", "sent", "hold-fresh", "confirmed")))
            cases.extend(broken_relay_evidence(facts))
            other, missed, lookup, _, claim = self.discover(config, compact, during, lost=True, **history)
            self.assertEqual((state, command, statement), (other, lookup, claim))
            unknown = worker.recover(**missed)
            self.assertEqual(unknown, dict(proof, successor=dict(proof["successor"], destination="Unknown")))
            absent = release_facts(config, missed, unknown, atoms, statement=claim, lookup=lookup)
            self.assertEqual(absent, [fact for fact in facts if fact[0] != "Accepted"])
            cases.append((absent, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, {action: 24, "withheld": 24 * (1 + sum(map(len, facts)))})


class FromHead(HeadScenario, unittest.TestCase):
    def test_two_links_from_a_newer_head_recover_the_same_pair(self):
        state, data, command, explicit, _ = self.discover(isolated=True)
        proof = fresh(data, worker.__name__)
        self.assertEqual(proof, worker.recover(**explicit))
        self.assertEqual((proof["proposal"], proof["spent"], proof["successor"]["following"]), ([], 2, None))
        self.assertEqual(proof["successor"]["value"], ["Ids", ["A", "C"]])
        direct = self.issue(state, "runner", ["ReleaseHistory", TARGET, SUCCESSOR], "compare", 1836)
        self.assertEqual(self.issue(state, "runner", command, "compare", 1836), direct)
        self.assertEqual(self.handler.served, 6)

    def test_a_new_send_preserves_the_anchor_but_a_new_note_moves_it(self):
        state, data, command, explicit, _ = self.discover()
        started, claimed, noted = self.advance_head(state)
        for at, source in enumerate((started, claimed, noted), 1861):
            read = f"delayed-{at}"
            same, result = self.submit(source, "runner", command, read, at)
            self.assertEqual(same, source)
            delayed = dict(data, latest=dict(data["latest"], read=read, result=result))
            if source is noted:
                with self.assertRaisesRegex(ValueError, "missing linked pair"):
                    worker.recover(**delayed)
            else:
                self.assertEqual(worker.recover(**delayed), worker.recover(**explicit))
        self.assertEqual(noted[4][0], 7)
        self.assertEqual(self.issue(noted, "runner", command, "stale", 1865)[3], ["stale", []])
        self.refused(noted, "agent", WAKE, 1866)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the two history links")
    def test_mm2_requires_both_links_the_old_statement_and_a_real_acceptance(self):
        self.compare_linked_histories(0, "Linked")

    def test_missing_slots_wait_but_the_intact_slots_are_still_readable(self):
        state, data, command, _, _ = self.discover()
        reads = {4: ["ReleaseHistory", TARGET], 5: ["DeliveryStatus", SUCCESSOR], 6: ["ModelHistory", []]}
        for missing in reads:
            partial = deepcopy(state)
            del partial[5][missing]
            self.assertIsNone(self.issue(partial, "runner", command, "links", 1837))
            for position, signal in reads.items():
                if position != missing:
                    kind, same, _, (_, value) = self.issue(partial, "runner", signal, "intact", 1838)
                    self.assertEqual((kind, same), (signal[0], partial))
                    self.assertTrue(value)
            self.refused(partial, "agent", WAKE, 1839)
        for which in ("head", "latest"):
            empty = deepcopy(data)
            for view in empty[which]["result"]["views"].values():
                view["receipts"] = []
            with self.assertRaisesRegex(ValueError, "all four reads empty"):
                worker.recover(**empty)
        with self.assertRaisesRegex(ValueError, "second debit needs the first refusal"):
            model_delivery_status.recover(**self.read_status(state, 1840, SUCCESSOR))

    def test_pinned_head_and_both_private_links_are_required(self):
        state, _, command, _, _ = self.discover()
        for role in ("agent", "owner", "helper", A, B):
            self.refused(state, role, command, 1837)
        for anchor in ([], SUCCESSOR, [6, "awake", "new-start"], [6, "new-step", "last"]):
            result = self.issue(state, "runner", ["ReleaseHistory", "Before", anchor], "wrong", 1837)
            self.assertEqual(result[3], ["wrong", []])
        for path, value in (
                ((4, 0), 7), ((4, 1), SUCCESSOR[1:]), ((5, 6, 0), SUCCESSOR[1:]),
                ((5, 6, 1), []), ((5, 6, 1), TARGET[1:]), ((5, 6, 1), ["awake", "claim"]),
                ((5, 6, 2, 1, 2, 1), "last"), ((5, 6, 2, 3, 2, 2), "awake"), ((5, 6, 2, 6), 1838),
                ((5, 6, 3, 1, 1), 2), ((5, 5, 1), []), ((5, 5, 1), ["question", "last"]),
                ((5, 5, 1), SUCCESSOR[1:]), ((5, 5, 0), TARGET[1:]), ((5, 4, 0), SUCCESSOR[1:]),
                ((4, 2, "claim", 1, 2, 5), "last")):
            changed = deepcopy(state)
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.subTest(path=path, value=value):
                result = self.issue(changed, "runner", command, "links", 1837)
                self.assertEqual(result, ("ReleaseHistory", changed, ["Quiet"], ["links", []]))

    def test_consistent_reader_substitutions_cannot_join_the_wrong_pair(self):
        _, data, _, explicit, _ = self.discover()
        for which, changes in (
                ("head", (((1,), SUCCESSOR), ((2,), 7), ((3,), []), ((3,), TARGET[1:]), ((3, 1), "claim"),
                          ((4, 1, 4, 6), "new-note"), ((4, 1, 4, 6), "confirmed"),
                          ((4, 1, 3, 3, 9, 2, 3), "owner"), ((4, 1, 3, 3, 10, 2), ["Ids", ["A", "D"]]),
                          ((4, 1, 3, 3, -1), ["Rested"]), ((4, 3, 1, 3, 1), "last"))),
                ("latest", (((0,), 1834), ((1,), SUCCESSOR), ((1, 2), "last"), ((2,), 7),
                            ((3, 0), "question"), ((5, 2, 6), "other"), ((7, 1), "new-step"),
                            ((7, 2, 2, 1), "new-start"), ((7, 9, 3), "owner")))):
            for path, value in changes:
                changed = deepcopy(data)
                for view in changed[which]["result"]["views"].values():
                    part = view["receipts"][0]["details"][1]
                    for key in path[:-1]:
                        part = part[key]
                    part[path[-1]] = value
                with self.subTest(which=which, path=path, value=value), self.assertRaises(ValueError):
                    worker.recover(**changed)
            changed = deepcopy(data)
            for view in changed[which]["result"]["views"].values():
                view["term_sha256"] = "other"
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        for latest in (explicit["latest"], dict(data["latest"], target=TARGET), dict(data["latest"], paired=SUCCESSOR)):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, latest=latest))
        blind = worker.recover(**dict(data, provider=data["provider"][:1]))
        self.assertEqual((blind["provider"], blind["successor"]["provider"], blind["proposal"]),
                         ("Unknown", "Unknown", []))
        with self.assertRaises(ValueError):
            worker.recover(**dict(data, provider=[*data["provider"][:2], [216, helpers.read(self.log)[5]]]))


class AcrossNotes(HeadScenario, unittest.TestCase):
    def test_first_gap_keeps_the_unspent_unit_and_recovers_the_older_pair(self):
        snapshots = []
        for code in (None, 402, 200):
            state, data, command, explicit, _ = self.discover(extra=1, exchange=(code, True), isolated=True)
            self.assertEqual(command, ["ReleaseHistory", "Held", [7, "another-step", "another-start"]])
            self.assertEqual(self.handler.served, 6 + int(code is not None))
            proof = fresh(data, worker.__name__)
            held = proof.pop("held")
            self.assertEqual(proof, worker.recover(**explicit))
            self.assertEqual((proof["spent"], proof["answer"], proof["proposal"]), (2, RETURN, []))
            self.assertEqual((held["key"], held["spent"], held["report"]), (command[2][1:], 1, "another-note"))
            self.assertEqual((held["provider"], held["answer"], held["response"]), (None, None, None))
            if code is not None:
                row = helpers.read(self.log)[-1]
                self.assertEqual(bytes.fromhex(held["request_body"]), base64.b64decode(row["body"]))
                self.assertEqual(row["status"], code)
            snapshots.append((state, data["head"], data["latest"], held))
            balance = model_flat.recover(**self.read_flat(state, "runner", "balance", 1900), limit=2)
            self.assertEqual((balance["reason"], balance["remaining"], balance["command"]), ("NoReply", 1, []))
            self.refused(state, "agent", ["ResumeModel", *state[2][1:5]], 1901)
            self.refused(state, "agent", WAKE, 1901)
            self.refused(state, "owner", ["Rollback", "adoption"], 1901)
            for client in (A, B):
                self.refused(state, client, command, 1901)
                with self.assertRaises(ValueError):
                    next(model_flat.live_start(self.client_read(state, client, "blocked", 1901)))
        self.assertEqual(snapshots[0], snapshots[1])
        self.assertEqual(snapshots[0], snapshots[2])

    def test_held_page_is_a_snapshot_even_if_late_bytes_and_closure_follow(self):
        state, data, command, explicit, _ = self.discover(extra=5, exchange=(200, True), isolated=True)
        pin, head = worker.head_lookup(self.run_id, data["uri"], data["head"])
        self.assertEqual(command, ["ReleaseHistory", "Continue", 11, [6, *state[5][6][0]]])
        step, start = head["key"]
        number = ["Number", head["number"]]
        raw = base64.b64decode(helpers.read(self.log)[-1]["response_body"])
        answer = ["AnswerModel", number, head["event"], step, [head["repair"], head["recipe"]],
                  start, ["Wants", "open_tasks"], model_body.pack(start, raw)]
        late = self.lose_receipt(state, head["client"], answer, "new-late", 1960)
        self.assertEqual((state[:2], state[3:]), (late[:2], late[3:]))
        _, result = self.submit(late, "runner", pin, "new-peek", 1961)
        new_page = dict(read="new-peek", result=result)
        decision = ["SupersedeModel", number, head["event"], step, head["repair"], start, head["writer"], "owner"]
        closed, receipt = self.apply(late, "owner", decision, "new-owner", 1962)
        self.assertEqual((receipt["kind"], closed[4][:2]), ("Superseded", late[4][:2]))
        # Closure changed neither position nor key. A new Held read must still fail.
        _, stale = self.submit(closed, "runner", pin, "stale", 1963)
        with self.assertRaisesRegex(ValueError, "missing first-debit hold"):
            worker.head_lookup(self.run_id, data["uri"], data["head"], [dict(read="stale", result=stale)])
        _, result = self.submit(closed, "runner", command, "finish", 1964)
        latest = dict(data["latest"], read="finish", result=result)
        for pages, writer, body in ((data["pages"], None, None), ([new_page], "new-late", raw.hex())):
            proof = fresh(dict(data, pages=pages, latest=latest), worker.__name__)
            held = proof.pop("held")
            self.assertEqual((held["answer"], held["response"], held["provider"]), (writer, body, None))
            self.assertEqual(held["height"], 1961 if writer else 1958)
            self.assertEqual(proof, worker.recover(**explicit))
            self.assertNotEqual(proof["response"], body)
            self.assertEqual(proof["proposal"], [])

    def test_held_pin_needs_the_same_live_and_archived_report(self):
        state, data, command, _, _ = self.discover(extra=1, exchange=(200, True))
        for path, value in (((2, 4), "other"), ((2, 5), 1859), ((2, 7, 0), "other"),
                            ((4, 3, 1), 2), ((5, 7, 2, 2), "other"), ((5, 7, 3, 0), ["HTTP", "402"]),
                            ((0, 3, 1), ["Nil"]), ((0, 4, 1), ["Zero"]), ((1, 1), "restored")):
            # Change only one store, even when the table shares the frozen repair by reference.
            changed = [deepcopy(field) for field in state]
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(self.issue(changed, "runner", command, "bad", 1863)[3], ["bad", []])
        for position in range(4, 8):
            missing = deepcopy(state)
            del missing[5][position]
            self.assertIsNone(self.issue(missing, "runner", command, "wait", 1863))
            other = [] if position != 7 else [6, *state[5][6][0]]
            self.assertTrue(self.issue(missing, "runner", ["ModelHistory", other], "ok", 1864)[3][1])
        self.assertEqual(self.issue(state, "runner", ["ReleaseHistory", "Before", command[2]], "no", 1863)[3],
                         ["no", []])
        body = model_body.reports("another-start")[0]
        for index, value in ((1, "other"), (2, 1859), (3, ["new", 1861, model_body.reports("claim")[0]]),
                             (3, ["new", 1863, body]), (3, [RETURN, 1861, body]), (3, ["adoption", 1861, body])):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                view["receipts"][0]["details"][1][index] = value
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the first-debit hold")
    def test_mm2_links_the_live_hold_to_the_earlier_delivery_without_a_refusal(self):
        self.compare_linked_histories(1, "DuringHold", exchange=(200, True))

    def test_an_empty_worker_can_cross_several_first_debits_without_old_targets(self):
        for extra in (1, 2, 4):
            state, data, command, explicit, _ = self.discover(extra=extra, isolated=True)
            self.assertEqual(set(data["latest"]), {"result", "read", "inclusions"})
            proof = fresh(data, worker.__name__)
            self.assertEqual(proof, worker.recover(**explicit))
            self.assertEqual((proof["spent"], proof["proposal"], proof["successor"]["following"]), (2, [], None))
            self.assertEqual(proof["successor"]["value"], ["Ids", ["A", "C"]])
            direct = self.issue(state, "runner", ["ReleaseHistory", TARGET, SUCCESSOR], "compare", 1970)
            kind, same, effect, (_, (tag, path, pair)) = self.issue(state, "runner", command, "compare", 1970)
            self.assertEqual((kind, same, effect, tag, pair), ("ReleaseHistory", state, ["Quiet"], "Via", direct[3][1]))
            self.assertEqual([row[0][0] for row in path], list(range(5 + extra, 5, -1)))
            self.assertTrue(all(row[7][7] == ["Ids", ["A", "D"]] for row in path))
            self.assertEqual(self.handler.served, 6 + extra)
            self.refused(state, "agent", WAKE, 1971)
        blind = worker.recover(**dict(data, provider=data["provider"][:1], destination=data["destination"][:2]))
        self.assertEqual((blind["provider"], blind["successor"]["provider"], blind["successor"]["destination"]),
                         ("Unknown", "Unknown", "Unknown"))
        with self.assertRaisesRegex(ValueError, "second debit needs the first refusal"):
            model_delivery_status.recover(**self.read_status(state, 1972, SUCCESSOR))

    def test_find_the_release_while_refused_and_before_the_next_send(self):
        for extra, positions in ((1, [6]), (2, [7, 6])):
            state, data, command, explicit, _ = self.discover(extra=extra, refusal_at=7, isolated=True)
            self.assertEqual(state[2][0], "Reported" if extra == 1 else "Offered")
            self.assertEqual(command, ["ReleaseHistory", "Before", [6 + extra, *state[4][1]]])
            tag, path, pair = self.issue(state, "runner", command, "linked", 1890)[3][1]
            direct = self.issue(state, "runner", ["ReleaseHistory", TARGET, SUCCESSOR], "direct", 1890)
            self.assertEqual((tag, [row[0][0] for row in path], pair), ("Via", positions, direct[3][1]))
            audit = fresh(data, worker.__name__)
            self.assertEqual(audit, worker.recover(**explicit))
            self.assertEqual((audit["spent"], audit["proposal"], audit["successor"]["following"]), (2, [], None))
            self.assertEqual(self.handler.served, 6 + extra)
            self.refused(state, "agent", WAKE, 1891)
            changed = deepcopy(state)
            changed[5][7][3][0] = ["NoReply"]
            self.assertEqual(self.issue(changed, "runner", command, "wrong", 1892)[3], ["wrong", []])
            if extra == 1:
                _, result = self.submit(changed, "runner", ["ModelHistory", []], "unknown", 1893)
                held, _ = worker.head_lookup(self.run_id, data["uri"], dict(read="unknown", result=result))
                self.assertEqual(held, ["ReleaseHistory", "Held", command[2]])
                # Changing the immutable outcome alone cannot create a live hold.
                self.assertEqual(self.issue(changed, "runner", held, "wrong", 1894)[3], ["wrong", []])

    def test_second_debit_head_requires_the_private_report_and_both_endpoints(self):
        state, data, command, _, _ = self.discover(extra=2, refusal_at=7)
        partial = deepcopy(state)
        del partial[5][7]
        self.assertIsNone(self.issue(partial, "runner", command, "waiting", 1890))
        self.assertTrue(self.issue(partial, "runner", ["ModelHistory", []], "head", 1891)[3][1])
        for side in (1, 2):
            split = deepcopy(partial)
            split[5][8][3][1][4][side] = [state[5][7][0], "different", 1860]
            self.assertEqual(self.issue(split, "runner", command, "split", 1892)[3], ["split", []])
        for path, value in (((7, 0, 0), "new-step"), ((7, 0, 1), "new-start"), ((7, 2, 2), "wrong"),
                            ((7, 2, 3), 1859), ((8, 3, 1, 4), []), ((8, 3, 0, 3), "last")):
            changed = deepcopy(state)
            part = changed[5]
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            self.assertEqual(self.issue(changed, "runner", command, "bad", 1893)[3], ["bad", []])
        for path, value in (((0, 4), "different"), ((0, 5), 1859), ((0, 6), ["NoReply"]),
                            ((0, 0, 2), "other"), ((0, 1, 0), "other"), ((0, 3, 1), 0)):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1][1]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_exhausted_reports_find_the_release_without_a_third_start(self):
        unknown = []
        for code, lost in ((402, False), (None, True), (402, True), (200, True)):
            state, data, command, explicit, _ = self.discover(
                extra=2, refusal_at=7, exchange=(code, lost), isolated=True)
            self.assertEqual(command, ["ReleaseHistory", "Before", [8, "after-refusal", "after-start"]])
            _, head = worker.head_lookup(self.run_id, data["uri"], data["head"])
            self.assertEqual((head["status"], head["spent"], head["provider"]),
                             ("NoReply" if lost else "Refused", 2, None))
            self.assertEqual(self.handler.served, 7 if code is None else 8)
            if lost:
                unknown.append((state, data["head"], data["latest"]))
            balance = model_flat.recover(**self.read_flat(state, "runner", "balance", 1890), limit=2)
            self.assertEqual((balance["reason"], balance["remaining"], balance["command"], balance["summary"][0]),
                             ("NoReply" if lost else "Exhausted", 0, [], 1 if lost else 2))
            kind, same, effect, (_, (tag, path, pair)) = self.issue(state, "runner", command, "linked", 1891)
            direct = self.issue(state, "runner", ["ReleaseHistory", TARGET, SUCCESSOR], "direct", 1891)
            self.assertEqual((kind, same, effect), ("ReleaseHistory", state, ["Quiet"]))
            self.assertEqual((tag, [entry[0][0] for entry in path], pair), ("Via", [7, 6], direct[3][1]))
            audit = fresh(data, worker.__name__)
            self.assertEqual(audit, worker.recover(**explicit))
            self.assertEqual((audit["spent"], audit["answer"], audit["proposal"]), (2, RETURN, []))
            self.refused(state, "agent", WAKE, 1892)
            self.refused(state, "agent", ["ResumeModel", *state[2][1:5]], 1892)
            self.refused(state, "agent", ["Step"], 1892)
            for client in (A, B):
                with self.assertRaises(ValueError):
                    next(model_flat.live_start(self.client_read(state, client, "blocked", 1892)))
        self.assertEqual(unknown[0], unknown[1])
        self.assertEqual(unknown[0], unknown[2])

    def test_exhausted_head_counts_the_first_refusal_against_the_page(self):
        for exchange, position in product(((402, False), (200, True)), (10, 11, 12)):
            state, data, command, explicit, _ = self.discover(
                extra=position - 6, refusal_at=position - 1, exchange=exchange)
            self.assertEqual(worker.recover(**data), worker.recover(**explicit))
            if position == 10:
                self.assertNotIn("pages", data)
                tag, path, _ = self.issue(state, "runner", command, "full", 2000)[3][1]
                self.assertEqual((tag, [row[0][0] for row in path]), ("Via", [9, 8, 7, 6]))
            else:
                page, = data["pages"]
                tag, _, count, path = page["result"]["views"]["observer"]["receipts"][0]["details"][1]
                self.assertEqual((tag, count), ("TooFar", position))
                self.assertEqual([row[0][0] for row in path], list(range(position - 1, position - 6, -1)))
                self.assertEqual(command, ["ReleaseHistory", "Continue", position, path[-1][0]])

    def test_late_bytes_on_the_exhausted_hold_do_not_replace_the_old_answer(self):
        state, data, command, explicit, _ = self.discover(extra=6, refusal_at=11, exchange=(200, True))
        _, head = worker.head_lookup(self.run_id, data["uri"], data["head"])
        step, start = head["key"]
        body = model_body.pack(start, base64.b64decode(helpers.read(self.log)[-1]["response_body"]))
        number = ["Number", head["number"]]
        answer = ["AnswerModel", number, head["event"], step, [head["repair"], head["recipe"]],
                  start, ["Wants", "open_tasks"], body]
        after = self.lose_receipt(state, head["client"], answer, "held-answer", 2010)
        self.assertEqual((after[:2], after[3:]), (state[:2], state[3:]))
        read = self.observe(after, 2011, step)
        receipt = read["receipt"]
        tag, report, at, linked, late = receipt["details"][1]
        self.assertEqual((tag, report, at, late), ("Held", head["writer"], head["at"], ["held-answer", 2010, body]))
        current = model_claim.recover(**dict(read, receipt=dict(receipt, details=[read["read"], linked])))
        self.assertEqual(current["key"], head["key"])
        _, result = self.submit(after, "runner", command, "last-page", 2012)
        latest = dict(data["latest"], read="last-page", result=result)
        audit = fresh(dict(data, latest=latest), worker.__name__)
        self.assertEqual(audit, worker.recover(**explicit))
        self.assertEqual((audit["answer"], audit["proposal"]), (RETURN, []))
        self.assertNotEqual(audit["response"], model_body.response_bytes(body).hex())
        self.refused(after, "owner", ["SupersedeModel", number, head["event"], step, head["repair"],
                                      start, report, "owner"], 2013)
        self.refused(after, "owner", ["Rollback", head["repair"]], 2014)

    def test_exhausted_head_still_requires_the_first_402_and_its_context(self):
        for exchange in ((402, False), (200, True)):
            state, data, command, _, _ = self.discover(extra=2, refusal_at=7, exchange=exchange)
            missing = deepcopy(state)
            del missing[5][7]
            self.assertIsNone(self.issue(missing, "runner", command, "waiting", 1890))
            self.assertTrue(self.issue(missing, "runner", ["ModelHistory", []], "head", 1890)[3][1])
            for path, value in (((7, 3, 0), ["NoReply"]), ((7, 2, 2), "someone-else"),
                                ((8, 2, 1, 1), "other-base"), ((8, 2, 1, 2, 1), ["Zero"]),
                                ((8, 2, 1, 2, 2, 3), ["Nil"]), ((8, 2, 1, 0, 1), 1868),
                                ((8, 3, 1, 4), []), ((8, 3, 0), ["HTTP", "200"])):
                changed = deepcopy(state)
                part = changed[5]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
                with self.subTest(path=path, exchange=exchange):
                    self.assertEqual(self.issue(changed, "runner", command, "bad", 1891)[3], ["bad", []])
            for side in (1, 2):
                split = deepcopy(missing)
                split[5][8][3][1][4][side] = [state[5][7][0], "other", 1860]
                self.assertEqual(self.issue(split, "runner", command, "split", 1892)[3], ["split", []])
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                view["receipts"][0]["details"][1][1][0][6] = ["NoReply"]
            with self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_an_intervening_402_and_its_answer_cannot_stand_for_a_release(self):
        newest, data, command, explicit, _ = self.discover(extra=3, refusal_at=7, isolated=True)
        self.assertEqual(command, ["ReleaseHistory", "Before", [9, *newest[4][1]]])
        tag, path, pair = self.issue(newest, "runner", command, "linked", 1920)[3][1]
        direct = self.issue(newest, "runner", ["ReleaseHistory", TARGET, SUCCESSOR], "direct", 1920)
        self.assertEqual((tag, pair, pair[-1][0]), ("Via", direct[3][1], "Archived"))
        self.assertEqual([row[0][0] for row in path], [8, 7, 6])
        self.assertEqual(path[1][4:6], ["another-note", 1860])
        evidence = fresh(data, worker.__name__)
        self.assertEqual(evidence, worker.recover(**explicit))
        self.assertEqual((evidence["spent"], evidence["proposal"], evidence["successor"]["following"]), (2, [], None))
        refusal, answer = ([i, *newest[5][i][0]] for i in (7, 8))
        self.assertEqual(self.issue(newest, "runner", ["ReleaseHistory", refusal, answer], "bad", 1920)[3], ["bad", []])
        status = model_delivery_status.recover(**self.read_status(newest, 1921, answer))
        self.assertEqual((status["key"], status["phase"][0]), (answer[1:], "OwnerConfirmed"))
        self.refused(newest, "agent", WAKE, 1922)

    def test_a_summary_cannot_replace_or_relabel_the_private_402(self):
        state, _, command, _, _ = self.discover(extra=3, refusal_at=7)
        partial = deepcopy(state)
        del partial[5][7]
        self.assertIsNone(self.issue(partial, "runner", command, "wait", 1920))
        self.assertEqual(self.issue(partial, "runner", ["ReleaseHistory", TARGET, SUCCESSOR],
                                    "direct", 1921)[3][1][-1][0], "Archived")
        # The report is unavailable. A contradiction in the two
        # endpoints is still visible before attempting its lookup.
        for index in (1, 2):
            split = deepcopy(partial)
            split[5][8][3][1][4][index] = [[*state[5][7][0]], "other-report", 1860]
            self.assertEqual(self.issue(split, "runner", command, "split", 1921)[3], ["split", []])
        for path, value in (
                ((7, 0, 0), "awake"), ((7, 0, 1), "last"), ((7, 1, 1), "claim"),
                ((7, 2, 1, 0, 2, 1), "last"), ((7, 2, 1, 1), "restored"), ((7, 2, 1, 2, 1), ["Zero"]),
                ((7, 2, 1, 2, 2, 2, 1), "fresh"), ((7, 2, 1, 2, 2, 3), ["Nil"]),
                ((7, 2, 2), "other-report"), ((7, 2, 3), 1859), ((7, 3, 0), ["NoReply"]),
                ((7, 3, 0, 2), "00"), ((7, 3, 1, 1), 2), ((7, 3, 1, 3), SUCCESSOR[1:]),
                ((8, 1, 0), "new-step"), ((8, 1, 1), "new-start"), ((8, 2, 1, 1), 1871),
                ((8, 3, 1, 4), []), ((8, 3, 1, 4, 0), 2), ((8, 3, 1, 4, 1, 0, 0), "awake"),
                ((8, 3, 1, 4, 2, 0, 1), "last"), ((8, 3, 1, 4, 2, 1), "other-report")):
            changed = deepcopy(state)
            slot = changed[5][path[0]] = deepcopy(state[5][path[0]])
            for key in path[1:-1]:
                slot = slot[key]
            slot[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(self.issue(changed, "runner", command, "bad", 1921)[3], ["bad", []])

    def test_worker_checks_the_402_even_if_all_readers_agree(self):
        _, data, _, _, _ = self.discover(extra=3, refusal_at=7)
        for path, value in (
                ((1, 0, 0), 6), ((1, 0, 1), "other"), ((1, 0, 2), "other"),
                ((1, 1, 0), "other"), ((1, 1, 1), "other"), ((1, 2, 2, 1), "last"),
                ((1, 3, 1), 12), ((1, 4), "other-report"), ((1, 5), 1859),
                ((1, 6), ["NoReply"]), ((1, 6, 2), "00"), ((1, 7, 0), "fresh"),
                ((1, 7, 1), 2), ((1, 7, 3, 1), "last"), ((0, 11, 1, 4), [])):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                part = view["receipts"][0]["details"][1][1]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        for other in ("confirmed", "later-note", "adoption", "head"):
            changed = deepcopy(data)
            for view in changed["latest"]["result"]["views"].values():
                answer, refusal, _ = view["receipts"][0]["details"][1][1]
                refusal[4] = other
                for endpoint in answer[11][1][4][1:]:
                    endpoint[1] = other
            with self.subTest(writer=other), self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_a_page_is_bounded_and_keeps_the_refusal_with_its_answer(self):
        for extra, refusal_at, positions in ((5, None, [10, 9, 8, 7, 6]), (6, 7, [11, 10, 9, 8, 7]),
                                             (7, 7, [12, 11, 10, 9, 8, 7])):
            state, data, command, explicit, _ = self.discover(extra=extra, refusal_at=refusal_at)
            page, = data["pages"]
            tag, at, count, path = page["result"]["views"]["observer"]["receipts"][0]["details"][1]
            self.assertEqual((tag, [row[0][0] for row in path]), ("TooFar", positions))
            self.assertEqual(count, 6 + extra)
            self.assertEqual(command, ["ReleaseHistory", "Continue", count, path[-1][0]])
            self.assertEqual(worker.recover(**data), worker.recover(**explicit))
            self.refused(state, "helper", command, at + 1)
            # The first read cannot wait on a slot beyond the boundary.
            partial = deepcopy(state)
            del partial[5][positions[-1] - 1]
            first = ["ReleaseHistory", "Before", [count, *state[4][1]]]
            self.assertEqual(self.issue(partial, "runner", first, "page", at)[3][1][0], "TooFar")
            self.assertIsNone(self.issue(partial, "runner", command, "continue", at + 1))
            for cursor in ([], first[2], [2, *command[3][1:]], [*command[3][:2], "other"]):
                self.assertEqual(self.issue(state, "runner", [*command[:3], cursor], "bad", at + 1)[3], ["bad", []])
        started, _, moved = self.advance_head(state, extra)
        self.assertTrue(self.issue(started, "runner", command, "same", 2040)[3][1])
        self.assertEqual(self.issue(moved, "runner", first, "moved", 2040)[3], ["moved", []])
        _, result = self.submit(moved, "runner", command, "continued", 2040)
        latest = dict(data["latest"], read="continued", result=result)
        self.assertEqual(worker.recover(**dict(data, latest=latest)), worker.recover(**explicit))
        self.refused(moved, "agent", WAKE, 2041)

    def test_resume_between_new_notes_and_after_rollback(self):
        state, data, _, explicit, _ = self.discover(extra=12, refusal_at=7, lost=True)
        first, _ = data["pages"]
        initial = dict(run=self.run_id, uri=data["uri"], head=data["head"], pages=[first])
        command = fresh(initial, worker.__name__)
        self.assertEqual(command, ["ReleaseHistory", "Continue", 18, [13, *state[5][13][0]]])
        _, _, newer = self.advance_head(state, 12)
        _, result = self.submit(newer, "runner", command, "another-page", 2149)
        tag, _, count, path = result["views"]["observer"]["receipts"][0]["details"][1]
        self.assertEqual((tag, count, path[-1][0][0]), ("TooFar", 19, 7))
        initial["pages"].append(dict(read="another-page", result=result))
        command = fresh(initial, worker.__name__)
        self.assertEqual(command, ["ReleaseHistory", "Continue", 19, [7, *state[5][7][0]]])
        self.assertEqual(self.issue(state, "runner", command, "behind", 2150)[3], ["behind", []])
        _, _, later = self.advance_head(newer, 13)
        _, paused = self.finish_head(later, "final", 2180)
        rolled, result = self.apply(paused, "owner", ["Rollback", "adoption"], "back", 2185)
        self.assertEqual((result["kind"], rolled[4:6], rolled[4][0]), ("Restored", paused[4:6], 20))
        for current in (later, rolled):
            _, result = self.submit(current, "runner", command, "after", 2186)
            latest = dict(data["latest"], read="after", result=result)
            moving = dict(data, pages=initial["pages"], latest=latest)
            proof = fresh(moving, worker.__name__)
            self.assertEqual(proof, worker.recover(**explicit))
            self.assertEqual((proof["proposal"], proof["successor"]["destination"]), ([], "Unknown"))
            for view in result["views"].values():
                pair = view["receipts"][0]["details"][1][2]
                self.assertEqual(pair[2], 20)
                pair[2] = 18
            with self.assertRaisesRegex(ValueError, "count decreased"):
                worker.recover(**moving)
        for floor in (7, 21, True, "19", [19, *newer[4][1]]):
            bad = [*command[:2], floor, command[3]]
            self.assertEqual(self.issue(rolled, "runner", bad, "bad", 2187)[3], ["bad", []])
        partial = deepcopy(rolled)
        del partial[5][7]
        self.assertIsNone(self.issue(partial, "runner", command, "waiting", 2188))
        self.assertTrue(self.issue(partial, "runner", ["ModelHistory", []], "head", 2189)[3][1])
        self.refused(partial, "agent", WAKE, 2190)

    def test_restart_needs_each_page_in_order_from_the_original_pin(self):
        state, data, command, explicit, _ = self.discover(extra=12, refusal_at=7, isolated=True, lost=True)
        first, second = data["pages"]
        proof = fresh(data, worker.__name__)
        self.assertEqual(proof, worker.recover(**explicit))
        self.assertEqual((proof["proposal"], proof["successor"]["destination"]), ([], "Unknown"))
        self.assertEqual(command, ["ReleaseHistory", "Continue", 18, [7, *state[5][7][0]]])
        for pages in ([], [first], [second], [second, first], [first, first], [first, second, second]):
            with self.assertRaises(ValueError):
                worker.recover(**dict(data, pages=pages))
        # A real runner receipt under the same count is insufficient if
        # its cursor skipped the boundary established by the first page.
        wrong = [*command[:3], [9, *state[5][9][0]]]
        _, result = self.submit(state, "runner", wrong, "shorter", 2160)
        self.assertEqual(result["views"]["observer"]["receipts"][0]["details"][1][0], "Via")
        latest = dict(data["latest"], read="shorter", result=result)
        with self.assertRaises(ValueError):
            worker.recover(**dict(data, pages=[first], latest=latest))
        for index, path, value in (
                (0, (1, 1), 1800), (0, (1, 2), 19), (1, (1, 2), 17), (1, (1, 2), True),
                (0, (1, 3, -1, 1, 0), "wrong"), (1, (1, 3, -1, 4), "wrong"),
                (1, (1, 3, 0, 0, 1), "wrong"), (1, (0,), "wrong")):
            changed = deepcopy(data)
            for view in changed["pages"][index]["result"]["views"].values():
                part = view["receipts"][0]["details"]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(index=index, path=path), self.assertRaises(ValueError):
                worker.recover(**changed)
        with self.assertRaises(ValueError):
            worker.recover(**dict(explicit, pages=[first]))

    def test_only_the_pinned_path_can_reach_the_owner(self):
        state, data, command, _, _ = self.discover(extra=1)
        for position in range(4, 8):
            partial = deepcopy(state)
            del partial[5][position]
            self.assertIsNone(self.issue(partial, "runner", command, "wait", 1865))
            target = [6, *state[5][6][0]] if position == 7 else []
            self.assertTrue(self.issue(partial, "runner", ["ModelHistory", target], "ok", 1866)[3][1])
            self.refused(partial, "agent", WAKE, 1867)
        for position in range(4, 8):
            for column in (0, 1):
                for component in (0, 1):
                    if position == 4 and column == 1:
                        continue  # Below the release. The worker checks it against the buffered reply.
                    changed = deepcopy(state)
                    changed[5][position][column][component] = SUCCESSOR[1 + component] if position == 7 else "another"
                    with self.subTest(position=position, column=column, component=component):
                        self.assertEqual(self.issue(changed, "runner", command, "bad", 1865)[3], ["bad", []])
        for path, value in (
                ((5, 6, 2, 1, 2, 1), "last"), ((5, 6, 2, 3, 2, 2), "awake"),
                ((5, 6, 3, 0, 3), "last"), ((5, 6, 3, 1, 3), SUCCESSOR[1:]),
                ((5, 6, 3, 1, 1), 2), ((5, 6, 3, 1, 4), ["prior"]),
                ((4, 2, "new-step", 1), "sent"), ((4, 2, "new-step", 2), 1858),
                ((4, 2, "claim", 1, 2, 5), "last")):
            changed = deepcopy(state)
            part = changed
            for key in path[:-1]:
                part = part[key]
            part[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(self.issue(changed, "runner", command, "bad", 1865)[3], ["bad", []])
        _, _, moved = self.advance_head(state, 1)
        _, result = self.submit(moved, "runner", command, "stale", 1885)
        with self.assertRaisesRegex(ValueError, "missing linked pair"):
            worker.recover(**dict(data, latest=dict(data["latest"], read="stale", result=result)))

    def test_exchanging_a_link_in_every_observation_cannot_join_the_path(self):
        _, data, _, _, _ = self.discover(extra=2)
        for which, changes in (
                ("head", (((3, 0), "new-step"), ((3, 1), "new-start"), ((4, 1, 3, 3, 2, 2, 2), "hold-fresh"))),
                ("latest", (((1,), []), ((1, 0, 0, 0), 6), ((1, 0, 0, 1), "awake"), ((1, 0, 0, 2), "last"),
                            ((1, 0, 1, 0), "awake"), ((1, 0, 1, 1), "last"), ((1, 0, 2, 2, 1), "last"),
                            ((1, 0, 6), True), ((1, 0, 6), 31), ((1, 0, 6), 999),
                            ((1, 0, 7, 6), "second-note"), ((1, 0, 10, 2), 1871),
                            ((1, 0, 11, 0, 3), "claim"), ((1, 0, 12, 3), "confirmed"),
                            ((1, 1, 0, 1), "another-step"), ((1, 1, 1, 1), "claim"),
                            ((1, 1, 7, 7), ["Ids", ["A", "C"]]), ((1, 1, 11, 1, 1), 2),
                            ((2, 1, 2), "last"), ((2, 2), 7), ((2, 7, 2, 2, 1), "new-start")))):
            for path, value in changes:
                changed = deepcopy(data)
                for view in changed[which]["result"]["views"].values():
                    part = view["receipts"][0]["details"][1]
                    for key in path[:-1]:
                        part = part[key]
                    part[path[-1]] = value
                with self.subTest(which=which, path=path, value=value), self.assertRaises(ValueError):
                    worker.recover(**changed)

    def test_even_matching_statements_cannot_reuse_a_repair_writer(self):
        _, data, _, _, _ = self.discover(extra=1)
        for writer in ("adoption", "local-134", "local-169", "local-173"):
            changed = deepcopy(data)
            for view in changed["head"]["result"]["views"].values():
                statement = view["receipts"][0]["details"][1][4][1][3][3][2][2]
                self.assertEqual(statement[3], "later-owner")
                statement[3] = writer
            for view in changed["latest"]["result"]["views"].values():
                status = view["receipts"][0]["details"][1][1][0][12]
                self.assertEqual(status[3], "later-owner")
                status[3] = writer
            with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "reused repair writer"):
                worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the three history links")
    def test_mm2_needs_the_intervening_note_and_both_owner_statements(self):
        self.compare_linked_histories(1, "Traced")

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the refusal comparison")
    def test_mm2_matches_the_actual_refusal_to_both_summary_endpoints(self):
        self.compare_linked_histories(3, "Across402", refusal_at=7)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the two earlier heads")
    def test_mm2_follows_the_refusal_before_another_input(self):
        for extra in (1, 2):
            self.compare_linked_histories(extra, "Across402", refusal_at=7)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the exhausted heads")
    def test_mm2_keeps_the_second_refusal_distinct_from_a_missing_reply(self):
        self.compare_linked_histories(2, "Second402", refusal_at=7, exchange=(402, False))
        self.compare_linked_histories(2, "Unanswered", refusal_at=7, exchange=(200, True))
