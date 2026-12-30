"""Offline trace and replay of the dispatch-off ModelBuffered path."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import (activation_race, activation_replay, evidence, model_buffered_race as adapter,
               model_counted, model_flat, model_window)
from .test_activation_race import RUN, URI
from .test_model_window import WindowFixture
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class BufferedFixture(TrialFixture):
    model = adapter.MODEL
    reads = adapter.READS

    def __init__(self, fixture, first=1100):
        super().__init__()
        self.source, self.state = fixture
        self.first = first

    def deploy_id(self, number):
        return str(number).zfill(142 if number % 2 else 140)

    def height(self):
        return self.first + 8 * (self.batch - 1)

    def reply(self, request, deploy):
        term, slot = request["term"], request["role"]
        if self.batch == 1:
            assert slot == "owner" and term == self.source
            literal = term.split("installed!(", 1)[1].split(")", 1)[0]
            return json.loads(literal.replace('"uri": uri', '"uri": "' + URI + '"'))
        (run, signal), _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
        assert run == RUN and term == model_counted.command_term(run, URI, signal)
        actor = "clientA" if slot == "runner" and signal[0] not in self.reads else slot
        at = self.height()
        kind, self.state, effect, details = self.model.transition(
            self.state, actor, model_counted.convert(signal, expand=True), deploy,
            run=RUN, preferred="clientA", height=at)
        reply = dict(run=RUN, kind=kind, height=at, effect=effect, details=details)
        if signal[0] not in ("QueryAttempt", *self.reads):
            reply.update(state=self.state[:3])
        return model_flat.pack(reply)


class BufferedRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = adapter.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:-1]))
        cls.host = BufferedFixture(cls.fixture)
        cls.result = cls.host.run("ModelBuffered")

    def test_four_writers_and_only_two_read_guards(self):
        keys = {role: "04" + str(i) * 128 for i, role in enumerate(evidence.KEYS, 5)}
        source, seed = adapter.fixture(RUN, keys)
        self.assertEqual(source.count("=> role!("), 4)
        for actor, slot in (("agent", "agent"), ("owner", "owner"), ("helper", "helper"), ("clientA", "runner")):
            self.assertEqual(source.count(f'"{keys[slot]}" => role!("{actor}")'), 1)
        entry = source.split("  contract entry(")[1]
        self.assertEqual(entry.count('if (actor == "clientA")'), 2)
        for pattern in ('["DeliveryStatus", target]', '["BufferedTurn", target, expected]'):
            self.assertIn('if (actor == "clientA")', entry.split(pattern)[1].split("<<- cell")[0])
        cell = next(line for line in source.splitlines() if line.startswith("  cell!("))
        fields = json.loads("[" + cell.removeprefix("  cell!(").removesuffix(") |") + "]")
        self.assertEqual(fields, model_flat.pack([*seed[:3], [seed[3], []]]))
        with self.assertRaises(ValueError):
            adapter.fixture(RUN, dict(keys, runner=keys["owner"]))

    def test_both_confirmations_and_the_following_step(self):
        for first in (100, 950, 1100):
            host = BufferedFixture(self.fixture, first)
            result = host.run("ModelBuffered")
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual(result["observations"], 26)
            self.assertEqual([kind for _, kind, _ in result["heights"]], [
                "Hear", "Ask", "QueryAttempt", "ModelStarted", "QueryAttempt", "Note", "Started", "Held",
                "Buffered", "Recorded", "Ask", "Pause", "Hear", "Ask", "QueryAttempt", "ModelStarted",
                "QueryAttempt", "Note", "Started", "Held", "Recorded", "Ask",
                "DeliveryStatus", "BufferedTurn", "BufferedTurn"])

            def writer(i):
                return row(host.trace, i, 1)["deploy"]

            self.assertEqual(result["targets"], [[1, writer(3), writer(5)], [2, writer(15), writer(17)]])
            self.assertEqual(result["buffer"], writer(10))
            self.assertEqual(result["following"], writer(23))
            self.assertEqual(receipt(host.trace, 23)["state"][2], [])
            self.assertEqual(receipt(host.trace, 24)["details"][1][-1],
                             ["OwnerConfirmed", writer(20), writer(21), writer(22)])
            trail = receipt(host.trace, 25)["details"][1][1]
            self.assertEqual([step[1] for step in trail[1]], [writer(i) for i in range(10, 16)])
            self.assertEqual(trail[2], ["Ask", writer(20), writer(21), writer(22), writer(23), first + 176])
            self.assertEqual(receipt(host.trace, 26)["details"][1],
                             ["Displaced", result["targets"][0], writer(2), writer(10)])

    def test_reported_model_buffered_receipts_and_costs(self):
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_buffered.md"
        table = report.read_text().split("## Every command")[1].split("## The same command")[0]
        rows = []
        for line in table.splitlines():
            fields = [item.strip() for item in line.strip("|").split("|")]
            if len(fields) == 7 and fields[0].isdigit():
                batch, signer, kind, at, cost, size, depth = fields
                rows.append((int(batch), signer.split()[0], kind, int(at), int(cost.replace(",", "")),
                             int(size.replace(",", "")), int(depth)))

        class Reported(BufferedFixture):
            def height(self):
                return rows[self.batch - 1][3]

            def deploy_id(self, number):
                # One synthetic fit. Receipt lengths do not identify a deploy.
                width = 142 if number in {3, 4, 8, 9, 17, 18, 19, 20, 22, 23, 25} else 140
                return str(number).zfill(width)

        def levels(value):
            # Claude counted maps as well as lists. This is decoded JSON depth.
            if isinstance(value, dict):
                value = list(value.values())
            return 1 + max(map(levels, value), default=0) if isinstance(value, list) else 0

        host = Reported(self.fixture)
        result = host.run("ModelBuffered")
        self.assertEqual(host.replay(result, host.trace), result)
        for (batch, slot, kind, at, _, size, depth), entry in zip(rows, host.trace, strict=True):
            self.assertEqual((entry["batch"], entry["role"], entry["queue"]), (batch, slot, 1))
            reply = receipt(host.trace, batch)
            self.assertEqual((reply["kind"], levels(reply), len(json.dumps(reply, separators=(",", ":")))),
                             (kind, depth, size))
            if batch > 1:
                self.assertEqual(reply["height"], at)
        costs = [r[4] for r in rows]
        self.assertEqual(sum(costs), 9197427)
        self.assertEqual((sum(costs[2:7]), sum(costs[14:19]), sum(costs[23:25])), (1552573, 1881460, 764366))
        pairs = [(i, i + 12) for i in range(3, 10)] + [(11, 22), (12, 23)]
        self.assertEqual([round(100 * (costs[j - 1] / costs[i - 1] - 1)) for i, j in pairs],
                         [25, 16, 23, 15, 22, 21, 19, 7, 9])
        self.assertEqual([len(receipt(host.trace, i)["state"][0][3][1]) for i in (3, 15)], [12, 16])
        self.assertEqual(receipt(host.trace, 12)["state"][2][0], "Buffered")
        self.assertEqual(receipt(host.trace, 23)["state"][2], [])

        # Align the synthetic Event and Step IDs. Both copies Hear before
        # their first Ask. Only the model assignment differs in that state.
        class Open(WindowFixture):
            def height(self, request):
                return (81, 89, 96, 103, 110, 118, 126, 133)[self.batch - 1]

            def deploy_id(self, number):
                return host.deploy_id(number)

        plain = Open(model_window.fixture(RUN, evidence.KEYS, "ModelOpen"), scenario="ModelOpen")
        plain.run("ModelOpen")
        self.assertEqual(receipt(plain.trace, 2)["state"], receipt(host.trace, 2)["state"])
        left, right = (receipt(trace, 3)["state"] for trace in (plain.trace, host.trace))
        self.assertEqual(left[:2], right[:2])
        self.assertEqual(left[2][:2], right[2][:2])
        self.assertEqual(left[2][2:], ["Either", 100, [], "Spaced1"])
        self.assertEqual(right[2][2:], ["clientA", 3131, [], "Compact1"])

    def test_agreement_cannot_substitute_a_writer_or_a_receipt(self):
        for batch, path, value in (
            (5, ("height",), True), (8, ("details", 0), "other"), (10, ("details", 1), "other"),
            (13, ("kind",), "Ignored"), (15, ("state", 2, 1, 1), "other"),
            (19, ("state", 2, 1, 7), ["Ids", ["A"]]), (21, ("height",), 0),
            (24, ("details", 1, -1, 1), "other"), (25, ("details", 1, 1, 2, -2), "other"),
            (26, ("details", 1, -1), "other"),
        ):
            changed = deepcopy(self.host.trace)
            for view in row(changed, batch, 1)["views"].values():
                item = view["receipts"][0]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                self.host.replay(self.result, changed)

    def test_missing_verdict_stops_at_each_command_and_read(self):
        for batch in range(2, 27):
            host = BufferedFixture(self.fixture)

            def submit(commands):
                return host.submit(commands, pending_queue=1 if host.batch + 1 == batch else None)

            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, "ModelBuffered", submit)
            self.assertEqual(host.batch, batch)
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                host.save(path, host.trace, scenario="ModelBuffered", refused="pending")
                report = activation_replay.diagnose(path)
                self.assertEqual((report["status"], report["last_complete_batch"]), ("incomplete", batch - 1))
                self.assertNotIn("following", report)
