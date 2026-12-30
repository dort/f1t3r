"""Four synthetic readers of the ReleaseRefusal branches. No dispatch."""
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import activation_race, activation_replay, evidence, model_restart as adapter, model_window
from .test_activation_race import RUN
from .test_model_buffered_race import BufferedFixture
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


class RestartFixture(BufferedFixture):
    model = adapter.MODEL
    reads = adapter.READS


class RestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = adapter.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.runs = {}
        for scenario in activation_race.RESTART_MODELS:
            host = RestartFixture(cls.fixture)
            cls.runs[scenario] = host, host.run(scenario)

    def test_replay(self):
        for host, result in self.runs.values():
            self.assertEqual(host.replay(result, host.trace), result)

    def test_only_the_four_observation_routes_are_added_to_client_a(self):
        source, _ = self.fixture
        self.assertEqual(source.count("=> role!("), 4)
        entry = source.split("  contract entry(")[1]
        self.assertEqual(entry.count('if (actor == "clientA")'), 4)
        for pattern in ('["ModelClaim", buffer, pause]', '["ModelClaim", target]',
                        '["ReleaseHistory", []]', '["ReleaseHistory", target]'):
            route = entry.split(pattern + "] =>", 1)[1].split("new result", 1)[0]
            self.assertIn('if (actor == "clientA")', route)
            self.assertIn("<<- cell & @index <<- archive", route)

    def test_common_first_hold_and_both_debits_before_the_three_outcomes(self):
        original, _ = self.runs["ModelRestart"]
        for name, (host, result) in self.runs.items():
            self.assertEqual(host.trace[:40], original.trace[:40])
            self.assertEqual(result["observations"], 48 if name == "ModelRestartNote" else 42)
            self.assertEqual(result["grants"], [[host.deploy_id(i) for i in pair] for pair in ((26, 28), (35, 38))])
            self.assertEqual(result["owner"], host.deploy_id(33))
            self.assertEqual([i for i, (_, kind, _) in enumerate(result["heights"], 2)
                              if kind == "ModelStarted"], [5, 17, 28, 38])
            data = [receipt(host.trace, i)["details"][1] for i in (30, 32, 34, 36, 40, 42)]
            self.assertEqual([item[0] for item in data[:2]], ["Unreported", "Held"])
            self.assertEqual([item[-1][0] for item in data[2:]], ["Released", "Ask", "Ask", result["outcome"]])
            self.assertEqual(data[0][4], data[3][-1][3])
            self.assertEqual(data[4][-1][3], data[5][-1][3])
            self.assertEqual([data[i][-1][3][1] for i in (3, 4)], [1, 2])
            self.assertEqual(receipt(host.trace, 29)["details"][2][-1][2][3],
                             receipt(host.trace, 39)["details"][2][-1][2][3])
        self.assertEqual(receipt(self.runs["ModelRestartHeld"][0].trace, 41)["state"][0][4][0], "Model")
        self.assertEqual(receipt(original.trace, 41)["state"][0][1], ["Turn", ["Rest"]])
        note, _ = self.runs["ModelRestartNote"]
        self.assertEqual([len(receipt(note.trace, i)["details"][1][-1][-1]) for i in (42, 45, 48)], [0, 1, 3])

    def test_recipe_changes_only_at_a_new_ask(self):
        # The first Start crosses the recipe boundary. Both the hold and
        # Released still need the earlier spelling, even after the next Ask.
        host = RestartFixture(self.fixture, first=810)
        result = host.run("ModelRestart")
        self.assertEqual([receipt(host.trace, i)["details"][4][1] for i in (28, 38)], ["Spaced1", "Compact1"])
        self.assertEqual(host.replay(result, host.trace), result)

    def test_substituting_a_writer_even_on_all_four_readers_stops_replay(self):
        for name, batch, path in (("ModelRestart", 30, (4, 3, 1)), ("ModelRestart", 32, (1,)),
                                  ("ModelRestart", 34, (5, 0)), ("ModelRestart", 36, (-1, 1)),
                                  ("ModelRestart", 40, (-1, 2, 2, 1)), ("ModelRestart", 42, (-1, 4)),
                                  ("ModelRestartHeld", 42, (-1, 4)), ("ModelRestartNote", 48, (-1, -1, 2, 0))):
            host, result = self.runs[name]
            trace = deepcopy(host.trace)
            for view in row(trace, batch)["views"].values():
                fields = view["receipts"][0]["details"][1]
                for key in path[:-1]:
                    fields = fields[key]
                fields[path[-1]] = host.deploy_id(17)
            with self.subTest(batch=batch, path=path), self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                host.replay(result, trace)

    def test_a_pending_release_read_stops_before_wake(self):
        host = RestartFixture(self.fixture)

        def submit(commands):
            return host.submit(commands, pending_queue=1 if host.batch == 33 else None)

        with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
            activation_race.exercise(RUN, evidence.KEYS, "ModelRestart", submit)
        self.assertEqual(host.batch, 34)
        with TemporaryDirectory() as tmp:
            host.save(Path(tmp), host.trace, scenario="ModelRestart", refused="pending")
            interrupted = activation_replay.diagnose(Path(tmp))
            self.assertEqual(interrupted["last_complete_batch"], 33)
            self.assertNotIn("outcome", interrupted)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check grants against the live release")
    def test_mm2_counts_two_grants_without_dispatch_evidence(self):
        trace = self.runs["ModelRestart"][0].trace
        first, second = [receipt(trace, i)["details"] for i in (28, 38)]
        missing, _, client, start, step, status = receipt(trace, 31)["details"]
        owner, _, (_, (_, n), event, old, repair, winner, report, role) = receipt(trace, 33)["details"]
        wake = ["Resume", *receipt(trace, 33)["state"][2][1:], row(trace, 35)["deploy"]]
        source, spent, cap, grant, _ = receipt(trace, 30)["details"][1][4]
        phase, next_step, (_, _, (holder, last, _), _), debit = receipt(trace, 40)["details"][1][-1]
        facts = [
            ("Report", client, first[2], step, start, first[4][0], first[1][1], missing, *status),
            ("FirstDebit", source, spent, cap, *grant),
            ("Owner", owner, role, n, event, old, repair, winner, report), wake,
            ("LiveGrant", phase, next_step, holder, last),
            ("LastDebit", *debit[:3], *debit[3]),
            ("Winners", first[3], first[0], first[5], second[3], second[0], second[5]),
            ("CheckDebits",),
        ]
        names = {item["raw"]["deploy"]: f"d{item['batch']}" for item in trace}
        facts = [tuple(names.get(item, str(item)) for item in fact) for fact in facts]
        cases = [(facts, ("Reserved", "d33", "d26", "d28", "d35", "d38")), *broken_relay_evidence(facts)]
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, {"Reserved": 1, "withheld": 50})
