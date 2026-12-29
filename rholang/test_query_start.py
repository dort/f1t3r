"""F5 with a scripted model. Only the fake handler sees an in-memory HTTP request."""
from copy import deepcopy
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (gslt, helpers, learn, learn_probe, pending_query, query_start,
               query_start_worker as worker, task_package, task_tool, task_worker)
from .test_pending_query import publish
from .test_task_package import control
from .transport import ROOT

CHECKOUT = Path(os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))


def fresh(payload, module="rholang.query_start_worker"):
    """Run without the prior worker's files, journal or environment."""
    code = ('import runpy, sys; sys.path.insert(0, sys.argv[1]); '
            'runpy.run_module(sys.argv[2], run_name="__main__")')
    with TemporaryDirectory() as root:
        result = subprocess.run([sys.executable, "-IBS", "-c", code, str(ROOT), module], cwd=root, env={},
                                input=json.dumps(payload), capture_output=True, text=True,
                                timeout=15, check=True)
        if list(Path(root).iterdir()):
            raise AssertionError("worker wrote to the empty directory")
        return json.loads(result.stdout)


class QueryScenario:
    controller = query_start

    @classmethod
    def setUpClass(cls):
        run, original, _, actors, rows = control()
        cls.run_id = run
        state = cls.controller.initial()
        for row in rows[1:95]:
            _, state, *_ = cls.controller.transition(state, actors[row["signer"]], row["signal"],
                                                     row["deploy"], run=run)
        if state[:4] != original:
            raise AssertionError("changed the first publication")
        cls.first = state = publish(run, state, cls.controller)
        # Replay through rollback and the second comparison, inserting a Start
        # immediately before the first repaired Note. Preserve the original IDs.
        cls.checkpoints = {}
        for i, row in enumerate(rows[95:178], 96):
            actor, cmd, ref = actors[row["signer"]], row["signal"], row["receipt"]
            if i == 104:
                n, event, step, writer = cmd[1], *state[2][1:], state[1][1]
                start = ["StartModel", n, event, step, writer]
                kind, state, *_ = cls.controller.transition(state, "helper", start, "old", run=run)
                if kind != "ModelStarted":
                    raise AssertionError(kind)
                cls.old = cmd = ["AnswerModel", *start[1:], "old", cmd[2]]
            kind, state, effect, details = cls.controller.transition(state, actor, cmd, row["deploy"], run=run)
            expected = (ref["kind"], ["Quiet"] if i == 101 else ref["effect"],
                        [*ref["details"], "old"] if i == 104 else ref["details"])
            # A Pause opens publication instead of retaining a bare comparison.
            if (kind, effect, details) != expected or (97 <= i < 178 and "state" in ref and state[:3] != ref["state"]):
                raise AssertionError(i)
            if i in (101, 104, 134, 143):  # Ask, repaired Note, rollback, ordinary Note
                cls.checkpoints[i] = deepcopy(state)
        cls.second = publish(run, state, cls.controller)

    def issue(self, state, actor, cmd, deploy):
        return self.controller.transition(state, actor, cmd, deploy, run=self.run_id)

    def ask(self, initial, mode, tag="new"):
        cmd = ["Decide", *initial[2][2][1:3], mode]
        kind, active, *_ = self.issue(initial, "owner", cmd, tag + "-owner")
        self.assertEqual(kind, "Kept" if mode == "Keep" else "Adopted")
        event = ["Event", active[0][2][1], active[1][1], "query-send"]
        kind, heard, *_ = self.issue(active, "agent", event, tag + "-event")
        self.assertEqual(kind, "Hear")
        kind, asked, effect, details = self.issue(heard, "agent", ["Step"], tag + "-ask")
        original = pending_query.transition(heard[:4], "agent", ["Step"], tag + "-ask", run=self.run_id)
        self.assertEqual((kind, asked[:4], details), ("Ask", original[1], []))
        self.assertEqual(effect, original[2] if mode == "Keep" else ["Quiet"])
        return asked, original[2]

    def peek(self, state, read, records=None):
        kind, same, effect, details = self.issue(state, "runner", ["QueryAttempt"], read)
        self.assertEqual((kind, same, effect, details[0]), ("QueryAttempt", state, ["Quiet"], read))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, read=read, run=self.run_id, records=[] if records is None else records)

    def claim(self, state, command, writer):
        gslt.Call(command).term(self.run_id, "rho:id:" + "a" * 54)
        kind, after, effect, details = self.issue(state, "helper", command, writer)
        self.assertEqual((kind, effect, details), ("ModelStarted", ["Quiet"], [writer, *command[1:]]))
        return after, dict(run=self.run_id, kind=kind, effect=effect, details=details, state=after[:3])

    def refuse(self, state, actor, command):
        expected = deepcopy(state)
        self.assertEqual(self.issue(state, actor, command, "late"), ("Ignored", expected, ["Quiet"], []))

    def finish_offer(self, state, destination):
        """Lose the Note reply. The ordinary send path must recover the accepted IDs."""
        def inspect(current, read, records=None):
            kind, same, effect, details = self.issue(current, "runner", ["Inspect"], read)
            view = dict(run=self.run_id, kind=kind, state=same[:3], effect=effect, details=details)
            return task_worker.inspect(view, self.run_id, read, records)

        command = inspect(state, "offer")
        offer = state[2][1]
        self.assertEqual(command, ["Start", offer])
        kind, started, *_ = self.issue(state, "helper", command, "send")
        self.assertEqual(kind, "Started")
        self.refuse(started, "helper", command)
        self.refuse(started, "owner", ["Unknown", offer, "winner"])  # model Start, wrong action
        kind, held, *_ = self.issue(started, "owner", ["Unknown", offer, "send"], "hold")
        self.assertEqual(kind, "Held")
        self.assertEqual(inspect(held, "missing"), ["AwaitOutcome", offer, "send", "hold"])
        # The fixture supplies a synthetic acceptance. No delivery takes place.
        row = ["Accepted", self.run_id, offer, "send"]
        helpers.append(destination, row)
        proposal = inspect(held, "found", helpers.read(destination))
        self.assertEqual(proposal, ["ForOwner", ["Confirm", "hold", [row]]])
        self.refuse(held, "helper", proposal[1])
        kind, done, *_ = self.issue(held, "owner", proposal[1], "confirmed")
        self.assertEqual(kind, "Recorded")
        self.refuse(done, "owner", proposal[1])
        self.assertEqual(inspect(done, "final"), ["Recorded", ["OwnerConfirmed", row, "hold", "confirmed"]])
        self.assertEqual(done[0][3][1][2], state[0][3][1])
        return done


