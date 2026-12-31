"""An interrupted reader misses a rollback, a new MM2 comparison and a model turn."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, evidence, flat_batch, helpers, model_body, model_clients, model_encoding_worker, model_flat,
               model_fresh_release_worker, model_outage, model_past_pair, model_past_repair as repair,
               model_past_repair_worker as worker, model_past_worker as past, model_release_race,
               model_release_refusal, model_window, package_worker, query_start_worker, task_package,
               test_model_past_worker)
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past_pair import PairFixture
from .test_model_release_race import ReleaseFixture, compact_size
from .test_model_return import EXPIRED, PENDING, broken_relay_evidence
from .test_query_start import CHECKOUT
from .test_task_package import control, ready
from .test_trial_check import receipt


def issue(model, state, role, command, writer, height):
    past.command_term(RUN, URI, command)
    return model.transition(state, role, test_model_past_worker.linked(command), writer,
                            run=RUN, height=height, preferred=past.A)


def peek(state, command, writer, height, role="runner"):
    kind, same, effect, details = issue(repair.MODEL, state, role, command, writer, height)
    if same != state or effect != ["Quiet"]:
        raise AssertionError("recovery changed the turn")
    return model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details, height=height))


def question(state, client, writer, height):
    reply = peek(state, ["QueryAttempt"], writer, height, client)
    reply.pop("height")
    return dict(receipt=reply, read=writer, run=RUN, client=client, records=[])


class Reads:
    def __init__(self, state, start=3000, stop=None, edit=None):
        self.state, self.start, self.stop, self.edit = state, start, stop, edit
        self.commands, self.receipts = [], []

    def __call__(self, commands):
        (role, signal), = commands
        if role != "runner" or signal[0] not in ("RepairClaim", "RepairHold", "RepairRelease", "RepairReturn",
                                                "RepairHead", "RepairLink", "RepairPage", "PastPair",
                                                "ModelHistory", "PastPage"):
            raise AssertionError("unexpected recovery command")
        if signal[0] in ("PastPage", "RepairPage") and signal[1][1] == self.stop:
            raise InterruptedError
        height = self.start + len(self.commands)
        writer = f"reader-{height}"
        reply = peek(self.state, signal, writer, height)
        if self.edit:
            self.edit(signal, reply)
        self.commands.append(signal)
        self.receipts.append(reply)
        return [(reply, writer)]


class RepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed = model_window.repaired(RUN)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=seed))
        cls.source, initial = repair.fixture(RUN, model_clients.KEYS)
        # Fork at the end of the original eight turns. The two controls
        # use the same writers and heights, with and without checkpoints.
        host = PairFixture(model_past_pair.fixture(RUN, evidence.KEYS))
        assert host.state == initial
        host.run("ModelPastPair")
        full = ReleaseFixture(model_release_race.fixture(RUN, evidence.KEYS))
        full.run("ModelRelease")
        cls.host = host
        cls.before, cls.whole = host.state, full.state
        cls.grants = [(receipt(host.trace, i)["details"][2], receipt(host.trace, i + 1)["details"])
                      for i in (80, 93)]
        cls.original = past.cold_notes(RUN, Reads(cls.before, 2100), [], capacity=65536, joined=True)
        _, _, _, actors, rows = control()
        cls.lesson = [(actors[row["signer"]], model_flat.pack(row["signal"]), row["deploy"], row["receipt"]["kind"])
                      for row in rows[131:178]]

    def change(self, mode="Augment", late=None, *, extended=None, client=past.A, before_send=False, prefix=None):
        if extended is None:
            state, full = prefix or (self.before, self.whole)
            height = 2200
        else:
            state, full, height = extended, None, 22000
        count = state[4][0]
        self.steps = {}

        def apply(actor, command, writer, expected, *, same_height=False):
            nonlocal state, full, height
            if not same_height:
                height += 1
            kind, state, effect, details = issue(repair.MODEL, state, actor, command, writer, height)
            self.assertEqual(kind, expected, writer)
            if full is not None:
                tag, full, _, _ = issue(model_release_race.MODEL, full, actor, command, writer, height)
                self.assertEqual(tag, expected, writer)
            self.steps[writer] = state
            return details

        def delayed():
            first = state[5][1][0][1]
            tag, decision, empty, assignment = state[4][2][first]
            _, n, event, step, base, start, *_ = model_flat.pack(decision[2])
            answer = ["AnswerModel", n, event, step, [base, assignment[2]], start,
                      ["Wants", "open_tasks"], model_body.reports(start)[0]]
            before = state
            # Keep the original Ask and Start heights fixed across orders.
            # Those heights are part of the bytes the worker must recover.
            self.assertEqual(empty, [])
            apply("clientB", answer, "wrong-client", "Ignored", same_height=True)
            details = apply(past.A, answer, "delayed", "LateAnswer", same_height=True)
            self.assertEqual(state[:4] + state[5:], before[:4] + before[5:])
            self.assertEqual(state[4], [*before[4][:2], {**before[4][2], first: [tag, decision, details, assignment]},
                                         before[4][3]])
            apply(past.A, answer, "duplicate", "Ignored", same_height=True)

        # The intervening local query and lesson add five questions and
        # two Pause pages. Neither gets an entry in the model archive.
        offset = model_flat.pack(state[0][2][1])[1] - 9
        for actor, signal, writer, expected in self.lesson:
            if signal[0] in ("Event", "Answer"):
                signal = [signal[0], ["Number", signal[1][1] + offset], *signal[2:]]
            apply(actor, signal, writer, expected)
            if writer == late:
                delayed()
        self.assertEqual((len(state[-1]), state[4][0]), (count + 1, count))
        for who in task_package.WORKERS[:2]:
            apply(who, ready(state, who), who + "-ready", "Reported")
        apply("owner", ["Decide", *state[2][2][1:3], mode], "adopt", "Adopted")
        if late == "adopt":
            delayed()
        n = model_flat.pack(state[0][2][1])
        apply("agent", ["Event", n, "adopt", "query-send"], "input", "Hear")
        apply("agent", ["Step"], "question", "Ask")
        if client is None:
            return state, full
        if client != past.A:
            height = state[2][3]  # next inclusion is one height past A's priority
        args = [n, "input", "question", ["adopt", state[2][-1]]]
        apply(client, ["StartModel", *args], "start", "ModelStarted")
        if late == "start":
            delayed()
        answer = ["AnswerModel", *args, "start", ["Wants", "open_tasks"], model_body.reports("start")[1]]
        self.new_note = apply(client, answer, "answer", "Note")
        if before_send:
            return state, full
        apply("helper", ["Start", model_flat.pack(state[2][1])], "send", "Started")
        if late == "send":
            delayed()
        return state, full

    def interrupt(self, stop=4, joined=True):
        walk = {}
        with self.assertRaises(InterruptedError):
            past.cold_notes(RUN, Reads(self.before, 2050, stop), [], capacity=65536, joined=joined, walk=walk)
        self.assertEqual(len(walk["pages"]), 7 - stop)
        return json.loads(json.dumps(walk))

    def whole_history(self, state, pin):
        kind, same, effect, details = issue(model_release_race.MODEL, state, "runner", ["ModelHistory", pin],
                                            "reference", 3100)
        self.assertEqual(same, state)
        reply = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details))
        proof = model_flat.recover(receipt=reply, run=RUN, read="reference", target=pin)
        return flat_batch.encode(proof, counters=False)

    def claim(self, asked, client, capacity=65536, *, tag="", released=False):
        # The survivor starts with no pages or earlier keys. Simulate one
        # height per read, then settle its command on the checkpointed copy.
        through = asked[2][3]
        observed = through + 1 if client != past.A else through
        before = question(asked, client, tag + "before", observed)
        batch = Reads(asked, observed + 1)
        live = worker.live_start(before, batch, capacity=capacity)
        signal = next(live)
        if released:
            pos = asked[4][0]
            page = ["RepairPage", asked[-1][pos][0], [pos - 1, *asked[5][pos][1]]]
            self.assertEqual(batch.commands[:2], [["RepairRelease"], page])
        elif asked[1][0] == 4:
            self.assertEqual(batch.commands[0], ["RepairPage", asked[-1][len(asked[-1])][0], []])
        else:
            self.assertEqual(batch.commands[0], ["PastPair", []])
        self.assertEqual(len(batch.commands), len(asked[-1]) + 1 + int(released))
        at = observed + len(batch.commands) + 1
        kind, won, effect, details = issue(repair.MODEL, asked, client, signal, tag + "start", at)
        self.assertEqual((kind, details[-2:]), ("ModelStarted", [client, at]))
        reply = model_flat.pack(dict(run=RUN, kind=kind, state=won[:3], effect=effect, details=details))
        after = question(won, client, tag + "after", at + 1)
        return live, signal, won, (tag + "start", reply, after)

    def across_clients(self, mode, clients, log):
        """Replay two ordinary turns, change the repair and lose every client cache."""
        state, full = self.before, self.whole
        handler = helpers.provider_handler(CHECKOUT)
        original, returns = [], []
        walk = {}

        def both(role, command, writer, height, expected):
            nonlocal state, full
            kind, state, _, details = issue(repair.MODEL, state, role, command, writer, height)
            other, full, *_ = issue(model_release_race.MODEL, full, role, command, writer, height)
            self.assertEqual((kind, other), (expected, expected))
            return details

        for i, client in enumerate(clients):
            tag = f"turn-{i}-"
            if i < 2:
                n, at = ["Number", 24 + 2 * i], 2000 + 50 * i
                both("agent", ["Event", n, state[1][1], "query-send"], tag + "input", at, "Hear")
                both("agent", ["Step"], tag + "step", at + 1, "Ask")
            else:
                with self.assertRaises(InterruptedError):
                    worker.previous_pair(RUN, Reads(state, 2100, stop=5), [], capacity=65536, walk=walk)
                self.assertEqual(len(walk["pages"]), 4)
                state, full = self.change(mode, client=None, prefix=(state, full))

            live, signal, won, verdict = self.claim(state, client, tag=tag)
            start, reply, after = verdict
            at = reply["details"][-1]
            # Probe copies of the winning state. Neither a competing
            # Start nor an earlier AnswerModel can advance this question.
            for role in model_clients.CLIENTS:
                copy = issue(repair.MODEL, won, role, signal, tag + "lost-" + role, at + 1)
                self.assertEqual(copy[:2], ("Ignored", won))
            for j, (role, prior) in enumerate(returns):
                late = issue(repair.MODEL, won, role, prior, tag + f"late-{j}", at + 1)
                self.assertEqual(late[:2], ("Ignored", won))
            kind, full, *_ = issue(model_release_race.MODEL, full, client, signal, start, at)
            self.assertEqual(kind, "ModelStarted")
            state = won
            request = live.send(verdict)
            body = model_body.response_bytes(model_body.reports(start)[1])
            answer = live.send(helpers.exchange_bytes(handler, log, **request, response_body=body))
            live.close()
            note = both(client, answer, tag + "note", at + 2, "Note")
            returns.append((client, answer))
            original.append((after["receipt"]["details"][2], note, request, body))
            offer = model_flat.pack(state[2][1])
            send, hold = tag + "send", tag + "hold"
            both("helper", ["Start", offer], send, at + 3, "Started")
            if i < 2:
                both("owner", ["Unknown", offer, send], hold, at + 4, "Held")
                both("owner", ["Confirm", hold, [["Accepted", RUN, offer, send]]], tag + "owner", at + 5, "Recorded")
                both("agent", ["Step"], tag + "local", at + 6, "Ask")
                both("helper", ["Answer", ["Number", n[1] + 1], ["Rests"]], tag + "pause", at + 7, "Pause")

        reads, resumed = Reads(state), Reads(state, 3100)
        proofs = worker.recover(RUN, reads, [], capacity=65536)
        self.assertEqual(worker.recover(RUN, resumed, [], capacity=65536, walk=json.loads(json.dumps(walk))), proofs)
        self.assertEqual((len(reads.commands), len(resumed.commands)), (14, 10))
        self.assertEqual([p["number"] for p in proofs], [33, 26, 24])
        self.assertEqual([p["client"] for p in proofs], list(reversed(clients)))
        self.assertEqual(proofs[0]["value"][1], ["A", "D"] if mode == "Augment" else ["A", "C", "D"])
        self.assertEqual(handler.served, 3)
        for proof, (_, _, request, body), row in zip(reversed(proofs), original, helpers.read(log), strict=True):
            self.assertEqual(proof, self.whole_history(full, [proof["position"], *proof["key"]]))
            self.assertEqual((proof["spent"], proof["provider"]), (1, None))
            self.assertEqual(proof["request_body"], request["payload"].hex())
            self.assertEqual(proof["client_response"], dict(status=200, body=body.hex()))
            self.assertTrue(query_start_worker.matches_bytes([row], request, body, status=200))
        return state, original, reads.receipts, walk

    def test_each_client_order_across_rollback_and_the_second_lesson(self):
        cases = []
        for mode, clients in product(("Augment", "Replace"), product(model_clients.CLIENTS, repeat=3)):
            with self.subTest(mode=mode, clients=clients), TemporaryDirectory() as directory:
                state, original, replies, walk = self.across_clients(mode, clients, Path(directory) / "provider")
                grants = [item[:2] for item in original]
                facts, expected = self.comparison(state, replies, grants)
                cases.append((facts, expected))
                cases.extend(broken_relay_evidence(facts))
                # A cold reader has no earlier observation of either slot.
                # A returning reader must detect a change before reusing pages.
                for pos in (10, 11):
                    other = deepcopy(state)
                    claim = other[5][pos][2][1][2]
                    claim[0] = "clientB" if claim[0] == past.A else past.A
                    reads = Reads(other)
                    proof = worker.recover(RUN, reads, [], capacity=65536)[12 - pos]
                    self.assertEqual(proof["client"], claim[0])
                    self.assertNotEqual(proof["request_body"], original[pos - 10][2]["payload"].hex())
                    altered, _ = self.comparison(state, reads.receipts, grants)
                    cases.append((altered, None))
                    resumed = Reads(other, 3100)
                    with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                        worker.recover(RUN, resumed, [], capacity=65536, walk=deepcopy(walk))
                    self.assertEqual([cmd[0] for cmd in resumed.commands], ["RepairLink", "PastPair"])
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_repair.mm2", cases)
            self.assertEqual(counts, {"Recovered": 16, "withheld": 3360})

    def test_both_ordinary_claims_use_their_own_priority_window(self):
        with TemporaryDirectory() as directory:
            state, _, _, _ = self.across_clients("Replace", ["clientB"] * 3, Path(directory) / "provider")
        pin = [11, *state[5][11][0]]
        pair, link = ["PastPair", pin], ["RepairLink", []]
        # The old four-slot installation and reader have no B.
        self.assertEqual(issue(model_past_pair.MODEL, state, "runner", pair, "read", 3000)[3][1], [])
        with self.assertRaisesRegex(ValueError, "wrong model client"):
            past.cold_notes(RUN, Reads(state), [], capacity=65536, target=pin, joined=True)
        for pos in (10, 11):
            entry = state[5][pos]
            through = entry[2][1][1]
            noted = entry[2][-1]
            step, start = entry[0]
            for role, at, sent, valid in (
                ("clientA", through - model_clients.WINDOW, noted, True),
                ("clientA", through - model_clients.WINDOW - 1, noted, False),
                ("clientB", through, noted, False), ("clientB", through + 1, noted, True),
                ("owner", through + 1, noted, False), ("clientB", noted + 1, noted + 1, False),
                ("clientB", through + 1, noted - 1, False), ("clientB", through + 1, 3001, False),
            ):
                other = deepcopy(state)
                other[5][pos][2][1][2] = [role, start, at]
                other[4][2][step][2] = sent
                with self.subTest(position=pos, client=role, height=at, sent=sent):
                    self.assertEqual(bool(peek(other, pair, "peek", 3000)["details"][1]), valid)
                    # RepairLink follows only position 11. The pair must still check 10.
                    self.assertEqual(bool(peek(other, link, "peek", 3000)["details"][1]), valid or pos == 10)
                    if valid:
                        self.assertEqual(worker.recover(RUN, Reads(other), [], capacity=65536)[12 - pos]["client"], role)
                    else:
                        with self.assertRaises(ValueError):
                            worker.recover(RUN, Reads(other), [], capacity=65536)

            # Check the worker independently of the Rholang lookup.
            def too_early(signal, reply):
                if signal[0] == "PastPair":
                    current, prior = reply["details"][1][3:]
                    slot = current[1] if pos == 11 else prior[4]
                    slot[1][1][2] = ["clientB", start, through]

            with self.assertRaisesRegex(ValueError, "invalid claim height"):
                worker.recover(RUN, Reads(state, edit=too_early), [], capacity=65536)

    def test_a_missing_or_changed_last_page_prevents_the_ordinary_start(self):
        n = ["Number", 24]
        event = ["Event", n, self.before[1][1], "query-send"]
        _, heard, *_ = issue(repair.MODEL, self.before, "agent", event, "input", 2000)
        _, asked, *_ = issue(repair.MODEL, heard, "agent", ["Step"], "ask", 2001)
        before = question(asked, "clientB", "before", 2006)
        with self.assertRaises(InterruptedError):
            next(worker.live_start(before, Reads(asked, 2010, stop=8), capacity=65536))

        def changed(signal, reply):
            if signal[0] == "PastPage" and signal[1][1] == 8:
                reply["details"][1][1][1][2][1][-1] = "other-helper"

        with self.assertRaises(ValueError):
            next(worker.live_start(before, Reads(asked, 2010, edit=changed), capacity=65536))
        self.assertEqual(asked[2][4], [])
        self.assertEqual(asked[4], self.before[4])

    def test_either_survivor_can_finish_with_one_independent_exchange(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            with self.subTest(mode=mode, client=client), TemporaryDirectory() as directory:
                asked, full = self.change(mode, client=None)
                live, signal, won, verdict = self.claim(asked, client)
                request = live.send(verdict)
                at = verdict[1]["details"][-1]
                # One in-memory fake handler, no listener or external provider.
                handler = helpers.provider_handler(CHECKOUT)
                log = Path(directory) / "provider"
                body = model_body.response_bytes(model_body.reports("start")[1])
                exchange = helpers.exchange_bytes(handler, log, **request, response_body=body)
                answer = live.send(exchange)
                with self.assertRaises(StopIteration):
                    next(live)
                kind, noted, _, _ = issue(repair.MODEL, won, client, answer, "answer", at + 2)
                self.assertEqual(kind, "Note")
                self.assertEqual(issue(repair.MODEL, noted, client, answer, "copy", at + 3)[:2], ("Ignored", noted))
                # Lose the client and its verdict before a helper has acted.
                offered, *previous = worker.recover(RUN, Reads(noted, at + 3), [], capacity=65536)
                self.assertEqual(tuple(previous), self.original)
                self.assertEqual(offered["delivery"], [])
                self.assertEqual(offered["request_body"], request["payload"].hex())
                self.assertEqual(offered["client_response"], dict(status=exchange[0], body=exchange[1].hex()))
                send = ["Start", model_flat.pack(noted[2][1])]
                kind, state, _, _ = issue(repair.MODEL, noted, "helper", send, "send", at + 15)
                self.assertEqual(kind, "Started")
                # Same writers and inclusion heights with an undivided Past.
                for actor, command, ref, delay, expected in (
                    (client, signal, "start", 0, "ModelStarted"), (client, answer, "answer", 2, "Note"),
                    ("helper", send, "send", 15, "Started"),
                ):
                    kind, full, _, _ = issue(model_release_race.MODEL, full, actor, command, ref, at + delay)
                    self.assertEqual(kind, expected)
                result = worker.recover(RUN, Reads(state), [], capacity=65536)
                new, old, earlier = result
                self.assertEqual((old, earlier), self.original)
                self.assertEqual(new, self.whole_history(full, []))
                self.assertEqual(new, dict(offered, delivery=["helper", "send", at + 15]))
                self.assertEqual((new["spent"], new["client"], new["started"], new["provider"]), (1, client, at, None))
                self.assertEqual(new["request_body"], request["payload"].hex())
                self.assertEqual(new["client_response"], dict(status=exchange[0], body=exchange[1].hex()))
                self.assertEqual(new["value"][1], ["A", "D"] if mode == "Augment" else ["A", "C", "D"])
                self.assertTrue(query_start_worker.matches_bytes(helpers.read(log), request, exchange[1], status=200))
                self.assertEqual(handler.served, 1)
                self.assertEqual(worker.recover(RUN, Reads(self.finish(state)), [], capacity=65536), result)

    def test_helper_wins_during_the_walk_without_changing_the_first_observation(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            noted, full = self.change(mode, client=client, before_send=True)
            before = self.whole_history(full, [])
            self.assertEqual(before["delivery"], [])
            pin = [before["position"], *before["key"]]
            signal = ["Start", model_flat.pack(noted[2][1])]
            for cut in range(1, 12):
                batch = Reads(noted, 2300)
                at = batch.start + cut

                def advance(commands):
                    if len(batch.commands) == cut:
                        kind, batch.state, *_ = issue(repair.MODEL, noted, "helper", signal, "won", at)
                        self.assertEqual(kind, "Started")
                    return batch(commands)

                result = worker.recover(RUN, advance, [], capacity=65536)
                self.assertEqual(len(batch.commands), 12)
                self.assertEqual(result, (before, *self.original))
                # The earlier read did not reserve the delivery. A delayed
                # contender loses, and a new peek identifies the actual grant.
                self.assertEqual(issue(repair.MODEL, batch.state, "helper", signal, "lost", 2350)[:2],
                                 ("Ignored", batch.state))
                after = worker.recover(RUN, Reads(batch.state), [], capacity=65536, target=pin)
                self.assertEqual(after, (dict(before, delivery=["helper", "won", at]), *self.original))

    def test_restarting_a_stopped_walk_refreshes_the_offer_before_reusing_pages(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            noted, full = self.change(mode, client=client, before_send=True)
            before = self.whole_history(full, [])
            signal = ["Start", model_flat.pack(noted[2][1])]
            for stop in (10, 9, 8):
                walk = {}
                first = Reads(noted, 2300, stop)
                with self.assertRaises(InterruptedError):
                    worker.recover(RUN, first, [], capacity=65536, walk=walk)
                self.assertEqual(first.receipts[0]["details"][1][-1], ["Offered", signal[1]])
                self.assertEqual(len(walk["pages"]), 7)
                at = first.start + len(first.commands)
                kind, claimed, *_ = issue(repair.MODEL, noted, "helper", signal, "won", at)
                self.assertEqual(kind, "Started")
                fresh = Reads(claimed, at + 1)
                result = worker.recover(RUN, fresh, [], capacity=65536, walk=json.loads(json.dumps(walk)))
                self.assertEqual(result, (dict(before, delivery=["helper", "won", at]), *self.original))
                self.assertEqual(fresh.commands[:2], [["RepairLink", []], ["PastPair", before["earlier"]]])
                self.assertEqual([cmd[1][1] for cmd in fresh.commands[2:]], [10, 9, 8])

    def test_an_empty_send_slot_requires_the_live_offer_and_exact_gslt_state(self):
        claimed, _ = self.change(client="clientB")
        noted = self.steps["answer"]
        pin = [10, "question", "start"]
        found = peek(noted, ["RepairLink", pin], "read", 2258)["details"][1]
        self.assertEqual(found[-1], model_flat.pack(noted[2]))
        self.assertEqual(found[2][1][2], [])
        self.assertEqual(peek(noted, ["RepairLink", []], "read", 2257)["details"][1], [])
        for path, value in (
            ((0, 1), ["Turn", ["Rest"]]), ((0, 2), ["At", ["Zero"]]), ((0, 4), ["Model", ["Zero"]]),
            ((0, 3, 1, 1, 2), ["Ids", ["A", "C", "D"]]), ((0, 3, 1, 2, 2, 1, 3), "other-pause"),
            ((1, 1), "other-owner"), ((2, 1, 6), "other-note"), ((2, 1, 7), ["Ids", ["A"]]),
            ((4, 0), 11), ((4, 1), ["other", "start"]), ((4, 3, 1), 2),
            ((4, 2), {**noted[4][2], "question": ["helper", "unexpected", 2258]}),
        ):
            # The table shares some values across the cell and private
            # archive. Mutate just one channel, as in the rendered copy.
            changed = [deepcopy(part) for part in noted]
            field = changed
            for i in path[:-1]:
                field = field[i]
            field[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(peek(changed, ["RepairLink", pin], "read", 3000)["details"][1], [])
        for state in (claimed, self.finish(claimed)):
            missing = deepcopy(state)
            del missing[4][2]["question"]
            self.assertEqual(peek(missing, ["RepairLink", pin], "read", 3000)["details"][1], [])
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(noted, ["RepairLink", []], "read", 3000, role)["kind"], "Ignored")

    def test_replacement_requires_a_distinct_offer_witness_at_the_head(self):
        claimed, _ = self.change()
        noted = self.steps["answer"]
        pin = [10, "question", "start"]
        for state, path, value in (
            (noted, (7,), None),
            (noted, (7, 1, 6), "other-note"),
            (noted, (1,), 11),
            (noted, (2, 1, 2), ["helper", "invented", 2400]),
            (claimed, (2, 1, 2), []),
            (claimed, (7,), model_flat.pack(noted[2])),
        ):
            def damage(command, reply):
                if command[0] == "RepairLink":
                    # Keep the archive intact even where the two lists
                    # came from the same in-memory Python offer.
                    reply["details"] = json.loads(json.dumps(reply["details"]))
                    field = reply["details"][1]
                    for i in path[:-1]:
                        field = field[i]
                    field[path[-1]:path[-1] + 1] = [] if value is None else [value]

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                worker.recover(RUN, Reads(state, edit=damage), [], capacity=65536, target=pin)

    def test_priority_and_lost_grant_never_create_a_second_start(self):
        asked, _ = self.change(client=None)
        through = asked[2][3]
        early = question(asked, "clientB", "early", through)
        batch = Reads(asked)
        with self.assertRaisesRegex(ValueError, "no open priority"):
            next(worker.live_start(early, batch, capacity=65536))
        self.assertFalse(batch.commands)
        for client in model_clients.CLIENTS:
            live, signal, won, verdict = self.claim(asked, client)
            live.close()  # Lost winning verdict. No request was emitted.
            self.assertEqual(issue(repair.MODEL, asked, "clientB", signal, "early", through)[:2], ("Ignored", asked))
            self.assertEqual(won[4][3], ["input", 1, 2, ["question", "start"], []])
            for reader in model_clients.CLIENTS:
                self.assertEqual(issue(repair.MODEL, won, reader, signal, "again", 2400)[:2], ("Ignored", won))
                with self.assertRaisesRegex(ValueError, "no open priority"):
                    next(worker.live_start(question(won, reader, "restart", 2401), batch, capacity=65536))
            # A valid confirmation cannot substitute for another client's verdict.
            peer = next(role for role in model_clients.CLIENTS if role != client)
            other, *_ = self.claim(asked, peer)
            with self.assertRaisesRegex(ValueError, "unconfirmed grant"):
                other.send(verdict)
        self.assertFalse(batch.commands)

    def test_peer_sees_the_same_claim_before_and_after_acceptance(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            asked, _ = self.change(mode, client=None)
            peer = next(role for role in model_clients.CLIENTS if role != client)
            observations = []
            for reached in (False, True):
                live, signal, won, verdict = self.claim(asked, client)
                request = live.send(verdict)
                with TemporaryDirectory() as directory:
                    handler = helpers.provider_handler(CHECKOUT)
                    log = Path(directory) / "provider"
                    if reached:
                        body = model_body.response_bytes(model_body.reports("start")[1])
                        helpers.exchange_bytes(handler, log, **request, response_body=body)
                    live.close()  # Stop before publication, losing any answer.
                    observed = question(won, peer, "replacement", 2400)
                    observations.append(observed)
                    with self.assertRaisesRegex(ValueError, "no open priority"):
                        next(worker.live_start(observed, Reads(won), capacity=65536))
                    self.assertEqual(issue(repair.MODEL, won, peer, signal, "again", 2401)[:2], ("Ignored", won))
                    self.assertEqual(handler.served, int(reached))
                    self.assertEqual(len(helpers.read(log)) if log.exists() else 0, int(reached))
            self.assertEqual(observations[0], observations[1])

    def test_peer_checks_the_lesson_before_start_and_the_window_on_recovery(self):
        state, _ = self.change(client="clientB")
        asked = self.steps["question"]
        through = asked[2][3]
        before = question(asked, "clientB", "before", through + 1)
        for stop in range(1, 11):
            with self.assertRaises(InterruptedError):
                next(worker.live_start(before, Reads(asked, 2300, stop), capacity=65536))
        with self.assertRaisesRegex(ValueError, "capacity"):
            next(worker.live_start(before, Reads(asked), capacity=14342))

        def wrong_lesson(signal, reply):
            if signal[0] == "RepairPage" and signal[1][1] == 10:
                reply["details"][1][3][1][1][2][2] = "different-check"

        with self.assertRaisesRegex(ValueError, "different second comparison"):
            next(worker.live_start(before, Reads(asked, edit=wrong_lesson), capacity=65536))
        for role, height in (("clientB", through), ("clientA", through - model_clients.WINDOW - 1),
                             ("clientB", through + 3), ("helper", through + 1)):
            altered = deepcopy(state)
            altered[5][10][2][1][2] = [role, "start", height]
            self.assertEqual(peek(altered, ["RepairLink", []], "read", 3000)["details"][1], [])

            def change_receipt(signal, reply):
                if signal[0] == "RepairLink":
                    reply["details"][1][2][1][1][1][2] = [role, "start", height]

            with self.assertRaises(ValueError):
                worker.recover(RUN, Reads(state, edit=change_receipt), [], capacity=65536)

    def test_after_priority_a_plausible_client_swap_needs_the_original_grant(self):
        state, _ = self.change(client="clientB")
        actual, *_ = worker.recover(RUN, Reads(state), [], capacity=65536)
        altered = deepcopy(state)
        altered[5][10][2][1][2][0] = "clientA"
        other, *_ = worker.recover(RUN, Reads(altered), [], capacity=65536)
        # Both were eligible. Only the assignment in the request changes.
        self.assertNotEqual(actual["request_body"], other["request_body"])
        self.assertEqual(other, dict(actual, client="clientA", request_body=other["request_body"]))

    def test_each_mode_and_every_cut_against_the_complete_history(self):
        for mode in ("Augment", "Replace"):
            state, full = self.change(mode)
            cold = Reads(state)
            result = worker.recover(RUN, cold, [], capacity=65536)
            new, old, earlier = result
            self.assertEqual((old, earlier), self.original)
            self.assertEqual([p["position"] for p in result], [10, 9, 8])
            self.assertEqual([p["number"] for p in result], [29, 22, 20])
            self.assertEqual([len(p["context"][3]) for p in result], [51, 40, 36])
            self.assertEqual([p["spent"] for p in result], [1, 1, 1])
            self.assertEqual(old["value"], ["Ids", ["A", "C"]])
            revised = ["Ids", ["A", "C", "D"]]
            expected = (["Ids", ["A", "D"]], revised) if mode == "Augment" else (revised, [])
            self.assertEqual((new["value"], new["prediction"]), expected)
            for proof in result:
                self.assertEqual(proof, self.whole_history(full, [proof["position"], *proof["key"]]))
                self.assertIsNone(proof["provider"])
            self.assertEqual([len(bytes.fromhex(p["request_body"])) for p in result], [14342, 12457, 11002])
            self.assertEqual(len(cold.commands), 12)
            cold_bytes = sum(map(compact_size, cold.receipts))
            self.assertEqual(cold_bytes, 23719 if mode == "Augment" else 23704)
            for joined in (False, True):
                for stop in range(1, 8):
                    saved, resumed = self.interrupt(stop, joined), Reads(state)
                    self.assertEqual(worker.recover(RUN, resumed, [], capacity=65536, walk=saved), result)
                    self.assertEqual(cold_bytes - sum(map(compact_size, resumed.receipts)), (7 - stop) * 1535)
                    self.assertEqual(resumed.commands[:2], [["RepairLink", []], ["PastPair", [9, *old["key"]]]])
                    self.assertEqual([c[1][1] for c in resumed.commands[2:]], [*range(stop, 0, -1), 10, 9, 8])

    def test_frozen_requests_across_the_repair_after_question_256(self):
        # Fork at batch 100, before the host spends any IDs on its own cold reads.
        turns = test_model_past_worker.WorkerTests().extended_turns(self.host)
        state, grants = next((s, g) for turn, s, _, g, _ in turns if turn == 126)
        walk = {}
        with self.assertRaises(InterruptedError):
            past.cold_notes(RUN, Reads(state, 18000, 63), [], capacity=1_000_000, joined=True, walk=walk)
        self.assertEqual((walk["head"], len(walk["pages"]), compact_size(walk)), (127, 62, 107098))
        for mode in ("Augment", "Replace"):
            after, _ = self.change(mode, extended=state)
            reads = Reads(after, 23000)
            current, old, earlier = worker.recover(RUN, reads, [], capacity=1_000_000,
                                                   walk=json.loads(json.dumps(walk)))
            self.assertEqual((old, earlier), (grants[126], grants[125]))
            self.assertEqual([cmd[1][1] for cmd in reads.commands[2:]], [*range(63, 0, -1), 128, 127, 126])
            self.assertEqual((current["position"], current["number"]), (128, 265))
            cold = Reads(after, 23000)
            self.assertEqual(worker.recover(RUN, cold, [], capacity=1_000_000), (current, old, earlier))
            offered = worker.recover(RUN, Reads(self.steps["answer"], 23000), [], capacity=1_000_000)
            self.assertEqual(offered, (dict(current, delivery=[]), old, earlier))
            self.assertEqual((len(cold.commands), len(reads.commands)), (130, 68))
            self.assertEqual(sum(map(compact_size, cold.receipts)) - sum(map(compact_size, reads.receipts)), 95655)
            # Reconstruct from the original winning state, three Pause
            # writes and the undivided preceding prompt, using the old wire grammar.
            grant = peek(self.steps["start"], ["QueryAttempt"], "grant", 22400)["details"][2]
            fields, _, wait = grant
            rows = wait[2][3]
            for position in (128, 127, 126):
                cursor, entries = model_flat.pack(after[-1][position])
                self.assertEqual(rows.pop(), cursor)
                rows.extend(entries)
            self.assertEqual(rows.pop(), model_flat.pack(state[-1][125][0]))
            rows.extend(grants[126]["context"][3][1:])
            request = model_encoding_worker.reconstruct(RUN, test_model_past_worker.linked(wait),
                                                       fields[:3], fields[3])
            self.assertEqual(current["request_body"], request["payload"].hex())
            self.assertEqual(current["context"], wait[2])
            pending = Reads(self.steps["start"], 23000)
            claimed = worker.unreported(RUN, pending, [], capacity=1_000_000)
            self.assertEqual((claimed["context"], claimed["request_body"]), (wait[2], request["payload"].hex()))
            self.assertEqual(len(pending.commands), 130)
            # Fork before A's Start. B gets no saved walk or manifest, and
            # must reconstruct the same prompt with B's actual assignment.
            live, _, _, verdict = self.claim(self.steps["question"], "clientB", capacity=1_000_000)
            peer = live.send(verdict)
            live.close()
            assignment = verdict[2]["receipt"]["details"][2][0]
            self.assertEqual(peer, model_encoding_worker.reconstruct(
                RUN, test_model_past_worker.linked(wait), assignment[:3], assignment[3]))

    def finish(self, state):
        offer = model_flat.pack(state[2][1])
        for i, (role, command, kind) in enumerate((
            ("owner", ["Unknown", offer, "send"], "Held"),
            ("owner", ["Confirm", "finish-0", [["Accepted", RUN, offer, "send"]]], "Recorded"),
            ("agent", ["Step"], "Ask"),
            ("helper", ["Answer", ["Number", 30], ["Rests"]], "Pause"),
        )):
            actual, state, *_ = issue(repair.MODEL, state, role, command, f"finish-{i}", 2400 + i)
            self.assertEqual(actual, kind)
        return state

    def revised_turns(self, mode, clients, log, *, compact=True, delay=0):
        """Finish the new lesson and keep asking from an empty client cache."""
        state, full = self.change(mode, client=None)
        handler = helpers.provider_handler(CHECKOUT)
        history = []

        def both(role, command, writer, height, expected):
            nonlocal state, full
            kind, state, _, details = issue(repair.MODEL, state, role, command, writer, height)
            other, full, *_ = issue(model_release_race.MODEL, full, role, command, writer, height)
            self.assertEqual((kind, other), (expected, expected))
            return details

        for i, client in enumerate(clients):
            n = 29 + i * 2
            tag = f"q{n}-"
            if i:
                both("agent", ["Event", ["Number", n], "adopt", "query-send"], tag + "input", at + 8, "Hear")
                both("agent", ["Step"], tag + "step", at + 9, "Ask")
            asked = state
            live, signal, won, verdict = self.claim(asked, client, tag=tag)
            start, reply, confirmed = verdict
            at = reply["details"][-1]
            both(client, signal, start, at, "ModelStarted")
            self.assertEqual(state, won)
            # Competing on the same grant and returning stale answers
            # cannot settle any of these questions a second time.
            for role in model_clients.CLIENTS:
                self.assertEqual(issue(repair.MODEL, won, role, signal, "lost", at + 1)[:2], ("Ignored", won))
            for earlier in history:
                prior = issue(repair.MODEL, won, earlier["client"], earlier["answer"], "late", at + 1)
                self.assertEqual(prior[:2], ("Ignored", won))
            request = live.send(verdict)
            body = model_body.response_bytes(model_body.reports(start)[int(compact)])
            answer = live.send(helpers.exchange_bytes(handler, log, **request, response_body=body))
            live.close()
            at += delay
            note = both(client, answer, tag + "note", at + 2, "Note")
            noted, original = state, self.whole_history(full, [])
            offer = model_flat.pack(state[2][1])
            send, hold = tag + "send", tag + "hold"
            both("helper", ["Start", offer], send, at + 3, "Started")
            claimed = state
            reads = Reads(state, at + 4)
            proof = worker.latest(RUN, reads, [], capacity=65536)
            self.assertEqual(proof, self.whole_history(full, []))
            self.assertEqual(proof["request_body"], request["payload"].hex())
            self.assertEqual(proof["client_response"], dict(status=200, body=body.hex()))
            self.assertEqual((proof["number"], proof["spent"], proof["provider"]), (n, 1, None))
            self.assertTrue(query_start_worker.matches_bytes([helpers.read(log)[i]], request, body, status=200))
            self.assertEqual(handler.served, i + 1)
            self.assertEqual(len(reads.commands), len(state[-1]) + 2)
            expected = ["RepairHead"] + ["RepairPage"] * (i + 1) + ["PastPair"]
            self.assertEqual([c[0] for c in reads.commands[:i + 3]], expected)
            # Owner confirmation lets the local GSLT Ask and Pause proceed.
            # It supplies no evidence of the destination's own receipt.
            after = at + len(reads.commands) + 4
            both("owner", ["Unknown", offer, send], hold, after, "Held")
            both("owner", ["Confirm", hold, [["Accepted", RUN, offer, send]]], tag + "owner", after + 1, "Recorded")
            both("agent", ["Step"], tag + "local", after + 2, "Ask")
            page = both("helper", ["Answer", ["Number", n + 1], ["Rests"]], tag + "pause", after + 3, "Pause")
            history.append(dict(asked=asked, won=won, answer=answer, client=client,
                                grant=confirmed["receipt"]["details"][2],
                                note=note, offer=offer, page=model_flat.pack(page), reads=reads, proof=proof, state=state,
                                noted=noted, original=original, claimed=claimed))
            at = after + 3
        return history

    def revised_facts(self, history, reads, state):
        # The controller job at the cut comes from the original run,
        # independently of the replacement's first reply.
        symbols = {}

        def atom(value):
            return symbols.setdefault(json.dumps(value), f"x{len(symbols)}")

        rows = [reply["details"][1] for reply in reads.receipts[:4]]
        _, _, _, (root, lesson), (_, adoption) = rows[3]
        (_, ticket, test, mode), repair_id, _, (_, base), _ = adoption
        _, proposed, checked, _, _, comparison = lesson[1][2]
        selected = next(result for result in comparison if result[0] == mode)
        _, _, (prior, head), decision, *witness = rows[0]
        (_, ref, check, choice), writer, _, (_, rollback), _ = decision
        facts = [
            ("Lesson", atom(root), atom(proposed), atom(checked)),
            ("Adopted", atom(ticket), atom(test), atom(base), atom(repair_id), mode),
            ("HeadDecision", atom(ref), atom(check), atom(rollback), atom(writer), choice),
            ("Compared", atom(proposed), atom(checked), mode, *map(atom, selected[1:])),
        ]
        keys = []
        for i, item in enumerate(history):
            fields, original, (_, _, (_, _, (_, _, ask), (_, frozen))) = item["grant"]
            active, value, prediction, winner, client = item["note"]
            self.assertEqual(fields[2][:2], [client, winner])
            keys.extend(map(atom, (ask, winner)))
            grant = (fields, original, active, frozen, value, prediction, item["offer"])
            facts.append(("Grant", *keys[-2:], *map(atom, grant)))
            if i == 2:
                previous, entry = prior, head
            else:
                _, _, _, (cursor, page), (_, (previous, entry)) = rows[2 - i]
                sealed, parts = item["page"]
                private = item["state"][-2]
                _, _, sent_offer, send = parts[1][2][1]
                row = model_flat.pack(private[sent_offer[6], send])
                facts.extend([
                    ("Pause", *map(atom, (sealed, parts[1], parts[2][2], parts[-1]))),
                    ("ReadPage", atom(entry[0]), atom(entry[1][1][2][1]),
                     *map(atom, (cursor, page[1], page[2][2], page[-1]))),
                    ("Confirmation", *map(atom, (sent_offer, send, row))),
                    ("Helper", atom(entry[0]), atom(entry[1][1][2][1]), atom(entry[2][1])),
                ])
            step, (_, assignment, origin, context, offer, shadow, _), _, (_, debit) = entry
            start = assignment[2][1]
            facts.extend([
                ("ReadNote", *map(atom, (step, start, assignment, origin, offer[5], context[3][-1],
                                        offer[-1], shadow, offer))),
                ("Debit", *map(atom, debit[3]), str(debit[1]), str(debit[2])),
            ])
            if i:
                facts.append(("Previous", atom(step), atom(start), *map(atom, previous)))
        phase, offer, *senders = model_flat.pack(state[2])
        observed, saved, *helpers = witness[0] if witness else ["Started", head[1][4], head[2][1]]
        facts.extend([
            ("OriginalJob", *keys[-2:], atom(offer), phase, atom(senders)),
            ("ReadJob", atom(head[0]), atom(head[1][1][2][1]), atom(saved), observed, atom(helpers)),
        ])
        return facts, ("Recovered", *keys, mode, atom(selected[1]), phase, atom(senders))

    def test_fresh_clients_keep_using_the_revised_tool_after_its_first_pause(self):
        cases = []
        for mode, clients in product(("Augment", "Replace"), product(model_clients.CLIENTS, repeat=3)):
            with self.subTest(mode=mode, clients=clients), TemporaryDirectory() as directory:
                history = self.revised_turns(mode, clients, Path(directory) / "log")
                self.assertEqual([row["proof"]["client"] for row in history], list(clients))
                for row in history:
                    proof = row["proof"]
                    before = Reads(row["noted"], proof["at"])
                    offered = worker.latest(RUN, before, [], capacity=65536)
                    self.assertEqual(offered, row["original"])
                    self.assertEqual(offered, dict(proof, delivery=[]))
                    self.assertEqual(before.commands, row["reads"].commands)
                    row["before"] = before
                    revised = ["Ids", ["A", "C", "D"]]
                    self.assertEqual((proof["value"], proof["prediction"]),
                                     (["Ids", ["A", "D"]], revised) if mode == "Augment" else (revised, []))
                # The reader pinned the new Note. Later appends may change
                # the head but cannot move that Note's frozen history.
                first, middle, last = history
                batch = Reads(middle["state"], 2900)

                def advance(commands):
                    if len(batch.commands) == 1:
                        batch.state = last["state"]
                    return batch(commands)

                self.assertEqual(worker.latest(RUN, advance, [], capacity=65536), middle["proof"])
                self.assertEqual(batch.commands[1][2], [10, *first["proof"]["key"]])
                for reads, state, other in ((last["before"], last["noted"], last["claimed"]),
                                            (last["reads"], last["claimed"], last["noted"])):
                    facts, result = self.revised_facts(history, reads, state)
                    cases.append((facts, result))
                    cases.extend(broken_relay_evidence(facts))
                    # A complete valid reply from the other side of Start.
                    cases.append((self.revised_facts(history, reads, other)[0], None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_repair_page.mm2", cases)
            self.assertEqual(counts, {"Recovered": 32, "withheld": 5120})

    def test_stale_worker_returns_after_the_peer_finished_and_another_input_arrived(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            peer = next(role for role in model_clients.CLIENTS if role != client)
            with TemporaryDirectory() as directory:
                history = self.revised_turns(mode, [client, peer, peer], Path(directory) / "log")
            _, middle, last = history
            asked, later = middle["asked"], last["asked"]
            through = asked[2][3]
            before = question(asked, client, "stale-query", through + 1)
            # The other client completes 31 and the agent asks 33 while
            # this reader is away. It has yet to submit its own Start.
            for cut in range(13):
                reads = Reads(asked, through + 1)

                def resume(commands):
                    if len(reads.commands) == cut:
                        reads.state, reads.start = later, 2600
                    return reads(commands)

                live = worker.live_start(before, resume, capacity=65536)
                if not cut:
                    # The new head no longer has the position of page 11's Note.
                    with self.assertRaisesRegex(ValueError, "missing repair page"):
                        next(live)
                    self.assertEqual(len(reads.commands), 1)
                    continue
                signal = next(live)
                self.assertEqual(len(reads.commands), 12)
                self.assertEqual(signal[1:4], [["Number", 31], "q31-input", "q31-step"])
                kind, same, effect, details = issue(repair.MODEL, later, client, signal, "stale", 2700)
                self.assertEqual((kind, same, effect), ("Ignored", later, ["Quiet"]))
                observed = question(later, client, "after-stale", 2701)
                self.assertEqual(observed["receipt"]["details"][2][2][1], ["Number", 33])
                reply = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3], effect=effect, details=details))
                with self.assertRaisesRegex(ValueError, "missing confirmation"):
                    live.send(("stale", reply, observed))
                self.assertEqual(later[2][4], [])

    def claim_facts(self, row, reads, recovered):
        """Keep the original Start, adoption, previous Note and Pause independent of the runner."""
        symbols = {}

        def atom(value):
            return symbols.setdefault(json.dumps(value), f"x{len(symbols)}")

        def grant(name, record):
            fields, base, (_, number, (_, store, (_, event, step), (_, root))) = record
            return (name, *map(atom, (event, step, fields[2][1], fields, number, store, base, root)))

        asked = row["asked"]
        store = asked[1]
        _, writer, (ticket, test, _, mode, draft), fallback, _ = store
        (_, proposed, checked, choice), adopted, _, (_, base), _ = asked[3][ticket]
        _, (origin, candidate, verified), program = recovered["candidate"]
        _, rollback = recovered["rollback"]
        _, _, count, previous, debit, live = reads.receipts[0]["details"][1]
        _, _, pin, page, _ = reads.receipts[1]["details"][1]
        event, spent, cap, key, _ = debit
        facts = [
            grant("Grant", row["grant"]), grant("Unreported", live),
            ("Debit", atom(event), str(spent), str(cap), *map(atom, key)),
            ("Manifest", atom(store), atom(writer), atom(ticket), atom(test), mode, atom(draft), atom(fallback)),
            ("Adopted", atom(adopted), atom(proposed), atom(checked), choice, atom(base)),
            ("RecoveredFiles", *map(atom, (origin, candidate, verified, program, rollback))),
            ("Earlier", atom(asked[4][0]), *map(atom, asked[5][asked[4][0]][0])),
            ("Anchor", *map(atom, (*recovered["key"], count, *previous))),
            ("Pause", *map(atom, model_flat.pack(asked[-1][len(asked[-1])]))),
            ("ReadPage", *map(atom, (*pin, *page))),
        ]
        return facts, ("Unreported", *map(atom, key), mode)

    def test_each_unreported_claim_matches_the_original_grant_and_both_mm2_files(self):
        cases = []
        for mode, clients in product(("Augment", "Replace"), product(model_clients.CLIENTS, repeat=3)):
            with TemporaryDirectory() as directory:
                history = self.revised_turns(mode, clients, Path(directory) / "log")
            # Compare both files with the publication before the owner
            # selected the mode, independently of the current manifest.
            publication = self.steps["two-ready"]
            _, base, comparison, _ = publication[2]
            candidate = [RUN, [base, *comparison[1:3]], comparison[4]]
            rollback = [RUN, publication[1][2]]
            for index, row in enumerate(history):
                won, original = row["won"], row["proof"]
                reads = Reads(won)
                proof = worker.unreported(RUN, reads, [], capacity=65536)
                self.assertEqual(len(reads.commands), 12 + index)
                self.assertEqual(reads.commands[0], ["RepairClaim"])
                self.assertEqual(reads.commands[1][2], [original["position"] - 1, *original["previous"]])
                self.assertEqual(proof["head"], original["position"] - 1)
                self.assertEqual(package_worker.encode(proof["candidate"]), package_worker.encode(candidate))
                self.assertEqual(package_worker.encode(proof["rollback"]), package_worker.encode(rollback))
                for field in ("key", "previous", "client", "number", "event", "started", "through", "recipe",
                              "repair", "spent", "cap", "context", "request_body"):
                    self.assertEqual(proof[field], original[field], field)
                # The keyed control needs a separate lookup to discover the Step.
                live = peek(won, ["QueryAttempt"], "discover", 3000)["details"][2]
                _, _, (_, _, (_, _, (_, _, step), _)) = live
                keyed = peek(won, ["ModelClaim", step], "control", 3000)
                self.assertEqual(reads.receipts[0]["details"][1], keyed["details"][1])
                self.assertEqual(keyed["details"][1][-1], live)
                facts, result = self.claim_facts(row, reads, proof)
                cases.append((facts, result))
                cases.extend(broken_relay_evidence(facts))
                # Both roles are eligible by the time the live reader has
                # checked all pages. Only the original grant fixes the winner.
                changed = deepcopy(won)
                changed[2][4][0] = next(role for role in model_clients.CLIENTS if role != row["client"])
                altered = Reads(changed)
                other = worker.unreported(RUN, altered, [], capacity=65536)
                self.assertNotEqual(other["request_body"], proof["request_body"])
                cases.append((self.claim_facts(row, altered, other)[0], None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_repair_claim.mm2", cases)
            self.assertEqual(counts, {"Unreported": 48, "withheld": 48 * 64})

    def test_unreported_claim_survives_losing_the_winner_on_either_side_of_acceptance(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            peer = next(role for role in model_clients.CLIENTS if role != client)
            with TemporaryDirectory() as directory:
                _, row = self.revised_turns(mode, [peer, client], Path(directory) / "control")
                observations, holds = [], []
                for cut in ("verdict", "confirmed", 200, 402):
                    log = Path(directory) / str(cut)
                    handler = helpers.provider_handler(CHECKOUT)
                    live, signal, won, verdict = self.claim(row["asked"], client, tag="q31-")
                    if cut != "verdict":
                        request = live.send(verdict)
                        if cut in (200, 402):
                            handler.status = cut
                            body = (bytes.fromhex(model_outage.REFUSED[2]) if cut == 402 else
                                    model_body.response_bytes(model_body.reports(verdict[0])[1]))
                            with patch.object(handler, "send_response", side_effect=ConnectionResetError), \
                                    self.assertRaises(ConnectionResetError):
                                helpers.exchange_bytes(handler, log, **request, response_body=body)
                            self.assertTrue(query_start_worker.matches_bytes(helpers.read(log), request, body, status=cut))
                        self.assertEqual(request["payload"].hex(), row["proof"]["request_body"])
                    live.close()
                    self.assertEqual(handler.served, int(cut in (200, 402)))
                    if cut != "verdict":
                        # A NoReply after confirmation cannot distinguish a stop
                        # before the handler from either lost response.
                        held, _ = self.report_loss(dict(row, won=won))
                        holds.append(worker.held(RUN, Reads(held), [], capacity=65536))
                    reads = Reads(won)
                    proof = worker.unreported(RUN, reads, [], capacity=65536)
                    observations.append((reads.receipts, proof))
                    self.assertEqual((proof["status"], proof["spent"], proof["cap"], proof["provider"]),
                                     ("Unreported", 1, 2, None))
                    self.assertFalse({"command", "client_response", "delivery", "note"} & proof.keys())
                    self.assertEqual(proof["request_body"], row["proof"]["request_body"])
                    for role in model_clients.CLIENTS:
                        self.assertEqual(issue(repair.MODEL, won, role, signal, "retry", 3100)[:2], ("Ignored", won))
                        with self.assertRaisesRegex(ValueError, "no open priority"):
                            next(worker.live_start(question(won, role, "restart", 3101), Reads(won), capacity=65536))
                self.assertEqual(observations, [observations[0]] * 4)
                self.assertEqual(holds, [holds[0]] * 3)

    def test_unreported_read_pins_the_preceding_note_before_the_winner_returns(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            peer = next(role for role in model_clients.CLIENTS if role != client)
            with TemporaryDirectory() as directory:
                _, row, later = self.revised_turns(mode, [peer, client, peer], Path(directory) / "log")
            won = row["won"]
            self.assertEqual(worker.latest(RUN, Reads(won), [], capacity=65536)["number"], 29)
            expected = worker.unreported(RUN, Reads(won), [], capacity=65536)
            self.assertEqual(expected["number"], 31)
            # Discovery and a subsequent keyed claim can straddle two
            # Notes. The archive head no longer names the requested Step.
            _, _, (_, _, (_, _, (_, _, step), _)) = peek(won, ["QueryAttempt"], "read", 3000)["details"][2]
            self.assertEqual(peek(later["state"], ["ModelClaim", step], "lookup", 3001)["details"][1], [])
            for cut in range(13):
                reads = Reads(won)

                def advance(commands):
                    if len(reads.commands) == cut:
                        reads.state = later["state"]
                    return reads(commands)

                with self.subTest(mode=mode, client=client, cut=cut):
                    if cut:
                        self.assertEqual(worker.unreported(RUN, advance, [], capacity=65536), expected)
                        self.assertEqual(reads.commands[1][2], [10, *expected["previous"]])
                    else:
                        with self.assertRaisesRegex(ValueError, "missing unreported"):
                            worker.unreported(RUN, advance, [], capacity=65536)
                    self.assertIs(reads.state, later["state"])

    def test_repair_claim_requires_the_live_grant_its_adoption_and_the_same_debit(self):
        with TemporaryDirectory() as directory:
            first, row = self.revised_turns("Replace", model_clients.CLIENTS, Path(directory) / "log")
        won = row["won"]
        signal = ["RepairClaim"]
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(won, signal, "read", 3000, role)["kind"], "Ignored")
        for state in (row["asked"], row["noted"], row["claimed"], row["state"]):
            self.assertEqual(peek(state, signal, "read", 3000)["details"][1], [])
        for outcome in (["NoReply"], model_outage.REFUSED):
            report = ["ReportModel", *row["answer"][1:6], outcome]
            kind, reported, *_ = issue(repair.MODEL, won, row["client"], report, "report", 2900)
            self.assertEqual(kind, "ModelReported")
            self.assertEqual(peek(reported, signal, "read", 3000)["details"][1], [])
        # Mix the job and archive on either side of Start or Note.
        for path, value in (
            ((4,), row["asked"][4]), ((4,), row["noted"][4]), ((4, 3, 1), 2), ((4, 3, 3, 1), "other"),
            ((4, 1, 0), "q31-step"), ((3,), {}), ((3, won[1][2][0], 0, 3), "Augment"),
            ((2, 4, 2), won[2][3]), ((2, 4, 2), 3001), ((2, 5), "Spaced1"), ((0, 4), ["Ready"]),
        ):
            changed = deepcopy(won)
            node = changed
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(peek(changed, signal, "read", 3000)["details"][1], [])
        for path, value in (
            ((0,), "Recorded"), ((1,), 2999), ((2,), 9), ((3, 1), "wrong-grant"),
            ((4, 1), True), ((4, 2), 3), ((4, 3, 0), "other-step"), ((5, 0, 2, 2), won[2][3]),
            ((5, 0, 3), "Spaced1"), ((5, 1), "wrong-base"), ((5, 2, 1, 1), 33),
            ((5, 2, 2, 3, 1, 3), "wrong-pause"),
        ):
            def corrupt(command, reply):
                if command == signal:
                    node = reply["details"][1]
                    for k in path[:-1]:
                        node = node[k]
                    node[path[-1]] = value

            with self.subTest(path=path), self.assertRaises(ValueError):
                worker.unreported(RUN, Reads(won, edit=corrupt), [], capacity=65536)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.unreported(RUN, Reads(won), [], capacity=len(row["proof"]["request_body"]) // 2 - 1)
        # The first observation does not depend on any private page. The
        # following read waits for the matching Note even after another win.
        missing = deepcopy(won)
        del missing[5][10]
        self.assertEqual(peek(missing, signal, "read", 3000), peek(won, signal, "read", 3000))
        page = ["RepairPage", first["page"][0], [10, *first["proof"]["key"]]]
        self.assertIsNone(issue(repair.MODEL, missing, "runner", page, "page", 3001))

    def report_loss(self, row):
        command = ["ReportModel", *row["answer"][1:6], ["NoReply"]]
        kind, held, _, details = issue(repair.MODEL, row["won"], row["client"], command, "report", 2900)
        self.assertEqual(kind, "ModelReported")
        self.assertEqual(held[:2], row["won"][:2])
        self.assertEqual(held[4][3], row["won"][4][3])
        return held, details

    def test_first_hold_checks_the_revised_question_and_each_late_writer(self):
        cases, symbols = [], {}

        def atom(value):
            return symbols.setdefault(encode(value), f"x{len(symbols)}")

        def observed(reads, proof, original):
            _, _, count, previous, debit, frozen, writer, lost, saved = reads.receipts[0]["details"][1]
            event, spent, cap, key, _ = debit
            author, at, outcome = proof["report"]
            return [
                ("Debit", event, str(spent), str(cap), *key),
                ("Head", str(count), atom(previous), atom(frozen), writer, str(lost), atom(saved)),
                (proof["status"], proof["event"], *proof["key"], proof["client"], str(original["position"]),
                 atom(original["previous"]), atom(proof["request_body"]), author, str(at), *outcome, atom(proof["late"])),
            ]

        for mode, client, compact in product(("Augment", "Replace"), model_clients.CLIENTS, (False, True)):
            peer = next(role for role in model_clients.CLIENTS if role != client)
            with TemporaryDirectory() as directory:
                history = self.revised_turns(mode, [client, peer, client], Path(directory) / "log", compact=compact)
            for i, row in enumerate(history):
                held, report = self.report_loss(row)
                kind, late, _, evidence = issue(repair.MODEL, held, row["client"], row["answer"], "late", 2901)
                self.assertEqual((kind, late[:2], late[4:]), ("LateAnswer", held[:2], held[4:]))
                self.assertEqual(issue(repair.MODEL, late, row["client"], row["answer"], "copy", 2902)[:2],
                                 ("Ignored", late))
                original = row["proof"]
                for state, expected in ((held, []), (late, evidence)):
                    reads = Reads(state)
                    proof = worker.held(RUN, reads, [], capacity=65536)
                    self.assertEqual(len(reads.commands), 12 + i)
                    context = row["grant"][2][2]
                    pin = [9 + i, *original["previous"]]
                    self.assertEqual(reads.commands[:2], [["RepairHold"], ["RepairPage", context[3][1], pin]])
                    for field in ("key", "previous", "client", "number", "event", "started", "through",
                                  "recipe", "repair", "context", "request_body"):
                        self.assertEqual(proof[field], original[field], field)
                    self.assertEqual((proof["status"], proof["head"], proof["spent"], proof["provider"]),
                                     ("Held", 10 + i, 1, None))
                    self.assertEqual((proof["report"], proof["late"]), (["report", 2900, ["NoReply"]], expected))
                    self.assertFalse({"command", "relay", "client_response", "delivery", "note"} & proof.keys())

                    # Keep the grant, report verdict and late write out of the reader.
                    # Compare them to its first peek and reconstructed bytes in MM2.
                    ticket, check, owner, choice, draft = row["asked"][1][2]
                    base = row["asked"][3][ticket][3][1]
                    _, scope, program = proof["candidate"]
                    author, at, who, start, step, outcome = report
                    facts = [
                        ("Grant", *original["key"], atom(row["grant"]), atom(original["request_body"]),
                         *context[1][2][2:4]),
                        ("Report", step, start, who, author, str(at), *outcome, atom(expected)),
                        ("Adopted", owner, choice, atom([base, ticket, check]), atom(draft), atom(row["asked"][1][3])),
                        ("Files", proof["repair"], mode, atom(scope), atom(program), atom(proof["rollback"][1])),
                    ]
                    complete = facts + observed(reads, proof, original)
                    cases.append((complete, ("Held", step, start, author)))
                    cases.extend(broken_relay_evidence(complete))

                    # The current job and slot can agree on a different
                    # writer. Only the independent verdict distinguishes it.
                    changed = deepcopy(state)
                    changed[2][4] = changed[5][10 + i][2][2] = "backup"
                    altered = Reads(changed)
                    other = worker.held(RUN, altered, [], capacity=65536)
                    self.assertEqual(other, dict(proof, report=["backup", 2900, ["NoReply"]]))
                    self.assertEqual(compact_size(altered.receipts[0]), compact_size(reads.receipts[0]))
                    cases.append((facts + observed(altered, other, original), None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_repair_hold.mm2", cases)
            self.assertEqual(counts, dict(Held=48, withheld=48 * 53))

    def test_hold_snapshot_survives_release_during_the_walk_but_cannot_reopen_it(self):
        row, _, _ = self.saved_copy("Replace", past.A)
        held, _ = self.report_loss(row)
        _, n, event, step, (active, recipe), start, *_ = row["answer"]
        close = ["SupersedeModel", n, event, step, active, start, "report", "owner"]
        wake = ["ResumeModel", event, step, start, "report", "release"]
        for role, command in (("owner", ["Rollback", active]), ("agent", wake),
                              ("owner", [*close[:-2], "other", "owner"]),
                              ("clientB", row["answer"]), (row["client"], ["StartModel", *row["answer"][1:5]])):
            self.assertEqual(issue(repair.MODEL, held, role, command, "wrong", 2901)[:2], ("Ignored", held))
        for late_first in (False, True):
            state = held
            late = (row["client"], row["answer"], "late", "LateAnswer")
            release = ("owner", close, "release", "Superseded")
            for role, command, writer, expected in ((late, release) if late_first else (release, late)):
                kind, state, *_ = issue(repair.MODEL, state, role, command, writer, 3001)
                self.assertEqual(kind, expected)
            self.assertEqual(state[4][2][start][2], ["late", 3001, row["answer"][-1]])
            self.assertEqual((state[0][3], state[4][3]), (held[0][3], held[4][3]))
            self.assertEqual(issue(repair.MODEL, state, row["client"], row["answer"], "copy", 3002)[:2],
                             ("Ignored", state))
        # The successor can spend the other unit and report its own
        # NoReply. Its hold does not replace the first snapshot.
        kind, awake, *_ = issue(repair.MODEL, state, "agent", wake, "wake", 3002)
        self.assertEqual(kind, "Ask")
        signal = ["StartModel", ["Number", 32], event, "wake", [active, recipe]]
        kind, won, *_ = issue(repair.MODEL, awake, "clientB", signal, "second", 3007)
        self.assertEqual(kind, "ModelStarted")
        report = ["ReportModel", *signal[1:], "second", ["NoReply"]]
        kind, second, *_ = issue(repair.MODEL, won, "clientB", report, "second-report", 3008)
        self.assertEqual((kind, second[4][3][1]), ("ModelReported", 2))
        for other in (state, awake, won, second):
            with self.assertRaisesRegex(ValueError, "missing held"):
                worker.held(RUN, Reads(other, 3010), [], capacity=65536)
        before = worker.held(RUN, Reads(held), [], capacity=65536)
        for cut in range(1, 13):
            reads = Reads(held)

            def resume(commands):
                if len(reads.commands) == cut:
                    reads.state, reads.start = second, 3100
                return reads(commands)

            self.assertEqual(worker.held(RUN, resume, [], capacity=65536), before)
            self.assertIs(reads.state, second)

    def test_wake_after_a_hold_rechecks_the_second_adoption(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            row, _, _ = self.saved_copy(mode, client)
            held, _ = self.report_loss(row)
            _, n, event, step, (active, _), start, *_ = row["answer"]
            close = ["SupersedeModel", n, event, step, active, start, "report", "owner"]
            wake = ["ResumeModel", event, step, start, "report", "release"]
            kind, released, *_ = issue(repair.MODEL, held, "owner", close, "release", 2901)
            self.assertEqual(kind, "Superseded")
            ticket = released[1][2][0]
            self.assertEqual(ticket, "local-169")
            for field in (None, 0, 1, 2, 3, 4):
                changed = deepcopy(released)
                if field is None:
                    del changed[3][ticket]
                else:
                    changed[3][ticket][field] = "other"
                self.assertEqual(issue(repair.MODEL, changed, "agent", wake, "bad", 2902),
                                 ("Ignored", changed, ["Quiet"], []))
            for role, signal in (("runner", wake), ("agent", [*wake[:-1], "old"])):
                self.assertEqual(issue(repair.MODEL, released, role, signal, "stale", 2902)[:2],
                                 ("Ignored", released))
            kind, awake, *_ = issue(repair.MODEL, released, "agent", wake, "wake", 2902)
            self.assertEqual((kind, awake[4], awake[0][3]), ("Ask", released[4], held[0][3]))
            self.assertEqual(model_flat.pack(awake[0][4]), ["Model", ["Number", 32]])
            self.assertEqual(issue(repair.MODEL, awake, "agent", wake, "again", 2903)[:2], ("Ignored", awake))

    def wake_after_loss(self, row):
        held, original = self.report_loss(row)
        _, n, event, step, (active, _), first, *_ = row["answer"]
        close = ["SupersedeModel", n, event, step, active, first, "report", "owner"]
        wake = ["ResumeModel", event, step, first, "report", "release"]
        kind, released, _, decision = issue(repair.MODEL, held, "owner", close, "release", 2901)
        self.assertEqual(kind, "Superseded")
        kind, awake, *_ = issue(repair.MODEL, released, "agent", wake, "wake", 2902)
        self.assertEqual(kind, "Ask")
        return released, awake, model_flat.pack([original, decision, wake])

    def release_path(self, row, client):
        released, awake, writes = self.wake_after_loss(row)
        start = ["StartModel", ["Number", 32], row["answer"][2], "wake", row["answer"][4]]
        report = ["ReportModel", *start[1:], "second", ["NoReply"]]
        kind, won, *_ = issue(repair.MODEL, awake, client, start, "second", 2907)
        self.assertEqual(kind, "ModelStarted")
        kind, last, _, following = issue(repair.MODEL, won, client, report, "lost", 2908)
        self.assertEqual(kind, "ModelReported")
        self.assertEqual((released[4][0], last[4][0], last[5][12][1]), (11, 12, released[4][1]))
        return (released, awake, won, last), [*writes, model_flat.pack(following)]

    def test_repair_release_walk_recovers_both_grants_without_either_key(self):
        for mode, client, other in product(("Augment", "Replace"), model_clients.CLIENTS, model_clients.CLIENTS):
            row, _, _ = self.saved_copy(mode, client)
            path, (original, decision, wake, following) = self.release_path(row, other)
            for i, (state, tag) in enumerate(zip(path, ("Released", "Ask", "Ask", "NoReply"), strict=True)):
                reads = Reads(state)
                proof = worker.released(RUN, reads, [], capacity=65536)
                self.assertEqual(len(reads.commands), 13)
                self.assertEqual(reads.commands[0], ["RepairRelease"])
                self.assertEqual(reads.commands[1][-1], [10, *row["proof"]["previous"]])
                expected = model_release_refusal.read_release(state[:8], RUN, tag, 3000)
                self.assertEqual(reads.receipts[0]["details"][1], model_flat.pack(expected))
                first, second = proof["first"], proof["second"]
                self.assertEqual((proof["target"], proof["head"], proof["decision"]),
                                 ([11, *row["proof"]["key"]], 11 + int(i == 3), decision))
                for key in ("key", "client", "number", "context", "request_body"):
                    self.assertEqual(first[key], row["original"][key])
                self.assertEqual((first["spent"], first["report"], first["provider"]),
                                 (1, [*original[:2], original[-1]], None))
                # Reinsert the uncheckpointed control history. The older
                # reader expands linked counters and computes the wire bytes independently.
                receipt = deepcopy(reads.receipts[0])
                del receipt["height"]
                receipt["kind"] = "ReleaseHistory"
                receipt["details"][1][4][1][1][2][2] = row["original"]["context"]
                old, closed, _, phase = model_fresh_release_worker.released(receipt, RUN, "reader-3000", tag)
                _, current, proposal = model_fresh_release_worker.successor(RUN, "reader-3000", old, closed, phase, 3000)
                self.assertEqual(proposal, wake if i == 0 else [])
                self.assertFalse({"command", "relay", "proposal"} & proof.keys())
                if i == 0:
                    self.assertIsNone(second)
                    continue
                self.assertEqual((second["number"], second["step"], second["spent"]), (32, "wake", min(i, 2)))
                if i == 1:
                    self.assertNotIn("request_body", second)
                else:
                    for key in ("key", "client", "number", "request_body"):
                        self.assertEqual(second[key], current[key])
                    self.assertIsNone(second["provider"])
                if i == 3:
                    self.assertEqual(second["report"], [*following[:2], following[-1]])
                    self.assertEqual(issue(repair.MODEL, state, "agent", wake, "again", 3001)[:2], ("Ignored", state))

    def test_repair_release_needs_both_slots_and_the_live_adoption(self):
        row, _, _ = self.saved_copy("Replace", past.A)
        path, _ = self.release_path(row, "clientB")
        signal = ["RepairRelease"]
        for other in (row["won"], row["noted"], self.report_loss(row)[0]):
            self.assertEqual(peek(other, signal, "read", 3000)["details"][1], [])
        for state in path:
            for role in model_clients.KEYS.keys() - {"runner"}:
                self.assertEqual(peek(state, signal, "read", 3000, role)["kind"], "Ignored")
            for pos in range(11, state[4][0] + 1):
                missing = deepcopy(state)
                del missing[5][pos]
                self.assertIsNone(issue(repair.MODEL, missing, "runner", signal, "read", 3000))
                self.assertTrue(peek(missing, ["ModelHistory", [10, *state[5][10][0]]], "old", 3001)["details"][1])
            for path_to_field, value in (
                ((3,), {}), ((3, "local-169", 0, 3), "Augment"), ((0, 2), ["At", ["Zero"]]),
                ((0, 3), ["Past", ["Nil"]]), ((4, 2, "q31-start", 1, 2, 6), "wrong"),
                ((5, 11, 2, 1, 0, 0), "Either"), ((5, 11, 2, 1, 0, 2, 2), 2901), ((5, 11, 3, 0), model_outage.REFUSED),
            ):
                changed = deepcopy(state)
                node = changed
                for key in path_to_field[:-1]:
                    node = node[key]
                node[path_to_field[-1]] = value
                self.assertEqual(peek(changed, signal, "read", 3000)["details"][1], [])
        before = worker.released(RUN, Reads(path[0]), [], capacity=65536)
        for cut in range(1, 13):
            reads = Reads(path[0])

            def resume(commands):
                if len(reads.commands) == cut:
                    reads.state = path[-1]
                    reads.receipts[0]["details"].clear()
                return reads(commands)

            self.assertEqual(worker.released(RUN, resume, [], capacity=65536), before)
            self.assertIs(reads.state, path[-1])

    def test_repair_release_rejects_mixed_evidence_and_stale_pages(self):
        row, _, _ = self.saved_copy("Augment", "clientB")
        path, _ = self.release_path(row, past.A)
        for field, value in (
            ((0,), 2999), ((1, 0), 10), ((1, 1), "wake"), ((2,), 11), ((4, 0), "other"),
            ((4, 1, 2), "lost"), ((4, 1, 3), 2902), ((5, 0), "q29-note"), ((5, 1), 2899),
            ((5, 2, 5), "second"), ((6,), ["late", 2910, model_body.reports("second")[0]]),
            ((7, 0), "Ask"), ((7, 1), "release"), ((7, 2, 1), 2904), ((7, 2, 2), []),
            ((7, 3, 1), 1), ((7, 4), "report"), ((7, 5), 2906),
            ((7, 6), ["late", 2909, row["answer"][-1]]),
        ):
            def corrupt(command, reply):
                if command == ["RepairRelease"]:
                    node = reply["details"][1]
                    for index in field[:-1]:
                        node = node[index]
                    node[field[-1]] = value

            with self.subTest(field=field), self.assertRaises(ValueError):
                worker.released(RUN, Reads(path[-1], edit=corrupt), [], capacity=65536)

        def rewind(command, reply):
            if command[0] == "RepairPage":
                reply["details"][1][1] = 11

        with self.assertRaisesRegex(ValueError, "position"):
            worker.released(RUN, Reads(path[-1], edit=rewind), [], capacity=65536)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.released(RUN, Reads(path[-1]), [], capacity=128)

    def test_repair_release_matches_the_independent_late_writers_in_either_order(self):
        cases, atoms = [], {}

        def atom(value):
            return atoms.setdefault(encode(value), f"x{len(atoms)}")

        def owner(name, decision):
            writer, height, (op, number, *refs) = decision
            return name, writer, str(height), op, atom(number), *refs

        def observed(reads, proof):
            _, _, _, _, entry, _, _, phase = reads.receipts[0]["details"][1]
            facts = [owner("ReadOwner", proof["decision"])]
            for name, debit, item in (("FirstDebit", entry[3][1], proof["first"]),
                                      ("LastDebit", phase[3], proof["second"])):
                event, spent, cap, key, _ = debit
                writer, lost, outcome = item["report"]
                sender, when, body = item["late"]
                facts.append((name, event, str(spent), str(cap), *key))
                facts.append(("Recovered", *item["key"], item["client"], atom(item["request_body"]),
                              writer, str(lost), *outcome, sender, str(when), atom(body)))
            return facts

        for mode, client, other in product(("Augment", "Replace"), model_clients.CLIENTS, model_clients.CLIENTS):
            row, _, _ = self.saved_copy(mode, client)
            (_, _, won, last), (first, decision, wake, second) = self.release_path(row, other)
            fields, _, wait = question(won, other, "winner", 2907)["receipt"]["details"][2]
            wait[2][3] = row["original"]["context"][3]
            request = model_encoding_worker.reconstruct(RUN, test_model_past_worker.linked(wait), fields[:3], fields[3])
            answer = ["AnswerModel", wait[1], *wait[2][2][1:], ["adopt", fields[3]], "second",
                      ["Wants", "open_tasks"], model_body.reports("second")[0]]
            arrivals = [(client, row["answer"], "former"), (other, answer, "latter")]
            for order in (arrivals, arrivals[::-1]):
                state = last
                facts = [owner("Owner", decision), ("Wake", "wake", *wake)]
                for report, payload in ((first, row["original"]["request_body"]), (second, request["payload"].hex())):
                    writer, at, role, start, step, outcome = report
                    facts.append(("Granted", row["proof"]["event"], step, start, role, atom(payload)))
                    facts.append(("Reported", step, start, role, writer, str(at), *outcome))
                for when, (role, command, writer) in enumerate(order, 2909):
                    kind, state, _, late = issue(repair.MODEL, state, role, command, writer, when)
                    self.assertEqual((kind, state[:2]), ("LateAnswer", last[:2]))
                    facts.append(("LateWrite", command[3], command[5], role, writer, str(when), atom(command[-1])))
                    self.assertEqual(issue(repair.MODEL, state, role, command, "copy", 2911)[:2], ("Ignored", state))
                    reads = Reads(state)
                    proof = worker.released(RUN, reads, [], capacity=65536)
                    self.assertEqual(proof["first" if writer == "former" else "second"]["late"], late)
                complete = facts + observed(reads, proof)
                cases.append((complete, ("Held", "release", "former", "latter")))
                cases.extend(broken_relay_evidence(complete))
                # Equal-width writer substitutions preserve the two bodies.
                # Only the independent late verdicts can detect this exchange.
                swapped = deepcopy(state)
                swapped[4][2]["q31-start"][2][0], swapped[2][-1][0] = "latter", "former"
                changed = Reads(swapped)
                other_proof = worker.released(RUN, changed, [], capacity=65536)
                self.assertEqual(compact_size(changed.receipts[0]), compact_size(reads.receipts[0]))
                cases.append((facts + observed(changed, other_proof), None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_repair_release.mm2", cases)
            self.assertEqual(counts, dict(Held=16, withheld=1680))

    def test_live_successor_after_release_needs_its_own_winning_verdict(self):
        for mode, client, other in product(("Augment", "Replace"), model_clients.CLIENTS, model_clients.CLIENTS):
            row, _, _ = self.saved_copy(mode, client)
            with TemporaryDirectory() as directory:
                log = Path(directory) / "log"
                handler = helpers.provider_handler(CHECKOUT)
                original, _, won, verdict = self.claim(row["asked"], client, tag="q31-")
                request = original.send(verdict)
                original.close()
                self.assertEqual(won, row["won"])
                first_body = model_body.response_bytes(row["answer"][-1])
                with patch.object(handler, "send_response", side_effect=ConnectionResetError), \
                        self.assertRaises(ConnectionResetError):
                    helpers.exchange_bytes(handler, log, **request, response_body=first_body)
                self.assertTrue(query_start_worker.matches_bytes(helpers.read(log), request, first_body, status=200))
                _, awake, _ = self.wake_after_loss(row)
                self.assertEqual(awake[4][3][1], 1)
                live, signal, second, verdict = self.claim(awake, other, tag="q32-", released=True)
                self.assertEqual((handler.served, second[4][3][1]), (1, 2))
                self.assertEqual(signal, ["StartModel", ["Number", 32], "q31-input", "wake", ["adopt", "Compact1"]])
                expected = worker.released(RUN, Reads(second), [], capacity=65536)
                self.assertEqual(expected["first"]["request_body"], request["payload"].hex())
                for role in model_clients.CLIENTS:
                    self.assertEqual(issue(repair.MODEL, second, role, signal, "copy", 3001)[:2], ("Ignored", second))
                    with self.assertRaisesRegex(ValueError, "no open priority"):
                        next(worker.live_start(question(second, role, "restart", 3001), Reads(second), capacity=65536))

                request = live.send(verdict)
                self.assertEqual(request["payload"].hex(), expected["second"]["request_body"])
                body = model_body.response_bytes(model_body.reports(verdict[0])[1])
                answer = live.send(helpers.exchange_bytes(handler, log, **request, response_body=body))
                live.close()
                self.assertEqual(handler.served, 2)
                self.assertTrue(query_start_worker.matches_bytes(helpers.read(log)[1:], request, body, status=200))

                # If the second answer also goes missing, both late copies
                # stay attached to their own Starts and neither reaches memory.
                missing = ["ReportModel", *answer[1:6], ["NoReply"]]
                kind, held, *_ = issue(repair.MODEL, second, other, missing, "lost", 3002)
                self.assertEqual(kind, "ModelReported")
                for role, command, writer in ((other, answer, "later"), (client, row["answer"], "prior")):
                    kind, held, *_ = issue(repair.MODEL, held, role, command, writer, 3003)
                    self.assertEqual((kind, held[:2]), ("LateAnswer", second[:2]))
                proof = worker.released(RUN, Reads(held, 3010), [], capacity=65536)
                for item, writer in (("first", "prior"), ("second", "later")):
                    self.assertEqual(proof[item]["request_body"], expected[item]["request_body"])
                    self.assertEqual(proof[item]["late"][0], writer)
                # On the success fork only the second answer can run the tool.
                kind, noted, *_ = issue(repair.MODEL, second, other, answer, "note", 3002)
                self.assertEqual((kind, noted[2][0]), ("Note", "Offered"))
                self.assertEqual(noted[2][1][-1], row["proof"]["value"])
                self.assertEqual(issue(repair.MODEL, noted, other, answer, "again", 3003)[:2], ("Ignored", noted))
                kind, late, *_ = issue(repair.MODEL, noted, client, row["answer"], "late", 3003)
                self.assertEqual((kind, late[:3]), ("LateAnswer", noted[:3]))

    def completed(self, row, other):
        (_, _, state, _), writes = self.release_path(row, other)
        answer = ["AnswerModel", ["Number", 32], row["answer"][2], "wake", row["answer"][4], "second",
                  ["Wants", "open_tasks"], model_body.reports("second")[1]]
        original = model_flat.pack(state[2][2:])
        kind, state, *_ = issue(repair.MODEL, state, other, answer, "note", 3002)
        self.assertEqual(kind, "Note")
        offer = model_flat.pack(state[2][1])
        self.assertEqual(offer[-1], row["proof"]["value"])
        states, pause = [state], None
        for at, (role, signal, writer, expected) in enumerate((
            ("helper", ["Start", offer], "send", "Started"),
            ("owner", ["Unknown", offer, "send"], "hold", "Held"),
            ("owner", ["Confirm", "hold", [["Accepted", RUN, offer, "send"]]], "confirmed", "Recorded"),
            ("agent", ["Step"], "local", "Ask"),
            ("helper", ["Answer", ["Number", 33], ["Rests"]], "pause", "Pause"),
            ("agent", ["Event", ["Number", 34], "adopt", "query-send"], "next", "Hear"),
            ("agent", ["Step"], "next-step", "Ask"),
        ), 3003):
            kind, state, _, details = issue(repair.MODEL, state, role, signal, writer, at)
            self.assertEqual(kind, expected)
            states.append(state)
            if kind == "Pause":
                pause = model_flat.pack(details)
        return states, writes, original, answer, offer, pause

    def test_completed_successor_connects_both_grants_to_one_confirmed_page(self):
        cases, symbols = [], {}

        def atom(value):
            return symbols.setdefault(encode(value), f"x{len(symbols)}")

        def observation(reads):
            _, _, _, page, (tag, pair) = reads.receipts[1]["details"][1]
            self.assertEqual(tag, "Successor")
            _, (_, ask, start), _, _, (_, (_, (fields, _, _), report, _), _, (_, debit)), decision, _, phase = pair
            _, step, second, spent, offer, _, _, body, _, (_, send, hold, owner) = phase
            event, note = offer[2], offer[6]
            return [("ReadFirst", debit[0], ask, start, atom(fields), report, decision[0], atom(decision[2])),
                    ("Debited", debit[0], str(debit[1]), str(debit[2]), *debit[3]),
                    ("ReadSecond", event, step, second[2][1], atom(second), note, atom(offer), atom(body)),
                    ("Spent", spent[0], str(spent[1]), str(spent[2]), *spent[3]),
                    ("ReadDelivery", note, send, hold, owner, page[0][3], atom(page))]

        for mode, client, other in product(("Augment", "Replace"), model_clients.CLIENTS, model_clients.CLIENTS):
            row, _, _ = self.saved_copy(mode, client)
            states, writes, grant, answer, offer, pause = self.completed(row, other)
            for state in states[:5]:
                live = model_release_refusal.read_release(state[:8], RUN, "Noted", 3100)
                self.assertEqual(live[-1][:2], ["Noted", "wake"])
                self.assertEqual(peek(state, ["ReleaseHistory", live[1]], "pin", 3100)["details"][1],
                                 model_flat.pack(live))
                changed = deepcopy(state)
                del changed[3]["local-169"]
                self.assertEqual(model_release_refusal.read_release(changed[:8], RUN, "Noted", 3100), [])
            self.assertEqual(model_release_refusal.read_release(states[5][:8], RUN, "Noted", 3100), [])
            self.assertEqual((pause[0][1], states[-1][4][0]), (12, 12))
            report, decision, wake, _ = writes
            event = row["answer"][2]
            facts = [("First", event, row["answer"][3], report[3], atom(model_flat.pack(row["won"][2][2:])),
                      report[0], decision[0], atom(decision[2])),
                     ("Woke", wake[1], wake[2], wake[3], wake[5], "wake"),
                     ("Second", answer[2], answer[3], answer[5], atom(grant), offer[6], atom(offer), atom(answer[-1])),
                     ("Confirmed", offer[6], "send", "hold", "confirmed", "pause", atom(pause))]
            for next_client in model_clients.CLIENTS:
                state = states[-1]
                reads = Reads(state, 3110)
                live = worker.live_start(question(state, next_client, "reader", 3109), reads, capacity=65536)
                start = next(live)
                self.assertEqual(start, ["StartModel", ["Number", 34], "next", "next-step", ["adopt", "Compact1"]])
                self.assertEqual(len(reads.commands), 14)
                self.assertEqual(reads.commands[0], ["RepairRelease"])
                self.assertEqual([cmd[1][1] for cmd in reads.commands[1:4]], [12, 11, 10])
                self.assertEqual(reads.commands[2][-1], [10, "question", "q29-start"])
                kind, won, effect, details = issue(repair.MODEL, state, next_client, start, "fresh", 3124)
                self.assertEqual(kind, "ModelStarted")
                reply = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, state=won[:3], details=details))
                after = question(won, next_client, "again", 3125)
                request = live.send(("fresh", reply, after))
                fields, _, wait = deepcopy(after["receipt"]["details"][2])
                wait[2][3] = [["User", "query-send"], *pause[1][:-1], *row["original"]["context"][3][1:]]
                full = model_encoding_worker.reconstruct(RUN, test_model_past_worker.linked(wait), fields[:3], fields[3])
                self.assertEqual(request, full)
                self.check_interrupted_after_pair(won, start, next_client, request)
                body = model_body.response_bytes(model_body.reports("fresh")[0])
                answer34 = live.send((200, body))
                live.close()
                kind, noted, *_ = issue(repair.MODEL, won, next_client, answer34, "new-note", 3126)
                self.assertEqual((kind, noted[2][1][-1]), ("Note", offer[-1]))
                proof = worker.latest(RUN, Reads(noted, 3127), [], capacity=65536)
                self.assertEqual(proof["request_body"], request["payload"].hex())
                self.assertEqual(issue(repair.MODEL, noted, other, answer, "repeat", 3150)[:2], ("Ignored", noted))

            # One more ordinary Pause must still lead back through the pair.
            next_offer = model_flat.pack(noted[2][1])
            for at, (role, signal, writer, expected) in enumerate((
                ("helper", ["Start", next_offer], "new-send", "Started"),
                ("owner", ["Unknown", next_offer, "new-send"], "new-hold", "Held"),
                ("owner", ["Confirm", "new-hold", [["Accepted", RUN, next_offer, "new-send"]]],
                 "new-owner", "Recorded"),
                ("agent", ["Step"], "new-local", "Ask"),
                ("helper", ["Answer", ["Number", 35], ["Rests"]], "new-pause", "Pause"),
                ("agent", ["Event", ["Number", 36], "adopt", "query-send"], "another", "Hear"),
                ("agent", ["Step"], "another-step", "Ask"),
            ), 3151):
                kind, noted, *_ = issue(repair.MODEL, noted, role, signal, writer, at)
                self.assertEqual(kind, expected)
            later = Reads(noted, 3165)
            session = worker.live_start(question(noted, client, "later", 3164), later, capacity=65536)
            self.assertEqual(next(session)[1:4], [["Number", 36], "another", "another-step"])
            session.close()
            self.assertEqual([reply["details"][1][4][0] for reply in later.receipts[1:5]],
                             ["Delivery", "Successor", "Delivery", "Lesson"])

            complete = facts + observation(reads)
            cases.append((complete, ("Completed", "wake", "second", "note", "pause")))
            cases.extend(broken_relay_evidence(complete))
            # Both clients were eligible. Only the original grant distinguishes
            # a plausible signer substitution in the saved Note.
            swapped = deepcopy(state)
            swapped[5][12][2][1][2][0] = next(role for role in model_clients.CLIENTS if role != other)
            altered = Reads(swapped, 3110)
            self.assertEqual(next(worker.live_start(question(swapped, client, "reader", 3109), altered,
                                                     capacity=65536)), start)
            cases.append((facts + observation(altered), None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_repair_successor.mm2", cases)
            self.assertEqual(counts, dict(Completed=8, withheld=len(cases) - 8))

    def check_interrupted_after_pair(self, won, start, client, request):
        report = ["ReportModel", *start[1:], "fresh", ["NoReply"]]
        kind, held, *_ = issue(repair.MODEL, won, client, report, "stopped", 3127)
        self.assertEqual(kind, "ModelReported")
        for state, method in ((won, worker.unreported), (held, worker.held)):
            reads = Reads(state, 3130)
            proof = method(RUN, reads, [], capacity=65536)
            self.assertEqual((proof["number"], proof["spent"], proof["key"], proof["provider"]),
                             (34, 1, ["next-step", "fresh"], None))
            self.assertEqual(proof["request_body"], request["payload"].hex())
            self.assertEqual(reads.commands[1], ["RepairPage", state[-1][12][0], [12, "wake", "second"]])
            self.assertEqual(len(reads.commands), 14)
            for who in model_clients.CLIENTS:
                self.assertEqual(issue(repair.MODEL, state, who, start, "copy", 3150)[:2], ("Ignored", state))
            for field, value in (((4, 3, 1), 2), ((3,), {}), ((4, 2, "q31-start", 1, 2, 6), "other")):
                broken = [deepcopy(part) for part in state]
                part = broken
                for key in field[:-1]:
                    part = part[key]
                part[field[-1]] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    method(RUN, Reads(broken, 3130), [], capacity=65536)

    def test_completed_successor_needs_the_release_and_private_confirmation(self):
        row, _, _ = self.saved_copy("Replace", "clientB")
        states, *_ = self.completed(row, "clientA")
        state = states[-1]
        before = question(state, "clientA", "reader", 3109)
        page = ["RepairPage", state[-1][12][0], []]
        for table, key in ((5, 11), (5, 12), (-2, ("note", "send")), (-1, 12)):
            missing = deepcopy(state)
            del missing[table][key]
            self.assertIsNone(issue(repair.MODEL, missing, "runner", page, "blocked", 3110))
            self.assertEqual(question(missing, "clientA", "reader", 3109), before)
        for path, value in (
                ((4, 2, "q31-start", 1, 2, 6), "other-report"),
                ((5, 11, 3, 1, 1), 2), ((5, 12, 3, 1, 1), 1),
                ((5, 12, 1, 1), "other-start"), ((-2, ("note", "send"), 2, 2), "different-hold")):
            # The simulator shares row objects across private stores.
            broken = [deepcopy(store) for store in state]
            part = broken
            for field in path[:-1]:
                part = part[field]
            part[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(peek(broken, page, "refused", 3111)["details"][1], [])

        # Change the reply after the private reads. The successor must
        # agree with the original report, decision, page and next question.
        for path, value in (
                ((1, 0), 10), ((1, 1), "other-ask"), ((1, 2), "other-start"), ((2,), 13),
                ((3, 1), "other-predecessor"), ((4, 1, 2), "other-report"),
                ((4, 3, 1, 1), True), ((5, 0), "second"), ((5, 1), 3003), ((5, 2, 3), "other-ask"),
                ((7, 0), "Reported"), ((7, 2, 2, 2), 2901), ((7, 3, 1), 1), ((7, 4, 2), "next"),
                ((7, 5), ["wrong"]), ((7, 7, 3), "other-start"), ((7, 8, 2), 3200),
                ((7, 9, 3), "other-owner")):
            def corrupt(command, reply):
                if command == page:
                    part = reply["details"][1][-1][1]
                    for field in path[:-1]:
                        part = part[field]
                    part[path[-1]] = value

            with self.subTest(path=path), self.assertRaises(ValueError):
                next(worker.live_start(before, Reads(state, 3110, edit=corrupt), capacity=65536))

        # An empty release by itself cannot turn a released retry into
        # a fresh input, even on the same repair and counter offset.
        _, awake, _ = self.wake_after_loss(row)

        def empty(command, reply):
            if command == ["RepairRelease"]:
                reply["details"][1] = []

        with self.assertRaisesRegex(ValueError, "missing repair page"):
            next(worker.live_start(question(awake, "clientA", "reader", 3109),
                                   Reads(awake, 3110, edit=empty), capacity=65536))

    def test_live_successor_checks_the_same_open_question_through_a_rival_start(self):
        row, _, _ = self.saved_copy("Replace", past.A)
        (released, awake, won, held), _ = self.release_path(row, "clientB")
        before = question(awake, past.A, "reader", 2906)
        for state in (released, won, held):
            with self.assertRaisesRegex(ValueError, "no open question"):
                next(worker.live_start(before, Reads(state, 2909), capacity=65536))
        with self.assertRaisesRegex(ValueError, "no open priority"):
            next(worker.live_start(question(awake, "clientB", "peer", 2906), Reads(awake), capacity=65536))
        for field, value in (((0, 1), 2905), ((1,), "other"), ((2, 2, 1, 4), []),
                             ((2, 2, 2, 1), "other"), ((2, 2, 2, 2), "other"), ((2, 2, 3, 1, 3), "other")):
            mixed = deepcopy(before)
            node = mixed["receipt"]["details"][2]
            for key in field[:-1]:
                node = node[key]
            node[field[-1]] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                next(worker.live_start(mixed, Reads(awake, 2907), capacity=65536))

        for missing in ("verdict", "confirmation"):
            live, _, _, (writer, verdict, after) = self.claim(awake, past.A, tag="q32-", released=True)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                live.send((writer, {} if missing == "verdict" else verdict, {} if missing == "confirmation" else after))

        for cut in range(1, 13):
            reads = Reads(awake, 2907)
            start = ["StartModel", ["Number", 32], "q31-input", "wake", ["adopt", "Compact1"]]
            kind, rival, *_ = issue(repair.MODEL, awake, "clientB", start, "rival", 2907 + cut)
            self.assertEqual(kind, "ModelStarted")

            def race(commands):
                if len(reads.commands) == cut:
                    reads.state = rival
                return reads(commands)

            live = worker.live_start(before, race, capacity=65536)
            candidate = next(live)
            self.assertIs(reads.state, rival)
            kind, same, effect, details = issue(repair.MODEL, rival, past.A, candidate, "loser", 3000)
            self.assertEqual((kind, same), ("Ignored", rival))
            receipt = model_flat.pack(dict(run=RUN, kind=kind, state=same[:3], effect=effect, details=details))
            with self.assertRaises(ValueError):
                live.send(("loser", receipt, question(rival, past.A, "after", 3001)))

    def test_hold_rejects_different_live_facts_report_and_reused_writers(self):
        row, _, _ = self.saved_copy("Augment", "clientB")
        held, _ = self.report_loss(row)
        signal = ["RepairHold"]
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(held, signal, "read", 3000, role)["kind"], "Ignored")
        refused = ["ReportModel", *row["answer"][1:6], model_outage.REFUSED]
        kind, known, *_ = issue(repair.MODEL, row["won"], row["client"], refused, "known", 2900)
        self.assertEqual(kind, "ModelReported")
        for state in (known, row["won"], row["noted"]):
            self.assertEqual(peek(state, signal, "read", 3000)["details"][1], [])
        missing = deepcopy(held)
        del missing[5][11]
        self.assertIsNone(issue(repair.MODEL, missing, "runner", signal, "read", 3000))
        self.assertEqual(peek(missing, ["ModelHistory", [10, *held[5][10][0]]], "old", 3001)["kind"], "ModelHistory")
        for path, value in (
            ((3,), {}), ((3, held[1][2][0], 0, 3), "Replace"), ((0, 1), ["Turn", ["Rest"]]),
            ((0, 3), ["Past", ["Nil"]]), ((0, 4), ["Ready"]), ((4, 2, "q31-start"), ["Superseded"]),
            ((4, 3, 1), 2), ((2, 4), "other"), ((5, 11, 2, 1, 1), "wrong-base"),
            ((5, 11, 2, 1, 0, 2, 2), held[2][7][1]), ((5, 11, 2, 1, 0, 2, 2), 2901),
        ):
            changed = deepcopy(held)
            node = changed
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(peek(changed, signal, "read", 3000)["details"][1], [])
        for index, value in ((0, "Unreported"), (2, 10), (6, "q29-note"), (7, 3001), (7, 1),
                             (8, ["late", 2901, model_body.reports("other")[0]]),
                             (8, ["late", 2899, row["answer"][-1]]), (8, ["report", 2901, row["answer"][-1]])):
            def corrupt(command, reply):
                if command == signal:
                    reply["details"][1][index] = value

            with self.subTest(index=index), self.assertRaises(ValueError):
                worker.held(RUN, Reads(held, edit=corrupt), [], capacity=65536)

        def rewind(command, reply):
            if command[0] == "RepairPage":
                reply["details"][1][1] = 10

        with self.assertRaisesRegex(ValueError, "position"):
            worker.held(RUN, Reads(held, edit=rewind), [], capacity=65536)

    def saved_copy(self, mode, client, compact=True):
        peer = next(role for role in model_clients.CLIENTS if role != client)
        with TemporaryDirectory() as directory:
            log = Path(directory) / "log"
            _, row, later = self.revised_turns(mode, [peer, client, peer], log, compact=compact, delay=32)
            records = [helpers.read(log)[1]]
            term = past.command_term(RUN, URI, row["answer"])
            path = Path(directory) / "return"
            path.write_bytes(encode(dict(signer=client, deploy="q31-note", term=term)))
            copy = path.read_text()
        self.assertFalse(path.exists())
        return row, later, dict(capacity=65536, uri=URI, records=records,
                                prepared=copy, submission={"ready": "q31-note"})

    def test_lost_note_identifies_which_saved_answer_won(self):
        cases, symbols = [], {}

        def atom(value):
            return symbols.setdefault(encode(value), f"x{len(symbols)}")

        def compare(facts, outcome):
            cases.append((facts, outcome))
            cases.extend(broken_relay_evidence(facts))

        for mode, client, compact in product(("Augment", "Replace"), model_clients.CLIENTS, (False, True)):
            row, _, data = self.saved_copy(mode, client, compact)
            reads = Reads(row["won"], row["proof"]["started"] + 2)
            proof = worker.saved_return(RUN, reads, [], **data)
            self.assertEqual(len(reads.commands), 14)
            self.assertEqual(reads.commands[-1], ["RepairReturn", proof["target"]])
            self.assertEqual(proof["relay"], data["prepared"])
            self.assertEqual(proof["request_body"], row["proof"]["request_body"])
            # Decode only the surviving fixture text, without the winner's files.
            saved = json.loads(proof["relay"])
            (run, answer), _ = json.JSONDecoder().raw_decode(saved["term"].split("entry!(", 1)[1])
            self.assertEqual((run, saved["term"]), (RUN, past.command_term(RUN, URI, answer)))
            _, (_, n), event, ask, (repair_id, recipe), won, _, body = answer
            before, after = [reads.receipts[i]["details"][1] for i in (0, -1)]
            pos, step, start = proof["target"]
            log, = data["records"]
            raw = base64.b64decode(log["body"])
            meta = json.loads(raw)["metadata"]
            logged = ("Logged", log["request_deploy_id"], meta["start"], meta["assignment"][2][0],
                      atom(raw.hex()), str(log["status"]), atom(base64.b64decode(log["response_body"]).hex()))
            fields, _, (_, _, (_, _, (_, _, original_step), _)) = row["grant"]
            facts = [
                ("Before", str(before[2] + 1), *before[4][3], atom(before[2:]), atom(before[-1])),
                ("After", str(after[2] + 1), *after[4][3], atom(after[2:])),
                ("Grant", original_step, fields[2][1], atom(row["grant"])),
                (proof["status"], proof["client"], proof["event"], step, start, proof["repair"],
                 proof["recipe"], str(proof["number"]), atom(proof["request_body"])),
                logged,
                ("Copy", saved["signer"], event, ask, won, repair_id, recipe, str(n),
                 atom(model_body.response_bytes(body).hex()), saved["deploy"]),
                ("Publication", data["submission"]["ready"], "Ready"),
            ]
            compare(facts, ("Relay", saved["deploy"]))
            for status in (PENDING, EXPIRED):
                cases.append(([*facts[:-1], ("Publication", saved["deploy"], status)], None))

            # A competing return from the same winner can settle first.
            # Neither its receipt nor the original's is given to the reader.
            at = reads.receipts[-1]["height"] + 1
            peer = next(role for role in model_clients.CLIENTS if role != client)
            self.assertEqual(issue(repair.MODEL, row["won"], peer, answer, "peer", at)[:2], ("Ignored", row["won"]))
            for first, second in (("other-note", saved["deploy"]), (saved["deploy"], "other-note")):
                kind, noted, *_ = issue(repair.MODEL, row["won"], saved["signer"], answer, first, at)
                self.assertEqual(kind, "Note")
                self.assertEqual(issue(repair.MODEL, noted, client, answer, second, at + 1)[:2], ("Ignored", noted))
                result = worker.latest(RUN, Reads(noted), [], capacity=65536, target=proof["target"])
                self.assertEqual(result, dict(row["original"], note=first, writer=first, at=at))
                self.assertEqual(noted[0][3][1], ["Add", ["Did", "open_tasks", result["value"]], row["won"][0][3][1]])
                offer = model_flat.pack(noted[2][1])
                _, _, source, ref, _, active, writer, value = offer
                compare([("Target", str(pos), step, start), logged,
                         (result["status"], str(result["position"]), *result["key"], result["client"],
                          result["event"], result["repair"], atom(result["request_body"]),
                          atom(result["client_response"]["body"]), result["note"], atom(result["value"])),
                         ("Offer", source, ref, active, writer, atom(value))], ("Applied", first))
                kind, sent, *_ = issue(repair.MODEL, noted, "helper", ["Start", offer], "send", at + 2)
                self.assertEqual(kind, "Started")
                self.assertEqual(issue(repair.MODEL, sent, "helper", ["Start", offer], "again", at + 3)[:2],
                                 ("Ignored", sent))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_repair_return.mm2", cases)
            self.assertEqual(counts, dict(Relay=8, Applied=16, withheld=816))

    def test_saved_answer_requires_the_exact_original_log_and_publication_evidence(self):
        from .activation_race import READERS

        row, _, data = self.saved_copy("Replace", past.A)

        def relay(**changes):
            reads = Reads(row["won"], row["proof"]["started"] + 2)
            return worker.saved_return(RUN, reads, [], **dict(data, **changes))

        self.assertEqual(relay()["relay"], data["prepared"])
        for missing in (dict(prepared=None, submission=None), dict(records=None), dict(records=[]),
                        dict(submission=None)):
            proof = relay(**missing)
            self.assertNotIn("relay", proof)
            self.assertEqual(proof["spent"], 1)
        for state in (PENDING, EXPIRED):
            status = dict(deploy="q31-note", state=state)
            proof = relay(submission=dict(deploy="q31-note", views=dict.fromkeys(READERS, status)))
            self.assertEqual(proof["submission"], status)
            self.assertNotIn("relay", proof)
        log, = data["records"]
        for wrong in (dict(prepared=None), dict(submission={"ready": "other"}), dict(records=[log, log]),
                      dict(records=[dict(log, body=log["body"][:-4])]), dict(records=[dict(log, attempt="31")]),
                      dict(records=[dict(log, status=402)]), dict(records=[dict(log, response_body="")])):
            with self.assertRaises(ValueError):
                relay(**wrong)
        saved = json.loads(data["prepared"])
        other = [*row["answer"][:-1], model_body.reports("q31-start")[0]]
        for change in (dict(term=past.command_term(RUN, URI, other)), dict(signer="clientB"),
                       dict(term=saved["term"] + " "), dict(term=saved["term"].replace("q31-step", "q29-step"))):
            with self.assertRaisesRegex(ValueError, "different saved return"):
                relay(prepared=encode(dict(saved, **change)).decode())
        for writer in ("q31-start", "q29-note", "q29-owner", "adopt", "local-84",
                       "reader-" + str(row["proof"]["started"] + 15)):
            with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "repeated|reused"):
                relay(prepared=encode(dict(saved, deploy=writer)).decode(), submission={"ready": writer})

    def test_reusing_the_first_receipt_buffer_cannot_change_the_winner(self):
        row, later, data = self.saved_copy("Replace", past.A)

        def reuse(commands):
            if len(reads.receipts) == 1:
                record = reads.receipts[0]["details"][1]
                fields = record[-1][0] if record[0] == "Unreported" else record[2][1][1][1]
                fields[2][0] = "clientB"
            return reads(commands)

        reads = Reads(row["won"], row["proof"]["started"] + 2)
        proof = worker.saved_return(RUN, reuse, [], **data)
        self.assertEqual(proof["relay"], data["prepared"])
        reads = Reads(later["state"])
        observed = worker.latest(RUN, reuse, [], capacity=65536, target=proof["target"])
        self.assertEqual(observed, row["proof"])

    def test_recheck_follows_the_original_grant_if_the_answer_arrives_during_recovery(self):
        row, later, data = self.saved_copy("Augment", "clientB")
        target = [11, "q31-step", "q31-start"]
        for cut in range(1, 14):
            reads = Reads(row["won"], row["proof"]["started"] + 2)

            def advance(commands):
                if len(reads.commands) == cut:
                    reads.state, reads.start = later["noted"], 3100
                return reads(commands)

            with self.subTest(cut=cut), self.assertRaises(ValueError):
                worker.saved_return(RUN, advance, [], **data)
            self.assertEqual(reads.commands[-1], ["RepairReturn", target])
            self.assertEqual(reads.receipts[-1]["details"][1][2], row["reads"].receipts[0]["details"][1][2])
        # A different authorization with the same keys is not confirmation.
        def corrupt(command, reply):
            if command[0] == "RepairReturn":
                reply["details"][1][-1][0][2][0] = past.A

        with self.assertRaises(ValueError):
            worker.saved_return(RUN, Reads(row["won"], edit=corrupt), [], **data)
        for report in (["NoReply"], model_outage.REFUSED):
            cmd = ["ReportModel", *row["answer"][1:6], report]
            kind, held, *_ = issue(repair.MODEL, row["won"], row["client"], cmd, "report", 2900)
            self.assertEqual(kind, "ModelReported")
            self.assertEqual(peek(held, ["RepairReturn", target], "read", 3000)["details"][1], [])
            with self.assertRaises(ValueError):
                worker.latest(RUN, Reads(held), [], capacity=65536, target=target)

    def test_pinned_note_does_not_follow_a_later_offer_or_a_rollback(self):
        row, later, _ = self.saved_copy("Replace", past.A)
        target = [11, *row["proof"]["key"]]
        signal = ["RepairReturn", target]
        kind, restored, *_ = issue(repair.MODEL, later["state"], "owner", ["Rollback", "adopt"], "restore", 2900)
        self.assertEqual(kind, "Restored")
        for state in (row["won"], row["noted"], later["claimed"], restored):
            for role in model_clients.KEYS.keys() - {"runner"}:
                self.assertEqual(peek(state, signal, "read", 3000, role)["kind"], "Ignored")
            for wrong in ([10, *target[1:]], [12, *target[1:]], [11, "other", target[2]], [11, target[1], "other"]):
                self.assertEqual(peek(state, ["RepairReturn", wrong], "read", 3000)["details"][1], [])
        for state in (row["noted"], row["claimed"], later["won"], later["noted"], later["claimed"], restored):
            reads = Reads(state)
            proof = worker.latest(RUN, reads, [], capacity=65536, target=target)
            self.assertEqual(proof, row["original" if state is row["noted"] else "proof"])
            self.assertEqual(len(reads.commands), 13)
            self.assertEqual(reads.commands[0], signal)
        self.assertEqual(worker.latest(RUN, Reads(restored), [], capacity=65536)["number"], 33)
        changed = deepcopy(row["claimed"])
        changed[4][1] = ["other-step", "other-start"]
        self.assertEqual(peek(changed, signal, "read", 3000)["details"][1], [])
        for wrong in ([], [True, *target[1:]], [11, "same", "same"], [11, "", "start"]):
            with self.assertRaises(ValueError):
                worker.latest(RUN, Reads(restored), [], capacity=65536, target=wrong)
        missing = deepcopy(restored)
        del missing[5][11]
        self.assertIsNone(issue(repair.MODEL, missing, "runner", signal, "read", 3000))

    def test_repair_head_stays_at_the_first_peek_while_the_helper_and_peer_finish(self):
        for mode, client in product(("Augment", "Replace"), model_clients.CLIENTS):
            peer = next(role for role in model_clients.CLIENTS if role != client)
            with TemporaryDirectory() as directory:
                _, middle, last = self.revised_turns(mode, [peer, client, peer], Path(directory) / "log")
            noted, later = middle["noted"], last["state"]
            # The reader has no key before its first peek. After that
            # peek all remaining lookups are pinned, even across Pause.
            for cut in range(13):
                batch = Reads(noted, 2500)

                def resume(commands):
                    if len(batch.commands) == cut:
                        batch.state, batch.start = later, 3000
                    return batch(commands)

                with self.subTest(mode=mode, client=client, cut=cut):
                    proof = worker.latest(RUN, resume, [], capacity=65536)
                    self.assertIs(batch.state, later)
                    self.assertEqual(proof, middle["original"] if cut else last["proof"])
                    self.assertEqual(batch.commands[0], ["RepairHead"])
                    self.assertEqual(len(batch.commands), 13 if cut else 14)
            # A delayed Start against either snapshot cannot win again.
            for state in (middle["claimed"], later):
                result = issue(repair.MODEL, state, "helper", ["Start", middle["offer"]], "retry", 3100)
                self.assertEqual(result[:2], ("Ignored", state))

    def test_repair_head_needs_the_current_decision_and_consistent_helper_job(self):
        with TemporaryDirectory() as directory:
            _, row = self.revised_turns("Augment", model_clients.CLIENTS, Path(directory) / "log")
        noted, claimed, proof = row["noted"], row["claimed"], row["proof"]
        _, send, at = proof["delivery"]
        ticket = noted[1][2][0]
        command = ["RepairHead"]
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(noted, command, "read", 3000, role)["kind"], "Ignored")
        kind, held, *_ = issue(repair.MODEL, claimed, "owner", ["Unknown", row["offer"], send], "hold", at + 1)
        self.assertEqual(kind, "Held")
        kind, buffered, *_ = issue(repair.MODEL, held, "agent", ["Buffer", "hold", "query-send"], "input2", at + 2)
        self.assertEqual(kind, "Buffered")
        for state in (held, buffered, row["state"]):
            self.assertEqual(worker.latest(RUN, Reads(state), [], capacity=65536), proof)
        for state, path, value in (
            (noted, (3, ticket, 3, 1), "other-rollback"), (noted, (3,), {}),
            (noted, (2, 1, 6), "other-note"), (noted, (0, 3, 1, 1, 2), ["Ids", ["A"]]),
            (noted, (4, 3, 1), 2), (noted, (4, 2, "q31-step"), ["helper", "other", at]),
            (claimed, (4, 2), {}), (claimed, (2, 2), "other-send"), (held, (2, 1, 3), "other-step"),
            (buffered, (2, 1, 0), "other-hold"), (buffered, (2, 2, 2), "other-send"),
        ):
            changed = [deepcopy(part) for part in state]
            field = changed
            for key in path[:-1]:
                field = field[key]
            field[path[-1]] = value
            with self.subTest(path=path):
                self.assertEqual(peek(changed, command, "read", 3000)["details"][1], [])

    def test_missing_note_stops_only_the_matching_start_and_dependent_reads(self):
        for mode in ("Augment", "Replace"):
            with TemporaryDirectory() as directory:
                previous, row = self.revised_turns(mode, model_clients.CLIENTS, Path(directory) / "log")
            noted = row["noted"]
            position = noted[4][0]
            prior = ["ModelHistory", [position - 1, *noted[5][position - 1][0]]]
            missing = deepcopy(noted)
            del missing[5][position]
            before = deepcopy(missing)
            start = ["Start", row["offer"]]
            self.assertIsNone(issue(repair.MODEL, missing, "helper", start, "send", 3000))
            for command in (["RepairHead"], ["ModelHistory", []]):
                self.assertIsNone(issue(repair.MODEL, missing, "runner", command, "read", 3000))
            # Inspect uses just the cell. The prior Note needs the archive.
            # Neither a stale offer nor a different role needs the missing Note.
            page = model_flat.pack(noted[-1][position])
            for command in (["Inspect"], prior, ["PastPage", page[0]]):
                expected = issue(repair.MODEL, noted, "runner", command, "other", 3001)
                actual = issue(repair.MODEL, missing, "runner", command, "other", 3001)
                self.assertEqual(actual, (expected[0], before, *expected[2:]))
                self.assertTrue(actual[3][-1])
            for role, command in (("helper", ["Start", previous["offer"]]), ("runner", start)):
                self.assertEqual(issue(repair.MODEL, missing, role, command, "late", 3002),
                                 ("Ignored", before, ["Quiet"], []))
            self.assertEqual(missing, before)
            # The reverse fault leaves the current offer claimable.
            older = deepcopy(noted)
            del older[5][position - 1]
            self.assertEqual(issue(repair.MODEL, older, "helper", start, "send", 3003)[0], "Started")

    def test_cold_reader_rejects_a_changed_head_before_reading_any_pages(self):
        with TemporaryDirectory() as directory:
            _, row = self.revised_turns("Replace", model_clients.CLIENTS, Path(directory) / "log")
        for key, path, value in (
            ("noted", (4,), None), ("noted", (4, 1, 6), "other-note"),
            ("noted", (3, 0, 3), "Augment"), ("noted", (3, 3, 1), "other-base"),
            ("noted", (2, 1, 2), row["proof"]["delivery"]), ("claimed", (2, 1, 2), []),
            ("claimed", (4,), model_flat.pack(row["noted"][2])),
        ):
            def damage(signal, reply):
                self.assertEqual(signal, ["RepairHead"])
                field = reply["details"][1]
                for i in path[:-1]:
                    field = field[i]
                field[path[-1]:path[-1] + 1] = [] if value is None else [value]

            with self.subTest(key=key, path=path), self.assertRaises(ValueError):
                worker.latest(RUN, Reads(row[key], edit=damage), [], capacity=65536)

    def test_missing_or_relabelled_delivery_stops_before_start(self):
        state, _ = self.change(client="clientB")
        state = self.finish(state)
        for signal, writer, height, kind in (
            (["Event", ["Number", 31], "adopt", "query-send"], "new", 2410, "Hear"),
            (["Step"], "next", 2411, "Ask"),
        ):
            actual, state, *_ = issue(repair.MODEL, state, "agent", signal, writer, height)
            self.assertEqual(actual, kind)
        before = question(state, "clientB", "query", 2416)
        probe = ["RepairPage", state[-1][11][0], []]
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(state, probe, "read", 2500, role)["kind"], "Ignored")
        for stop in range(1, 12):
            with self.assertRaises(InterruptedError):
                next(worker.live_start(before, Reads(state, 2500, stop), capacity=65536))
        for table, key in ((-1, 11), (-2, ("answer", "send")), (5, 10)):
            broken = deepcopy(state)
            del broken[table][key]
            self.assertIsNone(issue(repair.MODEL, broken, "runner", probe, "read", 2500))
            # A missing private read does not take the live job.
            self.assertEqual(question(broken, "clientB", "query", 2416), before)
        for pin in ([10, "question", "other"], [9, *state[5][9][0]], [11, "question", "start"]):
            self.assertEqual(peek(state, [*probe[:2], pin], "read", 2500)["details"][1], [])
        for path, value in (
            ((-2, ("answer", "send"), 2, 3), "other-owner"), ((5, 10, 2, 1, 2, 2), 2256),
            ((4, 2, "question", 1), "other-send"), ((5, 10, 2, 4, 7), ["Ids", ["A"]]),
            ((5, 10, 2, 3, 3, 2, 1, 3), "other-root"), ((5, 10, 3, 1, 1), 2),
        ):
            broken = [deepcopy(part) for part in state]
            node = broken
            for field in path[:-1]:
                node = node[field]
            node[path[-1]] = value
            with self.subTest(path=path):
                result = issue(repair.MODEL, broken, "runner", probe, "read", 2500)
                self.assertTrue(result is None or result[-1] == ["read", []])

        # Independently corrupt one field after the private checks.
        for page, path, value in (
            (11, (1,), 11), (11, (2, 2), "other-start"), (11, (3, 1, 1, 2, 1, 3), "other-send"),
            (11, (3, 1, 4, 3), "different-pause"), (11, (4, 1, 1, 1, 5), []),
            (11, (4, 1, 1, 2, 2), 2412), (11, (4, 1, 0, 1), "different-predecessor"),
            (10, (4, 1, 1), "other-adoption"), (10, (4, 1, 3, 1), "other-rollback"),
            (10, (3, 1, 1, 2, 2), "other-check"),
        ):
            def damage(signal, reply):
                if signal[0] == "RepairPage" and signal[1][1] == page:
                    node = reply["details"][1]
                    for field in path[:-1]:
                        node = node[field]
                    node[path[-1]] = value

            with self.subTest(page=page, path=path), self.assertRaises(ValueError):
                next(worker.live_start(before, Reads(state, 2500, edit=damage), capacity=65536))
        self.assertEqual(next(worker.live_start(before, Reads(state, 2500), capacity=65536))[:2],
                         ["StartModel", ["Number", 31]])
        self.assertEqual(state[2][4], [])

    def test_follow_the_repair_after_another_note_moves_the_head(self):
        for mode in ("Augment", "Replace"):
            state, _ = self.change(mode)
            expected = worker.recover(RUN, Reads(state), [], capacity=65536)
            later = self.finish(state)
            n = ["Number", 31]

            def advance_turn(role, command, writer, kind, height):
                nonlocal later
                actual, later, *_ = issue(repair.MODEL, later, role, command, writer, height)
                self.assertEqual(actual, kind)

            advance_turn("agent", ["Event", n, "adopt", "query-send"], "next-0", "Hear", 2410)
            advance_turn("agent", ["Step"], "next-1", "Ask", 2411)
            args = [n, "next-0", "next-1", ["adopt", later[2][-1]]]
            advance_turn(past.A, ["StartModel", *args], "next-2", "ModelStarted", 2412)
            advance_turn(past.A, ["AnswerModel", *args, "next-2", ["Wants", "open_tasks"],
                                  model_body.reports("next-2")[1]], "next-3", "Note", 2413)
            advance_turn("helper", ["Start", model_flat.pack(later[2][1])], "next-send", "Started", 2414)
            history = peek(later, ["ModelHistory", []], "head", 2500)["details"][1]
            pin = [history[2] - 1, *history[3]]
            self.assertEqual(pin, [10, *expected[0]["key"]])
            for wrong in ([], [11, *pin[1:]], [10, "next-1", pin[2]], [10, pin[1], "next-2"]):
                self.assertEqual(peek(later, ["RepairLink", wrong], "read", 2600)["details"][1], [])
            # Lose the replacement during the final three pages. Its successor
            # can find the repair from a fresh head even without a saved key.
            saved = self.interrupt()
            with self.assertRaises(InterruptedError):
                worker.recover(RUN, Reads(state, 2300, 9), [], capacity=65536, walk=saved)
            again = Reads(later)
            self.assertEqual(worker.recover(RUN, again, [], capacity=65536, walk=json.loads(json.dumps(saved)),
                                            target=pin), expected)
            self.assertEqual(again.commands[:2], [["RepairLink", pin], ["PastPair", expected[0]["earlier"]]])
            self.assertEqual([c[1][1] for c in again.commands[2:]], [10, 9, 8])
            # The head may advance after any read. Finish the selected snapshot.
            for cut in range(1, 9):
                batch = Reads(state, 2300)

                def advance(commands):
                    if len(batch.commands) == cut:
                        batch.state, batch.start = later, 2600
                    return batch(commands)

                self.assertEqual(worker.recover(RUN, advance, [], capacity=65536, walk=self.interrupt()), expected)
                self.assertIs(batch.state, later)

    def test_link_matches_two_decisions_and_the_archived_send_after_another_rollback(self):
        for mode in ("Augment", "Replace"):
            state, _ = self.change(mode)
            for name in ("local-134", "local-147", "local-178", "adopt", "start"):
                self.assertEqual(peek(self.steps[name], ["RepairLink", []], "read", 3000)["details"], ["read", []])
            # Two extra Pauses broke the ordinary one-page-per-outcome relation.
            self.assertEqual(peek(state, ["PastPair", []], "read", 3000)["details"], ["read", []])
            result = worker.recover(RUN, Reads(state), [], capacity=65536)
            state = self.finish(state)
            kind, state, *_ = issue(repair.MODEL, state, "owner", ["Rollback", "adopt"], "finish-4", 2404)
            self.assertEqual(kind, "Restored")
            self.assertEqual(state[1][:2], [5, "finish-4"])
            self.assertEqual(worker.recover(RUN, Reads(state), [], capacity=65536, walk=self.interrupt()), result)
            current = peek(state, ["ModelHistory", []], "head", 3000)["details"][1]
            key = [9, *current[3]]
            prior = peek(state, ["ModelHistory", key], "reader", 3000)["details"][1]
            send = prior[4][2][1]
            confirm = peek(state, ["PastPage", state[-1][8][0]], "page", 3000)["details"][1][1][1][2]
            self.assertEqual(confirm[1][3], send)
            choices = [peek(state, ["Decision", ticket], "decision-" + ticket, 3000)["details"][2]
                       for ticket in ("local-84", "local-169")]
            link = peek(state, ["RepairLink", []], "link", 3000)["details"][1]
            self.assertEqual(link, [3000, 10, current[3:], ["OwnerConfirmed", send, *confirm[2:]], *choices, []])

    def test_old_answer_stays_with_the_released_attempt(self):
        for mode in ("Augment", "Replace"):
            control, _ = self.change(mode)
            expected = worker.recover(RUN, Reads(control), [], capacity=65536)
            for when in ("local-132", "local-134", "local-161", "local-178", "adopt", "start", "send"):
                state, _ = self.change(mode, late=when)
                self.assertEqual(state[:4] + state[5:], control[:4] + control[5:])
                self.assertEqual(state[4][3], ["input", 1, 2, ["question", "start"], []])
                self.assertEqual(state[5][2][3][1][1], 2)
                self.assertEqual(worker.recover(RUN, Reads(state), [], capacity=65536, walk=self.interrupt()), expected)

    def test_authority_missing_slots_and_unrelated_decisions(self):
        state, _ = self.change()
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.assertEqual(peek(state, ["RepairLink", []], "read", 3000, role)["kind"], "Ignored")
        for index, key in ((5, 10), (5, 9), (-2, (self.original[0]["note"], self.original[0]["delivery"][1]))):
            changed = deepcopy(state)
            del changed[index][key]
            self.assertIsNone(issue(repair.MODEL, changed, "runner", ["RepairLink", []], "read", 3000))
            self.assertEqual(peek(changed, ["PastPage", changed[-1][10][0]], "page", 3001)["kind"], "PastPage")
            hold = ["Unknown", model_flat.pack(changed[2][1]), "send"]
            self.assertEqual(issue(repair.MODEL, changed, "owner", hold, "hold", 3002)[0], "Held")
        broken = deepcopy(state)
        broken[5][9][1] = []  # The preceding Note must itself point back to the interrupted pair.
        self.assertEqual(peek(broken, ["RepairLink", []], "read", 3000)["details"][1], [])
        for ticket in ("local-84", "local-169"):
            for index in (None, 0, 1, 2, 3, 4):
                changed = deepcopy(state)
                if index is None:
                    del changed[3][ticket]
                else:
                    changed[3][ticket][index] = "unrelated"
                self.assertEqual(peek(changed, ["RepairLink", []], "read", 3000)["details"][1], [])

    def test_reject_changed_decisions_pages_and_reused_writers(self):
        state, _ = self.change()
        for which, path, value in (
            ("RepairLink", (0,), 2999), ("RepairLink", (1,), 11), ("RepairLink", (6,), [10, "question", "start"]),
            ("RepairLink", (2, 0, 1), "other-start"), ("RepairLink", (2, 1, 1, 5), []),
            ("RepairLink", (2, 1, 1, 4, 7), ["Ids", ["A", "C", "D"]]),
            ("RepairLink", (2, 1, 3, 1, 1), 2), ("RepairLink", (3, 1), "earlier-send"),
            ("RepairLink", (3, 3), "other-owner"), ("RepairLink", (4, 3, 0), True),
            ("RepairLink", (5, 0, 3), "Replace"), ("RepairLink", (5, 3, 1), "local-20"),
            (10, (1, 1, 2, 2), "other-check"), (10, (1, 2, 2, 2), "local-173"),
            (10, (1, 2, 2, 5, 1), "waiting"), (10, (1, 4, 2), 42),
            (9, (1, 1, 2), ["Ids", ["A"]]), (9, (1, 3, 3), "other-pause"),
            (8, (1, 1, 2, 1, 2, 5), "adopt"), (8, (1, 4, 3), "other-root"),
        ):
            def edit(signal, reply):
                if (signal[1][1] if signal[0] == "PastPage" else signal[0]) == which:
                    item = reply["details"][1]
                    for field in path[:-1]:
                        item = item[field]
                    item[path[-1]] = value

            with self.subTest(which=which, path=path), self.assertRaises(ValueError):
                worker.recover(RUN, Reads(state, edit=edit), [], capacity=65536, walk=self.interrupt())
        for key, value in (("head", 11), ("height", 3001)):
            with self.assertRaisesRegex(ValueError, "stale repair lookup"):
                worker.recover(RUN, Reads(state), [], capacity=65536, walk={**self.interrupt(), key: value})
        for target in ([True, "q", "s"], [10, "same", "same"], [10, "q"], [2**63, "q", "s"]):
            batch = Reads(state)
            with self.assertRaisesRegex(ValueError, "invalid repair target"):
                worker.recover(RUN, batch, [], capacity=65536, target=target)
            self.assertFalse(batch.commands)
        with self.assertRaisesRegex(ValueError, "capacity"):
            worker.recover(RUN, Reads(state), [], capacity=14341)
        for stop in (10, 9, 8):
            saved = self.interrupt()
            with self.assertRaises(InterruptedError):
                worker.recover(RUN, Reads(state, stop=stop), [], capacity=65536, walk=saved)
            self.assertEqual(len(saved["pages"]), 7)
            again = Reads(state, start=3100)
            worker.recover(RUN, again, [], capacity=14342, walk=saved)
            self.assertEqual([c[1][1] for c in again.commands[2:]], [10, 9, 8])

    def test_start_cannot_take_the_generic_route_or_skip_the_private_note(self):
        source = repair.MODEL.install(RUN, model_clients.KEYS, preferred=past.A)
        start = f'["{RUN}", ["Start", offer]] =>'
        general = f'["{RUN}", signal] =>'
        first = source.index(start)
        second = source.index(general, first)
        end = source.index("_ => Nil", second)
        # Both arms still answer once, but the general arm now takes the
        # cell without having seen the Note or recording the helper grant.
        with self.assertRaisesRegex(ValueError, "Start before"):
            check_replies.check(source[:first] + source[second:end] + source[first:second] + source[end:])
        for old, new in (
            (start, start.replace('"Start"', '"Other"')),
            (start, general + " { for (@actor <- role) { reply!([]) } } " + start),
            ("@actor, @offer, @identity, @height, out", "@actor, @offer, @height, @identity, out"),
            ('actor == "helper" and job == ["Offered", offer]', 'actor == "helper"'),
            ("lookupNote!(index, [], *loaded)", 'lookupNote!(index, [1, "q", "s"], *loaded)'),
            ("and grant == [step, start] and", "and true and"),
            ("_ => checked!(false, [])", "_ => checked!(true, step)"),
            ("checked!(true, step)", "checked!(true, [])"),
            ("if (valid) { out!([[facts", "if (true) { out!([[facts"),
        ):
            with self.subTest(old=old):
                # ModelTranscript also reads the latest Note. Mutate
                # the first occurrence in the delivery check only.
                offset = source.index("contract checkDelivery(")
                self.assertIn(old, source[offset:])
                with self.assertRaises(ValueError):
                    check_replies.check(source[:offset] + source[offset:].replace(old, new, 1))

    def test_repair_positions_use_one_consistent_set_of_guards(self):
        source = repair.MODEL.install(RUN, model_clients.KEYS, preferred=past.A)
        changes = [
            ("repairRelease", "page > 4", "true"),
            ("repairClaim", '"Checkpoint", page, _, _', '"Checkpoint", _, page, _'),
            ("repairHold", '"Checkpoint", page, _, _', '"Checkpoint", _, page, _'),
            ("repairPage", "number == (position + 1) and decisions", "number == position and decisions"),
            ("repairPage", '"Checkpoint", prior, size', '"Checkpoint", size, prior'),
        ]
        if "index.nth(0) - page, job" in source:
            changes.extend([
                ("repairRelease", "index.nth(0) - page, job", "index.nth(0) - 1, job"),
                ("repairClaim", "page + page + 10", "page + page + 9"),
                ("repairClaim", "page + page + 10", "page + count + 10"),
                ("repairHold", "(page + 1) == count", "true"),
                ("repairPage", "(number == position or number == (position + 1))", "not (number > (position + 1))"),
                ("repairPage", "number == position and debit", "not (number > position) and debit"),
            ])
        else:
            changes.extend([
                ("repairRelease", "not (page > index.nth(0))", "true"),
                ("repairRelease", "not (page > position)", "true"),
                ("repairRelease", "page + position + 9", "page + page + 9"),
                ("repairRelease", '"AwaitAnswer", number, _', '"AwaitAnswer", _, number'),
                ("repairClaim", "page + count + 10", "page + page + 10"),
                ("repairClaim", "not (page > (count + 1))", "true"),
                ("repairHold", "page + count + 9", "page + count + 10"),
                ("repairHold", "not (page > count)", "true"),
                ("repairPage", "not (number > (position + 1))", "(number == position or number == (position + 1))"),
                ("repairPage", "not (number > position) and debit", "number == position and debit"),
                ("repairPage", "prior + position + 9", "number + position + 9"),
                ("repairPage", "ref, questionNumber, active", "ref, _, active"),
            ])
        for name, old, new in changes:
            start = source.index(f"contract {name}(")
            body = source[start:source.index("contract ", start + 1)]
            with self.subTest(name=name, old=old):
                self.assertEqual(body.count(old), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(source[:start] + source[start:].replace(old, new, 1))

    def test_original_nine_roles_and_one_joined_peek(self):
        source = repair.MODEL.install(RUN, model_clients.KEYS, preferred=past.A)
        self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
        self.assertEqual(self.source.count("=> role!("), 9)
        self.assertEqual(source.count("wakeStep!("), 1)
        for old, new in (
            ("repairRelease!(facts, store, job, journal, index", "repairRelease!(facts, store, job, index, journal"),
            ("[count - 1, old, first], height, journal", "[count, old, first], height, journal"),
            ("attempt == [[], base, wait]", "true"),
            ("queryAttempt!(facts, store, job, journal.nth(0), *resumed)",
             "queryAttempt!(facts, store, job, journal.nth(1), *resumed)"),
            ("checkedReport!(facts, store, journal.nth(0)", "checkedReport!(facts, store, journal.nth(1)"),
            ('attempt == [[], base, ["AwaitAnswer", ["Number", (n + 1)]',
             'attempt == [[], base, ["AwaitAnswer", ["Number", n]'),
            ("resumeRelease!(actor, signal, *actual.toString(), facts, store, job, decisions.nth(0)",
             "resumeRelease!(actor, signal, *actual.toString(), facts, store, job, decisions.nth(1)"),
            ("[[], _, _] => wakeStep!", "_ => wakeStep!"),
        ):
            self.assertEqual(source.count(old), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))
        for role, key in model_clients.KEYS.items():
            self.assertEqual(self.source.count(f'"{key}" => role!("{role}")'), 1)
        for old, new in (
            ("target.nth(0) == (index.nth(0) + 1)", "true"),
            ("step, start])", "start, step])"),
            ("job, decisions, index, height", "job, journal, index, height"),
            ("job, target, height, true", "job, [], height, true"),
            ("position != index.nth(0) or key == index.nth(1)", "true"),
            ("singleNote and position == index.nth(0)", "singleNote"),
            ("journal.nth(0), index, target, height", "journal.nth(1), index, target, height"),
        ):
            offset = source.index("contract repairReturn(")
            self.assertIn(old, source[offset:])
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source[:offset] + source[offset:].replace(old, new, 1))
        start = source.index("contract repairClaim(")
        for old, new in (
            ("journal.nth(0), index, height, *result", "journal.nth(1), index, height, *result"),
            ("debit == [input, 1, 2, [step, start], []]", "true"),
            ("old != step", "true"), ("at > through", "at > (through - 1)"),
            ("decisions, index, step, height, *out", "decisions, index, old, height, *out"),
        ):
            offset = source.index('["RepairClaim"]] =>') if old.startswith("journal") else start
            self.assertIn(old, source[offset:])
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source[:offset] + source[offset:].replace(old, new, 1))
        start = source.index("contract repairHold(")
        for old, new in (
            ("not (saved.contains(start))", "true"), ("wait == question", "true"),
            ("called > through", "true"), ("writer == report", "true"), ("spent == debit", "true"),
            ("[fields, base, wait], report, lost, late", "[fields, base, wait], report, lost, []"),
            ("repairHold!(facts, store, job, journal.nth(0)", "repairHold!(facts, store, job, journal.nth(1)"),
        ):
            self.assertIn(old, source[start:])
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source[:start] + source[start:].replace(old, new, 1))
        start = source.index("contract repairPage(")
        for old, new in (
            ("readPage!(past, cursor", "readPage!(past, target"),
            ("journal.nth(0), cursor, target", "journal.nth(1), cursor, target"),
            ("decisions.get(ticket)", "decisions.get(check)"),
            ("lookupNote!(index, pin", "lookupNote!(index, []"),
            ("at > through", "at > (through - 1)"),
            ("root == rows.nth(4)", "true"),
            ("saved == rows.nth(1)", "true"),
            ("slot.nth(1).nth(1).nth(4), winner", "slot.nth(1).nth(1).nth(4), note"),
            ('pin, page, ["Delivery", slot]', 'pin, page, ["Delivery", []]'),
            ("[position - 1, old, first], height, steps", "[position, old, first], height, steps"),
            ("archivedPair!(release", "archivedPair!([]"),
            ('pin, page, ["Successor", pair]', 'pin, page, ["Successor", []]'),
        ):
            self.assertIn(old, source[start:])
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source[:start] + source[start:].replace(old, new, 1))
        guard = source.split('["RepairLink", target]] => {')[1].split("new result")[0]
        self.assertIn('if (actor == "runner")', guard)
        link = source.split("contract repairLink(", 1)[1].split("contract entry(", 1)[0]
        self.assertIn(f"not ((through - {model_clients.WINDOW}) > started) and not (started > noted) and "
                      "not (noted > height)", " ".join(link.split()))
        for old, new in (
            ("@target, @height, @singleNote", "@target, @singleNote, @height"),
            ("job, target, height, false", "job, target, height, true"),
            ("job, [], height, true", "job, [], height, false"),
            ("position, current, decisions.get(ticket)] ++ witness", "position, current, decisions.get(ticket)]"),
            ("winner == sender and buffered == hold", "winner == sender"),
            ("phase!(true, [job])", "phase!(true, [])"),
            ("position == index.nth(0) and key == index.nth(1) and debit == index.nth(3)", "true"),
            ('["Checkpoint", page, total, pause]]], ["Ready"]]', '["Checkpoint", page, total, note]]], ["Ready"]]'),
            ("noted > claimed or claimed > height", "false"),
            ("readRecorded!(index, [position - 1, old, grant]", "readRecorded!(index, [position, old, grant]"),
            ('[_, _, _, [_, _], [before, ["ModelNote",', '[_, _, _, _, [before, ["ModelNote",'),
            ("decisions.get(first) ==", "decisions.get(ticket) =="),
            ("[3, restored], [4, repair]", "[3, origin], [4, repair]"),
            ("repairLink!(index, journal.nth(0)", "repairLink!(index, journal.nth(1)"),
            ("decisions.get(ticket), target] ++ witness)", "decisions.get(ticket), target])"),
        ):
            # PastPair has its own readRecorded call with the same spelling.
            route = source.index("contract repairLink(")
            self.assertIn(old, source[route:])
            while (hit := source.find(old, route)) != -1:
                with self.subTest(old=old, at=hit), self.assertRaises(ValueError):
                    check_replies.check(source[:hit] + new + source[hit + len(old):])
                route = hit + len(old)

        for lookup in ("pastPair", "repairLink"):
            start = source.index(f"contract {lookup}(")
            for old, new in (
                ("priorStart > priorThrough", "priorStart > through"),
                ("priorStart > priorNote", "priorStart > height"),
                ("priorNote > sent", "false"),
                ("priorClient, won, priorStart", '"clientA", won, priorStart'),
                ("client, start, started", '"clientA", start, started'),
                ("started > through", "started > (through - 1)"),
            ):
                self.assertIn(old, source[start:].split("contract ", 2)[1])
                with self.subTest(lookup=lookup, old=old), self.assertRaises(ValueError):
                    check_replies.check(source[:start] + source[start:].replace(old, new, 1))

    def test_emitted_gslt_through_the_two_intervening_pauses(self):
        self.change()
        arms = self.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(before, actor, signal):
            return next(result for arm in arms if (result := emitted(arm.strip(), actor, before, signal)))

        for step, answer in ((140, 143), (153, 157), (164, 169)):
            facts = model_flat.pack(self.steps[f"local-{step}"][0])
            n = facts[4][1]
            name = "open_tasks" if step == 140 else "propose"
            call = reduce(facts, "helper", ["Answer", n, ["Wants", name]])
            at = answer if step == 140 else answer + 4
            after = model_flat.pack(self.steps[f"local-{at}"][0])
            value = after[3][1][0][2]
            result = reduce(call[1], "helper", ["Result", n, name, value])
            self.assertEqual(result[1], after)
        for step, pause in ((145, 147), (176, 178)):
            facts = model_flat.pack(self.steps[f"local-{step}"][0])
            result = reduce(facts, "helper", ["Answer", facts[4][1], ["Rests"]])
            pages = self.steps[f"local-{pause}"][-1]
            self.assertEqual(result[1][3][1], model_flat.pack(pages[len(pages)][1]))
        # The unclaimed offer must carry the actual GSLT result. In
        # Augment the selected answer differs from the prediction.
        facts = model_flat.pack(self.steps["start"][0])
        n = facts[4][1]
        call = reduce(facts, "helper", ["Answer", n, ["Wants", "open_tasks"]])
        noted = self.steps["answer"]
        value = model_flat.pack(noted[2][1][-1])
        self.assertNotEqual(value, self.new_note[2])
        result = reduce(call[1], "helper", ["Result", n, "open_tasks", value])
        self.assertEqual(result[1], model_flat.pack(noted[0]))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the decisions and both grants")
    def test_mm2_checks_the_original_grants_choices_and_three_pages(self):
        cases = []
        for mode, client, before in product(("Augment", "Replace"), model_clients.CLIENTS, (True, False)):
            state, _ = self.change(mode, client=client, before_send=before)
            batch = Reads(state)
            worker.recover(RUN, batch, [], capacity=65536, walk=self.interrupt())
            facts, expected = self.comparison(state, batch.receipts)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
            # Exchange the whole valid reply with the other side of Start.
            # A replacement relying on that snapshot alone accepts it.
            # MM2 still has the independent job at the intended cut.
            if before:
                signal = ["Start", model_flat.pack(state[2][1])]
                kind, other, *_ = issue(repair.MODEL, state, "helper", signal, "send", 2400)
                self.assertEqual(kind, "Started")
            else:
                other = self.steps["answer"]
            swapped = Reads(other)
            observed, *_ = worker.recover(RUN, swapped, [], capacity=65536, walk=self.interrupt())
            self.assertEqual(bool(observed["delivery"]), before)
            cases.append((self.comparison(state, swapped.receipts)[0], None))
            # Change the new adoption or winning Start everywhere in
            # recovery, leaving the actual question and Note untouched.
            for i in (3, 7):
                changed = next(f[i] for f in facts if f[:2] == ("Slot", "After"))
                cases.append(([tuple("swapped" if x == changed else x for x in fact)
                               if fact[0] != "Original" else fact for fact in facts], None))
            if client == "clientB":
                # A was eligible as well. The archived role alone cannot
                # detect this substitution. Keep the original grant fixed.
                cases.append(([(f[:-2] + ("clientA", f[-1])) if f[:2] == ("Slot", "After") else f
                               for f in facts], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past_repair.mm2", cases)
        self.assertEqual(counts, {"Recovered": 8, "withheld": 1692})

    def comparison(self, state, replies, grants=None):
        atoms = {}

        def atom(value):
            if value == []:
                return "Empty"
            return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

        def original(side, grant, noted):
            fields, base, (_, _, (_, store, (_, _, step), (_, root))) = grant
            ticket, test, writer, mode, _ = store[2]
            return ("Original", side, atom(step), atom(fields[2][1]), atom(base), atom(ticket), atom(test),
                    atom(writer), mode, atom(root), atom(noted[1]), atom(noted[2]),
                    str(fields[1]), fields[3], fields[2][0], str(fields[2][2]))

        def archived(side, entry, decision):
            step, (_, fields, base, context, offer, prediction, _), _, (_, debit) = entry
            ticket, test, owner, mode, _ = context[1][2]
            command, writer, tag, (_, origin), _ = decision
            return [
                ("Slot", side, atom(step), atom(fields[2][1]), atom(base), atom(ticket), atom(test),
                 atom(owner), mode, atom(context[3][-1]), atom(offer[-1]), atom(prediction),
                 str(fields[1]), fields[3], fields[2][0], str(fields[2][2])),
                (tag, side, atom(command[1]), atom(command[2]), atom(writer), command[3], atom(origin)),
                ("Debit", side, str(debit[1]), str(debit[2]), *map(atom, debit[3])),
            ]

        _, _, (link, new), phase, first, second, _, *extra = replies[0]["details"][1]
        _, _, _, (previous, old), prior = replies[1]["details"][1]
        if grants is None:
            granted = peek(self.steps["start"], ["QueryAttempt"], "check", 2400)["details"][2]
            grants = [*self.grants, (granted, self.new_note)]
        earlier, before, after = [original(side, *grant)
                                  for side, grant in zip(("Earlier", "Before", "After"), grants, strict=True)]
        facts = [earlier, before, after, *archived("Earlier", prior[4], first),
                 *archived("Before", old, first), *archived("After", new, second),
                 ("Previous", atom(old[0]), atom(old[1][1][2][1]), *map(atom, previous)),
                 ("Previous", atom(new[0]), atom(new[1][1][2][1]), *map(atom, link)),
                 ("Recorded", *map(atom, phase[1:]))]
        kind, offered, *senders = model_flat.pack(state[2])
        snapshot = (kind, atom(senders))
        saved = new[1][4]
        stage, observed, helpers = (*extra[0], []) if extra else ("Started", saved, new[2][1:2])
        facts.extend([("OriginalJob", *after[2:4], atom(offered), *snapshot),
                      ("SlotOffer", atom(new[0]), atom(new[1][1][2][1]), atom(saved), atom(saved[-1])),
                      ("ReadJob", atom(new[0]), atom(new[1][1][2][1]), atom(observed), stage, atom(helpers))])
        root = new[1][3][3][-1][1]
        for pos, name, reply in zip(range(root, root - 3, -1), ("Lesson", "Query", "Delivery"), replies[-3:], strict=True):
            for tag, (cursor, rows) in (("Sealed", model_flat.pack(state[-1][pos])), ("Reread", reply["details"][1])):
                facts.append((tag, name, atom(cursor), atom(rows[:-1]), atom(rows[-1])))
        _, ticket, test, _, _, report = replies[-3]["details"][1][1][1][2]
        mode, value, shadow = next(case for case in report if case[0] == second[0][-1])
        _, (_, _, offer, send), hold, owner = replies[-1]["details"][1][1][1][2]
        facts.extend([("Compared", atom(ticket), atom(test), mode, atom(value), atom(shadow)),
                      ("Confirmed", *map(atom, (offer[3], offer[7], send, hold, owner)))])
        return facts, ("Recovered", *earlier[2:4], *before[2:4], *after[2:4], mode, *snapshot)
