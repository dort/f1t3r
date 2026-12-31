"""F8 with no successor Note. Only the independent logs can count arrivals."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_spend_interrupted as controller,
               model_spend_supersede_worker as worker, test_model_spend_supersede as original)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_page_race import FULL, STOP
from .test_model_spend_return import decode
from .transport import ROOT


class Reads(original.Reads):
    model = controller.MODEL


def evidence(grant, reads, result):
    """Compare live Ask, independent arrivals, joint observation and reconstructed bytes."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def arrival(tag, rows):
        row, = rows
        return (tag, str(len(rows)), atom(row["request_deploy_id"]), atom(base64.b64decode(row["body"]).hex()),
                str(row["status"]), atom(base64.b64decode(row["response_body"]).hex()))

    opened = grant.live.views[1][0]
    release, _ = reads.views[0]
    _, pin, count, _, record, decision, (late, _, old_body), phase = release
    step, (_, _, lost, _), _, (_, (event, spent, _, (_, first), _)) = record
    kind, _, _, (source, used, cap, (ask, second), _), report, _, (writer, _, body) = phase
    old, new = result["first"], result["second"]
    meta = json.loads(grant.request["payload"])["metadata"]
    facts = [
        ("Open", atom(opened[1]), atom(opened[5]), atom(opened[7][1])),
        ("Release", str(count), atom(pin), atom(decision), atom(event), str(spent), atom(step), atom(first),
         atom(lost), atom(late), atom(model_body.response_bytes(old_body).hex())),
        ("First", str(old["number"]), *map(atom, old["key"]), atom(old["report"][0]), atom(old["late"][0]),
         atom(old["request_body"]), "Unknown" if old["provider"] is None else "Known"),
        (kind, atom(source), str(used), str(cap), atom(ask), atom(second), atom(report), atom(writer),
         atom(model_body.response_bytes(body).hex())),
        ("Prepared", str(model_flat.pack(meta["number"])[1]), atom(grant.request["request_id"]), atom(meta["start"]),
         atom(grant.request["payload"].hex())),
        ("Second", new["status"], str(new["number"]), *map(atom, new["key"]), atom(new["report"][0]),
         atom(new["late"][0]), atom(new["request_body"]), atom(result["decision"]),
         "Unknown" if new["provider"] is None else "Known"),
        arrival("Original", grant.logs[0]), arrival("Following", grant.logs[1]),
    ]
    yield facts, ("Held", atom(late), atom(writer))
    yield from broken_relay_evidence(facts)


