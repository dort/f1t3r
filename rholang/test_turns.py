"""Audit the mixed schedule and the limits of a replacement helper's authority."""
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import helpers, turn_probe, turn_worker, turns
from .bound import LOCAL_KEYS
from .effects import Held
from .transport import ROOT

RUN = "ab" * 16
CHECKOUT = Path(os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))


class TurnTests(unittest.TestCase):
    def test_same_offer_two_claims(self):
        state = turns.State()
        state, _ = state.predict("agent", state.call("Hear", body="open_tasks"), "offer")
        start = state.call("Start", ref="offer", body="model")
        winner, kind = state.predict("helper", start, "won")
        self.assertEqual(kind, "Started")
        loser, _ = state.predict("helper", start, "lost")
        self.assertEqual(winner.predict("helper", start, "lost"), (winner, "Ignored"))
        self.assertEqual(winner.predict("helper", winner.call(
            "Answer", ref="offer", claim="lost", body="open_tasks"), "late"), (winner, "Ignored"))
        before = state.receipt(RUN, "Observed", "read1")
        after = winner.receipt(RUN, "Observed", "read2")
        turn_worker.confirm(before, winner.receipt(RUN, "Started", "won"), after)
        with TemporaryDirectory() as tmp, patch.object(helpers, "exchange") as send:
            channel = Mock()
            channel.recv.return_value = (loser.receipt(RUN, "Started", "lost"), after)
            with self.assertRaisesRegex(ValueError, "did not survive"):
                turn_worker.worker(channel, before, Path(tmp), None, None)
            send.assert_not_called()

    def test_later_read_must_be_distinct_and_match(self):
        state = turns.State(phase="send-ready", request="r", model_start="m", action="s", ids=["A"])
        before = state.receipt(RUN, "Observed", "before")
        after = replace(state, phase="sending", send_start="winner")
        grant = after.receipt(RUN, "Started", "winner")
        view = after.receipt(RUN, "Observed", "after")
        for change in (dict(observation="winner"), dict(observation="before"), dict(phase="send-held"),
                       dict(version=True), dict(action="stale"), dict(sendStart="lost"),
                       dict(ids=["B"]), dict(run="cd"*16), dict(kind="Ignored")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                turn_worker.confirm(before, grant, dict(view, **change))

    def test_rendering_and_commands(self):
        text = turns.install(RUN, LOCAL_KEYS)
        self.assertFalse(re.search(r"\b[A-Z]+_(?:PK|ID|ARMS)\b", text))
        self.assertIn('"observation": *actual.toString()', text)
        self.assertIn('"waiting", req, *actual.toString()', text)
        self.assertIn('"sending", req, modelStart, action, *actual.toString()', text)
        queue = text.split('"Queue", ""] =>', 1)[1].split('match [rev, active, target]', 1)[0]
        self.assertIn('pos < 2 and phase != "idle"', queue)
        arms = re.findall(r'\["([a-f0-9]{64})", "(\w+)"\] => selectRows!', text)
        self.assertCountEqual(arms, [(key, status) for key, rule in turns.selectors().items()
                                     for status in rule["include"]])
        state = turns.State()
        for call in [state.call("Inspect"), state.call("Hear", ref='"'), state.call("Other"),
                     replace(state.call("Queue"), version=True), turns.Call("Start")]:
            with self.assertRaises(ValueError):
                call.term(RUN, "rho:id:" + "a"*54)


@unittest.skipUnless((CHECKOUT / "chain_llm/fake_provider.py").is_file(), "needs dort/if fake provider")
class ReplacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.saved = Path(root.name) / "guards"
        cls.result = turn_probe.drive(cls.saved, CHECKOUT, guards=True)

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "copy"
        shutil.copytree(self.saved, self.path)
        self.log = self.path / "trace.jsonl"
        self.rows = helpers.read(self.log)
        self.views = [row["receipt"] for row in self.rows[1:]]
        self.proofs = self.path / "receipts"

    def test_no_repeated_effect_across_rollback(self):
        self.assertEqual(self.result, dict(mode="reference", observations=72, phase="idle",
                                          results=[["A"], ["A", "C"], ["A", "D"]], calls=3, deliveries=3))
        self.assertEqual(sum(r["kind"] == "Started" for r in self.views), 6)
        self.assertEqual(sum(r["kind"] == "Held" for r in self.views), 2)
        self.assertEqual([r["phase"] for r in self.views if r["kind"] == "Queued"],
                         ["model-held", "send-held"])
        for i, entry in enumerate(self.views[-1]["history"]):
            receipt, = helpers.read(self.proofs / f"{i}-inbox.jsonl")
            self.assertEqual((entry[1], receipt["route"], receipt["depends"]), (i+1, f"chat.{i}", f"input.{i}"))
            self.assertEqual(entry[3:7], [receipt[key] for key in ("request", "modelStart", "action", "sendStart")])
        before = {p: p.read_bytes() for p in self.path.rglob("*") if p.is_file()}
        with patch.object(turn_probe, "fresh_worker", side_effect=AssertionError("worker on replay")):
            self.assertEqual(turn_probe.verify(self.path), self.result)
        self.assertEqual(before, {p: p.read_bytes() for p in self.path.rglob("*") if p.is_file()})

    def test_crash_after_start_without_outcome(self):
        for slot, phase, count in [("model", "model-held", 1), ("send.0", "send-held", 2)]:
            path = self.path.parent / slot
            run = turn_probe.drive(path, CHECKOUT, stop=slot)
            self.assertEqual((run["phase"], run["calls"], run["deliveries"]), (phase, count, 1))
            rows = helpers.read(path / "trace.jsonl")
            for observation in rows[-2:]:
                view = observation["receipt"]
                self.assertEqual((view["phase"], view["version"], view["pending"]),
                                 (phase, 2, turns.packages()[2]))
                with self.assertRaises(Held):
                    turn_worker.propose(view, path / "receipts")

    def test_rejects_changed_or_missing_observation(self):
        row = next(row for row in self.rows[1:] if row["receipt"]["kind"] == "Started")
        original = row["receipt"]["modelStart"]
        for changed in ("other", None):
            row["receipt"]["modelStart"] = changed
            self.log.write_text("".join(json.dumps(r)+"\n" for r in self.rows))
            with self.assertRaisesRegex(ValueError, "unexpected controller state"):
                turn_probe.verify(self.path)
        row["receipt"]["modelStart"] = original
        self.rows.remove(row)
        self.log.write_text("".join(json.dumps(r)+"\n" for r in self.rows))
        with self.assertRaises(ValueError):
            turn_probe.verify(self.path)

    def test_rejects_wrong_claim_route_or_duplicate_receipt(self):
        path = self.proofs / "1-inbox.jsonl"
        proof, = helpers.read(path)
        for change in (dict(sendStart="lost"), dict(package=turns.packages()[0]), dict(route="chat.0"),
                       dict(text='["A"]'), dict(action="old"), dict(modelStart="lost")):
            path.write_text(json.dumps(dict(proof, **change))+"\n")
            with self.assertRaisesRegex(ValueError, "conflicting outcome"):
                turn_probe.verify(self.path)
        path.write_text((json.dumps(proof)+"\n")*2)
        with self.assertRaisesRegex(ValueError, "conflicting outcome"):
            turn_probe.verify(self.path)

    def test_new_worker_never_replays_an_old_effect(self):
        before = next(view for view in self.views if view.get("phase") == "model-ready"
                      and view["kind"] == "Observed")
        with self.assertRaisesRegex(Held, "already has external evidence"):
            turn_worker.propose(before, self.proofs)
        path = self.proofs / "0-provider.jsonl"
        evidence, = helpers.read(path)
        path.write_text(json.dumps(dict(evidence, request_deploy_id="wrong"))+"\n")
        with self.assertRaisesRegex(ValueError, "conflicting outcome"):
            turn_probe.verify(self.path)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "conflicting outcome"):
            turn_probe.verify(self.path)
