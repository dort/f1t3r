"""Stop a disposable helper process at four points on either side of each effect."""
from multiprocessing import get_context
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import helpers
from .effects import Held, Journal
from .protocol import State
from .transport import ROOT

CHECKOUT = Path(os.environ.get("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
RUN = "ab" * 16
ASK = {"deploy": "request", "receipt":
       State("waiting", "input.1", "chat.1", "ping." + RUN).receipt(RUN, "Ask")}
SEND = {"deploy": "response", "receipt":
        State("sending", "input.1", "chat.1", "ping." + RUN, "pong." + RUN).receipt(RUN, "Run")}


def interrupt(root, grant, cut):
    """Called only in a child. Exit without finally blocks or flushing Python buffers."""
    journal = Journal(root, RUN)
    journal.remember(grant)
    if cut == "ready":
        os._exit(23)
    kind = grant["receipt"]["kind"]
    effect = "ask" if kind == "Ask" else "send"
    original = getattr(helpers, effect)

    def dispatch(*args):
        if cut == "dispatching":
            os._exit(23)
        outcome = original(*args)
        if cut == "accepted":
            os._exit(23)
        return outcome

    with patch.object(helpers, effect, dispatch):
        journal.resolve(kind, helpers.provider_handler(CHECKOUT))
    if cut == "done":
        os._exit(23)


@unittest.skipUnless((CHECKOUT / "chain_llm/fake_provider.py").is_file(), "needs dort/if fake provider")
class RestartTests(unittest.TestCase):
    def prepare(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        journal = Journal(root, RUN)
        journal.initialize()
        return root, journal, helpers.provider_handler(CHECKOUT)

    def stop(self, root, grant, cut):
        process = get_context("spawn").Process(target=interrupt, args=(root, grant, cut))
        process.start()
        process.join(15)
        if process.is_alive():
            process.terminate()
            process.join()
            self.fail("helper did not reach the requested cut")
        self.assertEqual(process.exitcode, 23)

    def test_restart_at_effect_boundaries(self):
        for grant, filename, expected in ((ASK, "provider.jsonl", "pong." + RUN),
                                          (SEND, "inbox.jsonl", "SUCCESS")):
            kind = grant["receipt"]["kind"]
            for cut in ("ready", "dispatching", "accepted", "done"):
                with self.subTest(kind=kind, cut=cut):
                    root, journal, handler = self.prepare()
                    if grant is SEND:
                        journal.remember(ASK)
                        journal.resolve("Ask", handler)
                    self.stop(root, grant, cut)
                    # The surviving process sees no prior Python objects or chain scan.
                    survivor = Journal(root, RUN)
                    self.assertEqual(survivor.pending(), [] if cut == "done" else [kind])
                    survivor.remember(grant)
                    if cut == "dispatching":
                        for _ in range(2):
                            with self.assertRaises(Held):
                                survivor.resolve(kind, handler)
                        self.assertFalse((root / filename).exists())
                        self.assertEqual(survivor.pending(), [kind])
                        continue
                    self.assertEqual(survivor.resolve(kind, handler), expected)
                    self.assertEqual(Journal(root, RUN).resolve(kind, handler), expected)
                    self.assertEqual(survivor.pending(), [])
                    self.assertEqual(len(helpers.read(root / filename)), 1)

    def test_missing_state_or_conflict_never_dispatches(self):
        root, journal, handler = self.prepare()
        with self.assertRaises(ValueError):
            journal.remember(SEND)
        journal.remember(ASK)
        with self.assertRaises(ValueError):
            journal.remember(dict(ASK, deploy="new-id"))
        with self.assertRaises(ValueError):
            journal.remember(dict(ASK, receipt=dict(ASK["receipt"], route="other")))
        with self.assertRaises(FileExistsError):
            journal.initialize()
        journal.path.unlink()
        with self.assertRaises(FileNotFoundError):
            Journal(root, RUN).resolve("Ask", handler)
        self.assertFalse((root / "provider.jsonl").exists())

    def test_mismatched_receipt_does_not_release_a_hold(self):
        root, journal, handler = self.prepare()
        self.stop(root, ASK, "accepted")
        log = root / "provider.jsonl"
        log.write_text(log.read_text().replace('"request"', '"wrong"'))
        with self.assertRaises(Held):
            journal.resolve("Ask", handler)
        self.assertEqual(journal.pending(), ["Ask"])
        self.assertEqual(len(helpers.read(log)), 1)
