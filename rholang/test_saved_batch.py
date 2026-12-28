"""The same LastBatch read with a second copy of the question in the cell."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import batch_cost, batch_worker, evidence, gslt_probe, helpers, last_batch


class SavedBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "saved"
        cls.result = gslt_probe.drive(cls.path, "Replace", protocol="saved-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.run_id = cls.header["run"]
        cls.roles = {key: role for role, key in evidence.KEYS.items()}
        cls.states = {1: last_batch.initial()}
        for n, row in enumerate(cls.rows[1:], 2):
            _, cls.states[n], _, _ = last_batch.transition(
                cls.states[n-1], cls.roles[row["signer"]], row["signal"], row["deploy"], run=cls.run_id, retain=True)

    def step(self, state, actor, signal, writer):
        return last_batch.transition(state, actor, signal, writer, run=self.run_id, retain=True)

    def read(self, state):
        kind, same, effect, details = self.step(state, "runner", ["LastBatch"], "reader")
        self.assertEqual(same, state)
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=details)
        return batch_worker.recover(receipt, self.run_id, "reader")

    def test_separate_installation_keeps_the_single_write_and_peek(self):
        source = last_batch.install(self.run_id, evidence.KEYS, retain=True)
        self.assertNotRegex(source, r'findBatch|COMPLETED_BATCH|RUN_ID|EXTENSION_|[A-Z]+_PK')
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertEqual(source.count(" <<- cell)"), 4)
        self.assertIn("saveBatch!(kind, after, store, job,", source)
        self.assertIn("cell!(after, chosen, waiting, records, last)", source)
        self.assertIn("_ => out!(saved)", source.split("contract readBatch(")[1].split("contract entry(")[0])
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="saved-batch", shard=True)
        with self.assertRaisesRegex(ValueError, "wrong deploy term"):
            gslt_probe.execute(self.path, dict(self.header, protocol="last-batch"), saved=iter(self.rows))

    def test_every_position_agrees_with_the_walk_including_outstanding_jobs(self):
        self.assertEqual(self.result["observations"], 206)
        old = last_batch.initial()
        for n, row in enumerate(self.rows[1:], 2):
            _, old, _, _ = last_batch.transition(
                old, self.roles[row["signer"]], row["signal"], row["deploy"], run=self.run_id)
            new = self.states[n]
            self.assertEqual(old[:4], new[:4], n)
            self.assertEqual(last_batch.recover(*old[:3], old[4]),
                             last_batch.recover(*new[:3], new[4], retain=True), n)
            if n not in (86, 104):
                self.assertEqual(new[4], self.states[n-1][4], n)
        for n, ask, check in ((86, 72, 78), (104, 89, 96)):
            view = self.read(self.states[n])
            self.assertEqual(view["offer"], self.rows[ask-1]["receipt"]["effect"])
            self.assertEqual(view["first"], self.rows[check-1]["receipt"]["details"])
            self.assertEqual(view["second"], [f"local-{n}", ["Ids", ["A"]]])
            self.assertIsNone(view["action"])

    def test_query_cost_and_copy_at_next_note(self):
        samples = list(batch_cost.compare(self.path))
        self.assertEqual([s["turns"] for s in samples], [0, 1, 10, 100])
        for sample in samples:
            n, old, new = sample["turns"], sample["before"], sample["after"]
            self.assertEqual(old["live_entries"], 17 + 3*n)
            self.assertEqual(old["find_calls"], 6 + 3*n)
            self.assertEqual(old["copied_entries"], 10)
            self.assertEqual(old["saved_bytes"] - old["index_bytes"], 1112)
            self.assertEqual(sample["extra_query_bytes"], 5*n*1112)
            self.assertEqual(old["writer_bytes"], 13)
            self.assertEqual(sample["avoided_with_archive"], 5*n*(1370-13))
            self.assertEqual(new["find_calls"], 1)
            self.assertEqual(new["copied_entries"], 18 + 3*n)
            self.assertEqual(new["saved_bytes"] - new["index_bytes"], 1819 + 91*n)

    def test_read_races_a_new_pair_and_two_workers_after_rollback(self):
        # After Ask 180 a fresh proposal can use D, unlike the pair at 104.
        _, number, change = self.rows[184]["signal"]
        answer = ["Answer", number, ["Batch", change, ["Wants", "open_tasks"]]]
        check = ["Check", "draft"]
        resume = ["Continue", "local-150", "draft", "check"]
        prior = self.read(self.states[184])
        seen = set()
        for order in permutations(("draft", "check", "left", "right", "read")):
            state = self.states[184]
            phase, winner = "old", None
            for writer in order:
                if writer == "read":
                    view = self.read(state)
                    seen.add((phase, winner))
                    if phase == "old":
                        self.assertEqual(view, prior)
                    else:
                        self.assertEqual(view["offer"], self.rows[179]["receipt"]["effect"])
                        self.assertEqual(view["answer"], answer)
                        self.assertEqual(view["action"], {"testing": check, "pending": resume, "done": None}[phase])
                        self.assertEqual(view["second"], [winner, ["Ids", ["A", "D"]]] if winner else [])
                    continue
                if writer == "draft":
                    actor, signal, expected, phase = "helper", answer, "Proposed", "testing"
                elif writer == "check":
                    actor, signal, expected = "runner", check, "Ignored"
                    if phase == "testing":
                        expected, phase = "Compared", "pending"
                else:
                    actor, signal, expected = "runner", resume, "Ignored"
                    if phase == "pending":
                        expected, phase, winner = "Note", "done", writer
                kind, state, effect, _ = self.step(state, actor, signal, writer)
                self.assertEqual((kind, effect), (expected, ["Quiet"]))
                self.assertEqual(state[3], self.states[184][3])
                if winner:
                    self.assertEqual(state[4][5], [winner, ["Ids", ["A", "D"]]])
                else:
                    self.assertEqual(state[4], self.states[104][4])
            for role in ("owner", "helper", "agent"):
                self.assertEqual(self.step(state, role, ["LastBatch"], "other"), ("Ignored", state, ["Quiet"], []))
            self.assertEqual(self.step(state, "runner", self.rows[103]["signal"], "late"),
                             ("Ignored", state, ["Quiet"], []))
        self.assertEqual(seen, {("old", None), ("testing", None), ("pending", None),
                                ("done", "left"), ("done", "right")})

    def test_inconsistent_first_result_cannot_revive_previous_completion(self):
        for field in range(6):
            # Change just Past. The reference can share a Python list with
            # the waiting job, while the serialized cell stores both values.
            state = deepcopy(self.states[96])
            entry = state[0][3][1][1]
            entry[2] = entry[2].copy()
            entry[2][field] = "broken"
            with self.assertRaisesRegex(ValueError, "incomplete"):
                self.read(state)
            kind, after, *_ = self.step(state, "runner", self.rows[103]["signal"], "writer")
            self.assertEqual(kind, "Note")
            self.assertEqual(after[4], ["Incomplete"])
            with self.assertRaisesRegex(ValueError, "incomplete"):
                self.read(after)
            self.assertEqual(self.step(after, "runner", self.rows[103]["signal"], "again")[0], "Ignored")

    def test_disagreement_between_the_private_slot_and_past(self):
        # No public writer can swap this field. Inject an earlier valid slot.
        # The scan notices that the adjacent pair is newer. Direct recovery
        # relies on atomic replacement and cannot compare the two histories.
        state = self.states[150]
        stale = [*state[:4], self.states[86][4]]
        self.assertEqual(self.read(stale), self.read(self.states[86]))
        old_index = [stale[4][1], stale[4][2], "local-74", "local-78", "local-86"]
        self.assertEqual(last_batch.recover(*state[:3], old_index), ["Incomplete"])

    def test_a_plausible_old_record_is_not_evidence_of_the_latest_note(self):
        # Both pairs returned A. An isolated worker cannot detect substitution
        # of the whole earlier record, even if all its internal IDs are valid.
        for n in (105, 109, 151, 206):
            rows = self.rows.copy()
            rows[n-1] = deepcopy(rows[n-1])
            receipt = rows[n-1]["receipt"]
            receipt["details"][1] = self.states[86][4]
            view = batch_worker.recover(receipt, self.run_id, f"local-{n}")
            self.assertEqual(view, self.read(self.states[86]))
            self.assertNotEqual(view, self.read(self.states[n]))
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                gslt_probe.execute(self.path, self.header, saved=iter(rows))
