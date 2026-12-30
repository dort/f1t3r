"""Advance the ModelPast script beyond the linked reader's two expansion limits."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from . import (evidence, flat_batch, gslt, model_counted, model_encoding_worker, model_flat, model_past as past,
               model_past_pair, model_past_worker as worker, model_sends, model_transcript_worker, model_window)
from .test_activation_race import RUN, URI
from .test_gslt import emitted
from .test_model_past import PAUSES, PastFixture
from .test_model_release_race import compact_size
from .test_model_sends import Snapshots
from .test_trial_check import receipt, row


def linked(value):
    """Independent linked oracle for the finite schedule. Never handle arbitrary numbers here."""
    if not isinstance(value, list):
        return value
    match value:
        case ["Number", n] if type(n) is int and 0 <= n <= 300:
            number = ["Zero"]
            for _ in range(n):
                number = ["Next", number]
            return number
        case ["Context", store, question, rows]:
            history = ["Nil"]
            for entry in reversed(rows):
                history = ["Add", linked(entry), history]
            return ["Context", store, question, history]
        case _:
            return [linked(x) for x in value]


def observation(trace, i):
    reply = deepcopy(receipt(trace, i))
    del reply["height"]
    return dict(receipt=reply, read=row(trace, i)["deploy"], run=RUN, client=worker.A, records=[])


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = past.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.host = PastFixture(cls.fixture)
        cls.host.run("ModelPast")
        cls.pages = {i: receipt(cls.host.trace, pause)["details"] for i, pause in enumerate(PAUSES, 1)}

    def test_emitted_rules_preserve_the_frozen_tail_across_the_counter_boundary(self):
        arms = self.host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduction(rule, n, rows):
            history = ["Nil"]
            for row in reversed(rows):
                history = ["Add", linked(row), history]
            env = {"?n": linked(["Number", n]), "?k": linked(["Number", n + 1]),
                   "?m": ["Think"], "?e": "query-send", "?h": history, "?c": "open_tasks",
                   "?o": ["Ids", ["A", "C"]], "?t": "fixture"}
            before = gslt.substitute(rule["before"], env)
            signal = gslt.substitute(rule["input"], env)
            return before, signal, model_flat.pack(gslt.reduce(rule["actor"], before, signal))

        for cursor, _ in self.pages.values():
            rows = [["Did", "open_tasks", ["Ids", ["A", "C"]]], ["User", "query-send"], cursor]
            for offset in range(3):
                tail = rows[offset:]
                full = past.expand(["Past", tail], self.pages)[1]
                for n in (1, 256, 266):
                    for rule, arm in zip(gslt.RULES, arms, strict=True):
                        before, signal, expected = reduction(rule, n, tail)
                        result = emitted(arm.strip(), rule["actor"], model_flat.pack(before), model_flat.pack(signal))
                        self.assertEqual(result, expected)
                        self.assertEqual(past.expand(result, self.pages), reduction(rule, n, full)[2])

    def test_both_original_encodings_at_all_nine_starts(self):
        for first in (100, 950, 1100):
            host = PastFixture(self.fixture, first)
            host.run("ModelPast")
            pages = {}
            for batch in range(2, 101):
                reply = receipt(host.trace, batch)
                if reply["kind"] == "Pause":
                    past.restore_pause(reply, host.deploy_id(batch), pages)
                if reply["kind"] != "ModelStarted":
                    continue
                before = observation(host.trace, batch - 1)
                won = observation(host.trace, batch)
                after = observation(host.trace, batch + 1)
                original = model_flat.live_start(past.expand(before, pages))
                flat = worker.live_start(before, pages, capacity=65536)
                command = next(flat)
                self.assertEqual(command, next(original))
                self.assertEqual(worker.command_term(RUN, URI, command), model_counted.command_term(RUN, URI, command))
                winners = (won["read"], won["receipt"], after)
                expected = original.send((won["read"], past.expand(won["receipt"], pages), past.expand(after, pages)))
                self.assertEqual(flat.send(winners), expected)
                original.close()
                flat.close()

    def test_missing_checkpoint_or_changed_claim_cannot_release_a_request(self):
        before, won, after = [observation(self.host.trace, i) for i in (91, 92, 93)]
        for pos in range(1, 8):
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, "missing Past page"):
                next(worker.live_start(before, {i: v for i, v in self.pages.items() if i != pos}, capacity=65536))
        for index, path, value in (
            (0, ("receipt", "details", 2, 2, 1, 1), True),
            (0, ("receipt", "details", 2, 2, 1, 1), 2**63 - 1),
            (0, ("receipt", "details", 2, 2, 2, 3, 1), self.pages[6][0]),
            (0, ("receipt", "details", 2, 0, 2), ["clientA", "spent", 1820]),
            (1, ("receipt", "state", 0, 2, 1, 1), 22),
            (1, ("receipt", "state", 0, 3, 1, -1, 3), "changed"),
            (1, ("read",), "x" * 193),
            (2, ("receipt", "details", 2, 0, 2, 1), "different"),
            (2, ("receipt", "details", 2, 1), "other-repair"),
            (2, ("receipt", "details", 2, 2, 2, 3, 1), self.pages[8][0]),
        ):
            data = deepcopy([before, won, after])
            item = data[index]
            for field in path[:-1]:
                item = item[field]
            item[path[-1]] = value
            with self.subTest(index=index, path=path, value=value), self.assertRaises(ValueError):
                live = worker.live_start(data[0], self.pages, capacity=65536)
                next(live)
                live.send((data[1]["read"], data[1]["receipt"], data[2]))

    def test_budget_before_a_grant_and_the_longest_permitted_winner(self):
        before, won, after = [observation(self.host.trace, i) for i in (91, 92, 93)]
        writer = "f" * 192
        at = worker.CUTOFF - 1
        fields, _, (_, (_, n), context) = before["receipt"]["details"][2]
        assignment = [*fields[:2], [worker.A, writer, at]]
        wait = ["AwaitAnswer", ["Number", n], past.expand(context, self.pages)]
        expected = model_encoding_worker.reconstruct(RUN, linked(wait), assignment, fields[3])
        limit = len(expected["payload"])
        with self.assertRaisesRegex(ValueError, "exceeds reader capacity"):
            next(worker.live_start(before, self.pages, capacity=limit - 1))
        session = worker.live_start(before, self.pages, capacity=limit)
        next(session)
        won["receipt"]["details"][0] = writer
        won["receipt"]["details"][-1] = at
        won["receipt"]["state"][2][4] = assignment[2]
        after["receipt"]["details"][1] = at
        after["receipt"]["details"][2][0][2] = assignment[2]
        self.assertEqual(session.send((writer, won["receipt"], after)), expected)
        session.close()
        with self.assertRaisesRegex(ValueError, "exceeds reader capacity"):
            worker.wire(["Number", 2**63 - 1], (",", ":"), limit)

    def test_settlement_cannot_change_the_prompt_through_a_cached_page(self):
        before, won, after = [observation(self.host.trace, i) for i in (91, 92, 93)]
        pages = deepcopy(self.pages)
        session = worker.live_start(before, pages, capacity=65536)
        next(session)
        pages[3][1][1][2][-1] = "other"
        pages.clear()
        request = session.send((won["read"], won["receipt"], after))
        fields, _, wait = past.expand(after["receipt"], self.pages)["details"][2]
        self.assertEqual(request, model_encoding_worker.reconstruct(RUN, linked(wait), fields[:3], fields[3]))
        wrong = model_transcript_worker.response(self.host.deploy_id(17))
        with self.assertRaises(ValueError):
            session.send((200, json.dumps(wrong).encode()))

    def peek_at(self, state, role, signal, ref, height):
        self.assertEqual(role, "runner")
        self.assertIn(signal[0], ("ModelHistory", "PastPair", "PastPage"))
        worker.command_term(RUN, URI, signal)
        controller = model_past_pair.MODEL if signal[0] == "PastPair" else past.MODEL
        kind, after, effect, details = controller.transition(
            state, role, signal, ref, run=RUN, height=height, preferred=worker.A)
        self.assertEqual((kind, after), (signal[0], state))
        return model_flat.pack(dict(run=RUN, kind=kind, height=height, effect=effect, details=details))

    def check_cold_note(self, state, batch, turn, grants, *, target=None):
        # Fork at this Pause. No additional commands in the live schedule.
        sizes, commands_seen = [], []

        def peek(commands):
            (role, signal), = commands
            commands_seen.append(signal)
            ref = self.host.deploy_id(2000 + len(sizes))
            height = 1100 + 8 * (batch + len(sizes))
            reply = self.peek_at(state, role, signal, ref, height)
            sizes.append(compact_size(reply))
            return [(reply, ref)]

        if turn == 125 and not target:
            proof, pages = past.cold_read(RUN, peek, [])
            self.assertEqual(list(pages), list(range(124, 0, -1)))
            self.assertEqual((len(sizes), sum(sizes)), (125, 211349))
        elif turn == 126 and not target:
            # Question 258 exceeds the unchanged linked historical reader.
            with self.assertRaisesRegex(ValueError, "unsupported flat number"):
                past.cold_read(RUN, peek, [])
            self.assertEqual((len(sizes), sum(sizes)), (126, 213029))

        def recover(joined):
            sizes.clear()
            commands_seen.clear()
            with patch.object(model_counted, "original", side_effect=AssertionError("expanded a flat receipt")):
                pair = worker.cold_notes(RUN, peek, [], capacity=1_000_000, target=target, joined=joined)
            queries = [["PastPair", target or []]] if joined else [
                ["ModelHistory", target or []], ["ModelHistory", [turn, *grants[turn - 1]["key"]]]]
            self.assertEqual(commands_seen[:len(queries)], queries)
            self.assertEqual([cursor[1] for kind, cursor in commands_seen[len(queries):] if kind == "PastPage"],
                             list(range(turn - 1, 0, -1)))
            self.assertEqual(len(sizes), turn + int(not joined))
            # Compact receipts only, including the position and both IDs
            # in the later lookup. No pricing inference from these sizes.
            separate_bytes, joined_bytes = {
                (125, 126): (215021, 215214),
                (126, 127): (216689, 216886),
                (130, 131): (223381, 223578),
                (126, 131): (216982, 217179),
            }[turn, state[4][0]]
            self.assertEqual(sum(sizes), joined_bytes if joined else separate_bytes)
            return pair

        separate = recover(False)
        self.assertEqual(recover(True), separate)
        for i, actual in zip((turn, turn - 1), separate, strict=True):
            self.assertEqual(actual, grants[i])
            self.assertIsNone(actual["provider"])
            self.assertFalse({"command", "proposal", "relay"} & actual.keys())
        if turn == 125 and not target:
            self.assertEqual(separate[0], flat_batch.encode(proof, counters=False))
        return separate

    def check_resumption(self, earlier, later, target, expected):
        """Fork after Pause 126, then give a replacement only a pin and surviving verified reads."""
        self.assertEqual((earlier[4][0], later[4][0]), (127, 131))

        def walk(state, joined, start, page, stop, saved, pin):
            seen, sizes, heights = [], [], []

            def peek(commands):
                (role, signal), = commands
                if signal[0] == "PastPage":
                    if signal[1][1] == stop:
                        raise InterruptedError
                    seen.append(signal[1][1])
                writer = self.host.deploy_id(start + len(sizes))
                reply = self.peek_at(state, role, signal, writer, 20000 + start + len(sizes))
                sizes.append(compact_size(reply))
                return [(reply, writer)]

            def read():
                return worker.cold_notes(RUN, peek, heights, capacity=1_000_000,
                                         target=pin, joined=joined, walk=saved)

            if stop:
                with self.assertRaises(InterruptedError):
                    read()
            else:
                self.assertEqual(read(), expected)
            self.assertEqual(seen, list(range(page, stop, -1)))
            self.assertEqual(len(heights), len(sizes))
            self.assertEqual(len(sizes), len(seen) + 2 - int(joined))
            return sum(sizes)

        for joined in (False, True):
            saved = {}
            first = walk(earlier, joined, 2000, 125, 63, saved, [])
            self.assertEqual(saved["target"], target)
            self.assertEqual(len(saved["pages"]), 62)
            self.assertEqual(saved["pages"][-1][1]["details"][1][1][-1], later[-1][63][0])
            self.assertFalse({"command", "request_body", "proposal", "relay", "provider"} & saved.keys())
            # A round trip loses all object sharing with the interrupted worker.
            restored = json.loads(json.dumps(saved))
            resumed = walk(later, joined, 2200, 63, 0, restored, target)
            empty = walk(later, joined, 2200, 125, 0, {}, target)
            self.assertEqual(len(restored["pages"]), 125)
            self.assertEqual((first, resumed, empty, compact_size(saved)),
                             (110887, 113526, 217179, 123222) if joined else (110692, 113329, 216982, 122918))
            # The same installation permits both routes. Stop a second time,
            # keeping 32 more pages and losing the in-memory reader again.
            walk(later, not joined, 2200, 63, 31, saved, target)
            self.assertEqual((len(saved["pages"]), saved["head"]), (94, 131))
            walk(later, joined, 2300, 31, 0, json.loads(json.dumps(saved)), target)

    def check_every_pair(self, state, pages):
        """Start at the last head. Only the preceding key can select the next pair."""
        sequence = 3000

        def peek(commands):
            nonlocal sequence
            (role, signal), = commands
            sequence += 1
            writer = self.host.deploy_id(sequence)
            return [(self.peek_at(state, role, signal, writer, 20000 + sequence), writer)]

        pin, overlap, controls = [], None, 0
        for position in range(131, 3, -1):
            pair = worker.cold_notes(RUN, peek, [], capacity=1_000_000, target=pin)
            self.assertEqual(pair, worker.cold_notes(RUN, peek, [], capacity=1_000_000, target=pin, joined=True))
            if overlap:
                self.assertEqual(overlap, pair[0])
            self.assertEqual(pair[0]["position"], position)
            pin, overlap = pair[0]["earlier"], pair[1]
            # Only this independent control gets the warm cache.
            for proof in pair:
                target = [proof["position"], *proof["key"]]
                (reply, ref), = peek([("runner", ["ModelHistory", target])])
                del reply["height"]
                archived = past.expand(reply, pages)
                _, fields, _, context, offer, _, _ = archived["details"][1][4][1]
                wait = linked(["AwaitAnswer", offer[4], context])
                expected = model_encoding_worker.reconstruct(RUN, wait, fields[:3], fields[3])
                self.assertEqual(proof["request_body"], expected["payload"].hex())
                if proof["number"] <= model_counted.MAX_EXPANSION:
                    control = model_flat.recover(receipt=archived, read=ref, run=RUN, target=target)
                    self.assertEqual(proof, flat_batch.encode(control, counters=False))
                    controls += 1
        self.assertEqual((pin[0], controls), (3, 247))

    def extended_turns(self, host):
        """Fork after the eight original turns. Both layouts must reproduce every request."""
        state = host.state
        pages = {i: receipt(host.trace, pause)["details"] for i, pause in enumerate(PAUSES, 1)}
        batch = 100
        observed, grants = {}, {}

        def issue(actor, signal, expected):
            nonlocal state, batch
            batch += 1
            writer = host.deploy_id(batch)
            term = worker.command_term(RUN, URI, signal)
            payload, _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
            self.assertEqual(payload, [RUN, signal])
            kind, state, effect, details = host.model.transition(
                state, actor, linked(signal), writer, run=RUN, height=1100 + 8 * (batch - 1), preferred=worker.A)
            self.assertEqual(kind, expected)
            result = dict(run=RUN, kind=kind, effect=effect, details=details)
            if kind not in ("QueryAttempt", "PastPage"):
                result["state"] = state[:3]
            return writer, model_flat.pack(result)

        def read():
            read, view = issue(worker.A, ["QueryAttempt"], "QueryAttempt")
            return dict(receipt=view, read=read, run=RUN, client=worker.A, records=[])

        for turn in range(9, 131):
            n = 2 * turn + 6
            event, _ = issue("agent", ["Event", ["Number", n], state[1][1], "query-send"], "Hear")
            step, _ = issue("agent", ["Step"], "Ask")
            before = read()
            if turn == 125:
                # Lose every cached Pause. The replacement has only the
                # current open question, before any charge to this input.
                pages = {}
                marker = before["receipt"]["details"][2][2][2][3][-1]

                def fetch(signal):
                    ref, reply = issue("runner", signal, "PastPage")
                    return reply, ref

                checkpoint = state
                pages = past.load_pages(RUN, marker, before["read"], fetch)
                self.assertEqual(list(pages), list(range(124, 0, -1)))
                self.assertEqual(state, checkpoint)
            if turn in (125, 127):
                with self.assertRaisesRegex(ValueError, "winning counter" if turn == 125 else "audit this much"):
                    next(model_flat.live_start(past.expand(before, pages)))
                with self.assertRaisesRegex(ValueError, "exceeds reader capacity"):
                    next(worker.live_start(before, pages, capacity=65536))
                self.assertEqual(state[2][4], [])
            live = worker.live_start(before, pages, capacity=1_000_000)
            start, won = issue(worker.A, next(live), "ModelStarted")
            after = read()
            request = live.send((start, won, after))
            self.assertEqual(request["request_id"], step)
            self.assertEqual(request["attempt"], n + 1)
            fields, _, wait = past.expand(after["receipt"], pages)["details"][2]
            self.assertEqual(request, model_encoding_worker.reconstruct(RUN, linked(wait), fields[:3], fields[3]))
            if turn in (124, 125, 126, 127, 130):
                observed[turn] = n, len(wait[2][3]), len(request["payload"])
            body = json.dumps(model_transcript_worker.response(start)).encode()
            answer = live.send((200, body))
            live.close()
            note, noted = issue(worker.A, answer, "Note")
            offer = noted["state"][2][1]
            self.assertEqual((offer[2], offer[7]), (event, ["Ids", ["A", "C"]]))
            send, _ = issue("helper", ["Start", offer], "Started")
            if turn >= 123:
                priority, through, (client, winner, started), recipe = fields
                sent = 1100 + 8 * (batch - 1)
                grants[turn] = dict(key=[step, winner], note=note, writer=note, position=turn + 1,
                                    client=client, priority=priority, through=through, started=started, at=sent - 8,
                                    delivery=["helper", send, sent], recipe=recipe, event=event, number=n,
                                    request_body=request["payload"].hex(), client_response=dict(status=200, body=body.hex()),
                                    repair=offer[5], base=after["receipt"]["details"][2][1], context=wait[2],
                                    value=offer[7], prediction=[], spent=1, cap=2, prior=[], status="Answered", provider=None)
                if turn > 123:
                    previous = grants[turn - 1]["key"]
                    grants[turn].update(previous=previous, earlier=[turn, *previous])
            held, _ = issue("owner", ["Unknown", offer, send], "Held")
            issue("owner", ["Confirm", held, [["Accepted", RUN, offer, send]]], "Recorded")
            _, prompt = issue("agent", ["Step"], "Ask")
            self.assertEqual(prompt["effect"][1], ["Number", n + 1])
            writer, pause = issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")
            past.restore_pause(pause, writer, pages)
            yield turn, state, batch, grants, pages
        self.assertEqual((len(pages), state[4][0], batch), (130, 131, 1442 + 124))
        self.assertEqual(observed, {
            124: (254, 504, 344571), 125: (256, 508, 348834), 126: (258, 512, 353129),
            127: (260, 516, 357440), 130: (266, 528, 370533),
        })

    def test_through_turn_130_with_the_same_gslt_and_exact_legacy_requests(self):
        for turn, state, batch, grants, pages in self.extended_turns(self.host):
            if turn in (125, 126, 130):
                recovered = self.check_cold_note(state, batch, turn, grants)
                if turn == 126:
                    original, earlier = recovered, state
                if turn == 130:
                    target = [127, *grants[126]["key"]]
                    self.assertEqual(self.check_cold_note(state, batch, 126, grants, target=target), original)
                    self.check_resumption(earlier, state, target, original)
        self.check_every_pair(state, pages)

    def test_one_live_send_through_turn_130_and_all_claims_from_the_last_head(self):
        host = Snapshots(model_sends.fixture(RUN, evidence.KEYS), model_sends.MODEL)
        host.run("ModelSends")
        # Compare each historical lookup with a read on the corresponding
        # earlier snapshot. Position 1 was NoReply with no delivery grant.
        heads = [host.states[i] for i in (7, *PAUSES)]
        for turn, state, _, _, _ in self.extended_turns(host):
            self.assertEqual((len(state[4][2]), len(state[5]["sends"])), (2, turn))
            heads.append(state)
        self.assertEqual(len(heads), 131)
        self.assertEqual(compact_size(model_flat.pack(state[4])), 1880)
        self.assertEqual(sum(map(compact_size, state[5]["sends"].values())), 58503)

        def read(snapshot, target, batch):
            kind, same, effect, details = host.model.transition(
                snapshot, "runner", ["ModelHistory", target], host.deploy_id(batch),
                run=RUN, height=30000 + batch, preferred=worker.A)
            self.assertEqual((kind, same, effect), ("ModelHistory", snapshot, ["Quiet"]))
            return details[1][3:]

        for pos, snapshot in enumerate(heads, 1):
            expected = read(snapshot, [], 2000 + pos)
            self.assertEqual(bool(expected[1][2]), pos > 1)
            self.assertEqual(read(heads[-1], [pos, *snapshot[4][1]], 3000 + pos), expected)
