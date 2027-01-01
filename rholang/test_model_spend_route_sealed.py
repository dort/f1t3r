"""Cold recovery after Pause 44 with an independent check of a moving archive."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import check_replies, helpers, model_flat, model_spend_route as routed, model_spend_route_sealed as sealed
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_after import Reads as Original
from .test_model_spend_route_delivery import DeliveryFixture
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = sealed.MODEL


def evidence(path, other, decision, turn, win, page, report, reads, proof, log, phase):
    """The actual Pause, earlier decision, grant verdicts and destination are outside recovery."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def key(grant):
        return atom([grant[3], grant[0]])

    observed, (at, position, initial, grant, (previous, entry)) = reads.views[0]
    i = reads.commands.index(["PastPage", turn.page[0]])
    earlier, prior, (saved, note, (repeated, _)) = reads.views[i - 1:i + 2]
    current = proof["current"]
    _, accepted, hold, owner = page[1][1][2]
    facts = [
        ("Earlier", str(earlier[0]), str(earlier[1][0]), str(earlier[2]), atom(earlier[5]),
         atom(earlier[1][1:]), atom(earlier[7][3][3])),
        ("Pair", str(note[1]), atom(saved), atom(note[3]), key(saved), key(note[3]), atom(repeated[5])),
        ("Written", atom(decision), atom(turn.page), atom(win.ref.full)), ("Pause42", atom(prior)),
        (win.kind, atom(win.grant), win.ref.step, win.grant[0], win.client, win.route, atom(win.request["payload"].hex())),
        ("Pause44", atom(page), atom(page[0]), accepted[-1], atom([accepted]), hold, owner),
        ("Recorded", win.sender, atom([["Accepted", RUN, win.job[1], win.sender]]), "hold43", "confirm43"),
        ("Sealed", atom(observed), str(at), str(position), str(initial), atom(grant), grant[5], grant[4][2],
         atom(previous), entry[2][1]),
        (current["status"], str(current["observed"]), str(current["head"]), str(current["number"]),
         *current["key"], current["client"], current["model_route"], atom(current["context"]),
         atom(current["request_body"]),
         atom(current["checkpoint"]), *current["delivery_status"], current["destination"]),
        ("Log", atom(log) if log else "Empty"),
    ]
    for old, name in ((path, "first"), (other, "second")):
        grant = old.receipt["details"]
        item = proof[name]
        facts.append(("Won", str(grant[1][1]), atom(grant), key(grant), atom(old.request["payload"].hex())))
        facts.append(("Rebuilt", str(item["observed"]), str(item["number"]), item["status"],
                      atom(item["key"]), atom(item["request_body"])))
    for command, view in zip(reads.commands[1:i], reads.views[1:i], strict=True):
        if command[0] == "ReleaseHistory":
            facts.append((command[1] if view else "EmptyBefore", *map(str, command[2:-1]), *map(str, command[-1])))
        else:
            when, _, count, link, (step, (_, (fields, _, (_, _, context)), author, lost), _, (body, _)) = view
            who, writer, _ = fields[2]
            changed = proof["displaced"]
            facts.extend([
                ("Head", str(when), str(count), *link, atom(context[3][1]), step, writer, who, author, str(lost), *body),
                ("ModelReported", report[0], str(report[1]), *report[2:5], *report[5]),
                ("Displaced", str(changed["observed"]), *map(str, changed["pin"]),
                 changed["report"][0], str(changed["report"][1]), *changed["report"][2]),
            ])
    return facts, ("Delivered" if log else "NoArrival", phase, atom(page[0]))


