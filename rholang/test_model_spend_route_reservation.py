"""First runner observation after Start 51, with no earlier client or runner receipts."""
import base64
from collections import Counter
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_body, model_flat, model_spend_route as routed,
               model_spend_route_reservation as reservation)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_race import levels
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_archive import evidence as archive_evidence
from .test_model_spend_route_intake import KEYS, atoms
from .test_model_spend_route_opening import OpeningFixture, Reads as Original, input_rows
from .test_model_spend_route_pair import replace
from .test_model_spend_route_winner import grant_rows
from .test_query_start import CHECKOUT


class Reads(Original):
    model = reservation.MODEL


def evidence(script, prior, body, accepted, buffered, cursor, handlers, arrival, ref, view, proof, log,
             current, received=None):
    """Compare the same spent claim with independent delivery and provider observations."""
    atom = atoms()
    *archive, (saved, (status, at, count, link, debit, frozen), journal) = view
    rows, (delivery, old, writer, _, _, local) = archive_evidence(
        script, prior, body, accepted, buffered, "local50", cursor, archive, proof, handlers, arrival, log, atom=atom)
    who, _ = input_rows(rows, atom, buffered, journal, ref, [])
    previous = archive[0][1][3]
    rows.extend([
        ("Key49", atom([prior.step, prior.grant[0]]), atom([previous[3], previous[0]]), atom(proof["outcome"]["key"])),
        ("Claim51", status, str(at), str(count), atom(link), atom(journal)),
    ])
    rows.extend((name + "51", *values) for name, *values in
                grant_rows(ref, atom, saved, debit, frozen, proof["grant"]))
    route = ref.command[4][2]
    for target, handler in current.items():
        rows.append(("Handler51", target, str(handler.served), "Received" if received and target == route else "Empty"))
    if received:
        rows.append(("Arrival51", route, received["request_deploy_id"], atom(base64.b64decode(received["body"]).hex()),
                     str(received["status"])))
    return rows, ("Arrival" if received else "NoArrivalYet", delivery, old, writer, local, who, route, ref.step)


class ReservationFixture(OpeningFixture):
    model = reservation.MODEL
    pages = Reads

    def walk(self, state, *, at=21258, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit)

        def batch(commands):
            if later is not None and len(reads.commands) == gap:
                reads.state, reads.height = later, 21279
            return reads(commands)

        return reads, reservation.recover(RUN, batch, [], capacity=capacity)

    def outcomes51(self, asked, client, encoding=0):
        won, ref = self.reference_grant(asked, client, 21258, number=51, height=21253)
        claim = [*start(asked)[1:], "s51"]
        report = ["ReportModel", *claim, ["NoReply"]]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s51")[encoding]]
        held = self.apply(won, client, report, "report51", 21279, "ModelReported")
        late = self.apply(held, client, answer, "late51", 21279, "LateAnswer")
        noted = self.apply(won, client, answer, "note51", 21279, "Note")
        helper = self.apply(noted, "helper", ["Start", model_flat.pack(noted[2][1])], "send51", 21279, "Started")
        return won, ref, (held, late, noted, helper)

    def histories51(self):
        """Original inputs and logs shared by the Start and first outcome comparisons."""
        prefix = self.first_three()
        for peer, encoding, writer in product((A, B), (0, 1), ("event47", "resume47", "alternate47")):
            for _, paused, script in self.sealed_inputs(prefix, peer, encoding, writer):
                _, opened, *_ = self.later_states(paused, intake_at=21200)
                for client in (A, B):
                    _, prior, body, (_, _, _, helper) = self.results49(opened, client, 1 - encoding)
                    accepted, choices = self.deliveries49(helper)
                    logs = self.logs49(routed.ROUTES[client], prior, body, accepted)
                    for done in choices[1::2]:
                        _, rested = self.finish49(done)
                        asked = self.after_pause50(rested, client)[1]
                        for who in (A, B):
                            yield script, prior, body, accepted, logs, rested, asked, who, encoding


