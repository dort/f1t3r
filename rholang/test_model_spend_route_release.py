"""Check released routes from the first NoReply through two MM2 repairs and rollback."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_flat, model_past_worker,
               model_spend_route as routed, model_spend_route_release as released)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN, URI
from .test_model_past_repair import issue
from .test_model_release_race import compact_size, levels
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_history import TaggedScript, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = released.MODEL


class Script(TaggedScript):
    """Retain command evidence separately. Only the audit comparison sees it."""
    def __init__(self, source, client, accept):
        super().__init__(source, released.MODEL)
        self.client, self.accept = client, accept
        self.reports, self.decisions, self.answers = {}, {}, {}
        self.snapshots = {}
        self.handlers = {route: helpers.provider_handler(CHECKOUT) for route in routed.ROUTES.values()}
        self.rows = {route: [] for route in self.handlers}

    def issue(self, actor, signal, expected):
        receipt, writer = super().issue(actor, signal, expected)
        position = len(self.verdicts)
        if expected == "ModelReported":
            self.reports[position] = (deepcopy(signal), writer, self.heights[-1][2])
        if expected == "Superseded":
            self.decisions[position] = [writer, self.heights[-1][2], deepcopy(signal)]
        if expected in ("ModelStarted", "ModelReported", "Superseded", "Note", "Pause"):
            self.snapshots[position, expected] = self.state
        return receipt, writer

    def missing(self):
        # B can win after the preference window. Keep the later Notes on A.
        client = self.client
        if client == B:
            for _ in range(model_clients.WINDOW):
                self.read(client)
        worker = model_past_worker.checked_start(self.read(client), self.warm, clients=model_clients.CLIENTS,
                                                 capacity=CAPACITY)
        with closing(worker) as live:
            start = next(live)
            receipt, writer = self.issue(client, start, "ModelStarted")
            request = live.send((writer, receipt, self.read(client)))
            route = routed.ROUTES[client]
            with closing(helpers.send_request(**request)) as wire, TemporaryDirectory() as root:
                if self.accept:
                    body = model_body.response_bytes(model_body.reports(writer)[0])
                    response = helpers.finish_exchange(self.handlers[route], Path(root) / route, wire, body)
                    self.rows[route].extend(helpers.read(Path(root) / route))
                    self.answers[len(self.verdicts)] = live.send(response)
        refs = [*start[1:], writer]
        _, report = self.issue(client, ["ReportModel", *refs, ["NoReply"]], "ModelReported")
        return refs, report, request["payload"]

    def finish(self):
        self.through_35()
        self.turn(release=True)
        self.turn()
        self.issue("owner", ["Rollback", self.state[1][1]], "Restored")
        return self


def evidence(script, view, proof, returned):
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, position, grant):
        start, (_, n), event, step, (repair, recipe, route), client, at = grant
        return (kind, str(position), str(n), atom(event), atom(step), atom(start), client, route,
                str(at), atom(repair), recipe)

    pos = proof["position"]
    won = script.verdicts[pos - 1]
    (_, (_, n), event, step, (repair, recipe), start, _), report, lost = script.reports[pos]
    owner, closed, (action, (_, number), source, ask, version, first, writer, role) = script.decisions[pos]
    _, position, _, saved, (outcome, (_, _, (client, _, at), encoding), recorded, when, budget), _, _, _ = view
    input_id, used, limit, (question, grant), _ = budget
    facts = [
        reservation("Won", pos, won), reservation("Saved", position, saved),
        ("Reported", str(pos), str(n), atom(event), atom(step), atom(start), atom(repair), recipe,
         atom(report), str(lost)),
        (outcome, atom(input_id), str(used), str(limit), atom(question), atom(grant), client, str(at), encoding,
         atom(recorded), str(when)),
        (action, str(number), atom(source), atom(ask), atom(version), atom(first), atom(writer), role,
         atom(owner), str(closed)),
        (view[-1][0], str(pos), str(proof["number"]), atom(proof["event"]), *map(atom, proof["key"]),
         proof["client"], proof["model_route"], atom(proof["repair"]), atom(proof["report"][0]),
         atom(proof["decision"][0]), str(proof["decision"][1]), atom(proof["late"]) if proof["late"] else "None",
         "Unknown" if proof["provider"] is None else "Known"),
        ("Return", atom(start), atom(returned) if returned else "None"),
    ]
    counts = []
    for route in ("East1", "West1"):
        rows = [row for row in script.rows[route] if row["request_deploy_id"] == step]
        counts.append(str(len(rows)))
        for row in rows:
            # Without a late report the archive has no response bytes to compare.
            body = atom(base64.b64decode(row["response_body"]).hex()) if returned else "None"
            facts.append(("Arrival", atom(step), route, str(row["status"]), body))
    facts.append(("Counts", atom(step), *counts))
    if returned:
        facts.append(("LateBytes", atom(returned), atom(model_body.response_bytes(returned[-1]).hex())))
    label = "Late" if returned else "Arrived" if script.accept else "Absent"
    yield facts, (label, str(pos), atom(start), won[4][2], atom(owner))
    yield from broken_relay_evidence(facts)
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in row) if row[0] != "Counts"
           else (row[0], row[1], row[3], row[2]) for row in facts], None


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = released.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        cls.scripts = {(who, accepted): Script(cls.source, who, accepted).finish()
                       for who, accepted in product((A, B), (False, True))}

    def test_all_releases_and_only_releases_after_rollback(self):
        cases = []
        for who in (A, B):
            absent, served = (self.scripts[who, flag] for flag in (False, True))
            self.assertEqual(absent.state, served.state)
            self.assertEqual(absent.state[4][0], 17)
            self.assertEqual(set(served.answers), {1, 11, 13, 15})
            for route in routed.ROUTES.values():
                self.assertEqual(absent.handlers[route].served, 0)
                self.assertEqual(served.handlers[route].served, 4 if route == routed.ROUTES[who] else 0)
            found = {}
            for pos in range(1, 18):
                reads = Reads(absent.state, 21300)
                reads([("runner", ["RouteRelease", pos])])
                if not reads.views[0]:
                    continue
                cold, proof = fresh_recovery(absent.state, dict(position=pos), pages=Reads,
                                             recover=released.recover, height=21300)
                found[pos] = proof["number"]
                self.assertEqual(cold.commands, [["RouteRelease", pos]])
                self.assertEqual(reads.views[0][3], absent.verdicts[pos - 1])
                self.assertEqual(proof["decision"], absent.decisions[pos])
                self.assertEqual(proof["report"], list(absent.reports[pos][1:]))
                self.assertIsNone(proof["provider"])
                self.assertTrue({"command", "relay", "offer", "request_body", "context"}.isdisjoint(proof))
                cases.extend(evidence(absent, reads.views[0], proof, []))
                cases.extend(evidence(served, reads.views[0], proof, []))
                answer = served.answers[pos]
                kind, state, effect, details = issue(released.MODEL, served.state, who, answer, "late", 21201)
                returned = ["late", 21201, answer[-1]]
                self.assertEqual((kind, effect, model_flat.pack(details)), ("LateAnswer", ["Quiet"], returned))
                self.assertEqual((state[:4], state[4][3], state[5:]),
                                 (served.state[:4], served.state[4][3], served.state[5:]))
                again, late = fresh_recovery(state, dict(position=pos), pages=Reads,
                                             recover=released.recover, height=21300)
                self.assertEqual(late, dict(proof, late=returned))
                cases.extend(evidence(served, again.views[0], late, returned))
                for other in served.answers.keys() - {pos}:
                    self.assertEqual(released.archived(state, RUN, other, 21300),
                                     released.archived(served.state, RUN, other, 21300))
            self.assertEqual(found, {1: 7, 11: 31, 13: 34, 15: 37})
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_release.mm2", cases)
            self.assertEqual(counts, dict(Absent=8, Arrived=8, Late=8, withheld=1904))

    def test_archived_phase_and_size_compared_with_the_keyed_read(self):
        for who, pos in product((A, B), (1, 11, 13, 15)):
            script = self.scripts[who, True]
            for stage, index in (("ModelReported", pos), ("Superseded", pos), ("Note", pos + 1)):
                state = script.snapshots[index, stage]
                self.assertEqual(released.archived(state, RUN, pos, 21300), [])
            paused = script.snapshots[pos + 1, "Pause"]
            self.assertEqual(released.archived(paused, RUN, pos, 21300)[2], pos + 1)
            key = [pos, *script.state[5][pos][0]]
            _, late, _, _ = issue(released.MODEL, script.state, who, script.answers[pos], "late", 21201)
            for state, extra in ((script.state, 0), (late, 539)):
                def peek(command):
                    return Reads(state, 21300)([("runner", command)])[0][0]

                new = peek(["RouteRelease", pos])
                old = peek(["ReleaseHistory", key])
                current, previous = (item["details"][1] for item in (new, old))
                self.assertEqual(current[5:], previous[5:])
                self.assertEqual(current[4][-1], previous[4][-1][1])
                self.assertEqual(bool(peek(["RoutePair", pos + 1])["details"][1]), pos in (13, 15))
                self.assertEqual((compact_size(new), levels(new)), ((2204 if pos == 1 else 2471) + extra, 6))
                self.assertEqual((compact_size(old), levels(old)),
                                 (3858 + extra, 16) if pos == 1 else (4116 + extra, 15))

    def test_only_the_runner_can_peek_and_only_below_the_head(self):
        state = self.scripts[A, False].state
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(issue(released.MODEL, state, role, ["RouteRelease", 1], "peek", 21300),
                             ("Ignored", state, ["Quiet"], []))
        sparse = deepcopy(state)
        sparse[5] = {}
        for pos in (True, 0, -1, 2**63, [], "1"):
            self.assertEqual(released.archived(sparse, RUN, pos, 21300), [])
            with self.assertRaises(ValueError):
                model_past_worker.command_term(RUN, URI, ["RouteRelease", pos])
            with self.assertRaises(ValueError):
                released.recover(RUN, self.fail, [], position=pos)
        for pos in (17, 18):
            self.assertEqual(issue(released.MODEL, sparse, "runner", ["RouteRelease", pos], "peek", 21300)[3],
                             ["peek", []])
        # No previous pair, stored live route, confirmation or page is needed.
        del sparse[4][2]["Route"]
        sparse[8:] = [{}, {}]
        for pos, other in ((1, 11), (11, 1)):
            sparse[5] = {pos: state[5][pos], **{table: {pos: state[5][table][pos]} for table in ("routes", "sends")}}
            self.assertEqual(released.archived(sparse, RUN, pos, 21300), released.archived(state, RUN, pos, 21300))
            for table in ("routes", "sends", None):
                changed = deepcopy(state)
                del (changed[5][table] if table else changed[5])[pos]
                self.assertIsNone(issue(released.MODEL, changed, "runner", ["RouteRelease", pos], "peek", 21300))
                self.assertTrue(released.archived(changed, RUN, other, 21300))

    def test_a_second_noreply_stays_held_even_when_the_first_answer_arrives(self):
        for who, pos in product((A, B), (1, 11)):
            script = self.scripts[who, True]
            won = script.snapshots[pos + 1, "ModelStarted"]
            start, n, event, step, version, client, at = script.verdicts[pos]
            report = ["ReportModel", n, event, step, version[:2], start, ["NoReply"]]
            kind, held, _, _ = issue(released.MODEL, won, client, report, "second", at + 2)
            self.assertEqual(kind, "ModelReported")
            kind, late, _, _ = issue(released.MODEL, held, who, script.answers[pos], "late", at + 3)
            self.assertEqual(kind, "LateAnswer")
            for state in (held, late):
                self.assertEqual(state[4][3], [event, 2, 2, [step, start], []])
                reads = Reads(state, at + 4)
                key = [pos, *state[5][pos][0]]
                reads([("runner", ["ReleaseHistory", key])])
                self.assertEqual(reads.views[0][-1][0], "Reported")
                with self.assertRaises(ValueError):
                    released.recover(RUN, reads, [], position=pos)
                self.assertEqual(reads.views[-1], [])
                self.assertEqual(issue(released.MODEL, state, "agent", ["Step"], "retry", at + 6),
                                 ("Ignored", state, ["Quiet"], []))

    def test_private_mismatch_and_changed_receipt_are_checked_separately(self):
        script = self.scripts[A, False]
        for pos in (1, 11):
            def refuse(indices, value):
                def edit(command, reply):
                    replace(reply["details"][1], indices, value)

                reads = Reads(script.state, 21300, edit)
                with self.assertRaises(ValueError):
                    released.recover(RUN, reads, [], position=pos)
                self.assertEqual(reads.commands, [["RouteRelease", pos]])

            for indices, wrong in (
                ((0,), "other"), ((1,), ["Zero"]), ((2,), "foreign"), ((3,), "different"),
                ((4, 0), "changed"), ((4, 1), "Spaced1"), ((4, 2), "West1"), ((5,), B), ((6,), 1200),
            ):
                with self.subTest(pos=pos, indices=indices):
                    changed = deepcopy(script.state)
                    replace(changed[5]["routes"][pos], indices, wrong)
                    self.assertEqual(released.archived(changed, RUN, pos, 21300), [])
                    refuse((3, *indices), wrong)
            start = script.verdicts[pos - 1][0]
            for indices, wrong in (
                ((4, 2, start, 1, 2, 6), "foreign"), ((4, 2, start, 1, 2, 7), "agent"),
                ((4, 2, start, 1, 1), 21301), ((4, 2, start, 3, 0), B),
                ((5, pos, 2, 2), "other"), ((5, pos, 3, 1, 1), 2), ((5, "sends", pos, 1), ["helper"]),
            ):
                changed = deepcopy(script.state)
                replace(changed, indices, wrong)
                self.assertEqual(released.archived(changed, RUN, pos, 21300), [])
            for indices, wrong in (
                ((0,), 21299), ((1,), pos + 1), ((2,), pos), ((4, 1, 0), B), ((4, 1, 1), 1300),
                ((4, 2), "other"), ((4, 3), 21301), ((4, 4, 1), True), ((4, 4, 3, 1), "other"),
                ((5, 0), start), ((5, 1), 21301), ((5, 2, 6), "other"), ((7,), ["Released"]),
                ((6,), ["late", 21301, model_body.reports(start)[0]]),
                ((6,), ["late", 21201, model_body.reports("foreign")[0]]),
            ):
                with self.subTest(pos=pos, receipt=indices):
                    refuse(indices, wrong)

    def test_matching_changes_need_the_independent_verdicts(self):
        cases = []
        for who, pos in product((A, B), (1, 11)):
            script = self.scripts[who, False]
            start = script.verdicts[pos - 1][0]
            for change in ("Start", "Supersede"):
                state = deepcopy(script.state)
                if change == "Start":
                    state[5]["routes"][pos][-1] += 1
                    state[5][pos][2][1][0][2][-1] += 1
                else:
                    state[4][2][start][1][0] = "foreign-owner-writer"
                reads = Reads(state, 21300)
                proof = released.recover(RUN, reads, [], position=pos)
                facts, _ = next(evidence(script, reads.views[0], proof, []))
                cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_release.mm2", cases),
                             dict(withheld=8))

    def test_emitted_read_guards(self):
        for old, new in (
            ('["RouteRelease", position]] => {\n              for (@actor <- role) {\n                if (actor == "runner")',
             '["RouteRelease", position]] => {\n              for (@actor <- role) {\n                if (actor == "owner")'),
            ("routeRelease!(facts, store, job, journal, index, position, height, *result)", "result!([])"),
            ("position > 0 and position < index.nth(0)", "true"),
            ("@saved <<- @[*routes, pair]) {\n                match saved", "@saved <- @[*routes, pair]) {\n                match saved"),
            ("resolvedNote!(facts, store, job, index, [position, step, start]", "resolvedNote!(facts, store, job, index, []"),
            ('decision, late, ["Archived"]] => {\n                            if', 'decision, late, _] => {\n                            if'),
            ("claim == [client, start, at] and encoding == recipe and\n                                input",
             "true and input"),
            ("input == event and number == n and repair == version", "true"),
            ("not (at > lost)) {\n                              out!", "true) {\n                              out!"),
            ("out!([height, position, count, saved,", "out!([height, position, count, [],"),
            ('decision, late, ["Archived"]])', 'decision, [], ["Archived"]])'),
        ):
            with self.subTest(old=old):
                self.assertEqual(self.source.count(old), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(self.source.replace(old, new))
