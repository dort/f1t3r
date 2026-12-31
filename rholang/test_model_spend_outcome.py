"""Lose both the decision and the previous key before the helper takes a Note."""
import base64
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_spend_outcome as controller,
               model_spend_supersede_worker as worker, test_model_spend_supersede as original)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_return import broken_relay_evidence
from .test_model_spend_page_race import FULL, STOP
from .test_model_spend_recheck_race import HOLD, NOTE, Host
from .test_model_spend_return import decode, fresh_recovery
from .test_trial_check import receipt, row


class Reads(original.Reads):
    model = controller.MODEL


def evidence(grant, settled, view, result):
    """The verdict and handler logs are comparison inputs only. The worker sees neither."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def arrival(tag, rows):
        row, = rows
        return (tag, str(len(rows)), atom(row["request_deploy_id"]), atom(base64.b64decode(row["body"]).hex()),
                str(row["status"]), atom(base64.b64decode(row["response_body"]).hex()))

    opened = grant.live.views[1][0]
    release, _ = view
    _, pin, count, _, record, decision, (late, _, old_body), phase = release
    _, (_, _, lost, _), _, (_, (event, spent, _, (old, first), _)) = record
    kind, step, (_, _, (_, start, _), _), (source, used, cap, key, _), *details = phase
    before, after = result["first"], result["second"]
    facts = [
        ("Wake", atom(opened[1]), atom(opened[5]), atom(opened[7][1])),
        ("Release", str(count), atom(pin), atom(decision), atom(event), str(spent), atom(old), atom(first),
         atom(lost), atom(late), atom(model_body.response_bytes(old_body).hex())),
        arrival("Original", grant.logs[0]),
        ("First", str(before["number"]), *map(atom, before["key"]), atom(before["report"][0]),
         atom(before["late"][0]), atom(before["request_body"]), "Unknown" if before["provider"] is None else "Known"),
        ("Debit", atom(source), str(used), str(cap), *map(atom, key)),
        arrival("Following", grant.logs[1]),
        ("Second", str(after["number"]), *map(atom, after["key"]), atom(result["decision"]),
         atom(after["request_body"]), "Unknown" if after["provider"] is None else "Known"),
    ]
    if kind == "Noted":
        offer, _, _, body, delivery, _ = details
        facts.extend([
            (kind, atom(step), atom(start), atom(offer[6]), atom(offer[7]), atom(model_body.response_bytes(body).hex()),
             "Claimed" if delivery else "Unclaimed"),
            ("Note", atom(settled[2][1][6]), atom(model_flat.pack(settled[0])[3][1][0][2])),
            ("RestoredNote", atom(after["note"]), atom(after["value"]), atom(after["client_response"]["body"]),
             after["delivery_status"][0], after["destination"]),
        ])
        yield facts, ("Noted", atom(offer[6]))
    else:
        writer, _, (sender, _, body) = details
        facts.extend([
            (kind, atom(step), atom(start), atom(writer), atom(sender), atom(model_body.response_bytes(body).hex())),
            ("ModelReported", atom(settled[2][4]), settled[2][6][0]),
            ("RestoredHold", atom(after["report"][0]), atom(after["late"][0]),
             atom(model_body.response_bytes(after["late"][2]).hex()), after["status"]),
        ])
        yield facts, ("Held", atom(writer), atom(sender))
    yield from broken_relay_evidence(facts)


class OutcomeTests(original.SupersedeFixture):
    model = controller.MODEL
    reads = Reads

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        test = cls()
        cls.grant = test.granted(cls.sample)
        cls.noted = test.settle(cls.grant, "note38")
        cls.held = test.settle(cls.grant, "lost38")

    def settle(self, grant, writer):
        answer = grant.successor
        role = grant.before["client"]
        if writer == "lost38":
            report = ["ReportModel", *answer[1:6], ["NoReply"]]
            return self.apply(grant.won, role, report, writer, 21059, "ModelReported")
        return self.apply(grant.won, role, answer, writer, 21059, "Note")

    def outcome(self, state, edit=None):
        reads = Reads(state, 21300, edit)
        result = worker.outcome(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual((len(reads.commands), reads.commands[0]), (15, ["SpendOutcome"]))
        # Independent two-read control with the same observation height.
        control = original.Reads(state, 21299)
        control([("runner", ["ModelHistory", []])])
        _, _, count, link, _ = control.views[0]
        control([("runner", ["SpendPrior", [count - 1, *link]])])
        self.assertEqual(reads.views[0], control.views[1])
        self.assertEqual(result["target"], [15, *link])
        return reads.views[0], result

    def test_one_query_for_both_winners_and_the_hold(self):
        cases = []
        for race, mode, style in product(((FULL, True), (FULL, False), (STOP, False)),
                                         ("Augment", "Replace"), (0, 1)):
            sample = self.prefix.interrupt(*race, style, mode)
            grant = self.granted(sample, style=1 - style)
            copy, old = decode(sample[1]["prepared"])
            for winner in ("note38", "other", "lost38"):
                with self.subTest(race=race, mode=mode, style=style, winner=winner):
                    settled = self.settle(grant, winner)
                    state = self.apply(settled, copy["signer"], old, copy["deploy"], 21060, "LateAnswer")
                    if winner == "lost38":
                        state = self.apply(state, grant.before["client"], grant.successor, "note38", 21061, "LateAnswer")
                    else:
                        self.check_rules(sample[0], grant.won, grant.successor, settled)
                    self.apply(state, grant.before["client"], grant.successor, "duplicate", 21062, "Ignored")
                    view, result = self.outcome(state)
                    first, second = result["first"], result["second"]
                    for item, (row,) in zip((first, second), grant.logs, strict=True):
                        self.assertEqual(item["request_body"], base64.b64decode(row["body"]).hex())
                        self.assertIsNone(item["provider"])
                        self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                    self.assertEqual(first["late"][0], copy["deploy"])
                    if winner == "lost38":
                        self.assertEqual(state[:2], grant.won[:2])
                        self.assertEqual(second["report"][0], winner)
                        self.assertEqual(second["late"][0], "note38")
                        self.assertFalse({"note", "value", "delivery"} & second.keys())
                        self.assertEqual(result, worker.interrupted(RUN, Reads(state, 21300), [], capacity=CAPACITY))
                    else:
                        self.assertEqual((second["status"], second["note"]), ("Noted", winner))
                        self.assertEqual(second["delivery_status"], ["Offered"])
                        self.assertEqual(second["client_response"]["body"],
                                         base64.b64decode(grant.logs[1][0]["response_body"]).hex())
                    cases.extend(evidence(grant, settled, view, result))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_outcome.mm2", cases)
            self.assertEqual(counts, dict(Noted=24, Held=12, withheld=2280))

    def test_delivery_progress_and_the_boundary_after_pause(self):
        state = self.noted
        with self.assertRaisesRegex(ValueError, "archived release"):
            worker.recover(RUN, original.Reads(state, 21300), [], capacity=CAPACITY)
        offer = model_flat.pack(state[2][1])
        for at, (role, command, writer, kind, expected) in enumerate((
            ("helper", ["Start", offer], "send38", "Started", ["Started", "send38"]),
            ("owner", ["Unknown", offer, "send38"], "hold38", "Held", ["Held", "send38", "hold38"]),
            ("owner", ["Confirm", "hold38", [["Accepted", RUN, offer, "send38"]]], "owner38", "Recorded",
             ["OwnerConfirmed", "send38", "hold38", "owner38"]),
            ("agent", ["Step"], "local39", "Ask", ["OwnerConfirmed", "send38", "hold38", "owner38"]),
        ), 21100):
            state = self.apply(state, role, command, writer, at, kind)
            _, result = self.outcome(state)
            second = result["second"]
            self.assertEqual(second["delivery_status"], expected)
            self.assertEqual(second["destination"], "Unknown")
            self.assertEqual(second["following"], ["Ask", ["Number", 39], writer, at] if kind == "Ask" else [])
        paused = self.apply(state, "helper", ["Answer", ["Number", 39], ["Rests"]], "pause39", 21104, "Pause")
        with self.assertRaisesRegex(ValueError, "missing SpendOutcome"):
            worker.outcome(RUN, Reads(paused, 21300), [], capacity=CAPACITY)
        archived = worker.recover(RUN, original.Reads(paused, 21300), [], capacity=CAPACITY)
        for key in ("key", "request_body", "note", "client_response", "delivery", "value"):
            self.assertEqual(archived["second"][key], second[key])

    def test_first_peek_pins_the_offer_or_the_hold_through_all_fourteen_gaps(self):
        offer = model_flat.pack(self.noted[2][1])
        for initial, actor, command, writer, kind in (
            (self.noted, "helper", ["Start", offer], "send38", "Started"),
            (self.held, self.grant.before["client"], self.grant.successor, "late38", "LateAnswer"),
        ):
            _, expected = self.outcome(initial)
            for gap in range(1, 15):
                reads = Reads(initial, 21300)

                def advance(commands):
                    if len(reads.commands) == gap:
                        reads.state = self.apply(initial, actor, command, writer, 21300 + gap, kind)
                        reads.height += 1
                    return reads(commands)

                with self.subTest(kind=kind, gap=gap):
                    self.assertEqual(worker.outcome(RUN, advance, [], capacity=CAPACITY), expected)
                    self.assertIsNot(reads.state, initial)
            current = worker.outcome(RUN, Reads(reads.state, 21400), [], capacity=CAPACITY)
            if kind == "Started":
                self.assertEqual(current["second"]["delivery_status"], ["Started", writer])
            else:
                self.assertEqual(current["second"]["late"][0], writer)

    def test_no_open_grant_and_no_inference_from_a_missing_private_reply(self):
        def peek(state, role="runner"):
            return issue(self.model, state, role, ["SpendOutcome"], "reader", 21300)

        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(self.noted, role), ("Ignored", self.noted, ["Quiet"], []))
        for state in (self.sample[0].state, self.grant.held, self.grant.awake, self.grant.won):
            self.assertEqual(peek(state), ("SpendOutcome", state, ["Quiet"], ["reader", []]))
        for state in (self.noted, self.held):
            note, send = state[5][14][2][4][6], state[5]["sends"][14][1][1]
            private = [(5, n) for n in range(13, 17)] + [(5, "sends", n) for n in range(13, 16)]
            for path in [*private, (8, (note, send))]:
                missing = deepcopy(state)
                store = missing
                for index in path[:-1]:
                    store = store[index]
                del store[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(peek(missing))
        for path, wrong in (((4, 3, 1), 1), ((4, 3, 3, 1), "other"), ((5, 16, 1, 0), "wake38"),
                            ((5, 16, 2, 2), "other"), ((5, 16, 2, 4, 6), "other"), ((2, 1, 6), "other")):
            # The table shares the offer object between job and slot.
            # Replace just one store, as a single changed record would.
            changed = deepcopy(self.noted)
            changed[2] = deepcopy(self.noted[2])
            value = changed
            for index in path[:-1]:
                value = value[index]
            value[path[-1]] = wrong
            with self.subTest(path=path):
                self.assertEqual(peek(changed)[3], ["reader", []])

    def test_reject_changed_observations_without_using_the_missing_verdict(self):
        for path, wrong in (
            ((0, 1, 0), 13), ((0, 2), 17), ((0, 5, 2, 6), "other"), ((0, 7, 0), "Ask"),
            ((0, 7, 1), "other"), ((0, 7, 2, 2, 1), "other"), ((0, 7, 3, 1), 1),
            ((0, 7, 4, 5), "old"), ((0, 7, 4, 6), "s38"), ((0, 7, 4, 7), ["Ids", ["A", "D"]]),
            ((0, 7, 5), ["other"]), ((0, 7, 6), 21054), ((0, 7, 6), 21301), ((0, 7, 7, 3), "other"),
            ((0, 7, 8), ["helper", "s38", 21100]), ((0, 7, 8), ["helper", "send38", 21058]),
            ((0, 7, 9), [["hold38", 21100]]), ((1, 7, 9, 3), "other"),
        ):
            def edit(command, reply):
                if command == ["SpendOutcome"]:
                    value = reply["details"][1]
                    for index in path[:-1]:
                        value = value[index]
                    value[path[-1]] = wrong

            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.outcome(RUN, Reads(self.noted, 21300, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.outcome(RUN, Reads(self.noted, 21300), [], capacity=64)

    def test_same_command_after_either_script_with_no_verdict_or_worker_files(self):
        for name in (NOTE, HOLD):
            # Only the controller copy used by this test gets the extra read.
            with patch.object(Host.script, "MODEL", self.model):
                host = Host(name)
                result = host.run(name)
            original_read = receipt(host.trace, 51)
            reads, proof = fresh_recovery(host.state, dict(capacity=CAPACITY), pages=Reads,
                                          recover=worker.outcome, height=original_read["height"])
            self.assertEqual(len(reads.commands), 15)
            self.assertEqual(reads.commands[0], ["SpendOutcome"])
            self.assertEqual(reads.views[0], original_read["details"][1])
            first, second = proof["first"], proof["second"]
            self.assertEqual(first["client"], second["client"])
            self.assertEqual([len(bytes.fromhex(item["request_body"])) for item in (first, second)],
                             result["request_bytes"])
            writer = second["note"] if name == NOTE else second["report"][0]
            self.assertEqual(writer, row(host.trace, 47)["deploy"])

    def test_rendered_route_and_successor_guards(self):
        source = self.model.install(RUN, model_clients.KEYS, preferred="clientA")
        check_replies.check(source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for name, old, new in (
            ("entry", 'actor == "runner"', 'actor == "helper"'),
            ("entry", "journal <<- cell", "journal <- cell"),
            ("entry", "index <<- archive", "index <- archive"),
            ("entry", "index, height, *result", "index, 0, *result"),
            ("spendOutcome", "grant == [step, start]", "true"),
            ("spendOutcome", "lookupNote!(index, []", "lookupNote!(index, grant"),
            ("spendOutcome", "debit == index.nth(3)", "true"),
            ("spendOutcome", "count - 1", "count"),
            ("spendOutcome", "old, first]", "first, old]"),
            ("spendOutcome", 'kind == "Reported"', 'kind == "Ask"'),
            ("spendOutcome", "grant == [ask, winner]", "true"),
            ("releasePhase", "index, key, input", "index, [], input"),
            ("answeredAgain", "link == previous", "true"),
            ("answeredAgain", "store == original", "true"),
            ("answeredAgain", "start == winner", "true"),
            ("answeredAgain", "if (valid)", "if (true)"),
            ("answeredAgain", "delivery, steps])", "[], steps])"),
        ):
            offset = source.index('["SpendOutcome"]') if name == "entry" else source.index("contract " + name + "(")
            changed = source[:offset] + source[offset:].replace(old, new, 1)
            self.assertNotEqual(source, changed)
            with self.subTest(name=name, old=old), self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                check_replies.check(changed)
