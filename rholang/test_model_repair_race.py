"""Unsigned four-slot host replay with all nine MM2 guards. No dispatch."""
from copy import deepcopy
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (activation_race, activation_replay, check_replies, evidence, model_clients, model_counted,
               model_flat, model_past_worker, model_repair_race as race, model_window,
               test_model_release_race as release, test_model_sends)
from .test_activation_race import RUN, URI
from .test_model_buffered_race import BufferedFixture
from .test_trial_check import receipt, row


class Nine(BufferedFixture):
    script = race

    def __init__(self, scenario, *, reverse=False, stride=8, heights=None):
        super().__init__(self.script.fixture(RUN, self.keys, scenario), first=2000)
        self.actors = {slot: actor for actor, slot in self.script.SLOTS[scenario].items()}
        self.reverse, self.stride = reverse, stride
        self.heights = heights

    def reply(self, request, deploy):
        if self.batch == 1:
            return super().reply(request, deploy)
        term = request["term"]
        (run, signal), _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
        assert run == RUN and term == model_past_worker.command_term(run, URI, signal)
        actor = self.actors[request["role"]]
        height = (self.first + self.batch * self.stride if self.heights is None
                  else self.heights[self.batch, request["queue"]])
        kind, self.state, effect, details = self.script.MODEL.transition(
            self.state, actor, model_counted.convert(signal, expand=True), deploy,
            run=run, height=height, preferred="clientA")
        reply = dict(run=run, kind=kind, height=height, effect=effect, details=details)
        if kind not in (*self.script.READS, "QueryAttempt"):
            reply.update(state=self.state[:3])
        return model_flat.pack(reply)


class CheckpointTests(unittest.TestCase):
    def assert_checkpoint(self, host):
        facts, store, job, decisions, index, slots, steps, trail, confirmations, pages = host.state
        initial, = re.findall(r"^  cell!\((.*)\) \|$", host.source, re.M)
        self.assertEqual(json.loads("[" + initial + "]"),
                         model_flat.pack([facts, store, job, [decisions, trail, steps]]))
        self.assertEqual(json.loads(re.search(r"^  archive!\((.*)\) \|$", host.source, re.M)[1]), model_flat.pack(index))
        entries = re.findall(r"^  @\[\*(\w+), (.*?)\]!\((.*)\) \|$", host.source, re.M)
        expected = [("notes", [[i]], slots[i]) for i in range(1, index[0] + 1)]
        expected.extend(("sends", [i], v) for i, v in slots["sends"].items())
        expected.extend(("routes", [[i]], v) for i, v in slots.get("routes", {}).items())
        expected.extend(("confirmations", list(k), v) for k, v in confirmations.items())
        expected.extend(("pages", [i], v) for i, v in pages.items())
        self.assertCountEqual([(name, json.loads("[" + k + "]"), json.loads(v)) for name, k, v in entries],
                              [(name, k, model_flat.pack(v)) for name, k, v in expected])

    def reported(self, scenario, width_hint=None, *, fixture=Nine, report="model_repair"):
        rows, result, host = self.reported_host(scenario, width_hint, fixture=fixture, report=report)
        return rows, result, host.trace

    def reported_host(self, scenario, width_hint=None, *, fixture=Nine, report="model_repair",
                      carried=()):
        """Check every public row at its execution height. The writer IDs are synthetic."""
        path = Path(__file__).resolve().parents[1] / f"docs/handoffs/claude_shard_runs_of_{report}.md"
        section = re.split(rf"^## {scenario}[:,\n]", path.read_text(), maxsplit=1, flags=re.M)[1]
        table = section.split("\n## ", 1)[0]
        rows, heights, merges = [], {}, {}
        for line in table.splitlines():
            fields = [item.strip() for item in line.strip("|").split("|")]
            if len(fields) != 9 or not fields[0].isdigit():
                continue
            batch, queue, role, kind, at, price, size, depth, merge = fields
            b, q, h, cost, length, level = (int(s.replace(",", "")) for s in (batch, queue, at, price, size, depth))
            rows.append((b, role, kind, h, cost, length, level))
            heights[b, q] = h
            merges[b, q] = merge
        self.assertEqual(len(heights), len(rows))
        # These reports list submissions in queue order. Execute the earlier
        # carrier first without renumbering either writer in the batch.
        # A single submission can also be carried after a merge. Match
        # those annotations explicitly, without inventing a second writer.
        self.assertEqual({key: label for key, label in merges.items()
                          if (key[0], 2) not in heights and label},
                         {key: "rejected, carried" for key in carried})
        orders = {}
        for (b, q), merge in merges.items():
            if (b, 2) not in heights:
                continue
            self.assertNotEqual(heights[b, 1], heights[b, 2], b)
            earlier = 1 if heights[b, 1] < heights[b, 2] else 2
            self.assertEqual(merge, "" if q == earlier else "rejected, carried", (b, q))
            orders[b] = (0, 1) if earlier == 1 else (1, 0)
        widths = width_hint

        class Reported(fixture):
            def __init__(self):
                super().__init__(scenario, heights=heights)
                self.orders.update(orders)

            def deploy_id(self, number):
                return str(number).zfill((widths or {}).get(number, 140))

        if widths is None:
            probe = Reported()
            probe.run(scenario)
            widths = release.ReleaseRaceTests().infer_widths(rows, probe.trace)
        host = Reported()
        result = host.run(scenario)
        self.assertEqual(host.replay(result, host.trace), result)
        for (b, role, kind, at, _, size, depth), (batch, queue), item in zip(rows, heights, host.trace, strict=True):
            self.assertEqual((item["batch"], item["role"], item["queue"]), (batch, role, queue))
            reply = receipt(host.trace, b, queue)
            self.assertEqual((reply["kind"], release.compact_size(reply), release.levels(reply)), (kind, size, depth), b)
            if b > 1:
                self.assertEqual(reply["height"], at)
        return rows, result, host


