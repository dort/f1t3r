"""Offline replay of the unsigned ModelRelease scenario."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import activation_race, activation_replay, evidence, model_flat, model_release_race as adapter, model_window
from .test_activation_race import RUN
from .test_model_buffered_race import BufferedFixture
from .test_trial_check import receipt, row


class ReleaseFixture(BufferedFixture):
    model = adapter.MODEL
    reads = adapter.READS


class ReleaseRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = adapter.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.host = ReleaseFixture(cls.fixture)
        cls.result = cls.host.run("ModelRelease")

    def test_four_writers_with_only_the_three_history_peeks(self):
        source, seed = self.fixture
        self.assertEqual(source.count("=> role!("), 4)
        for actor, slot in (("agent", "agent"), ("owner", "owner"), ("helper", "helper"), ("clientA", "runner")):
            self.assertEqual(source.count(f'"{evidence.KEYS[slot]}" => role!("{actor}")'), 1)
        entry = source.split("  contract entry(")[1]
        self.assertEqual(entry.count('if (actor == "clientA")'), 3)
        for pattern in ('["ModelHistory", target]', '["ReleaseHistory", "Before", anchor]',
                        '["ReleaseHistory", "Continue", minimum, cursor]'):
            arm = entry.split(pattern + "] =>", 1)[1].split("<<-", 1)[0]
            self.assertIn('if (actor == "clientA")', arm)
        self.assertEqual(seed[4:], [[0, [], {}, []], {}, [], []])
        cell = next(line for line in source.splitlines() if line.startswith("  cell!("))
        fields = json.loads("[" + cell.removeprefix("  cell!(").removesuffix(") |") + "]")
        self.assertEqual(fields, model_flat.pack([*seed[:3], [seed[3], [], []]]))

    def test_seven_lookups_then_a_page_across_a_new_note(self):
        for first in (100, 950, 1100):
            host = ReleaseFixture(self.fixture, first)
            result = host.run("ModelRelease")
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual(result["observations"], 100)
            writer = host.deploy_id
            self.assertEqual(result["targets"], [[1, writer(3), writer(5)], [2, writer(9), writer(11)]])
            self.assertEqual(result["owner"], writer(8))
            self.assertEqual(result["cursor"], [3, writer(20), writer(22)])
            self.assertEqual([i for i, (_, kind, _) in enumerate(result["heights"], 2) if kind == "ReleaseHistory"],
                             [75, 88, 100])

            def details(batch):
                return receipt(host.trace, batch)["details"][1]

            tag, path, pair = details(75)
            self.assertEqual((tag, pair[2], [r[0][0] for r in path]), ("Via", 7, [6, 5, 4, 3]))
            self.assertEqual(pair[5][2][5:7], [writer(5), writer(7)])
            tag, _, count, rows = details(88)
            self.assertEqual((tag, count, [r[0][0] for r in rows]), ("TooFar", 8, [7, 6, 5, 4, 3]))
            self.assertEqual(receipt(host.trace, 94)["kind"], "Note")
            self.assertEqual(details(100)[1:], [pair[1], 9, *pair[3:]])

    def test_matching_readers_cannot_substitute_the_owner_cursor_or_pair(self):
        for batch, path in ((8, (0,)), (75, (1, 2, 5, 0)), (88, (1, 2)), (88, (1, 3, -1, 0, 2)),
                            (100, (1, 2)), (100, (1, 7, 2, 2, 1))):
            trace = deepcopy(self.host.trace)
            for view in row(trace, batch)["views"].values():
                item = view["receipts"][0]["details"]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = 8 if path == (1, 2) and batch == 100 else "other"
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                self.host.replay(self.result, trace)

    def test_pending_owner_or_read_stops_the_script_and_replay(self):
        for batch in (8, 75, 88, 100):
            host = ReleaseFixture(self.fixture)

            def submit(commands):
                return host.submit(commands, pending_queue=1 if host.batch + 1 == batch else None)

            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, "ModelRelease", submit)
            self.assertEqual(host.batch, batch)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario="ModelRelease", refused="pending")
                report = activation_replay.diagnose(Path(tmp))
                self.assertEqual((report["status"], report["last_complete_batch"]), ("incomplete", batch - 1))
                self.assertNotIn("targets", report)
