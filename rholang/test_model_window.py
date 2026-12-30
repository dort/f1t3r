"""Four-reader fixtures for a two-client Start. No signing, submission or services."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import activation_race, activation_replay, evidence, model_counted, model_flat, model_window as window
from .test_activation_race import RUN, URI
from .test_trial_check import receipt, row
from .test_trial_collection import TrialFixture


class WindowFixture(TrialFixture):
    def __init__(self, fixture, *, reverse=False, first=1008, stride=1, scenario="ModelWindow"):
        super().__init__(reverse=reverse)
        self.controller, self.preferred = window.settings(scenario)
        self.source, self.state = fixture
        self.first, self.stride = first, stride

    def height(self, request):
        return self.first + self.stride * (self.batch - 1)

    def reply(self, request, deploy):
        term = request["term"]
        if self.batch == 1:
            assert term == self.source
            literal = term.split("installed!(", 1)[1].split(")", 1)[0]
            return json.loads(literal.replace('"uri": uri', '"uri": "' + URI + '"'))
        (run, signal), _ = json.JSONDecoder().raw_decode(term.split("entry!(", 1)[1])
        assert run == RUN and term == model_counted.command_term(run, URI, signal)
        actor = {"agent": "agent", "runner": "runner", "helper": "clientA", "owner": "clientB"}[request["role"]]
        at = self.height(request)
        linked = model_counted.convert(signal, expand=True)
        kind, self.state, effect, details = self.controller.transition(
            self.state, actor, linked, deploy, run=run, preferred=self.preferred, height=at)
        reply = dict(run=run, kind=kind, effect=effect, details=details)
        if signal[0] not in ("QueryAttempt", "ModelHistory"):
            reply.update(state=self.state[:3], height=at)
        return model_flat.pack(reply)


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = window.fixture(RUN, evidence.KEYS)
        cls.host = WindowFixture(cls.fixture)
        cls.report = cls.host.run("ModelWindow")  # reconstruct the seed from scratch
        cls.enterClassContext(patch.object(window, "repaired", return_value=cls.fixture[1]))

    def test_only_the_four_roles_and_the_scripted_repair(self):
        keys = {k: "04" + str(i) * 128 for i, k in enumerate(evidence.KEYS, 5)}
        source, seed = window.fixture(RUN, keys)
        self.assertEqual(source.count("=> role!("), 4)
        for slot, actor in (("helper", "clientA"), ("owner", "clientB"), ("agent", "agent"), ("runner", "runner")):
            self.assertEqual(source.count(f'"{keys[slot]}" => role!("{actor}")'), 1)
        self.assertIn('@height, _, _ <- blockInfo', source)
        self.assertIn('"height": height, "kind": kind', source)
        self.assertIn('actor == available.nth(2) or height > through', source)
        cell = next(line for line in source.splitlines() if line.startswith("  cell!("))
        terms = cell.removeprefix("  cell!(").removesuffix(") |")
        self.assertEqual(json.loads("[" + terms + "]"), model_flat.pack(seed[:4]))
        self.assertEqual(seed[1][:2], [2, "local-97"])
        with self.assertRaises(ValueError):
            window.fixture(RUN, dict(keys, helper=keys["owner"]))

    def test_through_h_then_both_orders_and_both_frozen_recipes(self):
        for reverse, client in ((False, "clientA"), (True, "clientB")):
            for first, stride, recipe in ((1008, 1, "Spaced1"), (1100, 6, "Compact1")):
                host = WindowFixture(self.fixture, reverse=reverse, first=first, stride=stride)
                result = host.run("ModelWindow")
                self.assertEqual(host.replay(result, host.trace), result)
                self.assertEqual((result["winner"], result["queue"], result["recipe"]), (client, 1 + reverse, recipe))
                self.assertEqual((result["spent"], result["value"]), (1, ["Ids", ["A", "C"]]))
                at = 9 if stride == 1 else 7
                self.assertEqual(result["observations"], at + 6)
                self.assertEqual(result["start"], row(host.trace, at, result["queue"])["deploy"])
                self.assertGreater(receipt(host.trace, at - 1)["details"][1], result["through"])
                if stride == 1:
                    self.assertEqual(receipt(host.trace, at - 2)["details"][1], result["through"])
                self.assertEqual([receipt(host.trace, i)["kind"] for i in range(at + 1, at + 6)],
                                 ["QueryAttempt", "Ignored", "Note", "Ignored", "ModelHistory"])
                self.assertEqual(host.state[4][3][1:3], [1, 2])
                self.assertEqual(host.state[2][0], "Offered")
                self.assertEqual(host.state[0][3][1], ["Add", ["Did", "open_tasks", result["value"]],
                                                       ["Add", ["User", "query-send"], self.fixture[1][0][3][1]]])

    def test_reported_heights_and_costs_include_both_settled_starts(self):
        # This checks the public table against a synthetic replay. There
        # are no host files, native identifiers or phlo measurements here.
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_window.md"
        rows = []
        for line in report.read_text().splitlines():
            fields = [f.strip() for f in line.strip("|").split("|")]
            if len(fields) == 9 and fields[0].isdigit():
                batch, queue, role, kind, first, carried, retry, phlo, size = fields
                rows.append((int(batch), int(queue), role, kind, int(first), int(carried), retry,
                             int(phlo.replace(",", "")), int(size.replace(",", ""))))
        self.assertEqual(len(rows), 13)
        heights = {(b, q): carried for b, q, _, _, _, carried, *_ in rows}

        class Carried(WindowFixture):
            def height(self, request):
                return heights[self.batch, request["queue"]]

            def deploy_id(self, number):
                # One set of text lengths consistent with all 13 sizes.
                width = 142 if number in (5, 6, 13) else 140
                return f"{number:0{width}x}"

        host = Carried(self.fixture)
        result = host.run("ModelWindow")
        self.assertEqual(host.replay(result, host.trace), result)
        self.assertEqual((result["through"], result["queue"], result["spent"]), (83685, 1, 1))
        self.assertEqual((heights[4, 1], heights[5, 1], heights[6, 1]), (83689, 83697, 83705))
        carried = {deploy: height for deploy, _, height in result["heights"]}
        prices = {}
        for (b, q, role, kind, first, final, retry, price, size), entry in zip(rows, host.trace, strict=True):
            slot = window.SLOTS.get(role, role)
            self.assertEqual((entry["batch"], entry["queue"], entry["role"]), (b, q, slot))
            reply = receipt(host.trace, b, q)
            self.assertEqual((reply["kind"], len(json.dumps(reply, separators=(",", ":")))), (kind, size))
            if b != 1:
                self.assertEqual(carried[entry["raw"]["deploy"]], final)
            if q == 2:
                self.assertEqual((b, first, final, retry), (7, 83713, 83718, "rejected, carried again"))
            else:
                self.assertEqual((first, retry), (final, "no"))
            prices[b, q] = price
        claim = ["clientA", row(host.trace, 7, 1)["deploy"], 83713]
        for queue in (1, 2):
            self.assertEqual(receipt(host.trace, 7, queue)["state"][2][4], claim)
        archived = receipt(host.trace, 12)["details"][1][4]
        self.assertEqual(archived[1][1][2], claim)
        self.assertEqual(archived[3][1][3], [row(host.trace, 3)["deploy"], claim[1]])
        self.assertEqual(sum(prices.values()), 3135832)
        self.assertEqual((prices[7, 1], prices[7, 2]), (218429, 186989))
        self.assertEqual(prices[7, 1] + prices[8, 1], 401201)
        self.assertEqual(sum(prices[b, 1] for b in (3, 5, 7, 8, 10)), 1379045)

        # Four matching readers cannot reconcile the loser's deploy ID
        # with the actual winner if either the retry or the archive changes.
        for batch, queue, path in ((7, 2, ("state", 2, 4)), (12, 1, ("details", 1, 4, 1, 1, 2))):
            altered = deepcopy(host.trace)
            for view in row(altered, batch, queue)["views"].values():
                record = view["receipts"][0]
                for key in path:
                    record = record[key]
                record[1] = row(host.trace, 7, 2)["deploy"]
            with self.assertRaises(ValueError):
                host.replay(result, altered)

    def test_no_start_when_heights_do_not_advance(self):
        host = WindowFixture(self.fixture, stride=0)
        with self.assertRaisesRegex(ValueError, "window still open"):
            host.run("ModelWindow")
        self.assertEqual(host.batch, 10)
        self.assertEqual(host.state[2][4], [])
        self.assertEqual(host.state[4][3], [])

    def test_four_matching_receipts_still_need_a_consistent_history(self):
        for number, queue, path, value in (
            (3, 1, ("state", 2, 3), 1013), (4, 1, ("details", 1), 1000),
            (7, 1, ("details", 2, 0, 3), 1013), (9, 1, ("height",), 1014),
            (9, 1, ("details", -2), "clientB"), (9, 2, ("kind",), "ModelStarted"),
            (10, 1, ("details", 2, 0, 2, 1), row(self.host.trace, 9, 2)["deploy"]),
            (11, 1, ("kind",), "Note"), (12, 1, ("state", 2, 1, -1), ["Ids", ["A"]]),
            (13, 1, ("effect",), ["AskModel"]), (14, 1, ("details", 1, 4, 3, 1, 1), True),
        ):
            changed = deepcopy(self.host.trace)
            for view in row(changed, number, queue)["views"].values():
                item = view["receipts"][0]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
            with self.subTest(number=number, path=path), self.assertRaises(ValueError):
                self.host.replay(self.report, changed)

    def test_pending_start_stops_before_confirmation_in_either_queue(self):
        for missing in (1, 2):
            host = WindowFixture(self.fixture)

            def submit(batch):
                return host.submit(batch, pending_queue=missing if len(batch) == 2 else None)

            with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, "ModelWindow", submit)
            self.assertEqual(host.batch, 9)
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                host.save(path, host.trace, scenario="ModelWindow", refused="pending")
                report = activation_replay.diagnose(path)
                self.assertEqual(report["last_complete_batch"], 8)
                self.assertEqual(report["queues"][missing - 1]["state"], "DEPLOY_STATE_PENDING")
                self.assertNotIn("winner", report)