class SealedFixture(DeliveryFixture):
    model = sealed.MODEL
    pages = Reads

    def finish(self, win, offer, hold, late, *, owner="confirm43", pause="pause44"):
        claimed, _, _ = self.advance(win, offer, hold, late)
        confirmed = self.confirm(self.stop(claimed, win), win, writer=owner)
        asked = self.apply(confirmed, "agent", ["Step"], "local44", 21160, "Ask")
        kind, state, effect, details = issue(
            self.model, asked, "helper", ["Answer", ["Number", 44], ["Rests"]], pause, 21161)
        self.assertEqual((kind, effect), ("Pause", ["Quiet"]))
        return state, model_flat.pack(details)

    def advance45(self, state, client, at=21163):
        event = ["Event", ["Number", 45], state[1][1], "query-send"]
        received = self.apply(state, "agent", event, "event45", at, "Hear")
        asked = self.apply(received, "agent", ["Step"], "ask45", at + 1, "Ask")
        command = tagged(start(asked), routed.ROUTES[client])
        won = self.apply(asked, client, command, "s45", at + 8, "ModelStarted")
        report = ["ReportModel", *command[1:4], command[4][:2], "s45", ["NoReply"]]
        reported = self.apply(won, client, report, "report45", at + 10, "ModelReported")
        return received, asked, won, reported


