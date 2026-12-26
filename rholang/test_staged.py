from contextlib import redirect_stdout
from dataclasses import asdict, replace
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .effects import Held, Journal
from .helpers import read
from .staged import Command, Progress, term
from .staged_probe import drive, evaluate, recover, rows, verify
from .transport import ROOT

CHECKOUT = Path(os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
RUN = "a" * 32


class Rules(unittest.TestCase):
    def test_reachable_states(self):
        table = rows(RUN)
        self.assertEqual(len(table), 10)
        valid = [
            Command("Hear", "input", "ping." + RUN),
            Command("Ask", "model"),
            Command("Start", "model", ref="ask"),
            Command("Unknown", "model", ref="ask"),
            Command("Send", "send.0", "pong." + RUN, "ask"),
            Command("Start", "send.0", ref="run"),
            Command("Unknown", "send.0", ref="run"),
            Command("Result", "send.0", "SUCCESS", "run"),
        ]
        commands = {Command("Answer", "model", "pong." + RUN, "ask")}
        for cmd in valid:
            commands.add(cmd)
            for mutation in (dict(depends=""), dict(event="other"), dict(route="other"),
                             dict(version=2), dict(attempt=2), dict(body="other"),
                             dict(slot="send.1"), dict(ref="")):
                commands.add(replace(cmd, **mutation))
            # Host checks the original grant ID before offering a Start to the cell.
            if cmd.op != "Start":
                commands.add(replace(cmd, ref="other"))
        todo = [Progress()]
        seen = set()
        while todo:
            state = todo.pop()
            if state in seen:
                continue
            seen.add(state)
            for cmd in commands:
                actual = evaluate(table, state, cmd)
                self.assertEqual(actual, state.step(RUN, cmd), (state, cmd))
                after, kind = actual
                if kind == "Started":
                    self.assertEqual(evaluate(table, after, cmd), (after, "Ignored"))
                if after not in seen:
                    todo.append(after)
        self.assertEqual(len(seen), 9)

    def test_signer_scopes_the_name(self):
        caller = term(RUN, Command("Ask", "model"))
        self.assertIn(f'@["f1t3r.stage.{RUN}", *installer]', term(RUN, None))
        address, payload = caller.split("!(")
        self.assertIn(f'@["f1t3r.stage.{RUN}", *signer]', address)
        self.assertNotIn("*signer", payload)

    def test_bad_envelopes(self):
        for field in [dict(version=True), dict(attempt=-1), dict(ref='"'), dict(op="")]:
            with self.assertRaises(ValueError):
                term(RUN, Command(**dict(asdict(Command("Ask", "model")), **field)))


@unittest.skipUnless((CHECKOUT / "chain_llm/fake_provider.py").is_file(), "needs dort/if fake provider")
class Restart(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.copy = Path(work.name)
        self.original = self.copy / "worker"
        with redirect_stdout(StringIO()):
            self.summary = drive(self.original, CHECKOUT)
        self.rows = read(self.original / "trace.jsonl")
        self.run = self.summary["run"]

    def prefix(self, count):
        (self.copy / "trace.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in self.rows[:count + 1]))

    def evidence(self, name, **change):
        path = name + ".jsonl"
        entry, = read(self.original / path)
        (self.copy / path).write_text(json.dumps(dict(entry, **change)) + "\n")

    def test_replacement_without_original_journal(self):
        self.assertEqual(verify(self.original), self.summary)
        self.assertEqual(self.summary["observations"], 7)
        self.prefix(2)
        self.assertEqual(recover(self.copy), Command("Ask", "model"))
        for n, slot, name, key in ((3, "model", "provider", "request_deploy_id"),
                                   (5, "send.0", "inbox", "action")):
            self.prefix(n)
            grant = self.rows[n]["deploy"]
            self.assertEqual(recover(self.copy), Command("Start", slot, ref=grant))
            self.prefix(n + 1)
            with self.assertRaises(Held):
                recover(self.copy)
            self.evidence(name, **{key: "other"})
            with self.assertRaises(Held):
                recover(self.copy)
            self.evidence(name)
            self.assertEqual(asdict(recover(self.copy)), self.rows[n + 2]["command"])
        self.prefix(7)
        self.assertIsNone(recover(self.copy))
        self.assertFalse((self.copy / "effects.json").exists())

    def test_wrong_start_and_missing_prefix(self):
        self.rows[4]["command"]["ref"] = "other"
        self.prefix(4)
        with self.assertRaisesRegex(ValueError, "wrong grant"):
            recover(self.copy)
        del self.rows[1]
        self.prefix(2)
        with self.assertRaises(ValueError):
            recover(self.copy)

    def test_grant_alone_cannot_dispatch(self):
        journal = Journal(self.copy, self.run)
        journal.initialize()
        ask, started = self.rows[3:5]
        with journal._lock(), self.assertRaises(Held):
            journal.remember(ask)
        journal.remember(ask)
        with self.assertRaises(Held):
            journal.resolve("Ask", None)
        with self.assertRaises(ValueError):
            journal.started("Ask", dict(started, receipt=dict(started["receipt"], request="other")))
        journal.started("Ask", started)
        journal.started("Ask", started)
        restarted = Journal(self.copy, self.run)
        restarted.started("Ask", started)
        with self.assertRaises(Held):
            restarted.resolve("Ask", None)
        with self.assertRaises(ValueError):
            journal.started("Ask", dict(started, deploy="another-start"))
        self.assertFalse((self.copy / "provider.jsonl").exists())

    def test_held_reconciliation(self):
        target = self.copy / "guards"
        with redirect_stdout(StringIO()):
            summary = drive(target, CHECKOUT, guards=True)
        self.assertEqual(summary["observations"], 24)
        self.assertEqual(verify(target), summary)
        self.original = target
        self.rows = read(target / "trace.jsonl")
        held = [i for i, row in enumerate(self.rows[1:], 1) if row["receipt"]["kind"] == "Held"]
        self.assertEqual(len(held), 2)
        for n, kind, service in zip(held, ["Send", "Result"], ["provider", "inbox"]):
            self.prefix(n)
            with self.assertRaises(Held):
                recover(self.copy)
            self.evidence(service)
            self.assertEqual(recover(self.copy).op, kind)
