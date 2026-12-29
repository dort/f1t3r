"""One index snapshot plus an immutable Note, including a concurrent append."""
from copy import deepcopy
from itertools import permutations, product
import json
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, gslt, helpers, model_body, model_clients, model_history_worker as worker,
               model_index)
from .test_model_history import HistoryScenario, size
from .test_model_return import NOTE, PENDING, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


class Indexed(HistoryScenario, unittest.TestCase):
    controller = model_index

    def test_missing_receipt_is_distinct_from_an_explicit_empty_lookup(self):
        states, _ = self.two()
        for target in ([], [STEP, START], [STEP, "unknown"]):
            signal = ["ModelHistory", target]
            term = gslt.Call(signal).term(self.run_id, URI)
            _, reply = Queue(self).submit(states[1834], "runner", signal, "read", term, 1835, None)

            def check(result):
                return worker.indexed_receipt(result, self.run_id, URI, "read", target)

            receipt = check(reply)
            if target == [STEP, "unknown"]:
                self.assertEqual(receipt["details"], ["read", []])
            else:
                self.assertTrue(worker.recover(receipt, self.run_id, "read", target)["key"])
            empty = deepcopy(reply)
            for view in empty["views"].values():
                view["receipts"] = []
            with self.assertRaisesRegex(ValueError, "read at finalized block .*missing private Note"):
                check(empty)
            for change, error in ((dict(state=PENDING), PENDING), (dict(signer="other"), "signed term"),
                                  (dict(block="other"), "disagrees"), (dict(receipts=[receipt]), "disagrees|exactly one")):
                broken = deepcopy(empty)
                broken["views"]["validator1"].update(change)
                with self.assertRaisesRegex(ValueError, error):
                    check(broken)
            del empty["views"]["observer"]["receipts"]
            with self.assertRaisesRegex(ValueError, "missing receipt observations"):
                check(empty)

    def test_three_workers_without_files_or_initial_ids(self):
        states, _ = self.two()
        before = helpers.read(self.log)
        delivered, third = self.third(states[1834])
        self.assertEqual((self.handler.served, helpers.read(self.log)), (1, before))
        target = []
        for i, (note, delivery, request, response) in enumerate((
            ("third-note", [], 4296, 191),
            ("next-note", ["helper", "next-delivery", 1839], 3697, 190),
            (NOTE, ["helper", "local-110", 1100], 2239, 174),
        )):
            proof = fresh(self.history(third, target, 1850 + i), worker.__name__)
            self.assertEqual((proof["note"], proof["delivery"]), (note, delivery))
            self.assertEqual(len(bytes.fromhex(proof["request_body"])), request)
            self.assertEqual(len(bytes.fromhex(proof["client_response"]["body"])), response)
            self.assertIsNone(proof["provider"])
            self.assertFalse({"offer", "command", "wait"} & proof.keys())
            target = proof["previous"]
        self.assertEqual(target, [])
        for step, start in third[5]:
            # The private entry survives. The Step-only transcript still
            # exposes just the current entry.
            if step != "third-step":
                self.assertIs(third[5][step, start], delivered[5][step, start])
                self.assertEqual(self.read(third, step, 1853, [])["receipt"]["details"][1], [])
            for _, other in third[5]:
                if start != other:
                    self.assertEqual(self.history(third, [step, other], 1854)["receipt"]["details"][1], [])

    def test_old_pair_and_delayed_head_during_competing_second_notes(self):
        states, _ = self.two()
        granted = states[1831]
        refs = [granted[0][4][1], "event", "step", "adoption", "next-start"]
        previous = [STEP, START]
        latest = ["step", "next-start"]
        saved = worker.recover(**self.history(granted, previous, 1833))
        for target, order in product(([], previous, latest), permutations((0, 1, "peek"))):
            state = granted
            winner = next(item for item in order if item != "peek")
            for item in order:
                if item == "peek":
                    delayed = self.history(state, target, 1834)
                    continue
                cmd = ["AnswerModel", *refs, ["Wants", "open_tasks"], model_body.reports("next-start")[item]]
                kind, state, *_ = self.issue(state, B, cmd, f"note-{item}", 1834)
                self.assertEqual(kind, "Note" if item == winner else "Ignored")
            self.assertEqual(len(state[5]), 2)
            self.assertIs(state[5][STEP, START], granted[5][STEP, START])
            self.assertEqual(worker.recover(**self.history(state, previous, 1835)), saved)
            current = worker.recover(**self.history(state, [], 1836))
            self.assertEqual((current["key"], current["previous"]), (latest, previous))
            self.assertEqual(current["note"], f"note-{winner}")
            self.assertEqual(state[5][tuple(latest)][2], model_body.reports("next-start")[winner])
            # A reader delayed after the index peek uses that same snapshot
            # when it finally reads the private Note, even after both writers.
            snapshot = granted[4] if order[0] == "peek" else state[4]
            found = model_index.lookup(snapshot, state[5], target)
            view = [1834, target, *found] if found else []
            self.assertEqual(delayed["receipt"]["details"][1], view)
            if order[0] == "peek" and target == latest:
                self.assertEqual(view, [])
            else:
                old = target == previous or order[0] == "peek"
                self.assertEqual(worker.recover(**delayed), saved if old else current)

    def test_payload_of_the_index_and_new_entries_only(self):
        for compact in (True, False):
            states, _ = self.two(compact=compact)
            states[1839], states[1847] = self.third(states[1834])
            sizes = []
            old = {}
            for height in (104, 110, 1834, 1839, 1847):
                index, entries = states[height][4:]
                for pair in old:
                    self.assertIs(entries[pair], old[pair])
                added = entries.keys() - old.keys()
                cost = sum(size(entries[pair]) for pair in added)
                contexts = sum(size(entries[pair][1][3]) for pair in added)
                sizes.append((size(index), cost, contexts))
                old = entries
            self.assertEqual(sizes, [(58, 2105 if compact else 2135, 1497), (83, 0, 0),
                                     (104, 3287, 2550), (133, 0, 0), (172, 3761, 2995)])

    def test_the_dynamic_address_has_one_writer_and_only_peeks(self):
        for preference in ("Either", A, B):
            source = model_index.install(self.run_id, model_clients.KEYS, preferred=preference)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            write = '@[*notes, pair]!([index.nth(0), record, body])'
            for old, new in ((write + " |", ""), (write, write + " | " + write),
                             ("archive!([[], {}])", 'archive!([[], {"x": ["y", []]}])'),
                             ("set(pair.nth(0), [pair.nth(1), []])", "set(pair.nth(1), [pair.nth(0), []])"),
                             ("peekNote!(pair, delivery, *out)", "peekNote!(target, delivery, *out)"),
                             ("@entry <<- @[*notes, pair]", "@entry <- @[*notes, pair]"),
                             ("@entry <<- @[*notes, pair]", "@entry <<- @[*notes, target]"),
                             ("peekNote!(pair, delivery, *out)", "Nil"),
                             ("else { out!([]) }\n                }\n                _ => out!([])",
                              "else { Nil }\n                }\n                _ => out!([])")):
                self.assertEqual(source.count(old), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(source.replace(old, new))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check the three Notes")
    def test_mm2_follows_both_index_links_and_the_explicit_end(self):
        cases = []
        for first, second in product((A, B), repeat=2):
            states, _ = self.two(first, second)
            _, third = self.third(states[1834])
            target, facts, writers = [], [], []
            for i, label in enumerate(("Head", "Link", "End")):
                proof = worker.recover(**self.history(third, target, 1850 + i))
                body = json.loads(bytes.fromhex(proof["client_response"]["body"]))
                facts.extend([(label, *proof["key"], *proof["previous"]),
                              ("Note", *proof["key"], proof["note"]),
                              ("Body", proof["note"], body["id"].removeprefix("fixture."))])
                writers.append(proof["note"])
                target = proof["previous"]
            self.assertEqual(target, [])
            cases.append((facts, ("History", *reversed(writers))))
            cases.extend(broken_relay_evidence(facts))
            for order in permutations((2, 5, 8)):
                if order != (2, 5, 8):
                    exchanged = facts.copy()
                    for pos, other in zip((2, 5, 8), order):
                        exchanged[pos] = (*facts[pos][:2], facts[other][2])
                    cases.append((exchanged, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_index.mm2", cases)
        self.assertEqual(counts, dict(History=4, withheld=156))