class ReservationTests(ReservationFixture):
    def test_seven_original_requests_and_two_independent_logs(self):
        cases, controls = [], []
        for *args, _ in self.histories51():
            self.compare_grant(*args, cases, controls)

        self.assertEqual((len(cases), len(controls)), (768, 1040))
        # Exercise every omission and single-field change once per fact
        # layout and verdict, including the displaced-journal layouts.
        seen = set()
        swap = {"East1": "West1", "West1": "East1"}
        for rows, verdict in cases:
            signature = tuple(row[0] for row in rows), verdict
            if signature not in seen:
                controls.extend(broken_relay_evidence(rows))
                seen.add(signature)
            # Swap only the new routes, keeping all earlier evidence valid.
            controls.append(([tuple(swap.get(x, x) for x in row) if row[0].endswith("51") else row
                              for row in rows], None))
            if verdict[0] == "Arrival":
                controls.append(([(*row[:2], "2", row[3]) if row[:2] == ("Handler51", verdict[-2]) else row
                                  for row in rows], None))
        self.assertEqual((len(seen), len(controls)), (40, 14_836))
        if os.getenv("MORK_BIN"):
            counts = Counter()
            for part in range(4):
                group = cases[part::4] + controls[part::4]
                counts.update(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_winner.mm2", group))
            self.assertEqual(counts, dict(Arrival=384, NoArrivalYet=384, withheld=len(controls)))

    def compare_grant(self, script, prior, body, accepted, logs, rested, asked, client, cases, controls):
        handlers, arrival, empty, delivered = logs
        won, ref = self.reference_grant(asked, client, 21258, number=51, height=21253)
        route = routed.ROUTES[client]
        current = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
        with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
            reads, proof = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                          recover=reservation.recover, height=21258)
            view = reads.views[0]
            self.assertEqual((len(reads.commands), reads.commands[0]), (22, ["RouteReservation"]))
            self.assertEqual(view[:5], self.view(rested, ["RouteArchive"], 21258))
            self.assertEqual(view[5], self.view(won, ["RouteGrant"], 21258)[:3])
            self.assertEqual((view[5][0], view[5][1][5]), (ref.grant, ref.live))
            self.assertEqual(set(proof), {*KEYS, "outcome", "prior_rest", "rest", "grant"})
            self.assertEqual([proof[k]["request_body"] for k in KEYS], script.requests)
            self.assertEqual(proof["outcome"]["request_body"], prior.request["payload"].hex())
            self.assertNotIn("pending_input", proof["outcome"])
            item = proof["grant"]
            self.assertEqual((item["head"], item["number"], item["spent"], item["cap"]), (22, 51, 1, 2))
            self.assertEqual((item["buffer"], item["model_route"], item["context"]), (view[5][2], route, ref.full))
            self.assertEqual(item["request_body"], ref.request["payload"].hex())
            self.assertEqual((item["status"], item["provider"], item["destination"]), ("Unreported", None, "Unknown"))
            self.assertTrue({"command", "relay", "offer", "report", "client_response"}.isdisjoint(item))

            cursor = model_flat.pack(rested[0][3][1])[0]
            args = script, prior, body, accepted, bool(rested[2]), cursor, handlers, arrival, ref
            for log in (empty, delivered):
                cases.append(evidence(*args, view, proof, log, current))
            peer = B if client == A else A
            alternate = self.apply(asked, peer, tagged(start(asked), routed.ROUTES[peer]), "s51", 21258, "ModelStarted")
            other, rebuilt = self.walk(alternate)
            self.assertNotEqual(rebuilt["grant"]["request_body"], item["request_body"])
            controls.append((evidence(*args, other.views[0], rebuilt, delivered, current)[0], None))
            if rested[2]:
                heard = self.apply(rested, "agent", ["Resume", rested[2][1]], "other51", 21253, "Hear")
                opened = self.apply(heard, "agent", ["Step"], "ask51", 21253, "Ask")
                alternate = self.apply(opened, client, ref.command, "s51", 21258, "ModelStarted")
                other, rebuilt = self.walk(alternate)
                self.assertEqual(rebuilt["grant"]["request_body"], item["request_body"])
                self.assertNotEqual(rebuilt["grant"]["buffer"], item["buffer"])
                controls.append((evidence(*args, other.views[0], rebuilt, delivered, current)[0], None))

            # Erase the entire surviving journal on a synthetic copy.
            # Its absence can resemble an unbuffered Event. Only the
            # original command distinguishes the two histories.
            missing = deepcopy(won)
            missing[7] = []
            other, rebuilt = self.walk(missing)
            for key in (*KEYS, "outcome", "grant"):
                self.assertEqual(rebuilt[key]["request_body"], proof[key]["request_body"])
            if rested[2] or script.job or script.trail:
                target = "grant" if rested[2] else "outcome" if script.job else "result"
                self.assertTrue(proof[target]["buffer"])
                self.assertEqual(rebuilt[target]["buffer"], [])
                controls.append((evidence(*args, other.views[0], rebuilt, delivered, current)[0], None))
            else:
                # Three Events leave an older input at 43 outside the
                # three seals. This reader never attested its journal.
                self.assertEqual(won[7][0][1], "input43")
                self.assertEqual((other.views[0], rebuilt), (view, proof))

            path = Path(root) / route
            response = model_body.response_bytes(model_body.reports("s51")[0])
            self.assertEqual(helpers.finish_exchange(current[route], path, wire, response), (200, response))
            row, = helpers.read(path)
            self.assertEqual(base64.b64decode(row["body"]), ref.request["payload"])
            self.assertEqual(self.walk(won)[1], proof)
            for log in (empty, delivered):
                cases.append(evidence(*args, view, proof, log, current, row))
            for wrong in (delivered * 2, [[*accepted[:-1], "send47"]]):
                controls.append((evidence(*args, view, proof, wrong, current, row)[0], None))
            wrong = dict(row, body=arrival["body"])
            controls.append((evidence(*args, view, proof, delivered, current, wrong)[0], None))

    def test_first_observation_survives_every_gap_before_and_after_the_outcome(self):
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(done)
                asked = self.after_pause50(rested, client)[1]
                won, _, phases = self.outcomes51(asked, client)
                reads, expected = self.walk(won)
                for phase, later in enumerate(phases):
                    self.assertEqual(self.view(later, ["RouteReservation"], 21279), [])
                    for gap in range(1, 22):
                        with self.subTest(resumed=resumed, queued=queued, client=client,
                                          buffered=bool(rested[2]), phase=phase, gap=gap):
                            moved, proof = self.walk(won, later=later, gap=gap)
                            commands = deepcopy(reads.commands)
                            if gap < 3:
                                commands[3][2] = 23
                            self.assertEqual(moved.commands, commands)
                            self.assertEqual(moved.views[0], reads.views[0])
                            for key in ("grant", "outcome", "result", "prior_rest", "rest"):
                                self.assertEqual(proof[key], expected[key])
                            for key in KEYS:
                                self.assertEqual(proof[key]["request_body"], expected[key]["request_body"])

    def test_only_the_runner_can_read_the_spent_claim(self):
        for done in self.confirmed49():
            _, rested = self.finish49(done)
            heard, asked, won, *_ = self.after_pause50(rested, B)
            original = deepcopy(won)
            for earlier in (rested, heard, asked):
                self.assertEqual(self.view(earlier, ["RouteReservation"], 21258), [])
            for actor in ("agent", "owner", "helper", A, B):
                self.assertEqual(issue(self.model, won, actor, ["RouteReservation"], "read", 21258),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteReservation"], 21257), [])
            depths = []
            reads, _ = self.walk(won, edit=lambda _, reply: depths.append(levels(reply)))
            self.assertEqual(depths[0], 17)
            self.assertEqual({c[0] for c in reads.commands}, {
                "RouteReservation", "PastPage", "RouteHistory", "ReleaseHistory", "RoutePair",
                "SpendPrior", "RepairPage", "PastPair"})
            for client in (A, B):
                self.apply(won, client, tagged(start(asked), routed.ROUTES[client]), "again", 21259, "Ignored")
            self.assertEqual(won, original)

    def test_old_helper_and_missing_private_records(self):
        for client in (A, B):
            _, rested = self.finish49(self.confirmed49(True, False, client)[0])
            won = self.after_pause50(rested, client)[2]
            short = self.view(won, ["RouteWinner"], 21258)
            self.assertTrue(self.view(won, ["RouteReservation"], 21258))
            changed = deepcopy(won)
            changed[7][2][1] = "send45"
            self.assertEqual(self.view(changed, ["RouteWinner"], 21258), short)
            self.assertEqual(self.view(changed, ["RouteReservation"], 21258), [])
            for path in ((5, 20), (5, 21), (5, 22), (5, "routes", 20), (5, "routes", 21), (5, "routes", 22),
                         (5, "sends", 20), (5, "sends", 21), (8, ("note45", "send45")), (8, ("note47", "send47")),
                         (8, ("note49", "send49")), (9, 17), (9, 18), (9, 19)):
                broken = deepcopy(won)
                data = broken
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                with self.subTest(path=path):
                    self.assertIsNone(issue(self.model, broken, "runner", ["RouteReservation"], "peek", 21258))

    def test_live_debit_and_route_before_the_private_replay(self):
        for done in self.confirmed49():
            _, rested = self.finish49(done)
            _, asked, won, *_ = self.after_pause50(rested, B)
            for path, value in (
                ((2, 4, 1), "s49"), ((4, 1), ["ask47", "s47"]), ((4, 2, "s51"), ["Released"]),
                ((4, 2, "Route"), asked[4][2]["Route"]), ((4, 2, "Route", 4, 2), "East1"), ((4, 2, "Send"), []),
                ((4, 3), asked[4][3]), ((4, 3, 1), 2), ((4, 3, 3, 1), "other"), ((6,), asked[6]),
                ((5, "routes", 22, 0), "s51"), ((7, 1, 3, 1), "pause46"), ((7, 1, 5, 1), "ask47"),
            ):
                changed = deepcopy(won)
                replace(changed, path, value)
                with self.subTest(path=path, buffered=bool(rested[2])):
                    self.assertEqual(self.view(changed, ["RouteReservation"], 21258), [])
            early = deepcopy(won)
            early[2][4][2] = early[4][2]["Route"][6] = 21257
            self.assertEqual(self.view(early, ["RouteReservation"], 21258), [])

    def test_the_ask_can_share_the_pause_height_but_cannot_precede_it(self):
        _, rested = self.finish49(self.confirmed49()[0])
        heard = self.apply(rested, "agent", ["Event", ["Number", 51], rested[1][1], "query-send"],
                           "event51", 21233, "Hear")
        asked = self.apply(heard, "agent", ["Step"], "ask51", 21233, "Ask")
        won = self.apply(asked, A, tagged(start(asked), routed.ROUTES[A]), "s51", 21233, "ModelStarted")
        self.assertEqual(self.walk(won, at=21233)[1]["grant"]["started"], 21233)
        early = deepcopy(won)
        early[2][3] -= 1
        self.assertTrue(self.view(early, ["RouteGrant"], 21233))
        self.assertEqual(self.view(early, ["RouteReservation"], 21233), [])

        def edit(command, reply):
            self.assertEqual(command, ["RouteReservation"])
            reply["details"][1][5][1][5][0][1] -= 1

        with self.assertRaisesRegex(ValueError, "predates the recorded Pause"):
            self.walk(won, at=21233, edit=edit)

    def test_worker_rejects_mixed_seals_first_debits_and_writers(self):
        _, rested = self.finish49(self.confirmed49()[1])
        won = self.after_pause50(rested, B)[2]
        for path, value in (
            ((0, 1, 0), 21257), ((1, 1, 2), 21), ((4, 0, 1, 2), 22), ((4, 2, 1), []), ((3,), []),
            ((2, 1, 1, 1), "other"), ((2, 2, 0, 2), 21208), ((2, 2, 3, 1), "pause48"),
            ((5, 0, 1, 1), 49), ((5, 0, 2), "event51"), ((5, 0, 4, 2), "East1"), ((5, 0, 6), 21257),
            ((5, 1, 1), 21257), ((5, 1, 2), 23), ((5, 1, 3, 1), "s47"), ((5, 1, 4, 1), True),
            ((5, 1, 4, 2), 3), ((5, 1, 4, 3, 0), "ask49"), ((5, 1, 4, 4), ["prior"]),
            ((5, 1, 5, 0, 2), []), ((5, 1, 5, 0, 2, 0), A), ((5, 1, 5, 0, 1), 21258),
            ((5, 1, 5, 2, 1, 1), 49), ((5, 1, 5, 2, 2, 3, 1, 1), 18),
            ((5, 1, 5, 2, 2, 3, 1, 3), "pause48"), ((5, 1, 5, 2, 2, 2, 1), "resume51"),
            ((5, 2), []), ((5, 2, 0, 0), "held47"), ((5, 2, 1, 1, 1), "other"),
            ((5, 2, 1, 3, 2), 21234), ((5, 2, 1, 4, 2), True), ((5, 2, 1, 4, 2), 21254),
            ((5, 2, 1, 5, 1), "ask49"), ((5, 2, 1, 5, 2), 21252),
            *(((5, 2, 1, 4, 1), name) for name in ("", "s51", "local50", "input51", "send47", "peek-21279")),
        ):
            def edit(command, reply):
                if command == ["RouteReservation"]:
                    replace(reply["details"][1], path, value)

            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                self.walk(won, edit=edit)

        for reused in ("s40", "owner49", "resume51", "peek-21259"):
            def collide(command, reply):
                if command == ["RouteReservation"]:
                    saved, claim, _ = reply["details"][1][5]
                    saved[0] = claim[4][3][1] = claim[5][0][2][1] = reused

            with self.subTest(reused=reused), self.assertRaises(ValueError):
                self.walk(won, edit=collide)

    def test_every_timeout_and_the_seventh_request_limit(self):
        _, rested = self.finish49(self.confirmed49()[1])
        asked = self.after_pause50(rested, B)[1]
        won, ref = self.reference_grant(asked, B, 21258, number=51, height=21253)
        for stop in range(22):
            reads = Reads(won, 21258)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                reservation.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)
        size = len(ref.request["payload"])
        for limit in (True, size - 1):
            with self.assertRaises(ValueError):
                self.walk(won, capacity=limit)
        self.assertEqual(self.walk(won, capacity=size)[1]["grant"]["request_body"], ref.request["payload"].hex())

    def test_later_pages_must_respect_the_observed_head(self):
        _, rested = self.finish49(self.confirmed49()[1])
        _, _, won, held, noted = self.after_pause50(rested, B)
        for later in (held, noted):
            for name, path, value in (
                ("RouteHistory", (2,), 21), ("RouteHistory", (2,), 24),
                ("ReleaseHistory", (2, 2), 22), ("ReleaseHistory", (2, 2), 24),
                ("RoutePair", (1, 2), 22), ("RoutePair", (2, 0, 2), 22), ("RoutePair", (2, 1, 2), 22),
                ("SpendPrior", (0, 2), 22), ("SpendPrior", (1, 2), 22), ("SpendPrior", (1, 2), 24),
            ):
                def edit(command, reply):
                    if command[0] == name:
                        replace(reply["details"][1], path, value)

                with self.subTest(name=name, path=path, value=value), self.assertRaises(ValueError):
                    self.walk(won, later=later, edit=edit)

    def test_guard_the_joint_peek_and_the_restored_index(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteReservation"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                       ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeReservation(", (
                ("routeGrant!(", "routeWinner!("), ("journal, index, height", "journal, index, 0"),
                ("index.nth(2).contains(saved.nth(0))", "false"), ("[], journal.nth(1)", "[], []"),
                ("slice(0, 4)", "slice(0, 5)"), ("routeArchive!(", "routeClosed!("),
                ("before.nth(0)", "[]"), ("before.nth(1)", "[]"), ('.set("Route", old)', ""),
                ("old), spent", "old), index.nth(3)"), ("seal != view.nth(3)", "false"),
                ("through - 4", "height"), ("prior ++", "[] ++"), ("view.nth(1), trail", "view.nth(1), []"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)

    def test_what_a_first_observation_of_the_outcome_at_23_can_recover(self):
        # Only the comparison has both snapshots. The new Note or report
        # displaced Send into the preceding slot, while Route and the
        # winning debit remain current in the index.
        for resumed, queued, client in product((False, True), (False, True), (A, B)):
            for done in self.confirmed49(resumed, queued, client):
                _, rested = self.finish49(done)
                asked = self.after_pause50(rested, client)[1]
                won, _, phases = self.outcomes51(asked, client)
                expected = self.view(won, ["RouteReservation"], 21279)
                self.assertTrue(expected)
                for label, state in zip(("Held", "Held", "Offered", "Helper"), phases, strict=True):
                    short = self.view(state, ["RouteSnapshot"], 21279)
                    self.assertEqual((short[0], short[1], short[3]), (label, expected[5][0], expected[5][2]))
                    if resumed and not queued and not rested[2]:
                        changed = deepcopy(state)
                        changed[7][2][1] = "send45"
                        self.assertEqual(self.view(changed, ["RouteSnapshot"], 21279), short)
                        self.assertEqual(self.view(self.before_outcome(changed), ["RouteReservation"], 21279), [])
                    copy = self.before_outcome(state)
                    self.assertEqual(self.view(copy, ["RouteReservation"], 21279), expected)
                    copy[4][2] = state[4][2]
                    self.assertEqual(self.view(copy, ["RouteReservation"], 21279), [])

    def before_outcome(self, state):
        _, (phase, (saved, outcome, seal), journal) = issue(
            self.model, state, "runner", ["RouteResult"], "result", 21279)[3]
        if phase == "Held":
            _, _, _, link, (_, (_, frozen, _, _), _, (_, debit)) = outcome[3]
        else:
            link, (_, (_, fields, base, context, offer, _, _), _, (_, debit)) = outcome[2]
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        fields, _, (_, number, (_, _, question, rows)) = frozen
        facts = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", rows], ["Model", number]]
        _, (_, position, head, old, (_, (_, _, sent, _))) = seal
        index = state[4]
        self.assertEqual((position, head, link), (22, 23, [old[3], old[0]]))
        expected_trail = state[7] if state[7] and state[7][0][1] == saved[2] else []
        self.assertEqual((saved, debit, journal), (index[2]["Route"], index[3], expected_trail))
        prefix = [position, link, dict(index[2], Send=sent), debit]
        return [facts, state[1], ["ModelJob", question, *fields], state[3], prefix, *state[5:]]
