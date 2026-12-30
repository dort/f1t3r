"""Compare checkpointed Rholang receipts with the independent complete Past."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, model_clients, model_counted, model_flat, model_past as past,
               model_release_race, model_window)
from .test_activation_race import RUN, URI
from .test_model_release_race import RecordedFixture, ReleaseFixture, compact_size
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


PAUSES = (18, 29, 40, 51, 62, 73, 86, 99)


class PastFixture(RecordedFixture):
    model = past.MODEL
    reads = past.READS

    def __init__(self, fixture, first=1100):
        super().__init__(fixture, first)
        self.state = [*self.state, {}]


class PastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = past.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.states = {}

        class Snapshots(PastFixture):
            def reply(self, request, deploy):
                result = super().reply(request, deploy)
                cls.states[self.batch] = self.state
                return result

        cls.host = Snapshots(cls.fixture)
        cls.result = cls.host.run("ModelPast")

    def test_replay(self):
        self.assertEqual(self.result["observations"], 108)
        self.assertEqual(self.host.replay(self.result, self.host.trace), self.result)

    def test_same_commands_and_full_receipts_through_both_searches(self):
        for first in (100, 950, 1100):
            full = ReleaseFixture(model_release_race.fixture(RUN, evidence.KEYS), first)
            full.run("ModelRelease")
            host = PastFixture(self.fixture, first)
            host.run("ModelPast")
            self.assertEqual(host.journal[2:200], full.journal[2:])
            pages = {}
            for batch in range(2, 101):
                reply = receipt(host.trace, batch)
                self.assertEqual(row(host.trace, batch)["views"]["observer"]["term_sha256"],
                                 row(full.trace, batch)["views"]["observer"]["term_sha256"])
                if batch in PAUSES:
                    reply = past.restore_pause(reply, host.deploy_id(batch), pages)
                self.assertEqual(past.expand(reply, pages), receipt(full.trace, batch), batch)
                if batch >= 18 and "state" in reply:
                    rows = reply["state"][0][3][1]
                    self.assertLessEqual(len(rows), 4)
                    self.assertEqual(rows[-1], pages[len(pages)][0])
            self.assertEqual(len(pages), 8)
            # Count JSON receipt bytes only. These are not phlo or block sizes.
            def totals(trace):
                return [sum(compact_size(receipt(trace, i)) for i in range(end - 10, end + 1))
                        for end in PAUSES[1:]]
            self.assertLess(max(totals(host.trace)), min(totals(full.trace)))
            self.assertLess(max(totals(host.trace)) - min(totals(host.trace)), 100)

    def issue(self, state, actor, signal):
        return past.MODEL.transition(state, actor, model_counted.convert(signal, expand=True), "read",
                                     run=RUN, height=2100, preferred="clientA")

    def test_only_pause_seals_and_the_next_pause_preserves_the_older_page(self):
        pages = {}
        for batch, state in self.states.items():
            if batch in PAUSES:
                cursor, chunk = receipt(self.host.trace, batch)["details"]
                self.assertEqual(cursor, ["Checkpoint", len(pages) + 1, 15 + 4 * len(pages), self.host.deploy_id(batch)])
                self.assertEqual(chunk, [["Rested"], *receipt(self.host.trace, batch - 1)["state"][0][3][1]])
                command = ["Answer", receipt(self.host.trace, batch - 1)["effect"][1], ["Rests"]]
                self.assertEqual(self.issue(state, "helper", command)[:2], ("Ignored", state))
                pages[len(pages) + 1] = [cursor, chunk]
            self.assertEqual(model_flat.pack(state[-1]), pages)

    def test_read_bounds_wrong_key_missing_slot_and_other_roles(self):
        state = self.states[100]
        for pos, page in state[-1].items():
            cursor = page[0]
            signal = ["PastPage", cursor]
            self.assertEqual(self.issue(state, "runner", signal), ("PastPage", state, ["Quiet"], ["read", page]))
            for actor in ("owner", "agent", "helper"):
                self.assertEqual(self.issue(state, actor, signal)[:2], ("Ignored", state))
            for key in ([*cursor[:-1], "other"], ["Checkpoint", pos, pos, cursor[-1]],
                        ["Checkpoint", 9, 47, "later"], []):
                self.assertEqual(self.issue(state, "runner", ["PastPage", key])[-1], ["read", []])
            damaged = [*state[:-1], state[-1].copy()]
            del damaged[-1][pos]
            self.assertIsNone(self.issue(damaged, "runner", signal))
            self.assertEqual(self.issue(damaged, "runner", ["ModelHistory", []])[0], "ModelHistory")
            event = ["Event", model_flat.pack(state[0][2][1]), state[1][1], "query-send"]
            self.assertEqual(self.issue(damaged, "agent", event)[0], "Hear")
        for number in (True, -1, 0, 16, 2**63):
            with self.assertRaises(ValueError):
                model_counted.command_term(RUN, URI, ["PastPage", ["Checkpoint", number, 15, "pause"]])

    def restart(self, trace):
        batches = iter(range(101, 109))

        def read(commands):
            i = next(batches)
            return [(receipt(trace, i), row(trace, i)["deploy"])]

        return past.cold_read(RUN, read, [])

    def test_cold_read_from_only_the_head_and_its_predecessors(self):
        trace = self.host.trace[100:]
        proof, pages = self.restart(trace)
        self.assertEqual(list(pages), list(range(7, 0, -1)))
        self.assertEqual(proof["key"], [self.host.deploy_id(i) for i in (90, 92)])
        self.assertEqual(past.info(proof["context"][-1])[1], 40)
        self.assertEqual(len(bytes.fromhex(proof["request_body"])), self.result["request_bytes"])
        self.assertIsNone(proof["provider"])
        self.assertFalse({"command", "proposal", "relay"} & proof.keys())
        for i in range(102, 109):
            for path, replacement in (((1,), []), ((1, 0, 2), 999), ((1, 0, 3), "wrong"),
                                      ((1, 1, 0), ["User", "query-send"]), ((0,), "other")):
                damaged = deepcopy(trace)
                item = receipt(damaged, i)["details"]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = replacement
                with self.subTest(i=i, path=path), self.assertRaises(ValueError):
                    self.restart(damaged)

    def test_replay_checks_contents_even_when_all_readers_agree(self):
        for i, path, value in ((29, (0, 2), 20), (40, (1, -1, 3), "wrong"),
                               (103, (1, 1, 1, 2, -1), "other"), (108, (1, 1, -1, 1), "other")):
            trace = deepcopy(self.host.trace)
            for view in row(trace, i)["views"].values():
                item = view["receipts"][0]["details"]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
            with self.subTest(i=i, path=path), self.assertRaises(ValueError):
                self.host.replay(self.result, trace)

    def test_rendered_slot_and_cell_guards(self):
        source = past.MODEL.install(RUN, model_clients.KEYS, preferred="clientA")
        self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
        for old, new in (('if (kind == "Pause") {\n                      sealPast!', 'if (kind == "Ask") { sealPast!'),
                         ("next!(info.nth(0) + 1", "next!(info.nth(0)"),
                         ("@page <<- @[*pages", "@page <- @[*pages"),
                         ("position > info.nth(0)", "position < info.nth(0)"),
                         ("page.nth(0) == target", "page.nth(0) != target"),
                         ("out!([0, 0])", "Nil"),
                         ("@[*pages, position]!([cursor", "@[*pages, position]!([writer")):
            self.assertEqual(source.count(old), 1)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to match the seven pages")
    def test_mm2_binds_each_frozen_checkpoint_to_its_pause_and_confirmation(self):
        trace = self.host.trace
        cases, atoms = [], {}

        def atom(value):
            return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

        for position, pause in enumerate(PAUSES[:-1], 1):
            _, *frozen = receipt(trace, pause + (4 if pause in (73, 86) else 2))["state"][0][3][1][-1]
            (_, slot, count, _), stored = receipt(trace, pause)["details"]
            (_, *key), page = receipt(trace, 109 - position)["details"][1]
            _, _, (_, (_, _, _, send), hold, decision) = page[1]
            saved = receipt(trace, pause - 2)["details"]
            writer = self.host.deploy_id(pause)
            facts = [
                ("Frozen", *map(atom, frozen)),
                ("Sealed", *map(atom, (writer, slot, count, stored[-1], stored))),
                ("Recorded", *map(atom, saved)),
                ("Page", *map(atom, (*key, page[-1], page, send, hold, decision))),
            ]
            cases.append((facts, ("Recovered", atom(writer), atom(decision))))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past.mm2", cases)
        self.assertEqual(counts, {"Recovered": 7, "withheld": 161})
