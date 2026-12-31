"""Compare Start 38 across a route change, before and after the second debit."""
import base64
from contextlib import closing
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_body, model_clients, model_encoding_worker, model_flat,
               model_repair_race, model_spend_outcome, model_spend_route as routed)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_outcome import Reads
from .test_model_spend_supersede import SupersedeFixture
from .test_query_start import CHECKOUT


def tagged(command, target):
    return [*command[:4], [*command[4], target]]


def evidence(before, reads, command, own, receipt, after, recheck, route):
    """Project independent observations of the release, the winning command and the live job."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def query(name, view):
        (priority, through, claim, recipe), base, wait = view["receipt"]["details"][2]
        _, (_, n), (_, store, (_, event, step), _) = wait
        return (name, str(n), atom(event), step, atom(store[1]), recipe, atom([priority, through]),
                atom([base, wait]), *map(str, claim))

    prior = reads.views[1][0]
    _, (_, _, lost, _), _, ((outcome,), (source, used, limit, (old, first), _)) = prior[4]
    owner, _, (action, (_, n), event, previous, repair, grant, report, role) = recheck[5]
    phase, step, (preferred, through, claim, encoding), debit = recheck[7]
    begin, (_, number), target, ask, (base, recipe, proposed) = command
    writer, (_, m), actual, question, (version, spelling, issued), holder, at = receipt["details"]
    user, spent, cap, (opened, winner), _ = debit
    return [
        (outcome, atom(prior[1:6]), atom(source), str(used), str(limit), atom(old), atom(first), lost, prior[5][0]),
        (action, owner, str(n), atom(event), atom(previous), atom(repair), atom(grant), report, role),
        (phase, atom(recheck[1:6]), step, atom([preferred, through]), encoding, *map(str, claim)),
        query("Opened", before),
        (begin, own, before["client"], str(number), atom(target), ask, atom(base), recipe, proposed),
        (receipt["kind"], writer, str(m), atom(actual), question, atom(version), spelling, issued, holder, str(at)),
        query("Confirmed", after),
        ("Spent", atom(user), str(spent), str(cap), opened, winner),
        ("Worker", after["client"], route),
    ]


class RouteReads(Reads):
    model = routed.MODEL


class RouteFixture(SupersedeFixture):
    route_reads = RouteReads

    @classmethod
    def setUpClass(cls):
        # Fork only at the held and released checkpoints. Nothing rewrites the prefix.
        cls.model, cls.reads = model_spend_outcome.MODEL, Reads
        super().setUpClass()
        cls.reference = cls().granted(cls.sample, accept=False)
        cls.model, cls.reads = cls.route_reads.model, cls.route_reads
        cls.source = cls.model.install(RUN, model_clients.KEYS, preferred=A)

    def observe(self, state, role, ref, height):
        kind, same, effect, details = issue(self.model, state, role, ["QueryAttempt"], ref, height)
        self.assertEqual((kind, same, effect), ("QueryAttempt", state, ["Quiet"]))
        receipt = model_flat.pack(dict(run=RUN, kind=kind, effect=effect, details=details))
        return dict(run=RUN, client=role, read=ref, records=[], receipt=receipt)

    def session(self, client, current):
        awake = self.reference.awake
        before = self.observe(awake, client, "before", 21035)
        reads = self.reads(awake, 21036)
        live = self.enterContext(closing(routed.live_start(before, reads, capacity=CAPACITY, current_route=current)))
        command = next(live)
        self.assertEqual(command, tagged(start(awake), routed.ROUTES[client]))
        self.assertEqual(len(reads.commands), 16)
        kind, won, effect, details = issue(self.model, awake, client, command, "s38", 21055)
        self.assertEqual((kind, effect, won[4][3]), ("ModelStarted", ["Quiet"],
                         [command[2], 2, 2, ["wake38", "s38"], []]))
        receipt = model_flat.pack(dict(run=RUN, kind=kind, state=won[:3], effect=effect, details=details))
        after = self.observe(won, client, "confirm", 21058)
        return live, won, before, reads, command, receipt, after


class RouteTests(RouteFixture):
    def test_rendered_start_checks_both_signers_before_the_only_reservation(self):
        original = model_spend_outcome.MODEL.install(RUN, model_clients.KEYS, preferred=A)
        # Compare every other token, including the live-Ask guard and both decline paths.
        guard = '''((actor == "clientA" and signal == ["StartModel", n, input, ask, [store.nth(1), recipe, "East1"]]) or
                    (actor == "clientB" and signal == ["StartModel", n, input, ask, [store.nth(1), recipe, "West1"]]))) {
                    reserveModel!(input, ask, facts, store, job,
                      ["ModelJob", job.nth(1), available.nth(2), through, [actor, identity, height], recipe],
                      [identity, n, input, ask, signal.nth(4), actor, height], *out)'''
        begin = original.index('signal == ["StartModel"')
        end = original.index("} else", begin)
        self.assertEqual(original.count("reserveModel!("), 1)
        self.assertEqual(check_replies.TOKEN.findall(self.source),
                         check_replies.TOKEN.findall(original[:begin] + guard + original[end:]))

    def test_mismatch_and_a_hold_leave_the_whole_reservation_unchanged(self):
        awake, held = self.reference.awake, self.reference.held
        legacy = start(awake)
        for client, peer in ((A, B), (B, A)):
            good = tagged(legacy, routed.ROUTES[client])
            self.apply(held, client, good, "before-release", 21024, "Ignored")
            for other in (legacy, tagged(legacy, "East0"), tagged(legacy, routed.ROUTES[peer]),
                          [*legacy[:4], ["other", legacy[4][1], routed.ROUTES[client]]],
                          [*legacy[:4], [legacy[4][0], "Spaced1", routed.ROUTES[client]]]):
                self.apply(awake, client, other, "foreign", 21054, "Ignored")
            self.apply(awake, "runner", good, "reader", 21054, "Ignored")
            missing = deepcopy(awake)
            missing[6][3][-1] = "wrong-owner"
            self.apply(missing, client, good, "without-release", 21054, "Ignored")
            baseline = issue(model_spend_outcome.MODEL, awake, client, legacy, "s38", 21055)
            self.assertEqual(baseline[0], "ModelStarted")
            won = self.apply(awake, client, good, "s38", 21055, "ModelStarted")
            self.assertEqual(won, baseline[1])
            self.apply(won, peer, tagged(legacy, routed.ROUTES[peer]), "rival", 21056, "Ignored")
            self.apply(won, client, good, "again", 21057, "Ignored")
        self.apply(awake, B, tagged(legacy, "West1"), "early", awake[2][3], "Ignored")

    def test_changed_route_cannot_redirect_or_refund_a_winning_start(self):
        for client, peer in ((A, B), (B, A)):
            route, wrong = routed.ROUTES[client], routed.ROUTES[peer]
            before = self.observe(self.reference.awake, client, "before", 21035)
            for cut in (0, 1):
                reads = RouteReads(self.reference.awake, 21036)
                current = Mock(side_effect=[route] * cut + [wrong])
                with self.assertRaisesRegex(ValueError, "route"):
                    next(routed.live_start(before, reads, capacity=CAPACITY, current_route=current))
                self.assertEqual(len(reads.commands), 16 * cut)
            for fault in ("changed", "missing", "other", "stale", "writer"):
                current = Mock(side_effect=[route, route, wrong if fault == "changed" else route])
                live, won, before, _, command, receipt, after = self.session(client, current)
                if fault == "missing":
                    receipt["details"][4].pop()
                if fault == "other":
                    receipt["details"][4][-1] = wrong
                if fault == "stale":
                    after = before
                with self.subTest(fault=fault, client=client), self.assertRaises(ValueError):
                    live.send(("other" if fault == "writer" else "s38", receipt, after))
                self.apply(won, peer, tagged(start(self.reference.awake), wrong), "rival", 21059, "Ignored")
                # Neither a route error nor a replacement read can authorize another grant.
                refusal = ["ReportModel", *command[1:4], command[4][:2], "s38", ["RouteRefused"]]
                self.apply(won, client, refusal, "refused", 21060, "Ignored")
                with self.assertRaises(ValueError):
                    next(routed.live_start(self.observe(won, client, "restart", 21061),
                                           RouteReads(won), capacity=CAPACITY, current_route=lambda: route))

    def test_one_handler_then_one_repaired_note(self):
        for client, peer in ((A, B), (B, A)):
            live, won, _, _, _, receipt, after = self.session(client, lambda: routed.ROUTES[client])
            route, request = live.send(("s38", receipt, after))
            self.assertEqual(route, routed.ROUTES[client])
            ref, at, opened = after["receipt"]["details"]
            fields, _, (tag, number, _) = opened
            full, _ = model_repair_race.Script(RUN, won, None).warm(RUN, ref, at, opened)
            self.assertEqual(request, model_encoding_worker.reconstruct(
                RUN, linked([tag, number, full]), fields[:3], fields[3]))
            handlers = {name: helpers.provider_handler(CHECKOUT) for name in routed.ROUTES.values()}
            with TemporaryDirectory() as directory:
                log = Path(directory) / "handler"
                body = model_body.response_bytes(model_body.reports("s38")[0])
                reply = helpers.exchange_bytes(handlers[route], log, **request, response_body=body)
                row, = helpers.read(log)
            self.assertEqual((handlers[route].served, handlers[routed.ROUTES[peer]].served), (1, 0))
            self.assertEqual((row["request_deploy_id"], base64.b64decode(row["body"])), ("wake38", request["payload"]))
            answer = live.send(reply)
            noted = self.apply(won, client, answer, "note38", 21059, "Note")
            self.apply(noted, client, answer, "copy", 21060, "Ignored")
            self.check_rules(SimpleNamespace(source=self.source, state=self.reference.awake), won, answer, noted)

    @skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the MM2 comparison")
    def test_compare_the_release_route_winner_and_debit(self):
        cases = []
        for client, peer in ((A, B), (B, A)):
            route = routed.ROUTES[client]
            live, won, before, reads, command, receipt, after = self.session(client, lambda: route)
            bound, _ = live.send(("s38", receipt, after))
            # A separate runner observes the debit without access to the winning worker.
            recheck = RouteReads(won, 21059)
            recheck([("runner", ["SpendRecheck"])])
            facts = evidence(before, reads, command, "s38", receipt, after, recheck.views[0], bound)
            cases.append((facts, ("Matched", "wake38", "s38", route)))
            cases.extend(broken_relay_evidence(facts))
            # Consistently changing all three route fields must also fail.
            for changed in (routed.ROUTES[peer], "Old"):
                cases.append(([tuple(changed if arg == route else arg for arg in row) for row in facts], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route.mm2", cases)
        self.assertEqual(counts, dict(Matched=2, withheld=150))
