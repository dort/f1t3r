"""Unsigned four-slot host replay with all nine MM2 guards. No dispatch."""
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (activation_race, activation_replay, check_replies, evidence, model_clients, model_counted,
               model_flat, model_past_worker, model_repair_race as race, model_window)
from .test_activation_race import RUN, URI
from .test_model_buffered_race import BufferedFixture
from .test_trial_check import receipt, row


class Nine(BufferedFixture):
    def __init__(self, scenario, *, reverse=False, stride=8):
        super().__init__(race.fixture(RUN, self.keys, scenario), first=2000)
        self.actors = {slot: actor for actor, slot in race.SLOTS[scenario].items()}
        self.reverse, self.stride = reverse, stride

    def reply(self, request, deploy):
        if self.batch == 1:
            return super().reply(request, deploy)
        term = request["term"]
        (run, signal), _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
        assert run == RUN and term == model_past_worker.command_term(run, URI, signal)
        actor = self.actors[request["role"]]
        height = self.first + self.batch * self.stride
        kind, self.state, effect, details = race.MODEL.transition(
            self.state, actor, model_counted.convert(signal, expand=True), deploy,
            run=run, height=height, preferred="clientA")
        reply = dict(run=run, kind=kind, height=height, effect=effect, details=details)
        if kind not in (*race.READS, "QueryAttempt"):
            reply.update(state=self.state[:3])
        return model_flat.pack(reply)


class NineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed = model_window.repaired(RUN)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=seed))

    def test_host_and_role_arms(self):
        self.assertEqual(set(race.SLOTS), set(activation_race.REPAIR_MODELS))
        for scenario in race.SLOTS:
            self.assertIn(scenario, activation_race.SCENARIOS)
            roles = race.identities(evidence.KEYS, scenario)
            self.assertEqual(set(roles), set(model_clients.KEYS))
            self.assertEqual(len(set(roles.values())), 9)
            source = race.MODEL.install(RUN, roles, preferred=race.A)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn('@[*sends, position]!', source)
            self.assertIn('repairRelease!(facts, store, job, journal, index', source)
            for role, key in roles.items():
                self.assertEqual(source.count(f'"{key}" => role!("{role}")'), 1)
            with self.assertRaises(ValueError):
                race.fixture(RUN, dict(evidence.KEYS, helper=evidence.KEYS["owner"]), scenario)

    def test_eight_plain_turns_seal_seven_grants(self):
        host = Nine("ModelRepairTurn")
        result = host.run("ModelRepairTurn")
        self.assertEqual((result["observations"], result["turns"]), (89, 8))
        self.assertEqual(len(host.state[5]["sends"]), 7)
        self.assertEqual(list(host.state[4][2]), ["Send"])
        for i in range(8):
            base = 2 + 11 * i
            self.assertEqual([receipt(host.trace, base + j)["kind"] for j in range(11)],
                             ["Hear", "Ask", "QueryAttempt", "ModelStarted", "QueryAttempt", "Note",
                              "Started", "Held", "Recorded", "Ask", "Pause"])
        self.assertEqual(host.replay(result, host.trace)["turns"], 8)

    def test_both_queues_need_the_same_settled_grant(self):
        for reverse in (False, True):
            host = Nine("ModelRepairRace", reverse=reverse, stride=1)
            result = host.run("ModelRepairRace")
            self.assertEqual(result["winner"], model_clients.CLIENTS[int(reverse)])
            self.assertEqual(host.replay(result, host.trace)["queue"], 1 + reverse)
            batch, = {r["batch"] for r in host.trace if r["batch_size"] == 2}
            loser = 2 - reverse
            self.assertEqual(receipt(host.trace, batch, loser)["kind"], "Ignored")
            altered = deepcopy(host.trace)
            for view in row(altered, batch, loser)["views"].values():
                view["receipts"][0]["state"][2][4][1] = view["deploy"]
            with self.assertRaises(ValueError):
                host.replay(result, altered)
        host = Nine("ModelRepairRace", stride=0)
        with self.assertRaisesRegex(ValueError, "window still open"):
            host.run("ModelRepairRace")
        self.assertEqual(host.state[4][3], [])

    def test_pending_start_or_absent_cold_reader_cannot_finish(self):
        for name, missing in (("ModelRepairRace", 1), ("ModelRepairRace", 2), ("ModelRepairCold", 1)):
            host = Nine(name)

            def submit(batch):
                stop = len(batch) == 2 or host.batch == 13
                return host.submit(batch, pending_queue=missing if stop else None)

            with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, name, submit)
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                host.save(path, host.trace, scenario=name, refused="pending")
                report = activation_replay.diagnose(path)
                self.assertEqual(report["last_complete_batch"], host.batch - 1)
                self.assertEqual(report["queues"][missing - 1]["state"], "DEPLOY_STATE_PENDING")
                self.assertNotIn("winner", report)
                self.assertNotIn("request_bytes", report)

    def test_cold_prefix_and_both_fresh_reports(self):
        host = Nine("ModelRepairCold")
        facts, store, job, decisions, index, slots, steps, trail, confirmations, pages = host.state
        self.assertEqual((len(pages), index[0]), (11, 10))
        initial, = re.findall(r"^  cell!\((.*)\) \|$", host.source, re.M)
        self.assertEqual(json.loads("[" + initial + "]"),
                         model_flat.pack([facts, store, job, [decisions, trail, steps]]))
        self.assertEqual(json.loads(re.search(r"^  archive!\((.*)\) \|$", host.source, re.M)[1]), model_flat.pack(index))
        entries = re.findall(r"^  @\[\*(\w+), (.*?)\]!\((.*)\) \|$", host.source, re.M)
        expected = [("notes", [[i]], slots[i]) for i in range(1, 11)]
        expected.extend(("sends", [i], v) for i, v in slots["sends"].items())
        expected.extend(("confirmations", list(k), v) for k, v in confirmations.items())
        expected.extend(("pages", [i], v) for i, v in pages.items())
        self.assertCountEqual([(name, json.loads("[" + k + "]"), json.loads(v)) for name, k, v in entries],
                              [(name, k, model_flat.pack(v)) for name, k, v in expected])
        result = host.run("ModelRepairCold")
        self.assertEqual((result["observations"], result["reads"]), (26, 13))
        self.assertEqual([receipt(host.trace, i)["kind"] for i in range(14, 27)],
                         ["RepairRelease", "RepairPage", "RepairPage", "PastPair"] + ["PastPage"] * 9)
        self.assertEqual(host.replay(result, host.trace)["request_bytes"], result["request_bytes"])
        self.assertEqual(host.state[2][0], "Reported")
        for i in (14, 15, 16, 17, 26):
            changed = deepcopy(host.trace)
            for view in row(changed, i)["views"].values():
                view["receipts"][0]["details"][1] = []
            with self.assertRaises(ValueError):
                host.replay(result, changed)
