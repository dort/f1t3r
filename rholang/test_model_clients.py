"""Stage 3. Two signers on a copy of the repaired open_tasks query. No node or socket."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import (check_replies, gslt, helpers, model_clients as model, model_clients_worker as worker,
               query_start_worker, task_package)
from .test_query_start import CHECKOUT, QueryScenario, fresh
from .test_task_package import control, ready

A, B = model.CLIENTS
H = 100 + model.WINDOW


class Clients(QueryScenario, unittest.TestCase):
    def apply(self, state, actor, signal, deploy, height, preferred="Either"):
        gslt.Call(signal).term(self.run_id, "rho:id:" + "a" * 54)
        return model.transition(state, actor, signal, deploy, run=self.run_id, height=height, preferred=preferred)

    def open_job(self, initial, mode, preferred, ask_height=100):
        ordinary, request = self.ask(initial, mode)
        decision = ["Decide", *initial[2][2][1:3], mode]
        _, active, *_ = self.apply(initial, "owner", decision, "new-owner", ask_height - 2)
        event = ["Event", active[0][2][1], active[1][1], "query-send"]
        _, heard, *_ = self.apply(active, "agent", event, "new-event", ask_height - 1)
        kind, state, effect, details = self.apply(heard, "agent", ["Step"], "new-ask", ask_height, preferred)
        job = ["ModelJob", ordinary[2], preferred, ask_height + model.WINDOW, []]
        self.assertEqual((kind, state, effect, details),
                         ("Ask", [*ordinary[:2], job, ordinary[3]], ["Quiet"], []))
        self.assertEqual(self.apply(state, "owner", decision, "repeat", ask_height + 1)[0], "Recalled")
        return state, request

    def read(self, state, client, height, read, records=None):
        kind, same, effect, details = self.apply(state, client, ["QueryAttempt"], read, height)
        self.assertEqual((kind, same, effect), ("QueryAttempt", state, ["Quiet"]))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, read=read, run=self.run_id, records=records or [], client=client)

    def win(self, state, client, command, height, writer="winner"):
        kind, after, effect, details = self.apply(state, client, command, writer, height)
        expected = [*state[:2], [*state[2][:-1], [client, writer, height]], state[3]]
        self.assertEqual((kind, after, effect, details),
                         ("ModelStarted", expected, ["Quiet"], [writer, *command[1:], client, height]))
        return after, dict(run=self.run_id, kind=kind, state=after[:3], effect=effect, details=details)

    def ignored(self, state, actor, command, height):
        before = deepcopy(state)
        self.assertEqual(self.apply(state, actor, command, "ignored", height), ("Ignored", before, ["Quiet"], []))

    def test_priority_through_h_applies_to_inclusion_only_until_claim(self):
        for preferred, other in permutations(model.CLIENTS):
            asked, _ = self.open_job(self.second, "Replace", preferred)
            start = worker.recover(**self.read(asked, preferred, H, "preferred"))["command"]
            for height in (H - 1, H):
                early = self.read(asked, other, height, "early")
                self.assertEqual(worker.recover(**early)["command"], [])
                with self.assertRaisesRegex(ValueError, "eligible"):
                    next(worker.live_start(early))
                self.ignored(asked, other, start, height)
            # An identical command first included later can win, even if prepared early.
            fallback = self.read(asked, other, H + 1, "later")
            self.assertEqual(worker.recover(**fallback)["command"], start)
            for who, when in ((preferred, H), (other, H + 1), (preferred, H + 1)):
                claimed, _ = self.win(asked, who, start, when)
                for client in model.CLIENTS:
                    self.ignored(claimed, client, start, H + 100)
                    late = self.read(claimed, client, H + 100, "late")
                    self.assertEqual(worker.recover(**late)["command"], [])

    def test_carried_past_priority_with_and_without_an_intervening_claim(self):
        # Claude's counter probe at b5c4268. Only the heights are measured.
        # Put the hypothetical cutoff one above the tip sampled before submission.
        for tip, kept, carried in ((75847, 75849, 75855), (75860, 75861, 75867),
                                   (75872, 75873, 75879), (75884, 75885, 75890)):
            for preferred, backup in permutations(model.CLIENTS):
                asked, _ = self.open_job(self.first, "Replace", preferred, tip + 1 - model.WINDOW)
                command = worker.recover(**self.read(asked, preferred, tip, "early"))["command"]
                self.ignored(asked, backup, command, tip)
                for client in model.CLIENTS:
                    self.win(asked, client, command, carried)
                first, _ = self.win(asked, preferred, command, kept)
                self.ignored(first, backup, command, carried)
                if kept > tip + 1:
                    other, _ = self.win(asked, backup, command, kept)
                    self.ignored(other, preferred, command, carried)
                else:
                    self.ignored(asked, backup, command, kept)

    def test_both_orders_and_losing_first_block_receipt(self):
        for priority in ("Either", A, B):
            state, _ = self.open_job(self.first, "Augment", priority)
            at = 101 if priority == "Either" else H + 1
            for left, right in permutations(model.CLIENTS):
                live = worker.live_start(self.read(state, left, at, "left"))
                lost = worker.live_start(self.read(state, right, at, "right"))
                command = next(live)
                self.assertEqual(next(lost), command)
                settled, reply = self.win(state, left, command, at + 1)
                sibling, overturned = self.win(state, right, command, at + 1, "loser")
                self.ignored(settled, right, command, at + 2)
                self.assertNotEqual(sibling, settled)
                with self.assertRaisesRegex(ValueError, "unconfirmed"):
                    lost.send(("loser", overturned, self.read(settled, right, at + 3, "other")))
                request = live.send(("winner", reply, self.read(settled, left, at + 3, "seen")))
                self.assertEqual(request["payload"]["metadata"]["start"], "winner")
                with self.assertRaises(StopIteration):
                    next(live)

    def test_one_survivor_and_restart_before_or_after_acceptance(self):
        for preferred, survivor in permutations(model.CLIENTS):
            for initial in (self.first, self.second):
                for mode in ("Augment", "Replace"):
                    state, original = self.open_job(initial, mode, preferred)
                    live = worker.live_start(self.read(state, survivor, H + 1, "open"))
                    command = next(live)
                    claimed, reply = self.win(state, survivor, command, H + 2)
                    request = live.send(("winner", reply, self.read(claimed, survivor, H + 3, "after")))
                    self.assertEqual(json.loads(request["payload"]["messages"][0]["content"]), original[2])
                    with TemporaryDirectory() as tmp:
                        log = Path(tmp) / "fake.jsonl"
                        log.touch()
                        recovery = self.read(claimed, preferred, H + 10, "replacement")
                        before = fresh(recovery, worker.__name__)
                        self.assertEqual((before["command"], helpers.read(log)), ([], []))
                        helpers.exchange(helpers.provider_handler(CHECKOUT), log, **request,
                                         response_body=query_start_worker.ANSWER)
                        row, = helpers.read(log)
                        self.assertEqual(fresh(recovery, worker.__name__), before)
                        # A restarted winner can publish the exact saved outcome, never send again.
                        saved = self.read(claimed, survivor, H + 11, "new", [row])
                        with self.assertRaisesRegex(ValueError, "eligible"):
                            next(worker.live_start(saved))
                        for bad in ([], [row, row], [dict(row, body="other")]):
                            self.assertEqual(worker.recover(**dict(saved, records=bad))["command"], [])
                        answer = fresh(saved, worker.__name__)["command"]
                        self.assertEqual(answer, ["AnswerModel", *command[1:], "winner", ["Wants", "open_tasks"]])
                        self.ignored(claimed, preferred, answer, H + 12)
                        kind, noted, effect, details = self.apply(claimed, survivor, answer, "note", H + 12)
                        old = ["Ids", ["A"] if initial is self.first else ["A", "D"]]
                        new = ["Ids", ["A", "C"] if initial is self.first else ["A", "C", "D"]]
                        value, prediction = (old, new) if mode == "Augment" else (new, [])
                        self.assertEqual((kind, effect, details),
                                         ("Note", ["Quiet"], ["new-owner", value, prediction, "winner", survivor]))
                        self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", value], state[0][3][1]])
                        for role in model.CLIENTS:
                            self.ignored(noted, role, answer, H + 13)
                            self.ignored(noted, role, ["Start", noted[2][1]], H + 13)
                        self.finish_offer(noted, Path(tmp) / "destination.jsonl")
                        self.assertEqual(helpers.read(log), [row])

    def test_wrong_role_read_id_or_height_cannot_release_a_request(self):
        asked, _ = self.open_job(self.second, "Replace", A)
        before = self.read(asked, A, 101, "start")
        command = worker.recover(**before)["command"]
        for role in task_package.KEYS:
            self.ignored(asked, role, command, 102)
        self.ignored(asked, B, [*command, "height"], H)
        self.ignored(asked, A, command[:-1] + ["replaced"], H)
        claimed, reply = self.win(asked, A, command, 102)
        seen = self.read(claimed, A, 103, "read")
        for bad in (dict(seen, client=B), self.read(claimed, A, 101, "early"),
                    self.read(claimed, A, 103, "winner"), self.read(claimed, A, 103, "start"),
                    dict(seen, records=[{}]), self.read(asked, A, 103, "old")):
            live = worker.live_start(before)
            next(live)
            with self.assertRaises(ValueError):
                live.send(("winner", reply, bad))
        for bad in (None, dict(reply, kind="Ignored"), dict(reply, details=reply["details"][:-1])):
            live = worker.live_start(before)
            next(live)
            with self.assertRaises(ValueError):
                live.send(("winner", bad, seen))
        for who, at in ((B, H), (A, True), (A, 99), ("helper", 102)):
            changed = deepcopy(seen)
            changed["receipt"]["details"][2][0][2] = [who, "winner", at]
            with self.assertRaises(ValueError):
                worker.recover(**changed)

    def test_start_and_late_answer_across_rollback(self):
        run, _, _, roles, rows = control()
        state = model.initial()

        def apply(actor, signal, writer, height):
            return model.transition(state, actor, signal, writer, run=run, height=height, preferred=A)

        for i, row in enumerate(rows[1:179], 2):
            actor, cmd = roles[row["signer"]], row["signal"]
            if i == 96:
                for name in task_package.WORKERS[:2]:
                    kind, state, *_ = apply(name, ready(state, name), name, 96)
                    self.assertEqual(kind, "Reported")
            if i == 104:
                start = ["StartModel", cmd[1], *state[2][1][1:], state[1][1]]
                kind, state, *_ = apply(A, start, "winner", 104)
                self.assertEqual(kind, "ModelStarted")
                actor, cmd = A, ["AnswerModel", *start[1:], "winner", cmd[2]]
                late = deepcopy(cmd)
            kind, state, effect, details = apply(actor, cmd, row["deploy"], i)
            reference = row["receipt"]
            self.assertEqual(kind, reference["kind"], i)
            self.assertEqual(effect, ["Quiet"] if i == 101 else reference["effect"])
            if i == 104:
                self.assertEqual(details, [*reference["details"], "winner", A])
            if 104 <= i <= 177 and "state" in reference:
                self.assertEqual(state[:3], reference["state"], i)
            if i in (134, 178):
                for client in model.CLIENTS:
                    for stale in (start, late):
                        self.assertEqual(apply(client, stale, "late", i), ("Ignored", state, ["Quiet"], []))

    def test_rendered_signers_clock_and_refusals(self):
        for priority in ("Either", A, B):
            source = model.install(self.run_id, model.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn('blockData(`rho:block:data`)', source)
            self.assertLess(source.index("@height, _, _ <- blockInfo"), source.index("@decisions <- cell"))
            self.assertIn(f'["ModelJob", waiting, "{priority}", height + {model.WINDOW}, []]', source)
            self.assertIn("actor == preferred or height > through", source)
            for client in model.CLIENTS:
                self.assertIn(f'"{model.KEYS[client]}" => role!("{client}")', source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            silent = source.replace('match [claim, facts.nth(4)] {', 'match [claim, facts.nth(4)] { [[], _] => Nil')
            with self.assertRaisesRegex(ValueError, "govern: silent arm"):
                check_replies.check(silent)
        for other in set(model.KEYS) - {B}:
            with self.assertRaisesRegex(ValueError, "distinct"):
                model.install(self.run_id, dict(model.KEYS, clientB=model.KEYS[other]), preferred=A)