class InterruptedTests(original.SupersedeFixture):
    model = controller.MODEL
    reads = Reads

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        test = cls()
        cls.grant = test.granted(cls.sample)
        cls.held = test.hold(cls.grant)
        cls.both = test.late(cls.sample, cls.grant, cls.held, (37, 38))

    def hold(self, grant, at=21059):
        command = ["ReportModel", *start(grant.awake)[1:], "s38", ["NoReply"]]
        return self.apply(grant.won, grant.before["client"], command, "lost38", at, "ModelReported")

    def late(self, sample, grant, state, order, *, start_at=21061):
        copy, answer = decode(sample[1]["prepared"])
        delayed = {37: (copy["signer"], answer, copy["deploy"]),
                   38: (grant.before["client"], grant.successor, "late38")}
        history = deepcopy(state[5:])
        for at, number in enumerate(order, start_at):
            role, command, writer = delayed[number]
            other = B if role == A else A
            self.apply(state, other, command, "peer", at, "Ignored")
            state = self.apply(state, role, command, writer, at, "LateAnswer")
            self.apply(state, role, command, "duplicate", at, "Ignored")
            self.assertEqual((state[:2], state[4][:2], state[4][3], state[5:]),
                             (grant.won[:2], [16, ["wake38", "s38"]], grant.won[4][3], history))
        return state

    def compare(self, state, grant):
        reads = Reads(state, 21300)
        result = worker.interrupted(RUN, reads, [], capacity=CAPACITY)
        self.assertEqual(result["observed"], 21300)
        self.assertEqual(len(reads.commands), 15)
        self.assertEqual(reads.commands[0], ["SpendInterrupted"])
        self.assertEqual(reads.commands[1:], [cmd[2] for cmd in grant.live.commands[2:]])
        first, second = result["first"], result["second"]
        self.assertEqual(first["request_body"], base64.b64decode(grant.logs[0][0]["body"]).hex())
        self.assertEqual(second["request_body"], grant.request["payload"].hex())
        self.assertEqual((first["spent"], second["spent"]), (1, 2))
        self.assertEqual(first["context"][3], second["context"][3])
        for proof in (first, second):
            self.assertIsNone(proof["provider"])
            self.assertTrue({"command", "relay", "offer", "note", "value"}.isdisjoint(proof))
        # Independent two-read control. The old key comes from the head
        # before the report, and from its previous link afterwards.
        control = original.Reads(state, 21299)
        control([("runner", ["ModelHistory", []])])
        _, _, count, link, entry = control.views[0]
        key = entry[3][1][3] if count == 15 else link
        control([("runner", ["SpendPrior", [15, *key]])])
        self.assertEqual(reads.views[0], control.views[1])
        self.assertEqual(result["target"], [15, *key])
        return reads, result

    def test_loss_on_either_side_of_acceptance_and_both_orders_of_late_answers(self):
        cases = []
        for race, mode, style in product(((FULL, True), (FULL, False), (STOP, False)),
                                        ("Augment", "Replace"), (0, 1)):
            with self.subTest(race=race, mode=mode, style=style):
                sample = self.prefix.interrupt(*race, style, mode)
                stopped = self.granted(sample, accept=False)
                grant = self.granted(sample, style=1 - style)
                self.assertEqual((stopped.won, stopped.request), (grant.won, grant.request))
                self.assertEqual(tuple(map(len, stopped.logs)), (1, 0))
                self.assertEqual(tuple(map(len, grant.logs)), (1, 1))
                held = self.hold(grant)
                self.assertEqual(self.hold(stopped), held)
                for state, status in ((grant.won, "Unreported"), (held, "Held")):
                    reads, result = self.compare(state, grant)
                    other, before = self.compare(state, stopped)
                    self.assertEqual((reads.views, result), (other.views, before))
                    self.assertEqual(result["second"]["status"], status)
                    self.assertEqual("report" in result["second"], status == "Held")
                    self.assertFalse(result["first"]["late"] or result["second"].get("late"))
                for order in ((37, 38), (38, 37)):
                    final = self.late(sample, grant, held, order)
                    reads, result = self.compare(final, grant)
                    for name, n, (row,) in zip(("first", "second"), (37, 38), grant.logs, strict=True):
                        item = result[name]
                        self.assertEqual(item["late"][1], 21061 + order.index(n))
                        self.assertEqual(model_body.response_bytes(item["late"][2]), base64.b64decode(row["response_body"]))
                    cases.extend(evidence(grant, reads, result))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_interrupted.mm2", cases)
            self.assertEqual(counts, dict(Held=24, withheld=24 * 59))

    def test_no_third_start_or_tool_even_when_both_answers_are_available(self):
        grant = self.grant
        _, answer = decode(self.sample[1]["prepared"])
        arms = self.sample[0].source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        for state in (self.held, self.both):
            # The question number alone would let the second answer run.
            for command, kind in ((answer, "Ignored"), (grant.successor, "Act")):
                signal = ["Answer", command[1], command[6]]
                match, = (result for arm in arms if (result := emitted(arm.strip(), "helper",
                                                                       model_flat.pack(state[0]), signal)))
                self.assertEqual(match[0], kind)
            _, n, event, step, version, winner, *_ = grant.successor
            third = ["StartModel", ["Number", 39], event, "wake39", version]
            ticket, check, _, mode, _ = state[1][2]
            other = "Augment" if mode == "Replace" else "Replace"
            for role, command in (
                ("owner", ["Decide", ticket, check, other]), ("owner", ["Rollback", version[0]]),
                ("owner", ["SupersedeModel", n, event, step, version[0], winner, "lost38", "owner"]),
                ("agent", ["ResumeModel", event, step, winner, "lost38", "release38"]),
                ("agent", ["Step"]), (A, start(grant.awake)), (B, start(grant.awake)), (A, third), (B, third),
            ):
                self.apply(state, role, command, "refused", 21100, "Ignored")

    def test_fresh_worker_needs_only_the_verified_runner_replies(self):
        code = """
import json, sys
sys.path.insert(0, sys.argv[1])
from rholang.model_spend_supersede_worker import interrupted
run, capacity, transcript = json.load(sys.stdin)
def batch(commands):
    expected, reply = transcript.pop(0)
    if [list(pair) for pair in commands] != expected:
        raise ValueError("unexpected read")
    return reply
proof = interrupted(run, batch, [], capacity=capacity)
if transcript:
    raise ValueError("unused reply")
json.dump(proof, sys.stdout)
"""
        for state in (self.grant.won, self.held, self.both):
            reads, transcript = Reads(state, 21300), []

            def capture(commands):
                reply = reads(commands)
                transcript.append([commands, reply])
                return reply

            expected = worker.interrupted(RUN, capture, [], capacity=CAPACITY)
            self.assertEqual(len(transcript), 15)
            with TemporaryDirectory() as root:
                result = subprocess.run([sys.executable, "-IBS", "-c", code, str(ROOT)], cwd=root, env={},
                                        input=json.dumps([RUN, CAPACITY, transcript]), text=True,
                                        capture_output=True, timeout=15, check=True)
                self.assertEqual(list(Path(root).iterdir()), [])
                self.assertEqual(json.loads(result.stdout), expected)

    def test_the_first_peek_pins_both_late_slots_during_the_walk(self):
        for before in (self.grant.won, self.held):
            expected = worker.interrupted(RUN, Reads(before, 21300), [], capacity=CAPACITY)
            for cut in range(1, 15):
                reads = Reads(before, 21300)
                held = self.hold(self.grant, 21300 + cut) if before is self.grant.won else before
                after = self.late(self.sample, self.grant, held, (38, 37), start_at=21301 + cut)

                def advance(commands):
                    if len(reads.commands) == cut:
                        reads.state = after
                        reads.height += 3
                    return reads(commands)

                with self.subTest(cut=cut, status=expected["second"]["status"]):
                    self.assertEqual(worker.interrupted(RUN, advance, [], capacity=CAPACITY), expected)
                    self.assertIs(reads.state, after)
        fresh = worker.interrupted(RUN, Reads(self.both, 21400), [], capacity=CAPACITY)
        self.assertTrue(fresh["first"]["late"] and fresh["second"]["late"])

    def test_only_the_runner_can_follow_a_spent_successor(self):
        def peek(state, role="runner"):
            return issue(self.model, state, role, ["SpendInterrupted"], "read", 21300)

        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(self.both, role), ("Ignored", self.both, ["Quiet"], []))
        noted = self.apply(self.grant.won, self.grant.before["client"], self.grant.successor,
                           "note38", 21059, "Note")
        for state in (self.sample[0].state, self.grant.held, self.grant.awake, noted):
            self.assertEqual(peek(state), ("SpendInterrupted", state, ["Quiet"], ["read", []]))
            with self.assertRaisesRegex(ValueError, "missing SpendInterrupted"):
                worker.interrupted(RUN, Reads(state, 21300), [], capacity=CAPACITY)

        for state in (self.grant.won, self.both):
            count = state[4][0]
            note = state[5][14][2][4][6]
            send = state[5]["sends"][14][1][1]
            private = [(5, n) for n in range(13, count + 1)]
            private.extend((5, "sends", n) for n in range(13, count))
            private.append((8, (note, send)))
            for path in private:
                missing = deepcopy(state)
                store = missing
                for index in path[:-1]:
                    store = store[index]
                del store[path[-1]]
                with self.subTest(count=count, path=path):
                    self.assertIsNone(peek(missing))

        for state, path, wrong in (
            (self.grant.won, (3,), {}), (self.grant.won, (4, 3, 3, 1), "other"),
            (self.grant.won, (4, 3, 1), 1), (self.both, (2, 4), "lost"),
            (self.both, (5, 16, 1, 0), "wake38"), (self.both, (5, 16, 2, 1, 1), "other"),
            (self.both, (4, 3, 4), [1]), (self.both, (4, 3, 3, 1), "other"),
        ):
            changed = deepcopy(state)
            value = changed
            for index in path[:-1]:
                value = value[index]
            value[path[-1]] = wrong
            with self.subTest(path=path):
                self.assertEqual(peek(changed)[3], ["read", []])

    def test_reject_changed_links_writers_debits_and_late_bytes(self):
        for path, wrong in (
            ((0, 0), 21299), ((0, 1, 0), 14), ((0, 2), 15), ((0, 3, 1), "s38"),
            ((0, 5, 2, 6), "lost38"), ((0, 5, 1), 21031), ((0, 6, 0), "late38"),
            ((0, 6, 2, 3), "s38"), ((0, 7, 0), "Ask"), ((0, 7, 1), "other"),
            ((0, 7, 2, 2, 2), 21060), ((0, 7, 2, 3), "Spaced1"), ((0, 7, 3, 1), 1),
            ((0, 7, 3, 3, 0), "other"), ((0, 7, 4), "lost"), ((0, 7, 5), True),
            ((0, 7, 6, 0), "s38"), ((0, 7, 6, 1), 21301), ((0, 7, 6, 2, 3), "other"),
            ((1, 2), 15), ((1, 7, 9, 3), "lost38"),
        ):
            def edit(command, reply):
                if command == ["SpendInterrupted"]:
                    value = reply["details"][1]
                    for index in path[:-1]:
                        value = value[index]
                    value[path[-1]] = wrong

            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.interrupted(RUN, Reads(self.both, 21300, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.interrupted(RUN, Reads(self.both, 21300), [], capacity=64)

    def test_rendered_lookup_and_report_comparisons(self):
        source = self.model.install(RUN, model_clients.KEYS, preferred=A)
        check_replies.check(source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for name, old, new in (
            ("entry", 'actor == "runner"', 'actor == "helper"'),
            ("entry", "journal <<- cell", "journal <- cell"),
            ("entry", "index, height, *result", "index, 0, *result"),
            ("spendInterrupted", "grant == [step, start]", "true"),
            ("spendInterrupted", "journal.nth(0)", "journal.nth(2)"),
            ("spendInterrupted", "count, old, first", "count, first, old"),
            ("spendInterrupted", "key == grant", "true"),
            ("spendInterrupted", "count - 1", "count"),
            ("spendInterrupted", "index, target, height", "index, [], height"),
            ("spendInterrupted", "origin == base", "true"),
            ("releasePhase", "reportedAgain!(index, job, key", "reportedAgain!(index, job, []"),
            ("reportedAgain", "link == previous", "true"),
            ("reportedAgain", "lost == at", "true"),
            ("reportedAgain", "writer == report", "true"),
            ("reportedAgain", "debit == index.nth(3)", "true"),
            ("reportedAgain", "writer, lost, late", "report, at, []"),
        ):
            offset = source.index('["SpendInterrupted"]') if name == "entry" else source.index("contract " + name + "(")
            changed = source[:offset] + source[offset:].replace(old, new, 1)
            self.assertNotEqual(source, changed)
            with self.subTest(name=name, old=old), self.assertRaisesRegex(ValueError, f"Spend guard in {name}"):
                check_replies.check(changed)
