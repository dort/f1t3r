"""Unsigned RouteAsked host transcripts, independently checked against GSLT and MM2."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import activation_race, activation_replay, model_flat, model_spend_route_asked as asked
from . import model_spend_route_asked_race as script, model_window
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_release_race import compact_size, levels
from .test_model_repair_race import CheckpointTests
from .test_model_return import broken_relay_evidence
from .test_model_spend_page_race import PageHost
from .test_model_spend_route_asked import AskedFixture, evidence
from .test_trial_check import receipt, row

NAME = "ModelSpendRouteAsked"


class Host(PageHost):
    script = script


class AskedRaceTests(CheckpointTests):
    @classmethod
    def setUpClass(cls):
        repaired = model_window.repaired(RUN)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=repaired))
        cls.host = Host(NAME)
        cls.seed = cls.host.state
        cls().assert_checkpoint(cls.host)
        cls.result = cls.host.run(NAME)

    def test_reported_rows_and_replay_command(self):
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_spend_route_asked.md"
        rows = []
        for line in report.read_text().splitlines():
            fields = [s.strip() for s in line.strip("|").split("|")]
            if len(fields) == 7 and fields[0].isdigit():
                b, role, kind, *values = fields
                rows.append((int(b), role, kind, *(int(s.replace(",", "")) for s in values)))
        self.assertEqual([r[0] for r in rows], list(range(1, 26)))
        costs = [r[4] for r in rows]
        self.assertEqual((sum(costs), sum(costs[8:]), max(costs)), (14847834, 9970569, costs[8]))

        class Reported(Host):
            def deploy_id(self, number):
                # One synthetic fit to the published whole rows. No native IDs.
                wide = {1, 3, 4, 6, 7, 9, 11, 12, 15, 17, 18, 20, 21, 22, 24}
                return str(number).zfill(142 if number in wide else 140)

        host = Reported(NAME, heights={(r[0], 1): r[3] for r in rows})
        result = host.run(NAME)
        self.assertEqual(len(host.source.encode()), 354249)
        for (b, role, kind, at, _, size, depth), item in zip(rows, host.trace, strict=True):
            reply = receipt(host.trace, b)
            self.assertEqual((item["batch"], item["queue"], item["role"], reply["kind"]), (b, 1, role, kind))
            self.assertEqual((compact_size(item), levels(item)), (size, depth), b)
            if b > 1:
                self.assertEqual(reply["height"], at)
        journal = receipt(host.trace, 9)["details"][1][1][2][1]
        added = [[rows[i - 1][2], row(host.trace, i)["deploy"], rows[i - 1][3]] for i in (2, 5, 6)]
        self.assertEqual(journal, self.seed[7][1] + added)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            host.save(path, host.trace, scenario=NAME, result=result)
            with redirect_stdout(StringIO()) as out:
                activation_replay.main([tmp])
            self.assertEqual(out.getvalue(), "25 deploys checked, journal and both earlier requests matched "
                             "in 17 reads, question 43 open\n")
            host.save(path, host.trace, scenario=NAME, result=dict(result, reads=16))
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err, \
                    self.assertRaises(SystemExit) as error:
                activation_replay.main([tmp])
            self.assertEqual((error.exception.code, out.getvalue()), (2, ""))
            self.assertIn("replayed result differs from host summary", err.getvalue())

    def test_only_slot_for_each_writer_and_no_dispatch(self):
        host = self.host
        self.assertEqual(set(script.SLOTS), set(activation_race.ROUTE_MODELS))
        self.assertEqual(host.actors, dict(agent="agent", helper="helper", owner="clientA", runner="runner"))
        self.assertEqual(host.source.count("=> role!("), 9)
        for slot, actor in host.actors.items():
            self.assertEqual(host.source.count(f'"{host.keys[slot]}" => role!("{actor}")'), 1)
        self.assertEqual(host.replay(self.result, host.trace), self.result)
        self.assertEqual((self.result["observations"], self.result["reads"]), (25, 17))
        self.assertEqual([r[1] for r in self.result["heights"]],
                         ["Ask", "LateAnswer", "Ignored", "Pause", "Hear", "RouteAsked", "Ask",
                          "RouteAsked", "SpendPrior", "PastPage", "PastPage", *["RepairPage"] * 3,
                          "PastPair", *["PastPage"] * 9])
        for field, number in zip(("local", "late", "pause", "resume", "ask"), (2, 3, 5, 6, 8)):
            self.assertEqual(self.result[field], row(host.trace, number)["deploy"])
        self.assertEqual(host.commands[3, 1], host.commands[4, 1])
        self.assertEqual(receipt(host.trace, 7)["details"][1], [])
        self.assertEqual(receipt(host.trace, 8)["state"][2][4], [])
        self.assertTrue(all(receipt(host.trace, i)["effect"] == ["Quiet"] for i in range(3, 26)))

    def test_compiled_steps_on_either_side_of_the_late_answer(self):
        host = self.host
        arms = host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()
        before = model_flat.pack(self.seed[0])
        for i, role, signal in ((2, "agent", ["Step"]), (5, "helper", host.commands[5, 1]),
                                (6, "agent", ["Event", "query-send"]), (8, "agent", ["Step"])):
            result, = (out for arm in arms if (out := emitted(arm.strip(), role, before, signal)))
            actual = receipt(host.trace, i)
            after = deepcopy(actual["state"][0])
            if i == 5:
                after[3][1] = actual["details"][1]  # GSLT Pause before sealing
            self.assertEqual(result[:2], [actual["kind"], after])
            before = actual["state"][0]
        for i in (3, 4):
            self.assertEqual(receipt(host.trace, i)["state"], receipt(host.trace, 2)["state"])

    def test_unchanged_prompt_cannot_substitute_for_the_resume_writer(self):
        host = self.host
        # Rebuild the two original requests before looking at the reader replies.
        prefix = script.Prefix(RUN, [*model_window.repaired(RUN), *script.MODEL.initial()[6:]],
                               controller=script.MODEL)
        prefix.hold_41()
        grants = [SimpleNamespace(receipt=dict(details=won), request=dict(payload=body))
                  for won, body in zip(prefix.verdicts[-2:], prefix.requests[-2:])]
        self.assertEqual([len(g.request["payload"]) for g in grants], self.result["request_bytes"])
        saved, initial, _ = self.seed[7]
        rows = initial + [[receipt(host.trace, i)["kind"], row(host.trace, i)["deploy"],
                           receipt(host.trace, i)["height"]] for i in (2, 5, 6)]
        turn = SimpleNamespace(saved=saved, rows=rows, page=receipt(host.trace, 5)["details"], source=saved[1],
                               command=host.commands[6, 1], writer=self.result["resume"])
        ref = AskedFixture().written(host.state, self.result["ask"], receipt(host.trace, 8)["height"],
                                     receipt(host.trace, 9)["height"])

        def compare(trace):
            batches = iter(range(9, 26))

            def read(commands):
                i = next(batches)
                self.assertEqual(commands, [("runner", host.commands[i, 1])])
                return [(receipt(trace, i), row(trace, i)["deploy"])]

            proof = asked.recover(RUN, read, [], capacity=CAPACITY)
            self.assertEqual(proof["asked"]["prompt"], ref.prompt)
            self.assertEqual([proof[k]["request_body"] for k in ("first", "second")],
                             [g.request["payload"].hex() for g in grants])
            return evidence(*grants, turn, ref, receipt(trace, 9)["details"][1], proof)

        facts, expected = compare(host.trace)
        cases = [(facts, expected), *broken_relay_evidence(facts)]
        for missing in (False, True):
            altered = deepcopy(host.trace)
            for view in row(altered, 9)["views"].values():
                header = view["receipts"][0]["details"][1][1]
                if missing:
                    header[2] = []
                else:
                    header[2][1][4][1] = row(altered, 4)["deploy"]  # Ignored duplicate
            cases.append((compare(altered)[0], None))
            with self.assertRaises(ValueError):
                host.replay(self.result, altered)
        if os.getenv("MORK_BIN"):
            # MORK symbols are limited to 63 bytes. Preserve equality of the
            # full fixture writers across facts and the expected result.
            names = {}

            def short(row):
                return tuple(names.setdefault(v, f"writer{len(names)}") if len(v) > 63 else v for v in row)

            compact = [([short(r) for r in facts], short(action) if action else None) for facts, action in cases]
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_asked.mm2", compact)
            self.assertEqual(counts, dict(Resume=1, withheld=len(cases) - 1))

    def test_pending_joint_read_stops_before_spend_prior(self):
        host = Host(NAME)

        def submit(batch):
            return host.submit(batch, pending_queue=1 if host.batch == 8 else None)

        with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING") as error:
            activation_race.exercise(RUN, host.keys, NAME, submit)
        self.assertEqual(host.batch, 9)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            host.save(path, host.trace, scenario=NAME, refused=str(error.exception))
            report = activation_replay.diagnose(path)
            self.assertEqual((report["status"], report["last_complete_batch"]), ("incomplete", 8))
            with redirect_stdout(StringIO()) as out, self.assertRaises(SystemExit) as error:
                activation_replay.main(["--stopped", tmp])
            self.assertEqual(error.exception.code, 1)
            self.assertIn('"status": "incomplete"', out.getvalue())
