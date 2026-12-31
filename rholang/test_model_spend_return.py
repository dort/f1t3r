"""Lose the guarded winner after saving its answer for question 37, before publication."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_flat,
               model_past_repair_worker as general, model_past_worker as past, model_repair_race,
               model_spend_audit as audit, model_spend_page_race as guarded, model_window)
from .activation_race import READERS
from .model_repair_race import CAPACITY
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import start
from .test_model_return import EXPIRED, PENDING, broken_relay_evidence
from .test_model_spend_page import Pages
from .test_model_spend_page_race import FULL, STOP, PageHost
from .test_model_spend_race import SpendChecks, eligible_probe
from .test_query_start import CHECKOUT
from .test_trial_check import receipt
from .transport import ROOT


def decode(prepared):
    copy = json.loads(prepared)
    (_, answer), _ = json.JSONDecoder().raw_decode(copy["term"].split("entry!(", 1)[1])
    return copy, answer


def fresh_recovery(state, data, *, pages=Pages, recover=audit.saved_return, height=21000):
    """Replay only the verified runner replies and surviving evidence in an empty directory."""
    reads = pages(state, height)
    transcript = []

    def capture(commands):
        replies = reads(commands)
        transcript.append([commands, replies])
        return replies

    proof = recover(RUN, capture, [], **data)
    code = f"""
import json, sys
sys.path.insert(0, sys.argv[1])
from {recover.__module__} import {recover.__name__} as recover
run, transcript, data = json.load(sys.stdin)
def batch(commands):
    expected, replies = transcript.pop(0)
    if [list(pair) for pair in commands] != expected:
        raise ValueError("different runner command")
    return replies
result = recover(run, batch, [], **data)
if transcript:
    raise ValueError("skipped runner command")
json.dump(result, sys.stdout)
"""
    with TemporaryDirectory() as root:
        result = subprocess.run([sys.executable, "-IBS", "-c", code, str(ROOT)], cwd=root, env={},
                                input=json.dumps([RUN, transcript, data]), text=True, capture_output=True,
                                timeout=15, check=True)
        if list(Path(root).iterdir()) or json.loads(result.stdout) != proof:
            raise AssertionError("fresh worker wrote local files or returned a different result")
    return reads, proof


def evidence(host, data, reads, proof):
    """Compare actual race receipts and runner observations with the surviving copy and log."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    copy, (action, (_, n), event, ask, version, won, _, body) = decode(data["prepared"])
    record, = data["records"]
    after = receipt(host.trace, host.batch)["details"][2]
    (_, _, (client, start, at), recipe), _, (_, number, (_, store, (_, source, step), _)) = after
    grant, = (item for row in host.trace
              if (item := receipt(host.trace, row["batch"], row["queue"]))["kind"] == "ModelStarted")
    writer, (_, question), input_id, ref, active, holder, height = grant["details"]
    first, last = reads.views[1], reads.views[-1]
    account, spent, cap, key, _ = first[4]
    facts = [
        (grant["kind"], str(question), atom(input_id), atom(ref), atom(active), holder, atom(writer), str(height)),
        ("Confirmed", str(number[1]), atom(source), atom(step), atom([store[1], recipe]),
         client, atom(start), str(at), atom(after)),
        (first[0], str(first[2]), atom(account), str(spent), str(cap), *map(atom, key), atom(first[5]), atom(first[2:])),
        ("Recheck", last[0], str(last[2]), *map(atom, last[4][3]), atom(last[2:])),
        ("Rebuilt", str(proof["number"]), atom(proof["event"]), *map(atom, proof["key"]),
         proof["client"], atom(proof["request_body"])),
        ("Handler", str(len(data["records"])), atom(record["request_deploy_id"]),
         atom(base64.b64decode(record["body"]).hex()), str(record["status"]),
         atom(base64.b64decode(record["response_body"]).hex())),
        (action, str(n), atom(event), atom(ask), atom(version), atom(won), copy["signer"],
         atom(model_body.response_bytes(body).hex()), atom(copy["deploy"])),
        ("Publication", atom(data["submission"]["ready"]), "Ready"),
    ]
    yield facts, ("Relay", atom(copy["deploy"]))
    yield from broken_relay_evidence(facts)
    for status in (PENDING, EXPIRED):
        yield [*facts[:-1], ("Publication", atom(copy["deploy"]), status)], None


