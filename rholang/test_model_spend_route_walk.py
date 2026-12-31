"""Find released NoReply routes without any saved position or client files."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_clients, model_outage, model_past_worker,
               model_spend_route_walk as walk)
from .test_activation_race import RUN, URI
from .test_model_past_repair import issue
from .test_model_release_race import compact_size, levels
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_pair import replace
from .test_model_spend_route_release import Reads as Original, Script, evidence


class Reads(Original):
    model = walk.MODEL


def coverage(script, views, result):
    """Give MM2 two independent sequences, matching writer pairs by exact value."""
    symbols = {}

    def atom(value):
        if value == []:
            return "Nil"
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    head = atom(views[0][2][1:])
    facts = [("Head", str(result["head"]), head)]
    previous = []
    for pos, (start, _, _, step, (_, _, route), _, _) in enumerate(script.verdicts, 1):
        key = [step, start]
        kind = "NoReply" if pos in script.reports else "Note"
        facts.append(("Won", str(pos), atom(key), atom(previous), kind))
        if kind == "NoReply":
            facts.append(("Decision", str(pos), atom(key), atom(script.reports[pos][1]),
                          atom(script.decisions[pos][0]), route))
        previous = key
    for _, _, (pos, *key), prior, outcome in views:
        facts.append(("Walk", str(pos), atom(key), atom(prior), outcome[0]))
    for item in result["reports"]:
        proof = item["release"]
        if proof:
            facts.append(("Recovered", str(proof["position"]), atom(proof["key"]), atom(proof["report"][0]),
                          atom(proof["decision"][0]), proof["model_route"],
                          "Unknown" if proof["provider"] is None else "Known"))
    return facts, ("Covered", head)


def discover(reads, limit=17):
    return walk.discover(RUN, reads, [], limit=limit)


class WalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = walk.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        cls.scripts = {}
        for who in (A, B):
            script = Script(cls.source, who, True)
            script.controller = walk.MODEL
            cls.scripts[who] = script.finish()

    def test_cold_walk_and_independent_evidence(self):
        paths, claims = [], []
        for who, script in self.scripts.items():
            absent = Script(self.source, who, False).finish()
            self.assertEqual(absent.state, script.state)
            self.assertEqual(sum(len(rows) for rows in absent.rows.values()), 0)
            self.assertEqual(sum(len(rows) for rows in script.rows.values()), 4)
            before = deepcopy(script.state)
            reads, proof = fresh_recovery(script.state, dict(limit=17), pages=Reads,
                                          recover=walk.discover, height=21300)
            self.assertEqual(script.state, before)
            self.assertEqual(proof["head"], 17)
            self.assertEqual([r["release"]["number"] for r in proof["reports"]], [37, 34, 31, 7])
            self.assertEqual(reads.commands, [["RouteWalk", []]] + [
                ["RouteWalk", [pos, *script.state[5][pos][0]]] for pos in range(16, 0, -1)])
            facts, answer = coverage(script, reads.views, proof)
            paths.append((facts, answer))
            paths.extend(broken_relay_evidence(facts))
            for item in proof["reports"]:
                pos = item["pin"][0]
                report = item["release"]
                self.assertEqual(report["decision"], script.decisions[pos])
                self.assertEqual(report["client"], who)
                self.assertIsNone(report["provider"])
                view = reads.views[17 - pos][4][-1]
                claims.extend(evidence(absent, view, report, []))
                claims.extend(evidence(script, view, report, []))

            later = script.state
            for pos, answer in script.answers.items():
                kind, later, _, _ = issue(walk.MODEL, later, who, answer, f"late{pos}", 21200 + pos)
                self.assertEqual(kind, "LateAnswer")
            after = Reads(later, 21300)
            for item in discover(after)["reports"]:
                pos = item["pin"][0]
                expected = [f"late{pos}", 21200 + pos, script.answers[pos][-1]]
                self.assertEqual(item["release"]["late"], expected)
                claims.extend(evidence(script, after.views[17 - pos][4][-1], item["release"], expected))

            # A coherent substitution on both ends of one Note link can
            # pass the worker. It cannot change the actual winning receipt.
            edited = deepcopy(script.state)
            slot = edited[5][9]
            slot[0][1] = "other-winner"
            slot[2][1][2][1] = slot[3][0][3] = slot[3][1][3][1] = "other-winner"
            edited[5]["sends"][9][0][1] = "other-winner"
            edited[5][10][1][1] = "other-winner"
            changed = Reads(edited, 21300)
            result = discover(changed)
            self.assertEqual(result, proof)
            paths.append((coverage(script, changed.views, result)[0], None))
        if os.getenv("MORK_BIN"):
            binary = Path(os.environ["MORK_BIN"])
            counts = compare_actions(binary, "model_spend_route_walk.mm2", paths)
            self.assertEqual(counts, dict(Covered=2, withheld=452))
            counts = compare_actions(binary, "model_spend_route_release.mm2", claims)
            self.assertEqual(counts, dict(Absent=8, Arrived=8, Late=8, withheld=1904))

    def test_limit_empty_archive_and_authority(self):
        script = self.scripts[A]
        initial = script.snapshots[1, "ModelStarted"]
        self.assertEqual(discover(Reads(initial, 21300)), dict(head=0, reports=[]))
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(issue(walk.MODEL, script.state, role, ["RouteWalk", []], "peek", 21300),
                             ("Ignored", script.state, ["Quiet"], []))
        for n in (0, -1, True, "1", 2**63):
            with self.assertRaises(ValueError):
                discover(self.fail, limit=n)
            with self.assertRaises(ValueError):
                model_past_worker.command_term(RUN, URI, ["RouteWalk", [n, "step", "start"]])
        reads = Reads(script.state, 21300)
        with self.assertRaisesRegex(ValueError, "walk limit"):
            discover(reads, limit=16)
        self.assertEqual(reads.commands, [["RouteWalk", []]])
        for key in ([18, "x", "y"], [17, "wrong", "key"]):
            self.assertEqual(walk.link(script.state, RUN, key, 21300), [])

    def test_advance_after_each_link_and_new_late_bytes(self):
        script = self.scripts[B]
        # While walking from 16 a new Note at 17 displaces the head.
        # Report 15 can acquire a late reply independently of that head.
        kind, later, _, _ = issue(walk.MODEL, script.state, B, script.answers[15], "late", 21200)
        self.assertEqual(kind, "LateAnswer")
        original = script.snapshots[16, "Pause"]
        for after in range(1, 16):
            reads = Reads(original, 21300)

            def advance(commands):
                if len(reads.commands) == after:
                    reads.state = later
                return reads(commands)

            result = discover(advance, limit=16)
            self.assertEqual([v[1] for v in reads.views], [16] * after + [17] * (16 - after))
            self.assertEqual([v[2][0] for v in reads.views], list(range(16, 0, -1)))
            first = result["reports"][0]["release"]
            self.assertEqual((result["head"], first["observed"], bool(first["late"])), (16, 21301, after == 1))
        fresh = discover(Reads(later, 21330))
        self.assertEqual(fresh["reports"][0]["release"]["late"][0], "late")

    def test_missing_or_inconsistent_private_data(self):
        state = self.scripts[A].state
        for table, pos in ((None, 12), ("sends", 10), ("routes", 11)):
            broken = deepcopy(state)
            del (broken[5] if table is None else broken[5][table])[pos]
            self.assertIsNone(issue(walk.MODEL, broken, "runner", ["RouteWalk", [pos, *state[5][pos][0]]],
                                    "peek", 21300))
        # An empty route comparison leaves the NoReply in the result.
        mismatch = deepcopy(state)
        mismatch[5]["routes"][11][4][2] = "West1"
        reports = discover(Reads(mismatch, 21300))["reports"]
        self.assertEqual([row["pin"][0] for row in reports if row["release"] is None], [11])
        self.assertEqual([row["pin"][0] for row in reports], [15, 13, 11, 1])
        for pos, replacement in ((15, []), (10, state[5][8][0]), (1, ["before", "genesis"])):
            broken = deepcopy(state)
            broken[5][pos][1] = replacement
            with self.assertRaises(ValueError):
                discover(Reads(broken, 21300))

    def test_refusal_and_two_reports_cannot_prove_a_release(self):
        script = self.scripts[B]
        for pos in (1, 11):
            first = script.snapshots[pos, "ModelStarted"]
            signal, writer, lost = script.reports[pos]
            kind, refused, _, _ = issue(walk.MODEL, first, B, [*signal[:-1], model_outage.REFUSED], writer, lost)
            self.assertEqual(kind, "ModelReported")
            reads = Reads(refused, 21300)
            self.assertFalse(any(item["pin"][0] == pos for item in discover(reads)["reports"]))
            self.assertEqual(reads.views[0][4], ["Refused", writer, lost])
            for stage in ("ModelReported", "Superseded"):
                found = discover(Reads(script.snapshots[pos, stage], 21300))["reports"][0]
                self.assertEqual((found["pin"][0], found["release"]), (pos, None))
            start, n, event, step, version, client, at = script.verdicts[pos]
            report = ["ReportModel", n, event, step, version[:2], start, ["NoReply"]]
            kind, held, _, _ = issue(walk.MODEL, script.snapshots[pos + 1, "ModelStarted"],
                                     client, report, "second", at + 2)
            self.assertEqual(kind, "ModelReported")
            kind, late, _, _ = issue(walk.MODEL, held, B, script.answers[pos], "late", at + 3)
            self.assertEqual(kind, "LateAnswer")
            for state in (held, late):
                found = discover(Reads(state, 21300))["reports"][:2]
                self.assertEqual([(r["pin"][0], r["used"], r["release"]) for r in found],
                                 [(pos + 1, 2, None), (pos, 1, None)])
                self.assertEqual(issue(walk.MODEL, state, "agent", ["Step"], "retry", 21400),
                                 ("Ignored", state, ["Quiet"], []))

    def test_changed_receipt_or_missing_verdict_stops_discovery(self):
        state = self.scripts[A].state
        for pos, path, value in (
            (17, (0,), 21299), (17, (1,), 18), (17, (2, 0), True), (17, (3,), []),
            (16, (1,), 16), (16, (2, 1), "other"), (16, (4, 1), 2000), (16, (4, 1), True),
            (15, (4, 1), "wrong"), (15, (4, 3), True), (15, (4, 3), 2), (15, (4, 4, 2), 18),
            (15, (4, 4, 0), 21301), (15, (4, 4, 3, 4, 2), "West1"), (1, (3,), ["x", "y"]),
        ):
            def edit(command, reply):
                row = reply["details"][1]
                if row[2][0] == pos:
                    replace(row, path, value)

            with self.subTest(position=pos, field=path), self.assertRaises(ValueError):
                discover(Reads(state, 21300, edit))
        for missing in range(17):
            reads = Reads(state, 21300)

            def stop(commands):
                if len(reads.commands) == missing:
                    raise InterruptedError
                return reads(commands)

            with self.assertRaises(InterruptedError):
                discover(stop)
            self.assertEqual(len(reads.views), missing)

    def test_receipts_compared_with_following_model_history(self):
        state = self.scripts[A].state
        old, new = [], []
        baseline, scan = Reads(state, 21300), Reads(state, 21300)

        def capture(reader, rows, commands):
            result = reader(commands)
            rows.append(result[0][0])
            return result

        def peek(command):
            return capture(baseline, old, [("runner", command)])[0][0]["details"][1]

        # Both workers start without a position. Only ModelHistory
        # returns the frozen context, even for an unrelated Note.
        target, releases = [], []
        while True:
            _, _, count, previous, entry = peek(["ModelHistory", target])
            pos = target[0] if target else count
            if entry[3][0] == ["NoReply"]:
                releases.append(peek(["RouteRelease", pos]))
            if not previous:
                break
            target = [pos - 1, *previous]
        found = discover(lambda commands: capture(scan, new, commands))
        self.assertEqual([row[1:] for row in releases],
                         [view[4][-1][1:] for view in scan.views if view[4][0] == "NoReply"])
        self.assertEqual([row["pin"][0] for row in found["reports"]], [15, 13, 11, 1])
        self.assertEqual([(len(rows), sum(map(compact_size, rows)), max(map(levels, rows)))
                          for rows in (old, new)], [(21, 72453, 16), (17, 21731, 8)])

    def test_emitted_walk_requires_the_joint_peek_and_both_links(self):
        for old, new in (
            ('["RouteWalk", target]] => {\n              for (@actor <- role) {\n                if (actor == "runner")',
             '["RouteWalk", target]] => {\n              for (@actor <- role) {\n                if (actor == "owner")'),
            ("routeWalk!(facts, store, job, journal, index, target, height, *result)", "result!([])"),
            ("[] => selected!([index.nth(0)] ++ index.nth(1))\n        _ => selected!(target)",
             "[] => selected!([])\n        _ => selected!(target)"),
            ("lookupNote!(index, target, *loaded) |\n      for (@pin <- selected; @entry <- loaded)",
             "loaded!([]) |\n      for (@pin <- selected; @entry <- loaded)"),
            ("target == [] and index.nth(0) == 0", "true"),
            ("ask == step and grant == start and start == winner", "true"),
            ("ask == step and grant == start and key == [step, start]", "true"),
            ("routeRelease!(facts, store, job, journal, index, position, height, *checked)", "checked!([])"),
            ('pin, previous, ["NoReply", report, lost, used, release]', 'pin, [], ["NoReply", report, lost, used, []]'),
            ('pin, previous, ["Refused", report, lost]', 'pin, previous, ["Note", lost]'),
        ):
            with self.subTest(old=old):
                self.assertEqual(self.source.count(old), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(self.source.replace(old, new))
