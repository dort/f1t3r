"""The local run is a Python oracle. Exercise the literal emitted filter arms separately."""
from itertools import product
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from . import helpers, revisions
from .bound import LOCAL_KEYS

RUN = "a" * 32


class CatalogTests(unittest.TestCase):
    def test_emitted_predicates_and_predecessors(self):
        text = revisions.install(RUN, LOCAL_KEYS)
        entries = revisions.catalog()
        part = text.split("match [rule, head.nth(1)] {", 1)[1].split("_ =>", 1)[0]
        arms = []
        for line in part.strip().splitlines():
            key, body = line.strip().split(" => ")
            self.assertEqual(body, "selectRows!(rule, tail, ids ++ [head.nth(0)], *out)")
            arms.append(tuple(json.loads(key)))
        self.assertEqual(len(set(arms)), 5)
        self.assertEqual(len(arms), 5)
        previous = None
        for name, entry in entries.items():
            self.assertEqual(entry["preservation"]["base"], previous)
            value = previous = entry["digest"]
            self.assertIn(value, text)
            for size in range(5):
                for statuses in product(("open", "done", "waiting"), repeat=size):
                    actual = [i for i, status in enumerate(statuses) if (value, status) in arms]
                    expected = [i for i, status in enumerate(statuses)
                                if status == "open" or (name != "base" and status == "waiting")]
                    self.assertEqual(actual, expected)
        for token in ["SELECTOR_ARMS", "AGENT_PK", "OWNER_PK", "HELPER_PK", "BASE_ID", "NEXT_ID", "LAST_ID"]:
            self.assertNotIn(token, text)

    def test_rollback_preserves_rows_and_history(self):
        with TemporaryDirectory() as tmp:
            for guards, length in [(False, 11), (True, 21)]:
                path = Path(tmp) / str(guards)
                result = revisions.drive(path, None, guards)
                self.assertEqual(result, revisions.verify(path))
                self.assertEqual(result, dict(mode="reference", observations=length,
                                              revisions=[1, 2, 3], results=[["A"], ["A", "C"], ["A", "D"]]))
                rows = helpers.read(path / "trace.jsonl")
                before = rows[-1]["receipt"]
                self.assertIn(["C", "waiting"], before["rows"])
                self.assertEqual(before["pending"], "")
                first, second, third = before["history"]
                self.assertEqual(first[2], third[2])
                self.assertNotEqual(first[2], second[2])
                restored = next(row for row in rows[1:] if row["receipt"]["kind"] == "Restored")
                self.assertEqual(restored["receipt"]["pending"], "")
                self.assertEqual(restored["receipt"]["history"], [first, second])

    def test_audit_rejects_rewritten_history(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test"
            revisions.drive(path, None)
            log = path / "trace.jsonl"
            rows = helpers.read(log)
            rows[-1]["receipt"]["history"][0][3].append("C")
            log.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaisesRegex(ValueError, "unexpected state"):
                revisions.verify(path)

    def test_bad_calls_fail_before_source_generation(self):
        uri = "rho:id:" + "x" * 54
        for cmd in (revisions.Change("Queue", 1, 0, "wrong"),
                    revisions.Change("Finish", 1, False, "a" * 64),
                    revisions.Change("Replace", 1, 1, "a" * 64)):
            with self.assertRaises(ValueError):
                cmd.term(RUN, uri)
