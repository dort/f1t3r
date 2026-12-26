from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import helpers
from .bound import Call, LOCAL_KEYS, State, Table, expected, install, normalized
from .bound_probe import drive, recover, verify
from .effects import Held
from .transport import ROOT

RUN = "1" * 32
CHECKOUT = Path(os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))


class Identity(unittest.TestCase):
    def test_term_scopes_command_and_key(self):
        source = install(RUN, LOCAL_KEYS)
        self.assertIn("register!(bundle+{*entry}", source)
        self.assertIn("if (*actual == *reply)", source)
        self.assertNotIn("deployerId", source)
        caller = Call("Ask", "model").term(RUN, "rho:id:" + "a" * 54)
        for key in LOCAL_KEYS.values():
            self.assertIn(key, source)
            self.assertNotIn(key, caller)
        with self.assertRaises(ValueError):
            install(RUN, dict(LOCAL_KEYS, agent=LOCAL_KEYS["owner"]))
        with self.assertRaises(ValueError):
            Call("Hear", "input").term(RUN, "wrong")
        with self.assertRaises(ValueError):
            Call("Ask", "model", call=False).fields(RUN)

    def test_grant_comes_from_offer(self):
        rules = Table(RUN, LOCAL_KEYS)
        self.assertEqual(len(rules.rules), 10)
        after, kind = rules.apply(State("received"), LOCAL_KEYS["agent"], Call("Ask", "model"), "aa")
        self.assertEqual((after.request, kind), ("aa", "Ask"))
        good = Call("Start", "model", ref="aa")
        for signer in ("agent", "owner"):
            self.assertEqual(rules.apply(after, LOCAL_KEYS[signer], good, "bb"), (after, "Ignored"))
        self.assertEqual(rules.apply(after, LOCAL_KEYS["helper"], Call("Start", "model", ref="cc"), "cc"),
                         (after, "Ignored"))
        self.assertEqual(rules.apply(after, LOCAL_KEYS["helper"], good, "bb")[1], "Started")

    def test_closed_normalization(self):
        proof = expected(RUN)
        raw = json.dumps(dict(content="pong." + RUN, channel="fixture"), indent=2)
        self.assertNotEqual(raw, proof["raw"])
        self.assertEqual(normalized(RUN, raw)["digest"], proof["digest"])
        with self.assertRaises(ValueError):
            normalized(RUN, raw, "older")
        for invalid in (raw.replace("fixture", "other"), raw.replace("{", '{"channel":"other",'),
                        raw.replace("{", '{"extra":1,'), "[]"):
            with self.assertRaises(ValueError):
                normalized(RUN, invalid)


@unittest.skipUnless((CHECKOUT / "chain_llm/fake_provider.py").is_file(), "needs dort/if fake provider")
class BoundReplay(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name) / "worker"
        self.trace = self.directory / "trace.jsonl"
        with redirect_stdout(StringIO()):
            self.summary = drive(self.directory, CHECKOUT)
        self.rows = helpers.read(self.trace)

    def prefix(self, count):
        self.trace.write_text("".join(json.dumps(row) + "\n" for row in self.rows[:count+1]))

    def test_controls_and_guards(self):
        self.assertEqual(self.summary["observations"], 7)
        self.assertEqual(verify(self.directory), self.summary)
        self.assertIsNone(recover(self.directory))
        guards = self.directory.parent / "guards"
        with redirect_stdout(StringIO()):
            guarded = drive(guards, CHECKOUT, guards=True)
        self.assertEqual(guarded["observations"], 26)
        self.assertEqual(guarded, verify(guards))

    def test_replay_requires_exact_receipt_and_signer(self):
        self.rows[3]["receipt"]["request"] = "local-4"
        self.prefix(3)
        with self.assertRaises(ValueError):
            recover(self.directory)
        self.rows[3]["receipt"]["request"] = "local-3"
        self.rows[3]["signer"] = LOCAL_KEYS["helper"]
        self.prefix(3)
        with self.assertRaises(ValueError):
            recover(self.directory)

    def test_new_worker_has_no_dispatch_authority(self):
        (self.directory / "effects.json").unlink()
        for count, role, op in [(2, "agent", "Ask"), (3, "helper", "Start"), (4, "helper", "Send"),
                                (5, "helper", "Start"), (6, "helper", "Result")]:
            self.prefix(count)
            signer, cmd = recover(self.directory)
            self.assertEqual((signer, cmd.op), (role, op))
            self.assertEqual(cmd, Call(**self.rows[count+1]["command"]))
        for count, file in [(6, "inbox"), (5, "intent"), (4, "provider")]:
            self.prefix(count)
            (self.directory / (file + ".jsonl")).unlink()
            with self.assertRaises(Held):
                recover(self.directory)