def pinned_evidence(saved, claims, reads, result):
    """Join both live claims to the Note recovered after another answer displaced it."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    first, last = claims.views[1], claims.views[-1]
    (lookup, pin), (_, before, anchor), (_, again, minimum, cursor) = reads.commands[:3]
    (_, position, (prior, (step, record, delivery, (body, debit))), _), empty, release = reads.views[:3]
    _, fields, base, context, offer, _, _ = record
    frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
    _, target, count, _, _, decision, _, phase = release
    facts = [
        (first[0], str(first[2]), atom(first[3]), atom(first[4]), atom(first[5])),
        ("Recheck", last[0], str(last[2]), atom(last[3]), atom(last[4]), atom(last[5])),
        ("Saved", atom(saved["return_target"]), atom(saved["target"]), atom(saved["decision"]),
         atom(saved["request_body"])),
        (lookup, atom(pin), str(position), atom(prior), atom(debit), atom(frozen),
         atom([position, step, fields[2][1]]), atom(offer[6]), atom(model_body.response_bytes(body).hex()),
         atom(delivery)),
        (before, atom(anchor), "Empty" if empty == [] else "Other"),
        (again, str(minimum), atom(cursor)),
        (phase[0], str(count), atom(target), atom(decision), atom(phase[3][3])),
        (result["status"], str(result["number"]), atom([result["position"], *result["key"]]),
         atom(result["note"]), atom(result["request_body"]), atom(result["client_response"]["body"]),
         atom(result["delivery"]), "Unknown" if result["provider"] is None else "Known"),
    ]
    yield facts, ("Recovered", atom(offer[6]), atom(delivery))
    yield from broken_relay_evidence(facts)


class ReturnTests(SpendChecks):
    @classmethod
    def setUpClass(cls):
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=model_window.repaired(RUN)))

    def interrupt(self, scenario=FULL, reverse=True, style=0, mode="Replace"):
        # Select the repair mode on the synthetic prefix only. Both clients then
        # run the original guarded code against that installation.
        original = model_repair_race.Script.issue

        def choose(script, actor, command, expected):
            if script.batch is None and expected == "Adopted":
                command = [*command[:-1], mode]
            return original(script, actor, command, expected)

        handler = helpers.provider_handler(CHECKOUT)

        def save(script, through, index, live, won, start):
            client = model_clients.CLIENTS[index]
            request = live.send((start, won, script.read(client)))
            body = model_body.response_bytes(model_body.reports(start)[style])
            with TemporaryDirectory() as tmp:
                log = Path(tmp) / "arrivals"
                exchange = helpers.exchange_bytes(handler, log, **request, response_body=body)
                answer = live.send(exchange)
                live.close()
                term = past.command_term(RUN, URI, answer)
                path = Path(tmp) / "return"
                path.write_bytes(encode(dict(signer=client, deploy=writer, term=term)))
                data.update(prepared=path.read_text(), records=helpers.read(log))
            self.assertFalse(path.exists())
            raise InterruptedError("lost winner")

        with patch.object(model_repair_race.Script, "issue", choose):
            host = PageHost(scenario, reverse=reverse)
            self.assertEqual(host.state[1][2][3], mode)
            writer = host.deploy_id(50)
            data = dict(capacity=CAPACITY, uri=URI, submission={"ready": writer})
            with patch.object(guarded.Script, "finish", save), self.assertRaisesRegex(InterruptedError, "lost winner"):
                host.run(scenario)
        grant = eligible_probe(host.trace) + (3 if scenario == STOP else 15)
        self.check_reductions(host, host.initial, grant=grant, note=None)
        self.assertEqual(handler.served, 1)
        self.assertEqual(receipt(host.trace, grant, 1 + reverse)["kind"], "ModelStarted")
        if scenario == FULL:
            self.assertEqual(receipt(host.trace, grant, 2 - reverse)["kind"], "Ignored")
        return host, data

    def test_either_race_winner_and_the_early_stop(self):
        cases, pinned = [], []
        schedules = ((FULL, False), (FULL, True), (STOP, False))
        for (scenario, reverse), style, mode in product(schedules, (0, 1), ("Augment", "Replace")):
            with self.subTest(scenario=scenario, reverse=reverse, style=style, mode=mode):
                host, data = self.interrupt(scenario, reverse, style, mode)
                reads, proof = fresh_recovery(host.state, data)
                self.assertEqual(proof["relay"], data["prepared"])
                self.assertEqual(proof["target"], [13, *host.state[5][13][0]])
                self.assertEqual(proof["return_target"], [15, *host.state[4][3][3]])
                self.assertEqual((proof["client"], proof["provider"]), (model_clients.CLIENTS[reverse], 200))
                self.assertEqual(len(reads.commands), 19)
                self.assertEqual(proof["checked_at"], 21018)
                self.assertEqual(reads.commands[1], ["ModelClaim", proof["key"][0]])
                self.assertEqual(reads.commands[-1], reads.commands[1])
                cases.extend(evidence(host, data, reads, proof))
                self.check_general(host, data, proof, reads)

                # The peer has the verified original. Substituting its own signer fails.
                copy, answer = decode(proof["relay"])
                peer = model_clients.CLIENTS[1 - reverse]
                self.assertEqual(issue(guarded.MODEL, host.state, peer, answer, "peer", 21020)[:2],
                                 ("Ignored", host.state))
                self.check_outcomes(host, copy, answer, proof, reads, pinned)

        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_return.mm2", cases)
            self.assertEqual(counts, dict(Relay=12, withheld=708))
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_pinned.mm2", pinned)
            self.assertEqual(counts, dict(Recovered=24, withheld=1080))

    def check_general(self, host, data, proof, claims):
        measured = "index.nth(0) - page, job" in host.source
        for claim in (claims.views[1], claims.views[-1]):
            peek = Pages(host.state, claim[1])
            peek([("runner", ["RepairReturn", proof["return_target"]])])
            self.assertEqual(peek.views, [[]] if measured else [claim])
        reads = Pages(host.state, 21000)
        if measured:
            with self.assertRaisesRegex(ValueError, "missing unreported repair claim"):
                general.saved_return(RUN, reads, [], **data)
            self.assertEqual(reads.commands, [["RepairClaim"]])
        else:
            other = general.saved_return(RUN, reads, [], **data)
            self.assertEqual(other["target"], proof["return_target"])
            for field in ("relay", "request_body", "client", "spent", "context"):
                self.assertEqual(other[field], proof[field])
            self.assertEqual([v[2][0] for c, v in zip(reads.commands, reads.views) if c[0] == "RepairPage"],
                             [14, 12, 10, 9])
            self.assertEqual(len(reads.commands), 16)
            self.assertEqual(reads.commands[-1], ["RepairReturn", other["target"]])

    def pause(self, state, height):
        offer = model_flat.pack(state[2][1])
        n = offer[4][1]
        send, hold = f"send{n}", f"hold{n}"
        for at, (role, command, writer, expected) in enumerate((
            ("helper", ["Start", offer], send, "Started"),
            ("owner", ["Unknown", offer, send], hold, "Held"),
            ("owner", ["Confirm", hold, [["Accepted", RUN, offer, send]]], f"owner{n}", "Recorded"),
            ("agent", ["Step"], f"local{n + 1}", "Ask"),
            ("helper", ["Answer", ["Number", n + 1], ["Rests"]], f"pause{n + 1}", "Pause"),
        ), height):
            kind, state, *_ = issue(guarded.MODEL, state, role, command, writer, at)
            self.assertEqual(kind, expected)
        return state

    def next_grant(self, state, client, n, height):
        event = ["Event", ["Number", n], state[1][1], "query-send"]
        kind, heard, *_ = issue(guarded.MODEL, state, "agent", event, f"e{n}", height)
        self.assertEqual(kind, "Hear")
        kind, state, *_ = issue(guarded.MODEL, heard, "agent", ["Step"], f"q{n}", height + 1)
        self.assertEqual(kind, "Ask")
        command = start(state)
        kind, won, *_ = issue(guarded.MODEL, state, client, command, f"s{n}", height + 7)
        self.assertEqual(kind, "ModelStarted")
        return won, [*command[1:], f"s{n}"]

    def next_note(self, noted, client):
        """Seal 37's helper claim. Use a scripted answer from the other client on 39."""
        peer, = (role for role in model_clients.CLIENTS if role != client)
        won, grant = self.next_grant(self.pause(noted, 21100), peer, 39, 21105)
        answer = ["AnswerModel", *grant, ["Wants", "open_tasks"], model_body.reports("s39")[0]]
        kind, later, *_ = issue(guarded.MODEL, won, peer, answer, "note39", 21113)
        self.assertEqual((kind, later[4][:2]), ("Note", [16, ["q39", "s39"]]))
        return later

    def check_outcomes(self, host, copy, answer, proof, claims, pinned):
        """After the last read, another answer or a NoReply can still settle first."""
        client = copy["signer"]
        writer = copy["deploy"]
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        arms = host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(before, signal):
            match, = (result for arm in arms if (result := emitted(arm.strip(), "helper", before, signal)))
            return match[1]

        value = ["Ids", ["A", "D"] if host.state[1][2][3] == "Augment" else ["A", "C", "D"]]
        call = reduce(model_flat.pack(host.state[0]), ["Answer", answer[1], answer[6]])
        expected_facts = reduce(call, ["Result", answer[1], "open_tasks", value])

        def apply(state, command, identity, at, expected):
            kind, result, *_ = issue(guarded.MODEL, state, client, command, identity, at)
            self.assertEqual(kind, expected)
            if expected == "Ignored":
                self.assertEqual(result, state)
            return result

        for first, second in ((writer, "other"), ("other", writer)):
            noted = apply(host.state, answer, first, 21021, "Note")
            apply(noted, answer, second, 21022, "Ignored")
            apply(noted, report, "late-report", 21023, "Ignored")
            target = proof["return_target"]
            head, by_key = Pages(noted, 21024), Pages(noted, 21024)
            found = audit.answered(RUN, head, [], capacity=CAPACITY)
            self.assertEqual(audit.answered(RUN, by_key, [], capacity=CAPACITY, target=target), found)
            self.assertEqual(by_key.commands, [["RepairReturn", target], *head.commands[1:]])
            self.assertEqual(by_key.views, head.views)
            self.assertEqual([found["position"], *found["key"]], proof["return_target"])
            self.assertEqual((found["note"], found["request_body"]), (first, proof["request_body"]))
            self.assertEqual(found["client_response"]["body"], model_body.response_bytes(answer[-1]).hex())
            self.assertEqual(found["value"], value)
            self.assertEqual(model_flat.pack(noted[0]), expected_facts)
            self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", found["value"]], host.state[0][3][1]])
            self.assertEqual(noted[2][1][6], first)

            later = self.next_note(noted, client)
            reads = Pages(later, 21200)
            recovered = audit.answered(RUN, reads, [], capacity=CAPACITY, target=target)
            self.assertEqual(recovered, dict(found, delivery=["helper", "send37", 21100]))
            self.assertEqual(len(reads.commands), 17)
            self.assertEqual(reads.commands[:3], [["RepairReturn", target], ["ReleaseHistory", "Before", target],
                                                  ["ReleaseHistory", "Continue", 16, target]])
            self.assertEqual((reads.views[1], reads.views[2][1:3]), ([], [proof["target"], 16]))
            pinned.extend(pinned_evidence(proof, claims, reads, recovered))
            if "index.nth(0) - page, job" not in host.source:
                other = Pages(later, 21200)
                self.assertEqual(general.latest(RUN, other, [], capacity=CAPACITY, target=target), recovered)
                self.assertEqual([v[2][0] for c, v in zip(other.commands, other.views) if c[0] == "RepairPage"],
                                 [14, 12, 10, 9])

        held = apply(host.state, report, "lost", 21021, "ModelReported")
        late = apply(held, answer, writer, 21022, "LateAnswer")
        apply(late, answer, "other", 21023, "Ignored")
        self.assertEqual((late[0], late[4]), (host.state[0], held[4]))
        found = audit.recover(RUN, Pages(late, 21024), [], capacity=CAPACITY)
        self.assertEqual(found["late"], [writer, 21022, answer[-1]])
        self.assertEqual((found["status"], found["request_body"]), ("Held", proof["request_body"]))
        self.assertIsNone(found["provider"])
        for state in (held, late):
            with self.assertRaises(ValueError):
                audit.answered(RUN, Pages(state, 21024), [], capacity=CAPACITY, target=proof["return_target"])

    def displaced(self):
        host, data = self.interrupt()
        saved = audit.saved_return(RUN, Pages(host.state, 21000), [], **data)
        copy, answer = decode(saved["relay"])
        kind, noted, *_ = issue(guarded.MODEL, host.state, copy["signer"], answer, copy["deploy"], 21021)
        self.assertEqual(kind, "Note")
        return saved["return_target"], noted, self.next_note(noted, copy["signer"])

    def test_later_answer_between_any_two_reads_preserves_the_first_observation(self):
        pin, noted, later = self.displaced()
        original = audit.answered(RUN, Pages(noted, 21025), [], capacity=CAPACITY)
        for target, cut in product((None, pin), range(1, 16)):
            reads = Pages(noted, 21025)

            def advance(commands):
                if len(reads.commands) == cut:
                    reads.state, reads.height = later, 21200
                return reads(commands)

            with self.subTest(target=target, cut=cut):
                found = audit.answered(RUN, advance, [], capacity=CAPACITY, target=target)
                self.assertIs(reads.state, later)
                self.assertEqual(found, original)
                self.assertEqual(found["delivery"], [])
                self.assertEqual(len(reads.commands), 17 if cut == 1 else 16)
                self.assertEqual(reads.commands[1], ["ReleaseHistory", "Before", pin])
                if cut == 1:
                    self.assertEqual(reads.commands[2], ["ReleaseHistory", "Continue", 16, pin])
        # A fresh unpinned lookup can no longer identify 37 as the head.
        with self.assertRaises(ValueError):
            audit.answered(RUN, Pages(later, 21200), [], capacity=CAPACITY)
        found = audit.answered(RUN, Pages(later, 21200), [], capacity=CAPACITY, target=pin)
        self.assertEqual(found, dict(original, delivery=["helper", "send37", 21100]))

    def test_continuation_requires_the_original_key_and_positive_evidence_of_growth(self):
        pin, noted, later = self.displaced()
        _, step, grant = pin
        for wrong in ([], [True, step, grant], [14, step, grant], [16, "q39", "s39"],
                      [15, "q39", grant], [15, step, "s39"]):
            # Even a reader handing back the real Note for the wrong request must fail.
            def substitute(commands):
                if commands[0][1][0] == "RepairReturn":
                    commands = [("runner", ["RepairReturn", pin])]
                return reads(commands)

            reads = Pages(later, 21200)
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                audit.answered(RUN, substitute, [], capacity=CAPACITY, target=wrong)
            self.assertLessEqual(len(reads.commands), 1)

        for bad in (None, False, {}, ["Archived"], []):
            def broken_before(command, reply):
                if command[1:2] == ["Before"]:
                    reply["details"][1] = bad

            reads = Pages(noted, 21200, broken_before)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit.answered(RUN, reads, [], capacity=CAPACITY, target=pin)
            # Even an explicit empty cannot complete the walk at head 15.
            self.assertEqual(len(reads.commands), 3 if bad == [] else 2)

        for path, wrong in (((1, 0), 14), ((2,), 15), ((2,), True), ((2,), 17),
                            ((5, 2, 5), grant), ((7, 3, 3, 1), "s39"), ((7, 9, 3), "owner37")):
            def change(command, reply):
                if command[1:2] == ["Continue"]:
                    node = reply["details"][1]
                    for field in path[:-1]:
                        node = node[field]
                    node[path[-1]] = wrong

            with self.subTest(path=path, wrong=wrong), self.assertRaises(ValueError):
                audit.answered(RUN, Pages(later, 21200, change), [], capacity=CAPACITY, target=pin)

    def test_rollback_later_hold_and_missing_private_grants(self):
        pin, _, later = self.displaced()
        original = audit.answered(RUN, Pages(later, 21200), [], capacity=CAPACITY, target=pin)
        paused = self.pause(later, 21300)
        kind, rolled, *_ = issue(guarded.MODEL, paused, "owner", ["Rollback", paused[1][1]], "rolled", 21305)
        self.assertEqual(kind, "Restored")
        won, grant = self.next_grant(paused, "clientB", 41, 21306)
        report = ["ReportModel", *grant, ["NoReply"]]
        kind, held, *_ = issue(guarded.MODEL, won, "clientB", report, "lost41", 21314)
        self.assertEqual(kind, "ModelReported")
        for state, count in ((rolled, 16), (held, 17)):
            reads = Pages(state, 21400)
            self.assertEqual(audit.answered(RUN, reads, [], capacity=CAPACITY, target=pin), original)
            self.assertEqual(reads.commands[2], ["ReleaseHistory", "Continue", 16, pin])
            self.assertEqual(reads.views[2][2], count)
            self.assertTrue({"relay", "offer", "command"}.isdisjoint(original))

        for position, command in ((15, ["RepairReturn", pin]), (14, ["ReleaseHistory", "Continue", 16, pin])):
            missing = deepcopy(later)
            del missing[5]["sends"][position]
            self.assertIsNone(issue(guarded.MODEL, missing, "runner", command, "peek", 21400))

    def test_emitted_continuation_pins_the_runner_cursor_minimum_and_reply(self):
        source = guarded.MODEL.install(RUN, model_clients.KEYS, preferred="clientA")
        offset = source.index('["ReleaseHistory", "Continue"')
        arm = source[offset:source.index('["ReleaseHistory", target, nextNote]', offset)]
        for old, new in (
            ('actor == "runner"', 'actor == "agent"'),
            ("job, index", "store, index"),
            ("index, cursor, minimum", "index, [], minimum"),
            ("cursor, minimum, true", "minimum, cursor, true"),
            ("cursor, minimum, true", "cursor, 0, true"),
            ("cursor, minimum, true", "cursor, minimum, false"),
            ("true, height", "true, 1"),
            ("journal.nth(2)", "[]"),
            ("actual.toString(), record", "actual.toString(), []"),
        ):
            with self.subTest(old=old, new=new):
                self.assertEqual(arm.count(old), 1)
                with self.assertRaisesRegex(ValueError, "Spend guard in entry"):
                    check_replies.check(source.replace(arm, arm.replace(old, new), 1))

    def test_every_interruption_after_the_first_read(self):
        host, data = self.interrupt()
        copy, answer = decode(data["prepared"])
        report = ["ReportModel", *answer[1:6], ["NoReply"]]
        for (command, expected), cut in product(((answer, "Recorded"), (report, "Held")), range(1, 19)):
            reads = Pages(host.state, 21000)

            def advance(commands):
                if len(reads.commands) == cut:
                    kind, reads.state, *_ = issue(guarded.MODEL, host.state, copy["signer"], command,
                                                  "competing", 21000 + cut)
                    self.assertIn(kind, ("Note", "ModelReported"))
                return reads(commands)

            with self.subTest(cut=cut, result=expected):
                with self.assertRaises(ValueError):
                    audit.saved_return(RUN, advance, [], **data)
                if cut < 4:
                    self.assertEqual(len(reads.commands), cut + 1)
                else:
                    # The archived release is pinned. The historical walk alone can now finish.
                    self.assertEqual(len(reads.commands), 19)
                    self.assertEqual(reads.commands[-1], ["ModelClaim", answer[3]])
                    self.assertEqual(reads.views[-1][0], expected)

    def test_missing_or_changed_evidence_never_supplies_a_second_call(self):
        host, data = self.interrupt()

        def recover(**changes):
            return audit.saved_return(RUN, Pages(host.state, 21000), [], **dict(data, **changes))

        saved, answer = decode(data["prepared"])
        writer = saved["deploy"]
        for missing in (dict(records=None), dict(records=[]), dict(prepared=None, submission=None),
                        dict(submission=None)):
            proof = recover(**missing)
            self.assertTrue({"command", "relay", "note"}.isdisjoint(proof))
            self.assertEqual((proof["status"], proof["spent"]), ("Unreported", 1))
        for state in (PENDING, EXPIRED):
            status = dict(deploy=writer, state=state)
            proof = recover(submission=dict(deploy=writer, views=dict.fromkeys(READERS, status)))
            self.assertEqual(proof["submission"], status)
            self.assertNotIn("relay", proof)

        log, = data["records"]
        other_body = [*answer[:-1], model_body.reports(answer[5])[1]]
        for wrong in (
            dict(records=[log, log]), dict(records=[dict(log, status=402)]),
            dict(records=[dict(log, request_deploy_id=host.state[5][13][0][0])]),
            dict(records=[dict(log, response_body="")]), dict(records=[dict(log, body="")]),
            dict(prepared=None), dict(submission={"ready": "other"}),
            dict(prepared=encode(dict(saved, signer="clientA")).decode()),
            dict(prepared=encode(dict(saved, term=past.command_term(RUN, URI, other_body))).decode()),
            dict(prepared=encode(dict(saved, term=saved["term"] + " ")).decode()),
        ):
            with self.assertRaises(ValueError):
                recover(**wrong)
        for reused in (answer[3], answer[5], host.state[5][13][0][1], "peek-21018"):
            with self.assertRaisesRegex(ValueError, "repeated|reused"):
                recover(prepared=encode(dict(saved, deploy=reused)).decode(), submission={"ready": reused})

        # The measured walk has only the Pause copy of the preceding confirmation.
        # Even a plausible replacement changes the exact bytes logged at acceptance.
        def change_owner(command, reply):
            if command[0] == "PastPage" and command[1][1] == 13:
                reply["details"][1][1][1][2][3] = "other-owner"

        changed = audit.recover(RUN, Pages(host.state, 21000, change_owner), [], capacity=CAPACITY)
        self.assertNotEqual(changed["request_body"], base64.b64decode(log["body"]).hex())
        with self.assertRaisesRegex(ValueError, "different Spend exchange"):
            audit.saved_return(RUN, Pages(host.state, 21000, change_owner), [], **data)

    def test_final_read_requires_the_whole_claim_and_a_distinct_observation(self):
        host, data = self.interrupt()
        for path, replacement in (((2,), 13), ((3,), ["old", "start"]), ((4, 1), True),
                                  ((5, 0, 2, 0), "clientA"), ((5, 2, 2, 1, 1), "other")):
            def change(command, reply):
                if reply["height"] == 21018:
                    node = reply["details"][1]
                    for index in path[:-1]:
                        node = node[index]
                    node[path[-1]] = replacement

            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.saved_return(RUN, Pages(host.state, 21000, change), [], **data)
        reads = Pages(host.state, 21000)

        def reuse(commands):
            if len(reads.commands) == 2:
                reads.views[1][5][0][2][0] = "clientA"
            return reads(commands)

        self.assertEqual(audit.saved_return(RUN, reuse, [], **data)["relay"], data["prepared"])

        def replay(commands):
            (reply, writer), = reads(commands)
            if len(reads.commands) == 19:
                writer = reply["details"][0] = "peek-21001"
            return [(reply, writer)]

        reads = Pages(host.state, 21000)
        with self.assertRaisesRegex(ValueError, "reused final reader"):
            audit.saved_return(RUN, replay, [], **data)

    def test_claim_requires_the_live_question_and_its_first_debit(self):
        source = guarded.MODEL.install(RUN, model_clients.KEYS, preferred="clientA")
        for name, old, new in (
            ("entry", "decisions.nth(0), index, target, height, *result", "decisions.nth(0), index, [], height, *result"),
            ("readOutcome", "index, target, height, *found", "index, [], height, *found"),
            ("readOutcome", '["Held", report, lost, view, late]', "view"),
            ("readClaim", "step == target, false", "false, false"),
            ("readClaim", "ask == target or predecessor", "true"),
            ("readClaim", "and event == input", "and true"),
            ("readClaim", "grant == [ask, start]", "grant == [start, ask]"),
            ("readClaim", "store, job, decisions, *live", "store, job, [], *live"),
            ("readClaim", '"Unreported", height, index.nth(0)', '"Unreported", height, index.nth(1)'),
            ("readClaim", "index.nth(1), index.nth(3), record", "index.nth(1), [], record"),
            ("linkClaim", "[_, 1, 2, _, []]", "[_, 2, 2, _, []]"),
        ):
            with self.subTest(name=name, old=old):
                offset = source.index(f"contract {name}(")
                self.assertIn(old, source[offset:].split("contract ", 2)[1])
                changed = source[:offset] + source[offset:].replace(old, new, 1)
                with self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                    check_replies.check(changed)
