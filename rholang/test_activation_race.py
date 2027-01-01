"""In-memory reader faults and race outcomes. No client library, signing or node."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import activation_race as race, activation_replay, evidence, gslt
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
        states = {1: FINAL, 2: "DEPLOY_STATE_PENDING", 3: "DEPLOY_STATE_EXPIRED"}
        return race.observe(self.client, "id", states, lambda p: p)

    def test_keep_loses_twice_before_its_final_verdict(self):
        # Synthetic hashes for the two carriers and their rejection blocks.
        # A pending hash can point to either. Neither permits reading a receipt.
        self.status.state = 2
        for height in (43972, 43973, 43977, 43978):
            self.status.latestBlockHash = height.to_bytes(32, "big")
            self.assertEqual(self.read(), dict(deploy="id", state="DEPLOY_STATE_PENDING"))
        self.client.show_block.assert_not_called()
        self.client.get_data_at_deploy_id.assert_not_called()
        self.status.state = 1
        self.status.latestBlockHash = bytes.fromhex(self.block)
        result = dict(deploy="id", views={name: self.read() for name in race.READERS})
        self.assertEqual(race.agreed(result, "signer", "term", RUN), self.receipt)
        self.client.show_block.assert_called_with(self.block)
        self.client.get_data_at_deploy_id.assert_called_with("id", block_hash=self.block)

    def test_expired_deploy_has_no_receipt(self):
        self.status.state = 3
        self.assertEqual(self.read(), dict(deploy="id", state="DEPLOY_STATE_EXPIRED"))
        self.client.show_block.assert_not_called()
        self.client.get_data_at_deploy_id.assert_not_called()

    def test_inclusion_survives_an_unavailable_receipt_reader_but_cannot_certify_an_effect(self):
        self.client.get_data_at_deploy_id.side_effect = TimeoutError("unavailable")
        with self.assertRaises(TimeoutError):
            self.read()
        self.client.get_data_at_deploy_id.reset_mock()
        views = {node: race.observe_inclusion(self.client, "id", {1: FINAL}) for node in race.READERS}
        result = dict(deploy="id", views=views)
        race.check_inclusion(result, "signer", "term")
        self.assertTrue(all("receipts" not in view for view in views.values()))
        with self.assertRaisesRegex(ValueError, "missing receipt observations"):
            race.agreed(result, "signer", "term", RUN)
        self.client.show_block.side_effect = LookupError("block unavailable")
        with self.assertRaises(LookupError):
            race.observe_inclusion(self.client, "id", {1: FINAL})
        self.client.get_data_at_deploy_id.assert_not_called()

    def test_failed_or_unrelated_deploy_has_no_receipt(self):
        for field, value in (("errored", True), ("systemDeployError", "fail")):
            self.shown.deploys = [SimpleNamespace(**dict(vars(self.item), **{field: value}))]
            with self.assertRaisesRegex(ValueError, f"^failed deploy id in block {self.block}$"):
                self.read()
        self.shown.deploys = [SimpleNamespace(sig="other")]
        with self.assertRaisesRegex(ValueError, f"^missing deploy id in block {self.block}$"):
            self.read()
        self.shown.deploys = [self.item, self.item]
        with self.assertRaisesRegex(ValueError, f"^duplicate deploy id in block {self.block}$"):
            self.read()
        self.shown.blockInfo.blockHash = "carrier"
        with self.assertRaisesRegex(ValueError, "wrong block"):
            self.read()
        self.client.get_data_at_deploy_id.assert_not_called()

    def test_possible_stranding_requires_four_empty_reads_of_the_same_verdict(self):
        self.client.get_data_at_deploy_id.return_value = SimpleNamespace(par=[])
        views = {node: self.read() for node in race.READERS}
        result = dict(deploy="id", views=views)
        with self.assertRaisesRegex(ValueError, f"id at finalized block {self.block}.*Possible stranded cell"):
            race.agreed(result, "signer", "term", RUN)
        for change in (dict(block="other"), dict(receipts=[self.receipt]), dict(state="DEPLOY_STATE_PENDING")):
            with self.subTest(change=change), self.assertRaises(ValueError) as caught:
                race.agreed(dict(result, views=dict(views, observer=dict(views["observer"], **change))),
                            "signer", "term", RUN)
            self.assertNotIn("stranded", str(caught.exception))
        self.client.send_deploy.assert_not_called()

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

    @staticmethod
    def execute(state, request, deploy):
        term = request["term"]
        (run, signal), _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
        assert run == RUN and term == gslt.Call(signal).term(RUN, URI)
        kind, after, effect, details = evidence.transition(state, request["role"], signal, deploy)
        return dict(run=run, kind=kind, state=after, effect=effect, details=details)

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
                receipt = self.execute(self.state, batch[i], deploy)
                self.state = receipt["state"]
            view = dict(state=FINAL, block=f"{self.sent:064x}", deploy=deploy, term_sha256=digest(term),
                        signer=evidence.KEYS[role], receipts=[receipt])
            results[i] = dict(queue=batch[i]["queue"], deploy=deploy,
                              views={node: deepcopy(view) for node in race.READERS})
        return results


class ReplayTests(unittest.TestCase):
    def test_command_prints_every_host_scenario_with_only_its_summary_fields(self):
        # Keep winner and queue out of the serial results that don't have them.
        # A new menu entry must declare what its completed replay can say.
        winner = dict(winner="clientA", queue=1)
        shapes = {
            ("Keep", "Activate", "Race", *race.TRIAL_SCENARIOS): dict(winner="Kept", queue=1),
            ("ModelWindow", "ModelAtAsk", "ModelOpen", "ModelPreferred", "ModelRepairRace"): winner,
            ("PendingCall",): dict(question=1, queue=1),
            ("ModelRepairTurn",): dict(turns=1),
            ("ModelRepairCold", "ModelSpendRelease", "ModelSpendRouteAsked"): dict(reads=17),
            ("ModelSpendRace", "ModelSpendPageRace"): dict(**winner, reads=16),
            ("ModelSpendPageStop",): dict(winner="clientA", reads=16, loser_reads=1),
            tuple(race.RECHECK_MODELS): dict(reads=16, outcome="Held"),
            tuple(race.RESTART_MODELS): dict(outcome="Reported"),
            ("ModelPastResume",): dict(position=8, retained=2),
            ("ModelPast", "ModelSends"): dict(request_bytes=1024, pages=5),
            ("ModelPastPair", "ModelBuffered", "ModelRelease", "ModelRecorded",
             *race.ROW_SCENARIOS, *race.USE_SCENARIOS, *race.DRAFT_SCENARIOS): {},
        }
        self.assertCountEqual([name for names in shapes for name in names], race.SCENARIOS)
        for names, fields in shapes.items():
            for name in names:
                checked = dict(scenario=name, observations=25, **fields)
                with self.subTest(name=name), patch.object(activation_replay, "verify", return_value=checked), \
                        redirect_stdout(StringIO()) as out:
                    activation_replay.main(["fixture"])
                    self.assertRegex(out.getvalue(), r"^25 deploys checked, .+\n$")

    def record(self, order, swap=False):
        host = Fixture(order)
        journal, trace, lifecycle = [], [], {}
        number = 0

        def submit(batch):
            nonlocal number
            number += 1
            results = host.submit(batch)
            # The host records IDs before it collects the four-reader replies.
            for stage in ("prepared", "accepted"):
                for request, result in zip(batch, results, strict=True):
                    journal.append(dict(batch=number, queue=request["queue"], role=request["role"],
                                        stage=stage, deploy=result["deploy"]))
            if swap and len(batch) == 3:
                results[1], results[2] = dict(results[2], queue=2), dict(results[1], queue=3)
            for request, result in zip(batch, results, strict=True):
                trace.append(dict(batch=number, batch_size=len(batch), queue=request["queue"],
                                  role=request["role"], raw=result))
                lifecycle[result["deploy"]] = dict(events=[], unread=[])
            return results

        result = race.exercise(RUN, evidence.KEYS, "Race", submit)
        return journal, trace, dict(scenario="Race", result=result, lifecycle=lifecycle)

    def verify(self, journal, trace, outcome):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name, entries in (("sent.jsonl", journal), ("trace.jsonl", trace)):
                (directory / name).write_text("".join(json.dumps(row) + "\n" for row in entries))
            (directory / "result.json").write_text(json.dumps(outcome))
            return activation_replay.verify(directory)

    def test_identical_runner_terms_need_the_journal_to_distinguish_queues(self):
        for order in ((2, 1, 0), (1, 2, 0)):
            with self.subTest(order=order):
                journal, trace, outcome = self.record(order)
                self.assertEqual((len(journal), len(trace)), (76, 38))
                self.assertEqual(self.verify(journal, trace, outcome)["queue"], order[0] + 1)
                # The four views still agree with one another after the swap.
                # Even the summary now names the other queue. The journal did not change.
                journal, trace, outcome = self.record(order, swap=True)
                self.assertEqual(outcome["result"]["queue"], order[1] + 1)
                with self.assertRaisesRegex(ValueError, "journal mismatch at batch 25 queue 2"):
                    self.verify(journal, trace, outcome)

    def test_complete_journal_and_matching_summary_required(self):
        journal, trace, outcome = self.record((1, 2, 0))
        for bad in (journal[1:], [journal[1], journal[0], *journal[2:]],
                    [dict(journal[0], role="runner"), *journal[1:]], journal + journal[:1]):
            with self.assertRaisesRegex(ValueError, "journal mismatch"):
                self.verify(bad, trace, outcome)
        with self.assertRaisesRegex(ValueError, "extra"):
            self.verify(journal, trace + trace[:1], outcome)
        with self.assertRaisesRegex(ValueError, "lifecycle"):
            self.verify(journal, trace, dict(outcome, lifecycle={}))
        outcome["result"]["queue"] = 3
        with self.assertRaisesRegex(ValueError, "summary"):
            self.verify(journal, trace, outcome)


class OutcomeTests(unittest.TestCase):
    def test_first_carriers_can_show_three_winners(self):
        # Queue 3 wins, then 2 and 1 settle on retry. Run each original
        # command against the same authorized parent as a separate branch.
        def submit(batch):
            if len(batch) == 1:
                return host.submit(batch)
            parent = deepcopy(host.state)
            results = host.submit(batch)
            first = [host.execute(deepcopy(parent), request, result["deploy"])
                     for request, result in zip(batch, results, strict=True)]
            self.assertEqual([r["kind"] for r in first], ["Kept", "Adopted", "Adopted"])
            self.assertEqual([r["views"]["observer"]["receipts"][0]["kind"] for r in results],
                             ["Ignored", "Ignored", "Adopted"])
            if fault == "first":
                # Mislabel each loser's first block as its verdict block.
                for result, receipt in zip(results[:2], first[:2], strict=True):
                    block = "ff" + f'{result["queue"]:062x}'
                    for view in result["views"].values():
                        view.update(block=block, receipts=[deepcopy(receipt)])
            elif fault:
                keep = results[0]
                keep["views"] = {node: dict(deploy=keep["deploy"], state=fault) for node in race.READERS}
            return results

        for fault, message in (("first", "one winning"), ("DEPLOY_STATE_PENDING", "PENDING"),
                               ("DEPLOY_STATE_EXPIRED", "EXPIRED")):
            host = Fixture((2, 1, 0))
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, message):
                race.exercise(RUN, evidence.KEYS, "Race", submit)
            self.assertEqual(host.sent, 27)  # no follow-up submissions after an inconclusive race

        fault = None
        host = Fixture((2, 1, 0))
        result = race.exercise(RUN, evidence.KEYS, "Race", submit)
        self.assertEqual((result["queue"], result["winner"], result["observations"]), (3, "Adopted", 38))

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
