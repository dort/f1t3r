"""Synthetic six-role observations. No signing, node execution or external calls."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race, activation_replay, gslt, handover
from .test_activation_race import Fixture, RUN, URI
from .test_handover import HandoverFixture
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class TransferFixture(TrialFixture):
    keys = handover.KEYS
    hold = False

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == handover.installation(RUN, self.keys)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        if self.batch == 2:
            reviewed = Fixture.execute(self.state, request, deploy)
            self.model = HandoverFixture(reviewed["state"], [])
            return reviewed
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        assert run == RUN and request["term"] == gslt.Call(signal).term(run, URI)
        f = self.model
        reply = f.command(request["role"], signal, deploy)
        if self.hold and reply["kind"] == "Complete":
            # A deliberate private cut. No claim that two deploys can interleave here.
            self.result = f.slots.pop("Replace")
        elif self.hold and reply["kind"] == "Assigned" and "Replace" in f.debits:
            if not f.finish(f.epoch, "Replace", self.result):
                raise AssertionError("lost the return after transfer")
        return reply


PAIR = 16


class TransferScheduleTests(unittest.TestCase):
    def test_spend_first_transfer_first_and_an_explicit_cut(self):
        for reverse, hold, expected in ((False, False, "Stored"), (True, False, "Unspent"),
                                        (False, True, "Admitted")):
            f = TransferFixture(reverse=reverse)
            f.hold = hold
            result = f.run("HandoverLast")
            self.assertEqual(result["at_transfer"], expected)
            self.assertEqual(result["observations"], 20 if reverse else 18)
            self.assertEqual(result["transfer"], row(f.trace, PAIR, 2)["deploy"])
            self.assertEqual(result["replace_writer"], row(f.trace, PAIR + 2 if reverse else PAIR)["deploy"])
            self.assertEqual(f.replay(result, f.trace), result)
            self.assertEqual(f.model.record()[2][2], [])
            self.assertEqual(f.model.state, f.model.snapshot)
            self.assertEqual(f.model.holder, "B")
            for batch in range(11, 15):
                self.assertEqual(receipt(f.trace, batch)["kind"], "Ignored")
        self.assertNotIn("HandoverLast", activation_race.SCENARIOS)
        with self.assertRaisesRegex(ValueError, "six distinct"):
            TrialFixture().run("HandoverLast")

    def test_unanimous_corruption_of_either_book_or_the_trial_stops_replay(self):
        f = TransferFixture()
        result = f.run("HandoverLast")
        for batch, queue in ((PAIR, 2), (PAIR, 1), (PAIR + 1, 1)):
            trace = deepcopy(f.trace)
            for view in row(trace, batch, queue)["views"].values():
                reply, = view["receipts"]
                if reply["kind"] == "Complete":
                    reply["details"][2] = "other"
                else:
                    reply["details"][1][2][3]["Keep"] = "other"
            with self.assertRaises(ValueError):
                f.replay(result, trace)

    def test_missing_either_verdict_stops_before_the_successor_read(self):
        for reverse in (False, True):
            for queue in (1, 2):
                for expired in (False, True):
                    f = TransferFixture(reverse=reverse)

                    def submit(batch):
                        result = f.submit(batch, pending_queue=queue if expired and len(batch) == 2 else None)
                        if len(batch) == 2:
                            raw = result[queue - 1]
                            state = "DEPLOY_STATE_EXPIRED" if expired else "DEPLOY_STATE_PENDING"
                            for node in raw["views"]:
                                raw["views"][node] = dict(deploy=raw["deploy"], state=state)
                        return result

                    with self.assertRaisesRegex(ValueError, "PENDING|EXPIRED"):
                        activation_race.exercise(RUN, f.keys, "HandoverLast", submit)
                    self.assertEqual(f.batch, PAIR)
                    with TemporaryDirectory() as tmp:
                        path = Path(tmp)
                        f.save(path, f.trace, scenario="HandoverLast", refused="missing verdict")
                        diagnosis = activation_replay.diagnose(path)
                        self.assertEqual(diagnosis["last_complete_batch"], PAIR - 1)
                        self.assertNotIn("receipt_kind", diagnosis["queues"][queue - 1])
                        if not expired and (queue == 1) != reverse:
                            # A surviving debit rules out expiry of A. A's refusal
                            # rules out expiry of the competing transfer here.
                            for view in row(f.trace, PAIR, queue)["views"].values():
                                view["state"] = "DEPLOY_STATE_EXPIRED"
                            f.save(path, f.trace, scenario="HandoverLast", refused="missing verdict")
                            with self.assertRaisesRegex(ValueError, "surviving handover receipt"):
                                activation_replay.diagnose(path)
                            for view in row(f.trace, PAIR, queue)["views"].values():
                                view["state"] = "DEPLOY_STATE_PENDING"
                        for view in row(f.trace, PAIR, 3 - queue)["views"].values():
                            view["receipts"][0]["details"] = ["wrong"]
                        f.save(path, f.trace, scenario="HandoverLast", refused="missing verdict")
                        with self.assertRaisesRegex(ValueError, "surviving handover receipt"):
                            activation_replay.diagnose(path)
