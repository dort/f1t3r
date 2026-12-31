"""Compare checkpointed Rholang receipts with the independent complete Past."""
from copy import deepcopy
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, evidence, model_clients, model_counted, model_flat, model_past as past,
               model_release_race, model_sends, model_window, test_model_release_race as release)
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
            self.check_full(host, full)
            # Count JSON receipt bytes only. These are not phlo or block sizes.
            def totals(trace):
                return [sum(compact_size(receipt(trace, i)) for i in range(end - 10, end + 1))
                        for end in PAUSES[1:]]
            self.assertLess(max(totals(host.trace)), min(totals(full.trace)))
            self.assertLess(max(totals(host.trace)) - min(totals(host.trace)), 100)

    def check_full(self, host, full):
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

    def reported(self):
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_past.md"
        table = report.read_text().split("## Every batch", 1)[1].split("\n## ", 1)[0]
        (recorded, original), _, _ = release.ReleaseRaceTests().paired_rows()
        rows = []
        for line in table.splitlines():
            fields = [x.strip().replace(",", "") for x in line.strip("|").split("|")]
            if not fields[0].isdigit():
                continue
            number, slot, kind, at, price, control, size, old_size, depth = fields
            i = int(number)
            if i <= 100:
                batch, role, tag, _, cost, length, _ = original[i - 1]
                self.assertEqual((i, slot, kind, int(control), int(old_size)), (batch, role, tag, cost, length))
                self.assertEqual(recorded[i - 1][:3], (i, slot, kind))
            else:
                self.assertEqual((control, old_size), ("", ""))
            rows.append((i, slot, kind, int(at), int(price), int(size), int(depth)))
        self.assertEqual([r[0] for r in rows], list(range(1, 109)))
        return rows, original, recorded

    def test_reported_turns_searches_and_complete_cold_recovery(self):
        rows, original, recorded = self.reported()
        groups = ((1,), PAUSES, (74, 75), (87, 88, 100))
        rest = set(range(1, 101)).difference(*groups)
        self.assertEqual(len(rest), 86)
        costs = {r[0]: r[4] for r in rows}
        self.assertEqual([sum(costs[i] for i in group) for group in (*groups, rest)],
                         [831596, 2552201, 2244697, 2965999, 26199699])
        self.assertEqual([sum(rows[i - 1][5] for i in group)
                          for group in (range(1, 101), PAUSES, (101,), range(102, 109))],
                         [221137, 17435, 3367, 12504])
        self.assertEqual([costs[i] for i in PAUSES], [441075, 301679, 301642, 301867, 301334, 301550, 301648, 301406])
        self.assertEqual([rows[i - 1][5] - original[i - 1][5] for i in (75, 88, 100)], [18, 48, -22])
        self.assertEqual([original[i - 1][4] for i in (29, 99)], [405975, 709872])
        turns = [[costs[i] for i in range(end - 10, end + 1)] for end in PAUSES[1:]]
        self.assertEqual(list(map(sum, turns)), [3174962, 3191087, 3211133, 3225120, 3243599, 3264070, 3277734])
        self.assertEqual([last - first for first, last in zip(turns[0], turns[-1], strict=True)],
                         [163, -207, 9032, 13203, 8973, 19397, 52780, -232, -18, -46, -273])
        pages = sum(costs[i] for i in range(102, 109))
        cold = costs[101] + pages
        self.assertEqual((costs[101], pages, cold, sum(costs.values())), (226318, 1072466, 1298784, 36092976))
        self.assertEqual(sum(costs.values()) - cold, 34794192)
        for baseline, total, saving in ((original, 26380465, 4940783), (recorded, 24487761, 4987064)):
            gaps = {r[0]: r[4] - costs[r[0]] for r in baseline}
            self.assertEqual(sum(gaps.values()), total)
            self.assertEqual(sum(gaps[i] for i in range(89, 100)), saving)
            self.assertEqual((saving // pages, saving // cold), (4, 3))
            cumulative = 0
            for i in range(1, 101):
                cumulative += gaps[i]
                self.assertEqual(cumulative > 0, i >= 20, i)

    def test_reported_heights_fit_all_receipts_and_the_frozen_request(self):
        rows, _, _ = self.reported()
        host, result = release.ReleaseRaceTests().fit_table(rows, self.fixture, "ModelPast", PastFixture)
        self.assertEqual((result["pages"], result["request_bytes"]), (7, 12461))
        proof, pages = self.restart(host.trace[100:])
        self.assertEqual((proof["position"], list(pages)), (9, list(range(7, 0, -1))))
        self.assertEqual(proof["key"], [host.deploy_id(i) for i in (90, 92)])
        self.assertEqual(len(bytes.fromhex(proof["request_body"])), 12461)
        for pos, page in pages.items():
            self.assertEqual(page, receipt(host.trace, PAUSES[pos - 1])["details"])
        if os.getenv("MORK_BIN"):
            self.check_mm2(host)

        # Replay the same schedule on each other layout. Their original
        # shard runs have different writers and heights. No phlo is inferred.
        for scenario, controller in (("ModelRelease", ReleaseFixture), ("ModelRecorded", RecordedFixture),
                                     ("ModelSends", PastFixture)):
            class Scheduled(controller):
                def height(self):
                    return rows[self.batch - 1][3]

                def deploy_id(self, number):
                    return host.deploy_id(number)

            if scenario == "ModelSends":
                peer = Scheduled(model_sends.fixture(RUN, evidence.KEYS))
                peer.model = model_sends.MODEL
                peer.run(scenario)
                self.assertEqual(host.trace[1:], peer.trace[1:])
            else:
                peer = Scheduled(model_release_race.fixture(RUN, evidence.KEYS, recorded=scenario == "ModelRecorded"))
                peer.run(scenario)
                self.check_full(host, peer)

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
        self.check_mm2(self.host)

    def check_mm2(self, host):
        cases = []
        for position, pause in enumerate(PAUSES[:-1], 1):
            facts, expected = page_comparison(host.trace, pause, 109 - position)
            cases.append((facts, expected))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_past.mm2", cases)
        self.assertEqual(counts, {"Recovered": 7, "withheld": 161})


def page_comparison(trace, pause, read):
    """Match one PastPage to the original confirmation, Pause and following Ask."""
    atoms = {}

    def atom(value):
        return atoms.setdefault(json.dumps(value), f"x{len(atoms)}")

    _, *frozen = receipt(trace, pause + (4 if pause in (73, 86) else 2))["state"][0][3][1][-1]
    (_, slot, count, _), stored = receipt(trace, pause)["details"]
    (_, *key), page = receipt(trace, read)["details"][1]
    _, _, (_, (_, _, _, send), hold, decision) = page[1]
    saved = receipt(trace, pause - 2)["details"]
    writer = row(trace, pause)["deploy"]
    facts = [
        ("Frozen", *map(atom, frozen)),
        ("Sealed", *map(atom, (writer, slot, count, stored[-1], stored))),
        ("Recorded", *map(atom, saved)),
        ("Page", *map(atom, (*key, page[-1], page, send, hold, decision))),
    ]
    return facts, ("Recovered", atom(writer), atom(saved[-1]))
