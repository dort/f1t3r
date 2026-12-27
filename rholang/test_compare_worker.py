"""A comparison can be lost between a successful trial and the owner's decision."""
import json
from copy import deepcopy
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import compare_worker, gslt_probe, helpers, learn_probe, recover, recover_probe
from .test_learn import RULES


class ComparisonRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.path = Path(root.name) / "replacement"
        cls.jobs = []
        launch = subprocess.run

        def record(argv, **kwargs):
            if Path(argv[-1]).name == "compare_worker.py":
                cls.jobs.append((Path(kwargs["cwd"]), json.loads(kwargs["input"]), kwargs["stdout"]))
            return launch(argv, **kwargs)

        with patch.object(subprocess, "run", record):
            cls.report = gslt_probe.drive(cls.path, "Replace", protocol="compare")
        cls.rows = helpers.read(cls.path / "trace.jsonl")[1:]

    def test_lost_reports_recomputed_in_new_directories_before_each_decision(self):
        self.assertEqual(self.report["observations"], 46)
        self.assertEqual(self.report["installed"], RULES)
        self.assertEqual(len(self.jobs), 4)
        self.assertEqual(len({d for d, _, _ in self.jobs}), 4)
        self.assertFalse(any(d.exists() for d, _, _ in self.jobs))
        decisions = [row for row in self.rows if row["signal"] and row["signal"][0] == "Decide"]
        self.assertEqual(len(decisions), 2)
        for i, lesson in enumerate(self.report["lessons"]):
            (_, old, lost), (_, new, kept) = self.jobs[2*i:2*i+2]
            self.assertEqual((lost, kept), (subprocess.DEVNULL, subprocess.PIPE))
            self.assertEqual(set(new), {"run", "ticket", "receipt", "deploy", "pages"})
            self.assertEqual(lesson["ledger_reads"], [
                dict(observation=job["deploy"], pages=[dict(offset=i, count=1, total=2) for i in range(2)])
                for job in (old, new)])
            self.assertNotEqual(new["deploy"], old["deploy"])
            self.assertEqual(new["ticket"], old["ticket"])
            self.assertEqual(new["ticket"], lesson["ticket"])
            self.assertEqual(decisions[i]["signal"], ["Decide", new["ticket"], "Replace"])
            self.assertEqual(self.rows[self.rows.index(decisions[i])-1]["deploy"], new["deploy"])
            self.assertEqual(compare_worker.compare(**old)["copies"], lesson["copies"])
            self.assertEqual(set(lesson["copies"]), {"Keep", "Augment", "Replace"})
            self.assertTrue(all(result["turns"] == 13 for result in lesson["copies"].values()))
        with patch.object(subprocess, "run", side_effect=AssertionError("worker during replay")):
            self.assertEqual(gslt_probe.verify(self.path), self.report)

    def test_stale_receipt_another_run_or_another_ticket_cannot_resume(self):
        old, new = self.jobs[0][1], self.jobs[1][1]
        for change in (dict(receipt=old["receipt"]), dict(run="different"), dict(ticket="other")):
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                compare_worker.compare(**dict(new, **change))

    def test_replay_detects_a_changed_report_from_the_replacement(self):
        compare = recover_probe.comparison

        def change_count(job, *, replay, discard):
            result = compare(job, replay=replay, discard=discard)
            if not replay and not discard:
                result["copies"]["Keep"]["turns"] -= 1
            return result

        with TemporaryDirectory() as tmp, patch.object(recover_probe, "comparison", change_count):
            with self.assertRaisesRegex(ValueError, "trace replay disagrees"):
                gslt_probe.drive(Path(tmp) / "changed", "Keep", protocol="compare")

    def test_service_order_and_contents_must_agree_before_testing_copies(self):
        job = self.jobs[1][1]
        first, last = compare_worker.complete_rows(job["pages"])
        for rows in ([first], [last, first], [first, last, last], [first, ["B", "Waiting", "Now"]]):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "history disagree"):
                compare_worker.compare(**dict(job, pages=[dict(offset=0, total=len(rows), rows=rows)]))

    def test_page_coverage_checked_before_trials(self):
        job = self.jobs[1][1]
        first, last = job["pages"]
        with patch.object(learn_probe, "trials", side_effect=AssertionError("compared a partial ledger")):
            for pages in ([], [last], [first], [last, first], [first, first], [first, dict(last, total=3)]):
                with self.subTest(pages=pages), self.assertRaisesRegex(ValueError, "ledger"):
                    compare_worker.compare(**dict(job, pages=pages))

    def test_same_omission_in_history_and_service_still_fails_coverage(self):
        job = deepcopy(self.jobs[1][1])
        latest = job["pages"][-1]
        # Simulate a reader renumbering the latest page from zero and
        # incorrectly limiting Past to that same window.
        job["pages"] = [dict(latest, offset=0)]
        facts = job["receipt"]["state"][0]
        facts[3][1] = ["Add", ["Did", "ledger", ["Row", *latest["rows"][0]]], ["Nil"]]
        with self.assertRaisesRegex(ValueError, "incomplete ledger snapshot"):
            compare_worker.compare(**job)

    def test_paging_preserves_last_update_order_and_snapshot(self):
        service = learn_probe.Ledger()
        self.assertEqual(compare_worker.complete_rows(service.pages(1)), [])
        for name in ("A", "B", "C", "A"):
            service.update(name, "Active", "Now")
        pages = service.pages(2)
        service.update("B", "Delivered", "Later")
        self.assertEqual(compare_worker.complete_rows(pages), [[k, "Active", "Now"] for k in "BCA"])

    def test_already_adopted_or_retired_proposal_cannot_be_reviewed_again(self):
        job = self.jobs[3][1]
        state = job["receipt"]["state"]
        parent = state[1][-1][0]
        for command in (["Decide", job["ticket"], "Replace"], ["Retire", parent]):
            _, after, _, _ = recover.transition(state, "owner", command, "owner-read")
            kind, after, effect, details = recover.transition(after, "agent", ["Inspect"], "new-read")
            receipt = dict(run=job["run"], kind=kind, state=after, effect=effect, details=details)
            with self.subTest(command=command), self.assertRaisesRegex(ValueError, "no longer pending"):
                compare_worker.compare(**dict(job, deploy="new-read", receipt=receipt))
