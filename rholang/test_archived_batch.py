"""A simultaneous peek at the live writer and the latest completed batch."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import archived_batch, batch_worker, evidence, gslt_probe, helpers, last_batch


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "archive"
        cls.result = gslt_probe.drive(cls.path, "Replace", protocol="archived-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.run_id = cls.header["run"]
        roles = {key: role for role, key in evidence.KEYS.items()}
        cls.states = {1: archived_batch.initial()}
        for n, row in enumerate(cls.rows[1:], 2):
            _, cls.states[n], _, _ = archived_batch.transition(
                cls.states[n-1], roles[row["signer"]], row["signal"], row["deploy"], run=cls.run_id)

    def read(self, state):
        kind, same, effect, details = archived_batch.transition(state, "runner", ["LastBatch"], "r", run=self.run_id)
        self.assertEqual(same, state)
        return batch_worker.recover(dict(run=self.run_id, kind=kind, effect=effect, details=details), self.run_id, "r")

    def test_one_joined_peek_and_one_replacement_path(self):
        term = archived_batch.install(self.run_id, evidence.KEYS)
        self.assertNotRegex(term, r'findBatch|COMPLETED_BATCH|RUN_ID|EXTENSION_|[A-Z]+_PK')
        self.assertEqual(term.count("cell!("), 2)
        self.assertEqual(term.count("archive!("), 2)
        self.assertEqual(term.count(" <- archive)"), 1)
        self.assertEqual(term.count(" <<- archive)"), 1)
        self.assertIn("@latest <<- cell & @previous <<- archive)", term)
        self.assertIn("for (@record <- result; _ <- archive)", term)
        self.assertIn("archive!(record) | out!([identity])", term)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="archived-batch", shard=True)
        with self.assertRaisesRegex(ValueError, "wrong deploy term"):
            gslt_probe.execute(self.path, dict(self.header, protocol="saved-batch"), saved=iter(self.rows))

    def test_only_two_archive_replacements_and_no_change_in_authority(self):
        self.assertEqual(self.result["observations"], 206)
        for n, state in self.states.items():
            if n in (86, 104):
                self.assertEqual(state[4], [f"local-{n}"])
                self.assertEqual(state[5][5], [f"local-{n}", ["Ids", ["A"]]])
            elif n > 1:
                self.assertEqual(state[4:], self.states[n-1][4:])
        for n in (1, 86, 92, 96, 104, 150, 206):
            state = self.states[n]
            for role in ("agent", "helper", "owner"):
                self.assertEqual(archived_batch.transition(state, role, ["LastBatch"], "other", run=self.run_id),
                                 ("Ignored", state, ["Quiet"], []))
        self.assertEqual(self.read(self.states[206]), self.read(self.states[104]))

    def test_crossed_reads_and_missing_records(self):
        # Two independent peeks could pair values on opposite sides of Note.
        for live, stored in ((1, 86), (86, 1), (86, 104), (104, 86), (150, 86), (150, 1)):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                self.read([*self.states[live][:5], self.states[stored][5]])
        for n in (92, 96):
            state = self.states[n]
            self.assertEqual(self.read([*state[:5], []]), self.read(state))
        # A writer check alone cannot establish that the contents are correct.
        forged = deepcopy(self.states[86][5])
        forged[5][0] = "local-104"
        view = self.read([*self.states[150][:5], forged])
        self.assertEqual(view["offer"], self.rows[71]["receipt"]["effect"])
        rows = self.rows.copy()
        rows[150] = deepcopy(rows[150])
        rows[150]["receipt"]["details"][1] = forged
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            gslt_probe.execute(self.path, self.header, saved=iter(rows))

    def test_all_orders_against_the_single_cell_after_rollback(self):
        _, number, change = self.rows[184]["signal"]
        answer = ["Answer", number, ["Batch", change, ["Wants", "open_tasks"]]]
        resume = ["Continue", "local-150", "draft", "check"]
        commands = (("helper", answer, "draft"), ("runner", ["Check", "draft"], "check"),
                    ("runner", resume, "left"), ("runner", resume, "right"), ("runner", ["LastBatch"], "read"))
        for order in permutations(commands):
            state = self.states[184]
            single = [*state[:4], state[5]]
            for command in order:
                kind, state, effect, details = archived_batch.transition(state, *command, run=self.run_id)
                expected, single, output, record = last_batch.transition(single, *command, run=self.run_id, retain=True)
                self.assertEqual((kind, effect, details), (expected, output, record))
                self.assertEqual([*state[:4], state[5]], single)
                self.assertEqual(state[4], [state[5][5][0]])
