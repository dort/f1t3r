"""Count page boundaries without matching the prefix of the flat history."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import batch_worker, direct_batch, evidence, flat_adapter, flat_batch, flat_cost, gslt_probe
from . import index_cost, offset_batch, page_cost, task_probe
from .flat_batch import encode
from .protocol import check_receipt


class OffsetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name) / "paged"
        gslt_probe.drive(cls.base, "Replace", protocol="paged-batch")

    def test_only_the_slice_changes_in_all_four_seeded_installations(self):
        run = "4" * 32
        with self.assertRaises(ValueError):
            offset_batch.specialize(direct_batch.install(run, evidence.KEYS))
        for turns in (0, 1, 10, 100):
            old, command, note = flat_cost.note_fixture(self.base, turns, run, evidence.KEYS)
            term, signal, expected = offset_batch.note_fixture(self.base, turns, run, evidence.KEYS)
            self.assertEqual(command, signal)
            check_receipt(note, expected)
            self.assertEqual(term.split("  contract readBatch(")[1], old.split("  contract readBatch(")[1])
            self.assertEqual(term.split("  contract findBatch(")[0].split(" in {", 1)[1],
                             old.split("  contract findBatch(")[0].split(" in {", 1)[1])
            self.assertNotRegex(term, r"PAGE_WIDTH|takeSlice|skipPages|archive")
            self.assertIn('pageStart!(length, key, page + 1, pos + 16, *out)', term)
            self.assertIn('("${n}" %% {"n": page}) == key', term)
            self.assertIn("items ++ [prior.nth(pos)]", term)
            self.assertLess(term.index("pos == prior.length()"), term.index("items.length() == 16"))
            self.assertIn("offsetSlice!(prior, key, *result)", term)
            self.assertEqual(term.count("cell!("), 2)
            self.assertEqual(term.count("@saved <<- cell"), 2)
            with self.assertRaises(ValueError):
                offset_batch.specialize(term)

    def test_only_positions_inside_the_page_are_selected_even_at_an_exact_end(self):
        class Positions:
            def __init__(self, size):
                self.size = size
                self.accesses = []

            def __len__(self):
                return self.size

            def __getitem__(self, pos):
                if type(pos) is not int or not 0 <= pos < self.size:
                    raise AssertionError("outside history")
                self.accesses.append(pos)
                return pos

        for length in (*range(50), 304, 305, 318, 319, 320, 321, 512):
            for offset in range(0, length + 16, 16):
                prior = Positions(length)
                part, calls = offset_batch.select(prior, str(offset // 16))
                expected = list(range(offset, min(length, offset + 16)))
                self.assertEqual(prior.accesses, expected)
                self.assertEqual(calls, offset // 16 + 1)
                self.assertEqual(part, ["More" if offset + 16 < length else "End", expected] if expected else [])
            for key in ("00", "-1", "0.0", " 1", "9"*192, 0, ["1"]):
                prior = Positions(length)
                self.assertEqual(offset_batch.select(prior, key), ([], (length + 15)//16 + 1))
                self.assertEqual(prior.accesses, [])

    def test_cost_counts_for_the_complete_questions_and_the_last_page(self):
        for turns, entries, pages, skips, starts, last in (
            (0, 18, 2, 16, 3, 2), (1, 21, 2, 16, 3, 5),
            (10, 48, 3, 48, 6, 16), (100, 318, 20, 3040, 210, 14),
        ):
            self.assertEqual(offset_batch.measure(self.base, turns), dict(
                entries=entries, pages=pages, old_skips=skips, page_starts=starts,
                last=dict(old_skips=(pages-1)*16, page_starts=pages, positions=last)))

    def test_full_recovery_before_and_after_displacement_matches_the_linked_controller(self):
        seed, run, command, draft = index_cost.fixture(self.base, 100)
        _, old, _, _ = direct_batch.transition(seed[:5], "runner", command, "note", run=run)
        pending, resume, repair = page_cost.prepare([*old, []], run, repair=True)
        _, new, _, _ = direct_batch.transition(pending[:5], "runner", resume, "next", run=run)
        for current, writer, view in ((old, "note", draft), (pending[:5], "note", draft), (new, "next", repair)):
            flat = encode(current)
            pages = []
            prior = encode(view["offer"])[2][3]
            for i in range(20):
                key, read = str(i), f"page-{i}"
                signal = ["BatchPage", writer, key]
                _, same, receipt = flat_adapter.paired(current, flat, "runner", signal, read, run)
                self.assertEqual(flat, same)
                part, _ = offset_batch.select(prior, key)
                record = receipt["details"][1]
                self.assertEqual(record[:3], ["Slice", writer, key])
                check_receipt(dict(part=part), dict(part=[record[3], record[5]]))
                pages.append([read, receipt])
            recovered = task_probe.isolated(batch_worker, run=run, pages=pages, writer=writer)
            check_receipt(encode(recovered), encode(dict(view, second=[writer, ["Ids", ["A", "D"]]])))
        delayed = flat_adapter.read(encode(new), ["BatchPage", "note", "19"])
        self.assertEqual(delayed, ["Displaced", "note", "19", "next"])
