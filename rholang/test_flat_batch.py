"""Check the flat GSLT arms and the same four seeded task branches as the native Note probe."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import batch_worker, direct_batch, evidence, flat_batch, flat_cost, gslt, gslt_probe, index_cost
from .flat_batch import encode
from .protocol import check_receipt
from .test_gslt import emitted


class FlatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base, cls.run_id = Path(tmp.name) / "paged", "0" * 32
        gslt_probe.drive(cls.base, "Replace", protocol="paged-batch")
        cls.source = flat_batch.install(cls.run_id, evidence.KEYS)
        cls.arms = cls.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

    def apply(self, actor, state, signal):
        matches = [result for arm in self.arms if (result := emitted(arm.strip(), actor, state, signal))]
        self.assertEqual(len(matches), 1)
        return matches[0]

    def test_all_six_rules_with_old_and_wrong_question_controls(self):
        self.assertEqual(len(self.arms), 6)
        state = gslt.initial()
        zero = ["Zero"]
        one = ["Next", zero]
        two = ["Next", one]
        current = encode(state)
        for actor, signal in (
            ("agent", ["Event", "orchard"]), ("agent", ["Step"]),
            ("helper", ["Answer", one, ["Wants", "remember"]]),
            ("helper", ["Answer", zero, ["Wants", "remember"]]),
            ("helper", ["Result", zero, "remember", "saved"]),
            ("agent", ["Step"]), ("helper", ["Answer", one, ["Says", "thinking"]]),
            ("agent", ["Step"]), ("helper", ["Answer", two, ["Rests"]]),
        ):
            if signal[0] in ("Answer", "Result"):
                self.assertEqual(self.apply(actor, current, signal), ["Ignored", current, ["Quiet"], []])
            reference = gslt.reduce(actor, state, signal)
            result = self.apply(actor, current, encode(signal))
            self.assertEqual(result, encode(reference))
            current, state = result[1], reference[1]
        self.assertEqual(current[2], ["At", 3])
        self.assertEqual(current[3][1], [["Rested"], ["Nagged", "thinking"], ["Did", "remember", "saved"],
                                         ["User", "orchard"]])

    def test_flat_installation_has_no_linked_history_or_unary_successors(self):
        self.assertNotRegex(self.source, r'"(Next|Add|Zero|Nil)"|countNext|PAGE_WIDTH|RUN_ID')
        self.assertIn('[["Did", "open_tasks", want]] ++ ask.nth(2).nth(2)', self.source)
        self.assertIn('history.nth(1).nth(2), [saved.nth(4), value]', self.source)
        self.assertEqual(self.source.count('["At", number + 1]'), 2)
        self.assertIn('["Next", vn]', direct_batch.install(self.run_id, evidence.KEYS))
        for malformed in (["Add", "entry", []], ["Next", []], ["Zero", 2], ["Nil", 0]):
            with self.assertRaises(ValueError):
                encode(malformed)

    def test_seeded_note_and_next_ask_with_complete_original_context(self):
        for turns, prior, old, lists, number in ((0, 19, 29, 16, 10), (1, 22, 32, 16, 12),
                                                  (10, 49, 59, 34, 30), (100, 319, 329, 214, 210)):
            result = flat_cost.measure(self.base, turns)
            self.assertEqual((result["original_depth"], result["list_only_depth"], result["flat_depth"]),
                             (old, lists, 11))
            self.assertEqual((result["prior_entries"], result["completed_entries"]), (prior, prior+1))
            term, command, note = flat_cost.note_fixture(self.base, turns, self.run_id, evidence.KEYS)
            seed = next(line for line in term.splitlines() if line.startswith("  cell!(["))
            facts, store, job, _, saved = json.loads("[" + seed[len("  cell!("):-3] + "]")
            self.assertEqual((len(facts[3][1]), facts[2], saved), (prior, ["At", number], []))
            self.assertEqual(job[:4], ["NextCall", *command[1:]])
            ids = ["Ids", ["A", "D"]]
            kind, after, effect, _ = self.apply("helper", facts, ["Result", number-1, "open_tasks", ids])
            check_receipt(note, dict(run=self.run_id, kind=kind, state=[after, store, job[4]],
                                     effect=effect, details=["local-150", ids, []]))
            self.assertEqual(after[3][1][1:], facts[3][1])
            first, last, step = flat_cost.following(self.base, turns, self.run_id, "note")
            history = after[3][1]
            self.assertEqual(first[2]["details"][1][-1], history[2:18])
            self.assertEqual(last[2]["details"][1][-1], history[2 + (prior-2)//16*16:])
            for role, signal, receipt in (first, last, step):
                gslt.Call(signal).term(self.run_id, "rho:id:"+"a"*54)
                self.assertLessEqual(flat_cost.depth(receipt), 11)
            kind, asked, offer, _ = self.apply("agent", after, ["Step"])
            self.assertEqual(step[2]["state"], [asked, store, job[4]])
            self.assertEqual(step[2]["effect"], ["AskModel", number, ["Context", store, job[4], history]])
            self.assertEqual((kind, offer, asked[2]), ("Ask", ["AskModel", number, history], ["At", number+1]))

    def test_every_page_retains_both_earlier_send_confirmations_and_question_ids(self):
        seed, run, command, view = index_cost.fixture(self.base, 100)
        _, state, _, _ = direct_batch.transition(seed[:5], "runner", command, "note", run=run)
        pages = []
        for i in range(20):
            read, signal = f"read-{i}", ["BatchPage", "note", str(i)]
            record = encode(direct_batch.read(state, signal)[0])
            pages.append([read, dict(run=run, kind="BatchPage", details=[read, record], effect=["Quiet"])])
        recovered = batch_worker.recover_pages(pages, run, "note")
        self.assertEqual(encode(recovered), encode(dict(view, second=["note", ["Ids", ["A", "D"]]])))
        history = encode(recovered["offer"])[2][3]
        confirmed = [item[2][1][2][4] for item in history if item[:2] == ["Did", "send.0"]]
        self.assertEqual(confirmed, [7, 2])
        self.assertTrue(all(type(n) is int for n in confirmed))
