"""In-memory reader faults and race outcomes. No client library, signing or node."""
from copy import deepcopy
from itertools import permutations
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from . import activation_race as race, evidence, gslt
from .deploy import digest

RUN = "6" * 32
URI = "rho:id:" + "a" * 54
FINAL = "DEPLOY_STATE_FINALIZED"


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.status = SimpleNamespace(state=1, latestBlockHash=bytes.fromhex("bc" * 32))
        self.block = self.status.latestBlockHash.hex()
        self.client.deploy_finalization_status.return_value = self.status
        self.item = SimpleNamespace(sig="id", deployer="signer", term="term", errored=False, systemDeployError="")
        self.shown = SimpleNamespace(blockInfo=SimpleNamespace(blockHash=self.block), deploys=[self.item])
        self.client.show_block.return_value = self.shown
        self.receipt = dict(run=RUN, kind="Ignored")
        self.client.get_data_at_deploy_id.return_value = SimpleNamespace(par=[self.receipt])

    def read(self):
        return race.observe(self.client, "id", {1: FINAL, 2: "DEPLOY_STATE_PENDING"}, lambda p: p)

    def test_read_only_the_block_of_the_final_verdict(self):
        self.status.state = 2
        self.assertEqual(self.read(), dict(deploy="id", state="DEPLOY_STATE_PENDING"))
        self.client.show_block.assert_not_called()
        self.client.get_data_at_deploy_id.assert_not_called()
        self.status.state = 1
        result = dict(deploy="id", views={name: self.read() for name in race.READERS})
        self.assertEqual(race.agreed(result, "signer", "term", RUN), self.receipt)
        self.client.show_block.assert_called_with(self.block)
        self.client.get_data_at_deploy_id.assert_called_with("id", block_hash=self.block)

    def test_failed_or_unrelated_deploy_has_no_receipt(self):
        for field, value in (("errored", True), ("systemDeployError", "fail"), ("sig", "other")):
            self.shown.deploys = [SimpleNamespace(**dict(vars(self.item), **{field: value}))]
            with self.assertRaisesRegex(ValueError, "failed deploy"):
                self.read()
        self.shown.deploys = [self.item, self.item]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.read()
        self.shown.blockInfo.blockHash = "carrier"
        with self.assertRaisesRegex(ValueError, "wrong block"):
            self.read()
        self.client.get_data_at_deploy_id.assert_not_called()

    def test_no_majority_or_partial_acceptance(self):
        original = self.read()
        for node in race.READERS:
            for fault in (None, dict(deploy="other"), dict(block="carrier"), dict(signer="other"),
                          dict(term_sha256="wrong"), dict(state="DEPLOY_STATE_PENDING"),
                          dict(state="DEPLOY_STATE_EXPIRED"), dict(receipts=[]),
                          dict(receipts=[self.receipt] * 2), dict(receipts=[dict(run=RUN, kind="Adopted")])):
                views = dict.fromkeys(race.READERS, original)
                if fault is None:
                    del views[node]
                else:
                    views[node] = dict(original, **fault)
                with self.subTest(node=node, fault=fault), self.assertRaises(ValueError):
                    race.agreed(dict(deploy="id", views=views), "signer", "term", RUN)


class Fixture:
    """Only the fake host knows the execution order and Python transition table."""

    def __init__(self, order=(0, 1, 2)):
        self.order = order
        self.state = [gslt.initial(), [], []]
        self.sent = 0

    def submit(self, batch):
        n = len(batch)
        assert [r["queue"] for r in batch] == list(range(1, n + 1))
        if n > 1:
            assert [r["role"] for r in batch] == ["owner", "runner", "runner"]
            assert batch[1]["term"] == batch[2]["term"]
        results = [None] * n
        for i in self.order if n > 1 else (0,):
            role, term = batch[i]["role"], batch[i]["term"]
            self.sent += 1
            deploy = f"{self.sent:0128x}"
            if self.sent == 1:
                assert role == "owner" and term == evidence.install(RUN, evidence.KEYS)
                receipt = dict(run=RUN, kind="Installed", uri=URI, version=1)
            else:
                envelope, _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
                run, signal = envelope
                assert run == RUN and term == gslt.Call(signal).term(RUN, URI)
                kind, self.state, effect, details = evidence.transition(self.state, role, signal, deploy)
                receipt = dict(run=run, kind=kind, state=self.state, effect=effect, details=details)
            view = dict(state=FINAL, block=f"{self.sent:064x}", deploy=deploy, term_sha256=digest(term),
                        signer=evidence.KEYS[role], receipts=[receipt])
            results[i] = dict(queue=batch[i]["queue"], deploy=deploy,
                              views={node: deepcopy(view) for node in race.READERS})
        return results


class OutcomeTests(unittest.TestCase):
    def test_controls_and_all_six_orderings(self):
        for scenario in ("Keep", "Activate", "Race"):
            for order in permutations(range(3)) if scenario == "Race" else [(0, 1, 2)]:
                with self.subTest(scenario=scenario, order=order):
                    host = Fixture(order)
                    result = race.exercise(RUN, evidence.KEYS, scenario, host.submit)
                    adopted = scenario == "Activate" or (scenario == "Race" and order[0] != 0)
                    self.assertEqual(result["winner"], "Adopted" if adopted else "Kept")
                    self.assertEqual(result["queue"], order[0] + 1)
                    self.assertEqual(result["observations"], host.sent)
                    self.assertEqual(result["grants"], dict(Started=0, Authorized=1,
                                                            Adopted=int(adopted), Kept=int(not adopted)))
                    self.assertEqual(result["offers"], dict(AskModel=8, RunTool=3 if adopted else 4))
                    self.assertEqual(result["next_lesson"], "Attention" if adopted else "Open")

    def test_reject_bad_setup_or_race_even_if_final_rule_is_correct(self):
        for fault, message in (("setup", "PENDING"), ("loser", "disagrees"), ("reused", "duplicate"),
                               ("queue", "wrong submission"), ("double", "one winning"),
                               ("silent", "one winning"), ("effect", "unexpected")):
            host = Fixture((1, 2, 0))

            def submit(batch):
                results = host.submit(batch)
                if fault == "setup" and host.sent == 2:
                    results[0]["views"]["observer"]["state"] = "DEPLOY_STATE_PENDING"
                if len(batch) == 3:
                    loser = results[2]
                    if fault == "reused":
                        results[2] = dict(results[1], queue=3)
                    if fault == "queue":
                        results[2], results[1] = results[1], results[2]
                    if fault == "loser":
                        loser["views"]["validator3"]["receipts"][0]["kind"] = "Adopted"
                    for name in race.READERS:
                        record = loser["views"][name]["receipts"][0]
                        if fault == "double":
                            record["kind"] = "Adopted"
                        if fault == "silent":
                            results[1]["views"][name]["receipts"][0]["kind"] = "Ignored"
                        if fault == "effect":
                            record["effect"] = ["RunTool", ["Zero"], "Open"]
                return results

            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, message):
                race.exercise(RUN, evidence.KEYS, "Race", submit)
            if fault == "setup":
                self.assertEqual(host.sent, 2)