class QueryStartTests(QueryScenario, unittest.TestCase):
    def test_loss_before_start_and_after_provider_acceptance(self):
        for index, initial in enumerate((self.first, self.second)):
            for mode in ("Augment", "Replace"):
                asked, original = self.ask(initial, mode)
                stale = fresh(self.peek(asked, "stale"))
                before = self.peek(asked, "before")
                live = worker.live_start(before)
                start = next(live)
                self.assertEqual(start, stale["command"])
                claimed, reply = self.claim(asked, start, "winner")
                self.refuse(claimed, "helper", stale["command"])
                after = self.peek(claimed, "after")
                held = fresh(after)
                self.assertEqual((held["command"], held["start"]), ([], "winner"))
                self.assertEqual(held["wait"], ["AwaitAnswer", *original[1:]])
                self.assertEqual(held["candidate"][1][0], ("local-20", "local-134")[index])
                self.assertEqual(held["rollback"][1][2], "local-20")
                with self.assertRaises(ValueError):
                    next(worker.live_start(after))
                request = live.send(("winner", reply, after))
                self.assertEqual(json.loads(request["payload"]["messages"][0]["content"]), original[2])
                with self.assertRaises(StopIteration):
                    next(live)
                with TemporaryDirectory() as directory:
                    log = Path(directory) / "provider.jsonl"
                    helpers.exchange(helpers.provider_handler(CHECKOUT), log, **request, response_body=worker.ANSWER)
                    # Discard the response. Only the independent provider row survives.
                    row, = helpers.read(log)
                    recovered = fresh(self.peek(claimed, "replacement", [row]))
                    command = recovered["command"]
                    self.assertEqual(command, ["AnswerModel", *start[1:], "winner", ["Wants", "open_tasks"]])
                    gslt.Call(command).term(self.run_id, "rho:id:" + "a" * 54)
                    kind, noted, effect, details = self.issue(claimed, "helper", command, "note")
                    old = ["Ids", ["A"] if not index else ["A", "D"]]
                    new = ["Ids", ["A", "C"] if not index else ["A", "C", "D"]]
                    accepted, prediction = (old, new) if mode == "Augment" else (new, [])
                    self.assertEqual((kind, effect, details),
                                     ("Note", ["Quiet"], ["new-owner", accepted, prediction, "winner"]))
                    self.assertEqual(noted[2], ["Offered", ["send.0", "fixture", "new-event", "new-ask",
                                                            original[1], "new-owner", "note", accepted]])
                    self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", accepted], asked[0][3][1]])
                    self.refuse(noted, "helper", start)
                    self.refuse(noted, "helper", command)
                    self.assertEqual(self.peek(noted, "closed")["receipt"]["details"][1], [])
                    self.finish_offer(noted, Path(directory) / "destination.jsonl")
                    self.assertEqual(helpers.read(log), [row])

    def test_only_one_live_submitter_with_matching_later_evidence(self):
        asked, _ = self.ask(self.second, "Replace")
        before = self.peek(asked, "before")
        command = worker.recover(**before)["command"]
        claimed, reply = self.claim(asked, command, "winner")
        _, lost = self.claim(asked, command, "loser")
        after = self.peek(claimed, "after")
        for own, receipt, follow in (
                ("loser", lost, after), ("winner", lost, after), ("loser", reply, after),
                ("winner", reply, before), ("winner", reply, self.peek(claimed, "before")),
                ("winner", reply, self.peek(claimed, "winner")), ("winner", reply, dict(after, records=[{}])),
                ("winner", dict(reply, kind="Ignored"), after), ("winner", dict(reply, details=[]), after)):
            live = worker.live_start(before)
            self.assertEqual(next(live), command)
            with self.assertRaises(ValueError):
                live.send((own, receipt, follow))
        self.refuse(claimed, "helper", self.old)
        for state in (asked, claimed):
            self.refuse(state, "agent", ["Step"])
            self.refuse(state, "owner", ["Rollback", "new-owner"])
            self.refuse(state, "helper", ["Answer", command[1], ["Wants", "open_tasks"]])

    def test_a_different_or_ambiguous_record_cannot_end_the_wait(self):
        asked, _ = self.ask(self.second, "Augment")
        before = self.peek(asked, "before")
        live = worker.live_start(before)
        claimed, reply = self.claim(asked, next(live), "winner")
        after = self.peek(claimed, "after")
        request = live.send(("winner", reply, after))
        with TemporaryDirectory() as directory:
            log = Path(directory) / "provider.jsonl"
            helpers.exchange(helpers.provider_handler(CHECKOUT), log, **request, response_body=worker.ANSWER)
            row, = helpers.read(log)
        self.assertEqual(worker.recover(**dict(before, records=[row]))["command"], [])
        self.assertEqual(worker.recover(**dict(after, records=[row]))["command"][0], "AnswerModel")
        alternatives = [[], [row, row], [{}]]
        alternatives += [[dict(row, **{key: None})] for key in row.keys() - {"time"}]
        for records in alternatives:
            self.assertEqual(worker.recover(**dict(after, records=records))["command"], [])
        for initial, mode, name in ((self.first, "Augment", "winner"), (self.second, "Replace", "winner"),
                                    (self.second, "Augment", "loser")):
            # Keep the step ID and the script fixed. Check the actual request bytes.
            other, _ = self.ask(initial, mode)
            started, _ = self.claim(other, worker.recover(**self.peek(other, "r"))["command"], name)
            self.assertEqual(worker.recover(**self.peek(started, "other", [row]))["command"], [])

    def test_each_admissible_order_of_claims_replies_read_and_stale_answer(self):
        for mode in ("Augment", "Replace"):
            asked, _ = self.ask(self.second, mode)
            cmd = worker.recover(**self.peek(asked, "init"))["command"]
            outcomes = []
            for order in permutations(("a", "b", "A", "B", "read", "old")):
                # Give each worker its own reply attempt only after its proposal.
                if any(order.index(key) > order.index(key.upper()) for key in "ab"):
                    continue
                state, winner, noted = asked, None, None
                for name in order:
                    if name == "read":
                        record = self.peek(state, "read")["receipt"]["details"][1]
                        if noted:
                            self.assertEqual(record, [])
                        else:
                            self.assertEqual(record, [winner or [], *pending_query.read(asked)])
                        continue
                    if name == "old":
                        self.refuse(state, "helper", self.old)
                        continue
                    if name in ("a", "b"):
                        if winner:
                            self.refuse(state, "helper", cmd)
                        else:
                            winner = name
                            state, _ = self.claim(state, cmd, name)
                        continue
                    answer = ["AnswerModel", *cmd[1:], name.lower(), ["Wants", "open_tasks"]]
                    if name.lower() != winner:
                        self.refuse(state, "helper", answer)
                    else:
                        kind, state, _, details = self.issue(state, "helper", answer, name)
                        self.assertEqual((kind, details[-1]), ("Note", winner))
                        noted = name
                self.assertEqual(state[2][1][6], noted)
                outcomes.append(winner)
            self.assertEqual([outcomes.count(k) for k in "ab"], [90, 90])

    def test_roles_bindings_and_keep_control(self):
        state, _ = self.ask(self.second, "Replace")
        cmd = worker.recover(**self.peek(state, "read"))["command"]
        claimed, _ = self.claim(state, cmd, "winner")
        answer = ["AnswerModel", *cmd[1:], "winner", ["Wants", "open_tasks"]]
        for current, signal in ((state, cmd), (claimed, answer)):
            for actor in task_package.KEYS.keys() - {"helper"}:
                self.refuse(current, actor, signal)
            for actor in task_package.KEYS.keys() - {"runner"}:
                self.refuse(current, actor, ["QueryAttempt"])
            for i in range(1, len(signal)):
                self.refuse(current, "helper", [*signal[:i], "other", *signal[i+1:]])
        self.refuse(state, "helper", answer)
        broken = deepcopy(claimed)
        broken[3].clear()
        self.assertEqual(query_start.read(broken), ["Incomplete"])
        with self.assertRaises(ValueError):
            worker.recover(**self.peek(broken, "read"))
        kept, original = self.ask(self.first, "Keep")
        self.assertEqual(query_start.read(kept), [])
        self.refuse(kept, "helper", cmd)
        self.assertEqual(self.issue(kept, "helper", ["Answer", original[1], ["Wants", "open_tasks"]], "k")[0],
                         "Note")

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent MM2 comparison")
    def test_both_programs_survive_a_lost_start_receipt(self):
        for initial in (self.first, self.second):
            state, _ = self.ask(initial, "Augment")
            cmd = worker.recover(**self.peek(state, "begin"))["command"]
            claimed, _ = self.claim(state, cmd, "unseen")
            view = worker.recover(**self.peek(claimed, "later"))
            rows = view["wait"][2][1][4]
            with patch.object(learn, "CASES", [(key, status, "NA") for key, status in rows]):
                for program in (view["candidate"][2][3], view["rollback"][1][4][3]):
                    learn_probe.check_mork(Path(os.environ["MORK_BIN"]), program)
                    self.assertNotIn("B", task_tool.select(program, rows)[1])
            self.assertEqual(view["command"], [])

    def test_rendered_reader_and_mutating_route(self):
        source = query_start.install(self.run_id, task_package.KEYS)
        self.assertNotRegex(source, r"PENDING_QUERY|RUN_ID|_PK")
        self.assertEqual(source.count("contract govern("), 1)
        self.assertEqual(source.count("contract packageStep("), 1)
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count("<- cell) {") - source.count("<<- cell) {"), 1)
        read = source.split('["QueryAttempt"]] =>')[1].split('["Decision", ticket]] =>')[0]
        self.assertEqual(read.count("<<- cell"), 1)
        self.assertIn('if (actor == "runner")', read)
        self.assertNotRegex(read, r"cell!|govern!|packageStep!")
        self.assertIn('["StartModel", n, input, ask, store.nth(1)]', source)
        self.assertIn('winner, ["Wants", "open_tasks"]]', source)
        self.assertIn('details ++ [winner]', source)
        gslt.Call(["QueryAttempt"]).term(self.run_id, "rho:id:" + "a" * 54)
