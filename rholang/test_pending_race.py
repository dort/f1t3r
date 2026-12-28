"""Synthetic four-reader records for the flat repair. No signer, service or effects."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import activation_race as race, activation_replay, evidence, flat_adapter, flat_worker
from . import pending_call, pending_race, pending_worker, task_probe
from .flat_batch import encode
from .test_activation_race import RUN, URI
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class PendingFixture(TrialFixture):
    """Drive the flat table independently of the adapter's linked oracle."""

    def __init__(self, fixture, reverse=False):
        super().__init__(reverse=reverse)
        self.source, seed, _ = fixture
        self.state = encode(seed)

    def reply(self, request, deploy):
        term = request["term"]
        if self.batch == 1:
            assert term == self.source
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
        assert run == RUN and term == flat_adapter.term(signal, run, URI)
        kind, self.state, effect, details = pending_call.transition(
            self.state, request["role"], signal, deploy, run=run)
        reply = dict(run=run, kind=kind, effect=effect, details=details)
        if kind not in ("LastBatch", "BatchPage", "PendingCall", "Decision"):
            reply["state"] = self.state[:3]
        return reply


class PendingRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = pending_race.fixture(RUN, evidence.KEYS)
        cls.host = PendingFixture(cls.seed)
        cls.result = cls.host.run("PendingCall")
        # Keep the same initial snapshot across the fault injections.
        cls.enterClassContext(patch.object(pending_race, "fixture", return_value=cls.seed))

    def test_either_runner_can_win_and_only_history_names_the_winner(self):
        for reverse, winner in ((False, 1), (True, 2)):
            host = PendingFixture(self.seed, reverse)
            with patch.object(task_probe, "isolated", wraps=task_probe.isolated) as worker:
                report = host.run("PendingCall")
            self.assertEqual(host.replay(report, host.trace), report)
            self.assertEqual(report["observations"], 19)
            self.assertEqual((report["question"], report["next_question"]), (210, 211))
            self.assertEqual(report["answer"], ["Ids", ["A", "D"]])
            self.assertEqual(report["pending"], "AwaitOwner")
            self.assertEqual(host.state[3], self.seed[1][3])
            self.assertEqual(receipt(host.trace, 3)["details"][1][4][2][2], "check")
            self.assertEqual(receipt(host.trace, 4)["details"][1][2:4], ["19", "End"])
            command = ["Continue", "local-150", row(host.trace, 6)["deploy"], row(host.trace, 7)["deploy"]]
            self.assertEqual(receipt(host.trace, 8)["details"][1], [210, command])
            for call, module, n in zip(worker.call_args_list[1:], (pending_worker, flat_worker), (8, 9), strict=True):
                self.assertEqual(call.args, (module,))
                self.assertEqual(call.kwargs, dict(receipt=receipt(host.trace, n), run=RUN,
                                                   read=row(host.trace, n)["deploy"]))
            self.assertEqual(receipt(host.trace, 10)["kind"], "Ignored")
            self.assertEqual(receipt(host.trace, 11, winner)["kind"], "Note")
            self.assertEqual(receipt(host.trace, 11, 3 - winner)["kind"], "Ignored")
            self.assertEqual(report["queue"], winner)
            self.assertEqual(report["writer"], row(host.trace, 11, winner)["deploy"])
            self.assertEqual(receipt(host.trace, 12)["details"][1], [])
            self.assertEqual(receipt(host.trace, 13)["details"][1][1], report["writer"])
            self.assertLess(report["compact_bytes"], report["full_bytes"])

    def test_wrong_installation_or_metadata_stops_before_the_next_command(self):
        for batch, field, value in ((1, "uri", "rho:id:" + "b"*54), (1, "version", True),
                                    (1, "run", "9"*32), (2, "block", "other"), (2, "deploy", "other"),
                                    (2, "signer", evidence.KEYS["helper"]), (2, "term_sha256", "other")):
            host = PendingFixture(self.seed)

            def submit(requests):
                results = host.submit(requests)
                if host.batch == batch:
                    view = results[0]["views"]["observer"]
                    (view["receipts"][0] if batch == 1 else view)[field] = value
                return results

            with self.subTest(field=field), self.assertRaises(ValueError):
                race.exercise(RUN, evidence.KEYS, "PendingCall", submit)
            self.assertEqual(host.batch, batch)

    def test_four_matching_readers_cannot_move_a_writer_or_substitute_a_prediction(self):
        for n, q, path, value in (
            (1, 1, ("version",), True),
            (3, 1, ("details", 1, 4, 2, 2), row(self.host.trace, 3)["deploy"]),
            (8, 1, ("details", 1, 1, 3), "check"),
            (9, 1, ("details", 1, 4, 1), "draft"),
            (11, 1, ("details", 1), ["Ids", ["A", "C", "D"]]),
            (11, 2, ("kind",), "Note"),
            (12, 1, ("details", 1), receipt(self.host.trace, 8)["details"][1]),
            (13, 1, ("details", 1, 1), row(self.host.trace, 11, 2)["deploy"]),
            (14, 1, ("effect", 1), 210),
            (16, 1, ("details", 2), []),
            (18, 1, ("details", 2), receipt(self.host.trace, 16)["details"][2]),
        ):
            altered = deepcopy(self.host.trace)
            for view in row(altered, n, q)["views"].values():
                part = view["receipts"][0]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(batch=n, queue=q), self.assertRaises(ValueError):
                self.host.replay(self.result, altered)

    def test_swapping_identical_commands_still_needs_the_original_journal(self):
        with self.assertRaisesRegex(ValueError, "summary"):
            self.host.replay(dict(self.result, queue=True), self.host.trace)
        trace = deepcopy(self.host.trace)
        one, two = row(trace, 11, 1), row(trace, 11, 2)
        one["deploy"], two["deploy"] = two["deploy"], one["deploy"]
        one["views"], two["views"] = two["views"], one["views"]
        with self.assertRaisesRegex(ValueError, "journal mismatch"):
            self.host.replay(dict(self.result, queue=2), trace)

    def test_a_missing_verdict_never_advances_to_the_empty_peek(self):
        for missing in (1, 2):
            host = PendingFixture(self.seed)

            def submit(requests):
                results = host.submit(requests)
                if len(requests) == 2:
                    # Both executed in this fixture. Withhold the winner's
                    # verdict in one run and the refusal in the other.
                    raw = results[missing - 1]
                    raw["views"] = {reader: dict(deploy=raw["deploy"], state="DEPLOY_STATE_PENDING")
                                    for reader in race.READERS}
                return results

            with self.assertRaisesRegex(ValueError, "PENDING"):
                race.exercise(RUN, evidence.KEYS, "PendingCall", submit)
            self.assertEqual(host.batch, 11)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario="PendingCall", refused="pending")
                report = activation_replay.diagnose(Path(tmp))
                self.assertEqual(report["last_complete_batch"], 10)
                self.assertNotIn("writer", report)
                self.assertEqual(report["queues"][missing - 1]["state"], "DEPLOY_STATE_PENDING")
                self.assertEqual(report["queues"][2 - missing]["receipt_kind"],
                                 "Ignored" if missing == 1 else "Note")

    def test_no_continuation_after_an_unsettled_read_or_check(self):
        for stop in (7, 8, 9):
            host = PendingFixture(self.seed)

            def submit(requests):
                return host.submit(requests, pending_queue=1 if host.batch + 1 == stop else None)

            with self.assertRaisesRegex(ValueError, "PENDING"):
                race.exercise(RUN, evidence.KEYS, "PendingCall", submit)
            self.assertEqual(host.batch, stop)