class NineTests(CheckpointTests):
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

    def test_carried_start_and_the_complete_cold_table(self):
        # Submission 5 is the only longer ID needed for both queues.
        rows, result, trace = self.reported("ModelRepairRace", {5: 142})
        self.assertEqual((len(rows), sum(r[4] for r in rows)), (11, 4473810))
        self.assertEqual((result["through"], result["queue"]), (19751, 1))
        self.assertEqual([r[3:5] for r in rows[6:8]], [(19777, 342476), (19781, 307661)])
        grant = [race.A, row(trace, 7, 1)["deploy"], 19777]
        for queue in (1, 2):
            self.assertEqual(receipt(trace, 7, queue)["state"][2][4], grant)
        self.assertEqual(receipt(trace, 10)["details"][1][4][1][1][2], grant)
        rows, result, _ = self.reported("ModelRepairCold")
        self.assertEqual((len(rows), sum(r[4] for r in rows)), (26, 8997494))
        self.assertEqual([sum(r[4] for r in group) for group in (rows[:1], rows[1:13], rows[13:17], rows[17:])],
                         [1367733, 3942410, 2042077, 1645274])
        self.assertEqual(sum(r[5] for r in rows[13:]), 36276)
        self.assertEqual(result["request_bytes"], [17733, 17740])

    def test_seven_comparable_turns_against_model_sends(self):
        rows, _, _ = self.reported("ModelRepairTurn")
        self.assertEqual((len(rows), sum(r[4] for r in rows)), (89, 29995021))
        sends, _ = test_model_sends.SendTests().paired_rows()
        totals, differences = [], []
        for new_end, old_end in zip(range(23, 90, 11), test_model_sends.PAUSES[1:], strict=True):
            new, old = rows[new_end-11:new_end], sends[old_end-11:old_end]
            self.assertEqual([r[1:3] for r in new], [r[1:3] for r in old])
            totals.append(sum(r[4] for r in new))
            differences.append([a[4] - b[4] for a, b in zip(new, old, strict=True)])
            self.assertEqual([r[2] for r, delta in zip(new, differences[-1]) if delta < 0], ["Started"])
        self.assertEqual(totals, [3481124, 3479935, 3479135, 3475809, 3482260, 3478231, 3478783])
        self.assertEqual(sum(map(sum, differences)), 1902042)
        self.assertEqual(sum(d[6] for d in differences), -38049)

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
        self.assertEqual((len(host.state[-1]), host.state[4][0]), (11, 10))
        self.assert_checkpoint(host)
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
