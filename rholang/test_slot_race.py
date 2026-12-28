"""Unsigned slot schedule, with a fresh reader and a coordinator that retains its journal."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from . import activation_race, activation_replay, evidence, gslt, row_cells, slot_admission
from .test_activation_race import RUN, URI
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class SlotFixture(TrialFixture):
    def __init__(self, reverse=False):
        super().__init__(reverse=reverse)
        self.state = [], None

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == row_cells.install(RUN, evidence.KEYS, "RowCells", split_c=True)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        assert run == RUN and request["term"] == gslt.Call(signal).term(run, URI)
        self.state, result = slot_admission.transition(self.state, request["role"], signal, deploy, run=run)
        return result


class SlotRaceTests(TestCase):
    def test_both_orders_preserve_claims_and_lesson_writers(self):
        for reverse in (False, True):
            host = SlotFixture(reverse)
            report = host.run("SlotAdmission")
            trace = host.trace
            self.assertEqual(host.replay(report, trace), report)
            self.assertEqual((host.batch, report["observations"]), (43, 50))
            free, admitted = [receipt(trace, n)["details"] for n in (7, 10)]
            self.assertEqual(free[1], admitted[1])
            self.assertEqual(set(free[1][3]), set("abd"))
            self.assertEqual(free[2], ["Free"])
            self.assertEqual(admitted[2], ["Claim", row(trace, 8)["deploy"]])
            for index, (claim, completion, last) in enumerate(((8, 12, 17), (22, 26, 30), (34, 37, 43))):
                _, core, status = receipt(trace, last)["details"]
                self.assertEqual(status, ["Claim", row(trace, claim)["deploy"]])
                self.assertEqual(core[3]["c"][0], row(trace, completion)["deploy"])
                self.assertEqual(core[4][-1], report["lessons"][index]["seal"])
            c, d, covered = report["lessons"]
            self.assertEqual((c["outcome"], c["witness"]), ("c", row(trace, 12)["deploy"]))
            self.assertEqual((d["outcome"], d["witness"]), ("d", row(trace, 22, 2)["deploy"]))
            self.assertEqual(covered["outcome"], "Covered")
            # d survives the outstanding admission of c, the gap, the c
            # completion and the separate seal without changing writers.
            entry = receipt(trace, 22, 2)["details"][2]
            self.assertEqual(entry[0], d["witness"])
            for batch in (24, 28, 30):
                _, core, status = receipt(trace, batch)["details"]
                self.assertEqual(status, ["Claim", row(trace, 22)["deploy"]])
                self.assertEqual(core[3]["d"], entry)
                self.assertEqual(core[4], [] if batch < 30 else ["Teach", "d", row(trace, 29)["deploy"]])
            self.assertEqual(receipt(trace, 29)["details"][2], entry)
            # At 37 c finishes under an earlier claim while d runs directly.
            before, after = [receipt(trace, n)["details"][1] for n in (41, 43)]
            self.assertEqual(before[:4], after[:4])
            self.assertEqual((before[4], after[4]), ([], ["Covered", row(trace, 42)["deploy"]]))
            self.assertEqual([after[3][key][0] for key in "cd"], [row(trace, 37, q)["deploy"] for q in (1, 2)])

    def test_a_missing_verdict_stops_the_coordinator_even_with_one_known_writer(self):
        for stop in (22, 37):
            for missing in (1, 2):
                host = SlotFixture()

                def submit(requests):
                    return host.submit(requests, pending_queue=missing if host.batch + 1 == stop else None)

                with self.assertRaisesRegex(ValueError, "PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, "SlotAdmission", submit)
                self.assertEqual(host.batch, stop)
                other = 3 - missing
                raw = row(host.trace, stop, other)
                with TemporaryDirectory() as tmp:
                    path = Path(tmp)
                    host.save(path, host.trace, scenario="SlotAdmission", refused="pending")
                    result = activation_replay.diagnose(path)
                    self.assertNotIn("lessons", result)
                    self.assertEqual(result["last_complete_batch"], stop - 1)
                    survivor = result["queues"][other - 1]
                    self.assertEqual(survivor["key"], "c" if other == 1 else "d")
                    if other == 1 and stop == 22:
                        self.assertEqual(survivor["admission"], raw["deploy"])
                        self.assertNotIn("writer", survivor)
                    else:
                        self.assertEqual(survivor["writer"], raw["deploy"])
                        if other == 1:
                            self.assertEqual(survivor["admission"], row(host.trace, 34)["deploy"])
                    # Agreement on a relabelled admission, completion or d
                    # writer cannot make the surviving receipt credible.
                    for view in raw["views"].values():
                        data = view["receipts"][0]["details"]
                        if other == 1:
                            data[2] = "other"
                        else:
                            data[2][0] = "other"
                    host.save(path, host.trace, scenario="SlotAdmission", refused="pending")
                    with self.assertRaises(ValueError):
                        activation_replay.diagnose(path)

    def test_journal_detects_a_plausible_but_wrong_claim_on_all_four_readers(self):
        host = SlotFixture()
        report = host.run("SlotAdmission")
        trace = deepcopy(host.trace)
        for view in row(trace, 24)["views"].values():
            view["receipts"][0]["details"][2][1] = row(trace, 8)["deploy"]
        # A reader of the second ticket alone cannot know the first
        # ticket's claim ID. The coordinator checks the entire receipt.
        snapshot = receipt(trace, 24)
        result = slot_admission.observe(snapshot, row(trace, 24)["deploy"], run=RUN,
                                        ticket=row(trace, 19)["deploy"], program=snapshot["details"][1][2])
        self.assertEqual(result["slot"], ["Admitted", row(trace, 8)["deploy"]])
        self.assertEqual(result["commands"], [])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            host.replay(report, trace)
