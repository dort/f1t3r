"""Four synthetic readers of the ReleaseRefusal branches. No dispatch."""
from copy import deepcopy
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, activation_replay, evidence, model_restart as adapter, model_window,
               test_model_release_race as release)
from .test_activation_race import RUN
from .test_gslt import emitted
from .test_model_buffered_race import BufferedFixture
from .test_model_return import broken_relay_evidence
from .test_trial_check import receipt, row


class RestartFixture(BufferedFixture):
    model = adapter.MODEL
    reads = adapter.READS


def reported_runs():
    """Keep each price with its own size and depth, including the split at 41."""
    report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_restart.md"
    table = report.read_text().split("## Every batch", 1)[1].split("\n## ", 1)[0]
    runs = {name: [] for name in ("ModelRestart", "ModelRestartHeld", "ModelRestartNote")}
    for line in table.splitlines():
        cells = [item.strip() for item in line.strip("|").split("|")]
        if not cells[0].isdigit():
            continue
        batch, role, kinds, *entries = cells
        tags = kinds.split(" / ") if "/" in kinds else [kinds] * len(runs)
        for rows, tag, entry in zip(runs.values(), tags, entries, strict=True):
            if entry:
                fields = re.fullmatch(r"([\d,]+) \(([\d,]+) b, d(\d+)\)", entry)
                if not fields:
                    raise ValueError(f"unexpected restart measurement at batch {batch}: {entry}")
                price, size, depth = (int(value.replace(",", "")) for value in fields.groups())
                # The report omits execution heights. Use one five-digit schedule.
                i = int(batch)
                rows.append((i, role, tag, 11000 + 8 * (i - 1), price, size, depth))
    return runs


class RestartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = adapter.fixture(RUN, evidence.KEYS)
        cls.enterClassContext(patch.object(model_window, "repaired", return_value=cls.fixture[1][:6]))
        cls.runs = {}
        for scenario in activation_race.RESTART_MODELS:
            host = RestartFixture(cls.fixture)
            cls.runs[scenario] = host, host.run(scenario)

    def test_replay(self):
        for host, result in self.runs.values():
            self.assertEqual(host.replay(result, host.trace), result)

    def test_reported_prefix_and_branch_charges(self):
        runs = reported_runs()
        prices = [[r[4] for r in rows] for rows in runs.values()]
        self.assertEqual([sum(p[:40]) for p in prices], [17649922, 17656282, 17657686])
        self.assertEqual([sum(p[40:42]) for p in prices], [1408646, 1448070, 2321619])
        self.assertEqual([sum(p) for p in prices], [19058568, 19104352, 25215646])
        prefix = zip(*(p[:40] for p in prices), strict=True)
        spreads = [(max(p) - min(p), i) for i, p in enumerate(prefix, 1)]
        self.assertEqual(max(spreads), (768, 7))
        reads = [[r for r in rows if r[2] in adapter.READS] for rows in runs.values()]
        self.assertEqual([sum(r[4] for r in group) for group in reads], [3402525, 3462648, 6982871])
        self.assertEqual([sum(r[5] for r in group[:5]) for group in reads], [31378, 31412, 31362])
        self.assertEqual([r[0] for r in reads[2]], [30, 32, 34, 36, 40, 42, 45, 48])
        self.assertEqual(sum(r[4] for r in reads[2][-3:]), 4410044)

    def test_reported_receipts_and_two_possible_following_writers(self):
        runs = reported_runs()
        fit = release.ReleaseRaceTests().fit_table
        for name in ("ModelRestart", "ModelRestartHeld"):
            fit(runs[name], self.fixture, name, RestartFixture)

        # At 48 two previously unseen IDs occur once each. Fix the
        # Step width and infer the read width, then try the other fit.
        name = "ModelRestartNote"
        traces = []
        for step_width, read_width in ((142, 140), (140, 142)):
            host, _ = fit(runs[name], self.fixture, name, RestartFixture, known={47: step_width})
            self.assertEqual(len(row(host.trace, 48)["deploy"]), read_width)
            steps = receipt(host.trace, 48)["details"][1][-1][-1]
            self.assertEqual(steps, [[row(host.trace, i)["deploy"], receipt(host.trace, i)["height"]]
                                     for i in (44, 46, 47)])
            traces.append(host.trace)
        left, right = traces
        self.assertEqual(left[:46], right[:46])
        for i in (47, 48):
            self.assertEqual(row(left, i)["views"]["observer"]["term_sha256"],
                             row(right, i)["views"]["observer"]["term_sha256"])
        self.assertEqual(receipt(left, 47), receipt(right, 47))
        self.assertNotEqual(row(left, 47)["deploy"], row(right, 47)["deploy"])
        if os.getenv("MORK_BIN"):
            self.check_note_paths(left, right)

    def test_delivery_job_blocks_step_even_when_the_emitted_ask_matches(self):
        snapshots = {}

        class Saved(RestartFixture):
            def reply(self, request, deploy):
                result = super().reply(request, deploy)
                if self.batch in (41, 43, 44, 46, 47):
                    snapshots[self.batch] = deepcopy(self.state)
                return result

        host = Saved(self.fixture)
        host.run("ModelRestartNote")
        arms = host.source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def reduce(actor, facts, signal):
            return next(result for arm in arms if (result := emitted(arm.strip(), actor, facts, signal)))

        before = receipt(host.trace, 38)["state"][0]
        n = before[4][1]
        call = reduce("helper", before, ["Answer", n, ["Wants", "open_tasks"]])
        noted = reduce("helper", call[1], ["Result", n, "open_tasks", ["Ids", ["A", "C"]]])
        self.assertEqual(noted[1], receipt(host.trace, 41)["state"][0])

        # The bare Ask rule can already fire on the facts after Note.
        # The delivery job must block Step until the owner statement.
        for i in (41, 43, 44, 46):
            ask = reduce("agent", receipt(host.trace, i)["state"][0], ["Step"])
            self.assertEqual(ask[0], "Ask")
            result = host.model.transition(deepcopy(snapshots[i]), "agent", ["Step"], host.deploy_id(47),
                                           run=RUN, height=receipt(host.trace, 47)["height"], preferred=adapter.A)
            if i < 46:
                self.assertEqual(result, ("Ignored", snapshots[i], ["Quiet"], []))
            else:
                self.assertEqual(result[:2], ("Ask", snapshots[47]))
                self.assertEqual(ask[1], receipt(host.trace, 47)["state"][0])

    def test_only_the_four_observation_routes_are_added_to_client_a(self):
        source, _ = self.fixture
        self.assertEqual(source.count("=> role!("), 4)
        entry = source.split("  contract entry(")[1]
        self.assertEqual(entry.count('if (actor == "clientA")'), 4)
        for pattern in ('["ModelClaim", buffer, pause]', '["ModelClaim", target]',
                        '["ReleaseHistory", []]', '["ReleaseHistory", target]'):
            route = entry.split(pattern + "] =>", 1)[1].split("new result", 1)[0]
            self.assertIn('if (actor == "clientA")', route)
            self.assertIn("<<- cell & @index <<- archive", route)

    def test_common_first_hold_and_both_debits_before_the_three_outcomes(self):
        original, _ = self.runs["ModelRestart"]
        for name, (host, result) in self.runs.items():
            self.assertEqual(host.trace[:40], original.trace[:40])
            self.assertEqual(result["observations"], 48 if name == "ModelRestartNote" else 42)
            self.assertEqual(result["grants"], [[host.deploy_id(i) for i in pair] for pair in ((26, 28), (35, 38))])
            self.assertEqual(result["owner"], host.deploy_id(33))
            self.assertEqual([i for i, (_, kind, _) in enumerate(result["heights"], 2)
                              if kind == "ModelStarted"], [5, 17, 28, 38])
            data = [receipt(host.trace, i)["details"][1] for i in (30, 32, 34, 36, 40, 42)]
            self.assertEqual([item[0] for item in data[:2]], ["Unreported", "Held"])
            self.assertEqual([item[-1][0] for item in data[2:]], ["Released", "Ask", "Ask", result["outcome"]])
            self.assertEqual(data[0][4], data[3][-1][3])
            self.assertEqual(data[4][-1][3], data[5][-1][3])
            self.assertEqual([data[i][-1][3][1] for i in (3, 4)], [1, 2])
            self.assertEqual(receipt(host.trace, 29)["details"][2][-1][2][3],
                             receipt(host.trace, 39)["details"][2][-1][2][3])
        self.assertEqual(receipt(self.runs["ModelRestartHeld"][0].trace, 41)["state"][0][4][0], "Model")
        self.assertEqual(receipt(original.trace, 41)["state"][0][1], ["Turn", ["Rest"]])
        note, _ = self.runs["ModelRestartNote"]
        self.assertEqual([len(receipt(note.trace, i)["details"][1][-1][-1]) for i in (42, 45, 48)], [0, 1, 3])

    def test_recipe_changes_only_at_a_new_ask(self):
        # The first Start crosses the recipe boundary. Both the hold and
        # Released still need the earlier spelling, even after the next Ask.
        host = RestartFixture(self.fixture, first=810)
        result = host.run("ModelRestart")
        self.assertEqual([receipt(host.trace, i)["details"][4][1] for i in (28, 38)], ["Spaced1", "Compact1"])
        self.assertEqual(host.replay(result, host.trace), result)

    def test_substituting_a_writer_even_on_all_four_readers_stops_replay(self):
        for name, batch, path in (("ModelRestart", 30, (4, 3, 1)), ("ModelRestart", 32, (1,)),
                                  ("ModelRestart", 34, (5, 0)), ("ModelRestart", 36, (-1, 1)),
                                  ("ModelRestart", 40, (-1, 2, 2, 1)), ("ModelRestart", 42, (-1, 4)),
                                  ("ModelRestartHeld", 42, (-1, 4)), ("ModelRestartNote", 48, (-1, -1, 2, 0))):
            host, result = self.runs[name]
            trace = deepcopy(host.trace)
            for view in row(trace, batch)["views"].values():
                fields = view["receipts"][0]["details"][1]
                for key in path[:-1]:
                    fields = fields[key]
                fields[path[-1]] = host.deploy_id(17)
            with self.subTest(batch=batch, path=path), self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                host.replay(result, trace)

    def test_a_pending_release_read_stops_before_wake(self):
        host = RestartFixture(self.fixture)

        def submit(commands):
            return host.submit(commands, pending_queue=1 if host.batch == 33 else None)

        with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
            activation_race.exercise(RUN, evidence.KEYS, "ModelRestart", submit)
        self.assertEqual(host.batch, 34)
        with TemporaryDirectory() as tmp:
            host.save(Path(tmp), host.trace, scenario="ModelRestart", refused="pending")
            interrupted = activation_replay.diagnose(Path(tmp))
            self.assertEqual(interrupted["last_complete_batch"], 33)
            self.assertNotIn("outcome", interrupted)

    def grant_facts(self, trace):
        first, second = [receipt(trace, i)["details"] for i in (28, 38)]
        missing, _, client, start, step, status = receipt(trace, 31)["details"]
        owner, _, (_, (_, n), event, old, repair, winner, report, role) = receipt(trace, 33)["details"]
        wake = ["Resume", *receipt(trace, 33)["state"][2][1:], row(trace, 35)["deploy"]]
        source, spent, cap, grant, _ = receipt(trace, 30)["details"][1][4]
        phase, next_step, (_, _, (holder, last, _), _), debit = receipt(trace, 40)["details"][1][-1]
        return [
            ("Report", client, first[2], step, start, first[4][0], first[1][1], missing, *status),
            ("FirstDebit", source, spent, cap, *grant),
            ("Owner", owner, role, n, event, old, repair, winner, report), wake,
            ("LiveGrant", phase, next_step, holder, last),
            ("LastDebit", *debit[:3], *debit[3]),
            ("Winners", first[3], first[0], first[5], second[3], second[0], second[5]),
        ]

    def symbols(self, trace, facts):
        # Name writers from the independent submissions, never by
        # the position claimed in a substituted history reply.
        names = {item["raw"]["deploy"]: f"d{item['batch']}" for item in trace}
        # A foreign deploy ID also exceeds MORK's 63-byte symbol limit.
        for fact in facts:
            for item in fact:
                if isinstance(item, str) and len(item) > 63:
                    names.setdefault(item, f"foreign{len(names)}")
        return [tuple(names.get(item, str(item)) for item in fact) for fact in facts]

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to check grants against the live release")
    def test_mm2_counts_two_grants_without_dispatch_evidence(self):
        trace = self.runs["ModelRestart"][0].trace
        facts = self.symbols(trace, [*self.grant_facts(trace), ("CheckDebits",)])
        cases = [(facts, ("Reserved", "d33", "d26", "d28", "d35", "d38")), *broken_relay_evidence(facts)]
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, {"Reserved": 1, "withheld": 50})

    def note_facts(self, trace, batch, observation):
        """Compare one ReleaseHistory with the writes through the preceding command."""
        def offer_fields(offer):
            _, _, event, step, (_, number), repair, note, (_, ids) = offer
            return event, step, number, repair, note, *ids

        start, (_, number), event, step, (repair, _), client, called = receipt(trace, 38)["details"]
        note = receipt(trace, 41)
        revision, (_, ids), _, grant, holder = note["details"]
        facts = [
            *self.grant_facts(trace),
            ("SecondStart", number, event, step, repair, client, start, called),
            ("ToolNote", revision, holder, grant, row(trace, 41)["deploy"], note["height"], *ids),
        ]
        preceding = receipt(trace, batch - 1)
        state, _, job = preceding["state"]
        if batch > 42:
            for label, i in (("Started", 43), ("UnknownAt", 44)):
                write = receipt(trace, i)
                facts.append((label, *write["details"], write["height"]))
        if job:
            facts.append(("Job", job[0], *offer_fields(job[1]), *job[2:]))
        else:
            recorded = receipt(trace, 46)
            _, _, (status, (_, _, sent, writer), hold, decision) = state[3][1][0]
            facts.extend([
                ("RecordedAt", *recorded["details"], recorded["height"]),
                ("Statement", status, *offer_fields(sent), writer, hold, decision),
                ("FollowingAsk", preceding["kind"], state[4][0], state[4][1][1],
                 row(trace, batch - 1)["deploy"], preceding["height"]),
            ])

        owner, _, (command, (_, n), *target) = observation[5]
        tag, ask, (_, _, claim, _), debit, offer, _, at, _, delivery, steps = observation[-1]
        facts.extend([
            ("ReadRelease", owner, command, n, *target),
            ("ReadClaim", tag, ask, *claim),
            ("ReadDebit", *debit[:3], *debit[3]),
            ("ReadOffer", *offer_fields(offer), at),
            ("ReadPath", *delivery, *(item for pair in steps for item in pair)),
        ])
        return self.symbols(trace, facts)

    def check_note_paths(self, left, right):
        expected = {42: ("Offered", "d41"), 45: ("SendHeld", "d41", "d43", "d44"),
                    48: ("Continued", "d41", "d43", "d44", "d46", "d47")}
        cases = []
        for trace, other in ((left, right), (right, left)):
            for batch, conclusion in expected.items():
                facts = self.note_facts(trace, batch, receipt(trace, batch)["details"][1])
                cases.append((facts, conclusion))
                cases.extend(broken_relay_evidence(facts))
                for wrong in expected.keys() - {batch}:
                    cases.append((self.note_facts(trace, batch, receipt(trace, wrong)["details"][1]), None))
            # The other read has exactly the same size and names a
            # different Step, even with the same heights and earlier IDs.
            cases.append((self.note_facts(trace, 48, receipt(other, 48)["details"][1]), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_release.mm2", cases)
        self.assertEqual(counts, dict(Offered=2, SendHeld=2, Continued=2, withheld=738))
