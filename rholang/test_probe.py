from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from .deploy import observed, wait_receipt
from .helpers import read
from .probe import drive, verify
from .transport import ROOT, Table, validator_loss

CHECKOUT = Path(os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
UP = dict(identity="test-id", status="running", health="healthy", start="1", end="0")
DOWN = dict(UP, status="exited", health="unhealthy", end="2")
RECOVERED = dict(UP, start="3", end="2")


class MockShard(Table):
    """Exercise validation and orchestration offline, with clearly synthetic IDs."""
    mode = "shard"

    def submit(self, run, event, foreign, queue):
        row = super().submit(run, event, foreign, queue)
        return dict(row, deploy=f"{self.count:064x}", signer=("f" if foreign else "e") * 130,
                    block=f"{1000+self.count:064x}", validator=str(queue) * 130, status="finalized")


def save(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


@unittest.skipUnless((CHECKOUT / "chain_llm/fake_provider.py").is_file(), "needs dort/if fake provider")
class ProbeTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.directory = Path(workspace.name) / "new"
        out = redirect_stdout(StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def run_probe(self, transport=None, **options):
        return drive(self.directory, CHECKOUT, transport or Table(), **options)

    def test_control(self):
        summary = self.run_probe()
        self.assertEqual(summary, verify(self.directory))
        self.assertEqual((summary["mode"], summary["observations"]), ("table", 4))
        self.assertEqual([r["queue"] for r in read(self.directory / "trace.jsonl")[1:]], [3, 1, 2, 1])
        with self.assertRaises(FileExistsError):
            self.run_probe()

    def test_local_replay_cannot_claim_outage(self):
        with self.assertRaises(ValueError):
            self.run_probe(loss=True)

    def test_independent_effect_records(self):
        self.run_probe(guards=True)
        for name, field in (("provider", "request_deploy_id"), ("provider", "attempt"),
                            ("provider", "body"), ("provider", "response_body"),
                            ("inbox", "action"), ("inbox", "route"), ("inbox", "slot"),
                            ("inbox", "text")):
            path = self.directory / f"{name}.jsonl"
            row, = read(path)
            for bad in ([], [row, row], [dict(row, **{field: "wrong"})]):
                save(path, bad)
                with self.subTest(field=field), self.assertRaises(ValueError):
                    verify(self.directory)
            save(path, [row])
        self.assertEqual(verify(self.directory)["observations"], 18)

    def test_bad_prefix_does_not_trigger_a_call(self):
        transport = Table()
        submit = transport.submit

        def corrupt(*args):
            record = submit(*args)
            if record["receipt"]["kind"] == "Ask":
                record["receipt"]["route"] = "other"
            return record

        transport.submit = corrupt
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.run_probe(transport)
        self.assertFalse((self.directory / "provider.jsonl").exists())
        with self.assertRaisesRegex(ValueError, "receipt"):
            verify(self.directory)

    def test_finality_identity_and_order_controls(self):
        self.run_probe(MockShard(), guards=True)
        path = self.directory / "trace.jsonl"
        rows = read(path)
        foreign = next(i for i, r in enumerate(rows) if r.get("receipt", {}).get("kind") == "Denied")
        for index, patch_fields in (
            (1, {"status": "pending"}), (2, {"block": ""}), (2, {"term_sha256": "wrong"}),
            (3, {"deploy": rows[2]["deploy"]}), (3, {"validator": rows[2]["validator"]}),
            (4, {"queue": 2}), (4, {"signer": "a"*130}), (foreign, {"signer": rows[1]["signer"]}),
            (-1, {"receipt": rows[2]["receipt"]}), (0, {"mode": "table"})):
            bad = rows.copy()
            bad[index] = dict(rows[index], **patch_fields)
            save(path, bad)
            with self.subTest(index=index, field=list(patch_fields)), self.assertRaises(ValueError):
                verify(self.directory)
        for bad in (rows[:-1], rows + rows[-1:], rows[:2] + rows[3:]):
            save(path, bad)
            with self.assertRaises(ValueError):
                verify(self.directory)

    @patch("rholang.transport.subprocess.run")
    @patch("rholang.transport.inspect_validator", side_effect=[UP, DOWN, DOWN, RECOVERED])
    def test_outage_evidence(self, inspect, docker):
        summary = self.run_probe(MockShard(), loss=True)
        self.assertTrue(summary["loss"])
        self.assertEqual([c.args[0][1] for c in docker.call_args_list], ["stop", "start"])
        path = self.directory / "trace.jsonl"
        rows = read(path)
        self.assertEqual([r.get("outage") or r["receipt"]["kind"] for r in rows[1:]],
                         ["Installed", "before-input", "Ask", "Run", "Noted", "after-delivery", "restored"])
        rows[-2]["validator"]["end"] = "4"
        save(path, rows)
        with self.assertRaisesRegex(ValueError, "changed"):
            verify(self.directory)


class ObservationTests(unittest.TestCase):
    def test_observer_read(self):
        observer = Mock()
        deploy = SimpleNamespace(sig="request", deployer="signer", errored=False, systemDeployError="")
        block = SimpleNamespace(deploys=[deploy], blockInfo=SimpleNamespace(sender="validator", blockHash="block"))
        observer.show_block.return_value = block
        data = SimpleNamespace(par=["receipt"])
        observer.get_data_at_deploy_id.return_value = data

        def sample():
            return observed(observer, "request", "block", "signer", "validator", str)

        self.assertEqual(sample(), "receipt")
        observer.get_data_at_deploy_id.assert_called_with("request", block_hash="block")
        data.par = []
        self.assertIsNone(sample())
        data.par = ["a", "b"]
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            sample()
        data.par = ["receipt"]
        for field, new in (("sig", "another"), ("deployer", "another"), ("errored", True),
                           ("systemDeployError", "failed")):
            with patch.object(deploy, field, new), self.assertRaises(RuntimeError):
                sample()
        with patch.object(block.blockInfo, "sender", "wrong"), self.assertRaises(RuntimeError):
            sample()
        with patch.object(block.blockInfo, "blockHash", "carrier"), self.assertRaises(RuntimeError):
            sample()
        block.deploys *= 2
        with self.assertRaises(RuntimeError):
            sample()

    @patch("rholang.deploy.time.sleep")
    def test_finalized_but_empty_stops_only_after_the_read_deadline(self, sleep):
        observer = Mock()
        args = observer, "request", "block", "signer", "validator", str
        with (patch("rholang.deploy.time.monotonic", side_effect=[10, 12, 40]),
              patch("rholang.deploy.observed", return_value=None) as read):
            with self.assertRaisesRegex(TimeoutError, "request at finalized block block.*Possible stranded cell"):
                wait_receipt(*args)
            self.assertEqual(read.call_count, 2)
            sleep.assert_called_once_with(2)
        with patch("rholang.deploy.observed", side_effect=[None, "Ignored"]):
            self.assertEqual(wait_receipt(*args), "Ignored")
        observer.send_deploy.assert_not_called()

    @patch("rholang.transport.subprocess.run")
    @patch("rholang.transport.inspect_validator", side_effect=[UP, DOWN, RECOVERED])
    def test_failed_probe_restores_test_validator(self, inspect, docker):
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with validator_loss(lambda _: None):
                raise RuntimeError("interrupted")
        self.assertEqual([c.args[0] for c in docker.call_args_list],
                         [["docker", "stop", "test-id"], ["docker", "start", "test-id"]])

    @patch("rholang.transport.subprocess.run")
    @patch("rholang.transport.subprocess.check_output",
           return_value="id wrong-project validator3 running 1 2 healthy")
    def test_reject_other_project(self, inspect, docker):
        with self.assertRaisesRegex(RuntimeError, "outside"):
            with validator_loss(lambda _: None):
                self.fail("entered wrong project")
        docker.assert_not_called()
