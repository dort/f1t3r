"""Recover both client reports after delivery, rollback and another repaired Note."""
import base64
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, gslt, helpers, model_body, model_clients, model_history,
               model_history_worker as worker, model_transcript_worker as live)
from .test_model_body import BodyScenario
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


def size(value):
    """Bytes of the compact JSON projection, not a phlo or block-size estimate."""
    return len(json.dumps(value, separators=(",", ":")).encode())


class HistoryScenario(BodyScenario):
    def history(self, state, target, height):
        before = deepcopy(state)
        command = ["ModelHistory", target]
        term = gslt.Call(command).term(self.run_id, URI)
        read = f"history-{height}"
        same, result = Queue(self).submit(state, "runner", command, read, term, height, None)
        self.assertEqual(same, before)
        receipt = activation_race.agreed(result, model_clients.KEYS["runner"], term, self.run_id)
        return dict(receipt=receipt, run=self.run_id, read=read, target=target)

    def two(self, first=A, second=B, compact=True):
        _, old_answer, state, (old_row,) = self.completed(first, compact)
        checkpoints = {104: state}
        entries = deepcopy(state[5])
        for i, row in enumerate(self.rows[104:178], 105):
            kind, state, *_ = self.issue(state, self.actors[row["signer"]], row["signal"], row["deploy"], i * 10)
            self.assertEqual(kind, row["receipt"]["kind"], i)
            self.assertEqual(state[5], entries)
            if i in (110, 134, 143):
                checkpoints[i] = state
        asked = self.new_question(self.publish(state, 1790), "Augment")
        claimed, answer, _ = self.next_answer(asked, second)
        self.refused(claimed, second, [*answer[:-1], old_answer[-1]], 1833)
        kind, after, *_ = self.issue(claimed, second, answer, "next-note", 1834)
        self.assertEqual(kind, "Note")
        self.refused(after, second, answer, 1835)
        self.refused(after, first, old_answer, 1835)
        self.assertEqual(self.handler.served, 1)
        row, = helpers.read(self.log)
        checkpoints.update({1831: claimed, 1834: after})
        return checkpoints, (old_row, row)

    def test_follow_the_head_without_any_ids_journals_or_provider_records(self):
        for first, second, compact in product((A, B), (A, B), (False, True)):
            states, rows = self.two(first, second, compact)
            current = states[1834]
            latest = fresh(self.history(current, [], 1836), worker.__name__)
            older = fresh(self.history(current, latest["previous"], 1837), worker.__name__)
            self.assertEqual((latest["key"], latest["previous"]), (["step", "next-start"], older["key"]))
            self.assertEqual((older["key"], older["previous"]), ([STEP, START], []))
            self.assertEqual((older["note"], latest["note"]), (NOTE, "next-note"))
            self.assertEqual((older["client"], latest["client"]), (first, second))
            self.assertEqual((older["repair"], latest["repair"]), (states[104][1][1], "adoption"))
            self.assertEqual((older["delivery"], latest["delivery"]), (["helper", "local-110", 1100], []))
            self.assertEqual((older["value"], older["prediction"]), (["Ids", ["A", "C"]], []))
            self.assertEqual((latest["value"], latest["prediction"]),
                             (["Ids", ["A", "D"]], ["Ids", ["A", "C", "D"]]))
            for proof, row in zip((older, latest), rows):
                self.assertIsNone(proof["provider"])
                self.assertFalse({"offer", "command", "wait"} & proof.keys())
                self.assertEqual(bytes.fromhex(proof["request_body"]), base64.b64decode(row["body"]))
                self.assertEqual(proof["client_response"],
                                 dict(status=200, body=base64.b64decode(row["response_body"]).hex()))

    def test_named_read_across_the_move_and_a_later_delivery(self):
        states, _ = self.two()
        claimed, after = states[1831], states[1834]
        target = [STEP, START]
        earlier = self.history(claimed, target, 1833)
        saved = worker.recover(**earlier)
        self.assertEqual(worker.recover(**self.history(after, target, 1836)), saved)
        self.assertEqual(self.read(after, STEP, 1837, [])["receipt"]["details"][1], [])
        self.refused(after, "helper", ["Start", states[104][2][1]], 1838)
        command = ["Start", after[2][1]]
        kind, delivered, *_ = self.issue(after, "helper", command, "next-delivery", 1839)
        self.assertEqual(kind, "Started")
        self.refused(delivered, "helper", command, 1840)
        self.assertEqual(delivered[5], after[5])
        self.assertEqual(worker.recover(**self.history(delivered, target, 1841)), saved)
        current = worker.recover(**self.history(delivered, ["step", "next-start"], 1842))
        self.assertEqual(current["delivery"], ["helper", "next-delivery", 1839])
        self.assertEqual(current["previous"], target)
        self.assertEqual(worker.recover(**earlier), saved)
        self.assertEqual(self.handler.served, 1)

    def third(self, state):
        # Exercise a second displacement. Use a scripted third report with
        # no provider exchange. The client names the same repair.
        def advance(who, signal, writer, expected):
            nonlocal state, height
            height += 1
            kind, state, *_ = self.issue(state, who, signal, writer, height)
            self.assertEqual(kind, expected)

        height = 1838
        offer = state[2][1]
        advance("helper", ["Start", offer], "next-delivery", "Started")
        delivered = state
        advance("owner", ["Unknown", offer, "next-delivery"], "hold", "Held")
        accepted = ["Accepted", self.run_id, offer, "next-delivery"]
        advance("owner", ["Confirm", "hold", [accepted]], "confirm", "Recorded")
        advance("agent", ["Step"], "pause-step", "Ask")
        advance("helper", ["Answer", state[0][4][1], ["Rests"]], "rest", "Pause")
        advance("agent", ["Event", state[0][2][1], "adoption", "query-send"], "third-input", "Hear")
        advance("agent", ["Step"], "third-step", "Ask")
        refs = [state[0][4][1], "third-input", "third-step", "adoption"]
        advance(A, ["StartModel", *refs], "third-start", "ModelStarted")
        advance(A, ["AnswerModel", *refs, "third-start", ["Wants", "open_tasks"],
                    model_body.reports("third-start")[0]], "third-note", "Note")
        return delivered, state

    def test_missing_and_exchanged_records_supply_neither_history_nor_a_grant(self):
        states, _ = self.two()
        current = states[1834]
        self.assertEqual(self.history(self.asked, [], 1011)["receipt"]["details"][1], [])
        for target in ([STEP, "next-start"], ["step", START], ["missing", START], [STEP], "step"):
            payload = self.history(current, target, 1840)
            self.assertEqual(payload["receipt"]["details"], ["history-1840", []])
            with self.assertRaisesRegex(ValueError, "missing history"):
                worker.recover(**payload)
        for who in model_clients.KEYS.keys() - {"runner"}:
            self.refused(current, who, ["ModelHistory", []], 1841)
        old = self.history(current, [STEP, START], 1842)
        new = self.history(current, [], 1843)
        for payload in (old, new):
            with self.assertRaises(ValueError):
                next(live.live_start(dict(receipt=payload["receipt"], run=self.run_id,
                                          read=payload["read"], records=[], client=A)))
        for field in (0, 1, 3):  # An empty delivery slot is valid on its own.
            changed = deepcopy(old)
            changed["receipt"]["details"][1][3][field] = new["receipt"]["details"][1][3][field]
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        for key in (["step", "next-start"], [STEP, STEP], ["", START], "wrong"):
            changed = deepcopy(new)
            changed["receipt"]["details"][1][2] = key
            with self.assertRaises(ValueError):
                worker.recover(**changed)
        # Change both target fields together but leave the record in place.
        changed = deepcopy(old)
        changed["target"] = changed["receipt"]["details"][1][1] = [STEP, "next-start"]
        with self.assertRaisesRegex(ValueError, "different Step or Start"):
            worker.recover(**changed)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check both history links")
    def test_mm2_matches_the_pair_only_with_both_starts(self):
        cases = []
        for first, second in product((A, B), repeat=2):
            states, _ = self.two(first, second)
            latest = worker.recover(**self.history(states[1834], [], 1836))
            older = worker.recover(**self.history(states[1834], latest["previous"], 1837))
            facts = [("Latest", *latest["key"], *latest["previous"]), ("Lookup", *older["key"])]
            for proof in (latest, older):
                body = json.loads(bytes.fromhex(proof["client_response"]["body"]))
                facts.extend([("Note", *proof["key"], proof["note"]),
                              ("Body", proof["note"], body["id"].removeprefix("fixture."))])
            cases.append((facts, ("History", older["note"], latest["note"])))
            cases.extend(broken_relay_evidence(facts))
            swapped = facts.copy()
            for index, other in ((3, 5), (5, 3)):
                swapped[index] = (*facts[index][:2], facts[other][2])
            cases.append((swapped, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_history.mm2", cases)
        self.assertEqual(counts, dict(History=4, withheld=92))


class Histories(HistoryScenario, unittest.TestCase):
    controller = model_history

    def test_bytes_written_at_note_and_delivery_and_a_second_displacement(self):
        states, _ = self.two()
        delivered, third = self.third(states[1834])
        self.assertEqual(states[104][5], [[], {}])
        target = []
        for i, writer in enumerate(("third-note", "next-note", NOTE)):
            history = worker.recover(**self.history(third, target, 1850 + i))
            self.assertEqual((history["note"], history["provider"]), (writer, None))
            target = history["previous"]
        self.assertEqual(target, [])
        self.assertEqual(third[5][1][STEP], delivered[5][1][STEP])
        self.assertEqual(third[5][1]["step"], [[STEP, START], delivered[4]])
        # Note replaces both stores. Delivery takes and replaces archive alone.
        self.assertEqual([(size(s[4]), size(s[5])) for s in (states[104], states[1834])],
                         [(2117, 7), (3271, 2189)])
        self.assertEqual([size(s[4]) for s in (states[110], delivered)], [2142, 3300])
        self.assertEqual((size(third[4]), size(third[5])), (3755, 5521))

    def test_the_two_store_writes_and_the_joined_read(self):
        for preference in ("Either", A, B):
            source = model_history.install(self.run_id, model_clients.KEYS, preferred=preference)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("for (@saved <<- archive & @past <<- priorNotes)", source)
            self.assertIn("for (@saved <- archive; @past <- priorNotes)", source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for send in ("priorNotes!(past)", "archive!(current)", "out!([height, target, previous, entry.nth(1)])"):
                with self.assertRaisesRegex(ValueError, "silent arm"):
                    check_replies.check(source.replace(send, "Nil", 1))