class SealedTests(SealedFixture):
    def recover(self, state, edit=None, *, height=21174, gap=None, later=None):
        reads = Reads(state, height, edit)

        def advance(commands):
            if len(reads.commands) == gap:
                reads.state, reads.height = later, height + 12
            return reads(commands)

        return reads, sealed.recover(RUN, advance, [], capacity=CAPACITY)

    def test_sealed_requests_against_the_actual_writes_and_logs(self):
        cases, controls = [], []
        for (_, client, style), path in self.paths.items():
            for who in (A, B):
                late40 = None if who == client else (21034 if style else 21102)
                decision, other, _, _, sent = self.note41(path, client, who, 1 - style, late40)
                for mode, winner in product(("Event", "Resume"), (A, B)):
                    turn = self.intake(sent, mode)
                    _, win, *outcomes = self.outcomes(self.opened43(turn), winner, style)
                    state, page = self.finish(win, *outcomes)
                    reported = self.advance45(state, who)[-1]
                    args = path, other, decision, turn, win, page, self.reports["45"]
                    with TemporaryDirectory() as root:
                        dest = Path(root) / "destination"
                        dest.touch()
                        empty = helpers.read(dest)
                        helpers.append(dest, ["Accepted", RUN, win.job[1], win.sender])
                        log = helpers.read(dest)
                    for phase, source, height, size in (("Stable", state, 21162, 20), ("Changed", state, 21162, 22),
                                                        ("Later", reported, 21174, 21)):
                        if phase == "Changed":
                            reads, proof = self.recover(source, height=height, gap=1, later=reported)
                            self.assertEqual(reads.views[1], [])
                        else:
                            reads, proof = fresh_recovery(source, dict(capacity=CAPACITY), pages=Reads,
                                                          recover=sealed.recover, height=height)
                        self.assertEqual((len(reads.commands), reads.commands[0]), (size, ["RouteSealed", 19]))
                        self.assertEqual(reads.views[0][0], page)
                        self.assertEqual(page[0], ["Checkpoint", 16, 74, "pause44"])
                        self.assertEqual(reads.views[0][1][3], win.grant)
                        for name, old in (("first", path), ("second", other), ("current", win)):
                            item = proof[name]
                            self.assertEqual((item["model_route"], item["request_body"]),
                                             (old.route, old.request["payload"].hex()))
                            self.assertEqual((item["destination"], item["provider"]), ("Unknown", None))
                            self.assertTrue({"command", "offer", "relay"}.isdisjoint(item))
                        item = proof["current"]
                        self.assertEqual((item["context"], item["observed"]), (win.ref.full, height))
                        self.assertEqual(item["delivery_status"], ["OwnerConfirmed", win.sender, "hold43", "confirm43"])
                        self.assertEqual(proof["displaced"] is None, phase == "Stable")
                        for rows in (empty, log):
                            cases.append(evidence(*args, reads, proof, rows, phase))
                        for wrong in (log + log, [["Accepted", RUN, win.job[1], "send41"]]):
                            controls.append((evidence(*args, reads, proof, wrong, phase)[0], None))
                    for changes in (dict(owner="anotherOwner"), dict(pause="anotherPause")):
                        alternate, _ = self.finish(win, *outcomes, **changes)
                        reads, proof = self.recover(alternate, height=21162)
                        self.assertEqual(proof["current"]["request_body"], win.request["payload"].hex())
                        controls.append((evidence(*args, reads, proof, log, "Stable")[0], None))
        self.assertEqual((len(cases), len(controls)), (384, 512))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(field, field) for field in fact) for fact in facts], None))
        self.assertEqual(len(controls), 44288)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_sealed.mm2", cases + controls)
            self.assertEqual(counts, dict(NoArrival=192, Delivered=192, withheld=len(controls)))

    def test_during_every_gap_only_an_empty_before_needs_a_later_head(self):
        pin = [19, "ask43", "s43"]
        for (_, client, style), path in self.paths.items():
            peer = B if client == A else A
            *_, sent = self.note41(path, client, peer, style)
            for mode in ("Event", "Resume"):
                _, win, *outcomes = self.outcomes(self.opened43(self.intake(sent, mode)), peer, style)
                state, page = self.finish(win, *outcomes)
                first, initial = self.recover(state, height=21162)
                self.assertEqual(first.commands[1], ["ReleaseHistory", "Before", pin])
                self.assertEqual(initial["first"]["late"], [])
                for gap in range(1, len(first.commands)):
                    at = 21162 + gap
                    late = self.apply(state, client, path.answer, "late40", at, "LateAnswer")
                    later = self.advance45(late, client, at)[-1]
                    reads, proof = self.recover(state, height=21162, gap=gap, later=later)
                    with self.subTest(mode=mode, gap=gap):
                        self.assertEqual(reads.views[0][0], page)
                        self.assertEqual(proof["current"], initial["current"])
                        if gap == 1:
                            self.assertEqual(reads.views[1], [])
                            self.assertEqual(reads.commands[2:4], [["ModelHistory", []],
                                                                  ["ReleaseHistory", "Continue", 20, pin]])
                            self.assertEqual(proof["displaced"], dict(observed=21176, pin=[20, "ask45", "s45"],
                                                                      report=["report45", 21173, ["NoReply"]]))
                            self.assertEqual(proof["first"], dict(initial["first"], observed=21177,
                                                                  late=["late40", at, path.answer[-1]]))
                            self.assertEqual(proof["second"], dict(initial["second"], observed=21177))
                        else:
                            self.assertEqual(reads.commands, first.commands)
                            self.assertEqual(proof, initial)

    def test_reference_reads_private_rows_and_rollback(self):
        _, win, offer, hold, late = self.fixture43()
        state, page = self.finish(win, offer, hold, late)
        rolled = self.apply(state, "owner", ["Rollback", state[1][1]], "rollback", 21162, "Restored")
        self.assertNotEqual(state[1], rolled[1])
        *stages, reported = self.advance45(state, A)

        def read(source, signal=None, actor="runner"):
            return issue(self.model, source, actor, signal or ["RouteSealed", 19], "peek", 21174)

        for source in (offer, hold, late):
            self.assertEqual(read(source)[3], ["peek", []])
        for actor in ("agent", "helper", "owner", A, B):
            self.assertEqual(read(state, actor=actor), ("Ignored", state, ["Quiet"], []))
        for source in (state, rolled, *stages, reported):
            self.assertEqual(read(source, ["DeliveryStatus", []])[3], ["peek", []])
            self.assertEqual(read(source, ["RoutePaused"])[3], ["peek", []])
            cursor = model_flat.pack(read(source, ["Inspect"])[1][0])[3][1][-1]
            old = read(source, ["PastPage", cursor])[3][1]
            history = read(source, ["RouteHistory", 19])[3][1]
            self.assertEqual(model_flat.pack(old), page)
            self.assertEqual(read(source), ("RouteSealed", source, ["Quiet"], ["peek", [old, history]]))
            for pos in (17, 18, 20, 21):
                self.assertEqual(read(source, ["RouteSealed", pos])[3], ["peek", []])
        self.assertEqual(self.recover(rolled)[1], self.recover(state)[1])

        for index, table, key in ((9, None, 16), (8, None, ("outcome43", "send43")),
                                  (5, None, 19), (5, "routes", 19), (5, "sends", 19)):
            missing = deepcopy(reported)
            del (missing[index][table] if table else missing[index])[key]
            self.assertIsNone(read(missing))
            # The two private reads run together even if one will reply empty.
            if index == 9:
                missing[5]["routes"][19] = []
            elif index == 5:
                missing[9][16][0] = missing[9][15][0]
            self.assertIsNone(read(missing))
        for indices, wrong in (
            ((4, 2, "Send", 2), 21150), ((4, 2, "Send", 2), 21175), ((5, "routes", 19, 4, 2), "East1"),
            ((5, 19, 3, 1, 1), 2), ((5, 19, 2, 5), ["other"]), ((8, ("outcome43", "send43"), 2, 3), "confirm41"),
            ((9, 16, 0, 3), "pause42"), ((9, 16, 1, 2, 1, 2, 1, 3), "send41"),
            ((9, 16, 1, 2, 2, 2, 2, 1, 2), 69),
        ):
            changed = [deepcopy(field) for field in state]
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(read(changed)[3], ["peek", []])
        for original in (state, rolled):
            # A consistent substitution of the old tool's result passes
            # the ordinary historical lookup. Replay the adopted rule too.
            changed = [deepcopy(field) for field in original]
            fallback = ["Ids", ["A", "D"]]
            changed[5][19][2][4][7] = fallback
            changed[8]["outcome43", "send43"][2][1][2][7] = fallback
            rows = changed[9][16][1][2]
            rows[1][2][1][2][7] = fallback
            rows[2][1][2] = fallback
            self.assertTrue(read(changed, ["RouteHistory", 19])[3][1])
            self.assertEqual(read(changed)[3], ["peek", []])

    def test_new_head_needs_the_same_link_checkpoint_and_a_fresh_debit(self):
        _, win, *outcomes = self.fixture43()
        state, _ = self.finish(win, *outcomes)
        reported = self.advance45(state, A)[-1]
        for kind, changes in (
            ("RouteSealed", (
                ((0, 0, 1), 15), ((0, 0, 2), 73), ((0, 0, 3), "s41"), ((0, 0, 3), "peek-21191"),
                ((0, 1, 1, 2, 1, 3), "send41"), ((0, 1, 1, 2, 2), "confirm41"), ((0, 1, 1, 2, 3), "s45"),
                ((1, 0), 21173), ((1, 1), 20), ((1, 2), 21), ((1, 3, 4, 2), "East1"),
                ((1, 4, 0, 1), "s40"), ((1, 4, 1, 1, 5), ["other"]), ((1, 4, 1, 3, 1, 1), True))),
            ("ModelHistory", (
                ((0,), 21174), ((1,), [20, "ask45", "s45"]), ((2,), 19), ((3, 1), "s41"), ((4, 0), "ask43"),
                ((4, 1, 1, 2, 1, 1), 44), ((4, 1, 1, 2, 2, 3, 1, 3), "other"), ((4, 1, 2), "pause44"),
                ((4, 1, 2), "s40"), ((4, 1, 3), 21175), ((4, 3, 0), []), ((4, 3, 1, 1), 2))),
            ("ReleaseHistory", (((0,), 21175), ((1, 1), "ask41"), ((2,), 19), ((2,), 21))),
            ("RoutePair", (((1, 2), 19), ((2, 0, 2), 19), ((2, 1, 2), 19))),
            ("SpendPrior", (((0, 2), 19), ((1, 2), 19))),
        ):
            for indices, wrong in changes:
                def edit(command, reply):
                    if command[0] == kind:
                        replace(reply["details"][1], indices, wrong)

                with self.subTest(kind=kind, indices=indices, wrong=wrong), self.assertRaises(ValueError):
                    self.recover(reported, edit)

        def regress(command, reply):
            if command[0] == "RoutePair":
                _, note, (first, previous) = reply["details"][1]
                note[2] = first[2] = previous[2] = 19

        with self.assertRaisesRegex(ValueError, "wrong pair head"):
            self.recover(reported, regress)
        with self.assertRaisesRegex(ValueError, "capacity"):
            sealed.recover(RUN, Reads(state, 21162), [], capacity=23476)

    def test_only_a_verified_empty_before_permits_checking_for_displacement(self):
        _, win, *outcomes = self.fixture43()
        state, _ = self.finish(win, *outcomes)
        reported = self.advance45(state, A)[-1]
        for stop in range(4):
            reads, heights = Reads(state, 21162), []

            def interrupt(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                if reads.commands:
                    reads.state, reads.height = reported, 21174
                return reads(commands)

            with self.assertRaises(TimeoutError):
                sealed.recover(RUN, interrupt, heights, capacity=CAPACITY)
            self.assertEqual(len(heights), stop)
        for value, size in (([], 3), (None, 2), ([[]], 2)):
            def empty(command, reply):
                if command[:2] == ["ReleaseHistory", "Before"]:
                    reply["details"][1] = value

            reads = Reads(state, 21162, empty)
            with self.assertRaises(ValueError):
                sealed.recover(RUN, reads, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), size)
        # A real report that landed after a fabricated empty reply
        # cannot explain that reply, even if its link and writers fit.
        def empty_before(command, reply):
            if command[:2] == ["ReleaseHistory", "Before"]:
                reply["details"][1] = []

        with self.assertRaisesRegex(ValueError, "outside the observed change"):
            self.recover(state, empty_before, height=21162, gap=2, later=reported)

    def test_rendered_guard_keeps_the_archive_and_cell_on_one_peek(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteSealed", position]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteSealed", position]', '@journal <<- cell', '@journal <- cell'),
            ('["RouteSealed", position]', '@index <<- archive', '@index <- archive'),
            ('["RouteSealed", position]', 'position, height, *result', 'position, 0, *result'),
            ("contract routeSealed(", "position > 0", "true"),
            ("contract routeSealed(", "position > index.nth(0)", "false"),
            ("contract routeSealed(", "past.length() > 0", "true"),
            ("contract routeSealed(", "past.length() - 1", "0"),
            ("contract routeSealed(", "routeHistory!(index, position,", "routeHistory!(index, 19,"),
            ("contract routeSealed(", "[_, 1, 2, _, []]", "[_, 2, 2, _, []]"),
            ("contract routeSealed(", "current == (prior + 1)", "true"),
            ("contract routeSealed(", "total == (size + 4)", "true"),
            ("contract routeSealed(", "result == value", "true"),
            ("contract routeSealed(", "page.nth(1).nth(4)", "page.nth(1).nth(3)"),
            ("contract routeSealed(", "sent < noted", "false"),
            ("contract routeSealed(", "sent > height", "false"),
            ("contract routeSealed(", '"Accepted"', '"Other"'),
            ("contract routeSealed(", "replayPaused!(decisions,", "replayPaused!([],"),
            ("contract routeSealed(", "@saved <<-", "@saved <-"),
            ("contract routeSealed(", "valid and saved", "true and saved"),
            ("contract routeSealed(", "saved == page.nth(1).nth(1)", "true"),
            ("contract routeSealed(", "out!([page, history])", "out!([history, page])"),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
