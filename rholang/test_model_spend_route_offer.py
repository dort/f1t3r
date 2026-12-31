"""After answer 40, distinguish a live offer from a blank or overtaken delivery record."""
import base64
from copy import deepcopy
from itertools import product
import os
from pathlib import Path

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_past,
               model_spend_route_claim as claimed, model_spend_route_fresh as fresh,
               model_spend_route_offer as offered)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_release_spend import A, B
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route_fresh import FreshFixture, Reads as Original
from .test_model_spend_route_pair import replace


class Reads(Original):
    model = offered.MODEL


def evidence(mode, prefix, path, view, proof):
    """Only the comparison sees the adoption, winning verdict, resulting Past and handler logs."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, fields):
        writer, (_, n), event, step, (repair, recipe, route), client, at = fields
        return kind, writer, str(n), event, step, atom(repair), recipe, route, client, str(at)

    row = path.row
    saved, (height, head, slot, decision, job) = view
    _, (_, record, delivery, (body, debit)) = slot
    event, used, limit, key, _ = debit
    phase, (_, _, source, ask, (_, number), repair, writer, value) = job
    adoption = prefix.state[3][prefix.state[1][2][0]]
    response = proof["client_response"]
    facts = [
        ("Input", mode, "event40" if mode == "Event" else "input40"),
        reservation(path.receipt["kind"], path.receipt["details"]), reservation("Saved", saved),
        ("Rebuilt", proof["status"], str(proof["number"]), proof["event"], *proof["key"], atom(proof["repair"]),
         proof["recipe"], proof["client"], str(proof["started"]), proof["model_route"], atom(proof["request_body"]),
         "Unknown" if proof["provider"] is None else "Known"),
        ("Prepared", path.request["request_id"], path.route, atom(path.request["payload"].hex())),
        ("Counts", *map(str, path.counts)),
        ("Arrival", path.route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
         str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())),
        ("Adoption", atom(adoption[1]), atom(model_flat.pack(adoption))),
        ("Head", str(height), str(head), atom(decision)),
        ("Note", event, str(used), str(limit), *key, record[4][6], atom(record[4][7]),
         atom(model_body.response_bytes(body).hex()), "Claimed" if delivery else "Empty"),
        ("Result", path.noted[2][1][6], atom(path.noted[0][3][1][1][2])),
        ("Job", phase, source, ask, str(number), atom(repair), writer, atom(value)),
        ("Observation", str(proof["observed"]), proof["observed_job"], proof["note"], atom(proof["value"]),
         str(response["status"]), atom(response["body"]), "Claimed" if proof["delivery"] else "Empty",
         proof["destination"]),
    ]
    yield facts, ("Observed", path.route, event, writer)
    yield from broken_relay_evidence(facts)
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(v, v) for v in fact) if fact[0] != "Counts" else ("Counts", fact[2], fact[1])
           for fact in facts], None


class OfferFixture(FreshFixture):
    model = offered.MODEL
    pages = Reads

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.paths = {(mode, client, style): cls().answer40(mode, client, style, pages=cls.pages)
                     for mode, client, style in product(cls.opened, (A, B), (0, 1))}

    def report_first(self, path, client):
        report = ["ReportModel", *path.answer[1:6], ["NoReply"]]
        held = self.apply(path.won, client, report, "lost40", 21033, "ModelReported")
        late = self.apply(held, client, path.answer, "late40", 21034, "LateAnswer")
        return held, late


class OfferTests(OfferFixture):
    def peek(self, state, role="runner", *, height=21100):
        return issue(self.model, state, role, ["RouteOffer"], "peek", height)

    def test_recover_the_exchange_without_either_client_or_a_helper_grant(self):
        cases = []
        for (mode, client, _), path in self.paths.items():
            with self.assertRaisesRegex(ValueError, "missing RouteClaim evidence"):
                claimed.recover(RUN, Reads(path.noted, 21100), [], capacity=CAPACITY)
            with self.assertRaisesRegex(ValueError, "helper claim"):
                fresh.recover(RUN, Reads(path.noted, 21100), [], capacity=CAPACITY)
            reads, proof = fresh_recovery(path.noted, dict(capacity=CAPACITY), pages=Reads,
                                          recover=offered.recover, height=21100)
            self.assertEqual((len(reads.commands), reads.commands[0]), (18, ["RouteOffer"]))
            self.assertEqual(reads.views[0][0], path.receipt["details"])
            self.assertEqual((proof["observed"], proof["observed_job"], proof["position"], proof["delivery"]),
                             (21100, "Offered", 17, []))
            self.assertEqual((proof["model_route"], proof["client"], proof["context"], proof["request_body"]),
                             (path.route, client, path.warm, path.request["payload"].hex()))
            self.assertEqual(proof["client_response"], dict(status=200, body=path.body.hex()))
            self.assertEqual((proof["spent"], proof["cap"], proof["provider"], proof["destination"], proof["value"]),
                             (1, 2, None, "Unknown", ["Ids", ["A", "C", "D"]]))
            self.assertTrue({"command", "offer", "relay"}.isdisjoint(proof))
            cases.extend(evidence(mode, self.prefix, path, reads.views[0], proof))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_offer.mm2", cases)
            self.assertEqual(counts, dict(Observed=8, withheld=696))

    def test_only_the_first_peek_observes_the_helper(self):
        for mode, client in product(self.opened, (A, B)):
            path = self.paths[mode, client, 0]
            noted = path.noted
            start = ["Start", model_flat.pack(noted[2][1])]
            sent = self.apply(noted, "helper", start, "send40", 21101, "Started")
            self.apply(sent, "helper", start, "repeat", 21102, "Ignored")
            self.apply(noted, "runner", start, "wrong", 21101, "Ignored")
            with self.assertRaisesRegex(ValueError, "missing RouteOffer evidence"):
                offered.recover(RUN, Reads(sent, 21102), [], capacity=CAPACITY)
            completed = fresh.recover(RUN, Reads(sent, 21102), [], capacity=CAPACITY)
            self.assertEqual(completed["delivery"], ["helper", "send40", 21101])
            expected = offered.recover(RUN, Reads(noted, 21100), [], capacity=CAPACITY)
            self.assertEqual(expected, dict(completed, delivery=[], observed=21100, observed_job="Offered"))
            for gap in range(1, 18):
                reads = Reads(noted, 21100)
                heights = []

                def advance(commands):
                    if len(reads.commands) == gap:
                        # Reserve a height for the helper between these two runner reads.
                        at = heights[-1][2] + 1
                        reads.state = self.apply(noted, "helper", start, "send40", at, "Started")
                        reads.height += 1
                    return reads(commands)

                with self.subTest(mode=mode, client=client, gap=gap):
                    self.assertEqual(offered.recover(RUN, advance, heights, capacity=CAPACITY), expected)
                    grant = reads.state[4][2]["Send"]
                    self.assertEqual(grant, ["helper", "send40", 21100 + gap])
                    self.assertLess(heights[gap - 1][2], grant[2])
                    self.assertLess(grant[2], heights[gap][2])

    def test_the_same_bytes_after_noreply_cannot_create_an_offer(self):
        for (_, client, _), path in self.paths.items():
            held, late = self.report_first(path, client)
            self.assertEqual(held[0], late[0])
            self.assertEqual(held[4][0], 17)
            self.assertEqual(model_body.response_bytes(late[2][-1][2]), path.body)
            for state in (path.won, held, late):
                self.assertEqual(self.peek(state)[3], ["peek", []])
                self.apply(state, "helper", ["Start", model_flat.pack(path.noted[2][1])], "stale", 21100, "Ignored")
                with self.assertRaisesRegex(ValueError, "missing RouteOffer evidence"):
                    offered.recover(RUN, Reads(state, 21100), [], capacity=CAPACITY)

    def test_model_claim_by_step_finds_late_bytes_omitted_by_query_attempt(self):
        for (_, client, _), path in self.paths.items():
            held, late = self.report_first(path, client)
            # At a common height the report alone cannot distinguish these histories.
            observations = []
            for state in (held, late):
                read = model_past.verified_reader(Reads(state, 21100), [])
                attempt, _ = read(["QueryAttempt"])
                job, (previous, entry), count, debit = attempt["details"][2]
                _, event, step, start, writer, lost, outcome = job
                self.assertEqual((count, outcome, debit), (17, ["NoReply"], [event, 1, 2, [step, start], []]))
                pinned, _ = read(["ModelClaim", step])
                phase, author, at, record, extra = pinned["details"][1]
                self.assertEqual((phase, author, at), ("Held", writer, lost))
                self.assertEqual(record, ["Recorded", 21101, count, previous, [*entry[:3], [outcome, debit]]])
                observations.append((attempt, extra))
            self.assertEqual(observations[0][0], observations[1][0])
            self.assertEqual(observations[0][1], [])
            sender, arrived, body = observations[1][1]
            self.assertEqual((sender, arrived, model_body.response_bytes(body)), ("late40", 21034, path.body))

    def test_release_between_query_and_claim_moves_late_evidence_to_release_history(self):
        for (_, client, _), path in self.paths.items():
            held, late = self.report_first(path, client)
            for first in (held, late):
                # Query before the decision. The late bytes can precede or follow it.
                read = model_past.verified_reader(Reads(first, 21100), [])
                attempt, _ = read(["QueryAttempt"])
                job, _, position, debit = attempt["details"][2]
                _, event, step, start, report, _, _ = job
                command = ["SupersedeModel", path.answer[1], event, step, path.answer[4][0], start, report, "owner"]
                released = self.apply(first, "owner", command, "decide40", 21101, "Superseded")
                if first is held:
                    released = self.apply(released, client, path.answer, "late40", 21102, "LateAnswer")
                self.assertEqual(released[4][3], debit)
                read = model_past.verified_reader(Reads(released, 21103), [])
                claim, _ = read(["ModelClaim", step])
                self.assertEqual(claim["details"][1][:3], ["Recorded", 21103, 17])
                target = [position, step, start]
                history, _ = read(["ReleaseHistory", target])
                at, key, head, _, entry, decision, extra, phase = history["details"][1]
                self.assertEqual((at, key, head, entry), (21104, target, 17, claim["details"][1][4]))
                self.assertEqual((decision, phase), (["decide40", 21101, command], ["Released"]))
                self.assertEqual(extra, ["late40", 21102 if first is held else 21034, path.answer[-1]])
                self.assertEqual(self.peek(released, height=21105)[3], ["peek", []])

    def test_route_and_repair_must_describe_one_live_head(self):
        state = self.paths["Event", A, 0].noted
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(self.peek(state, role), ("Ignored", state, ["Quiet"], []))
        saved, head = self.peek(state)[3][1]
        self.assertEqual(saved, state[4][2]["Route"])
        self.assertEqual(head, issue(self.model, state, "runner", ["RepairHead"], "peek", 21100)[3][1])
        self.assertEqual(head[-1], state[2])
        for indices, wrong in (
            ((0, 1), ["Rest"]), ((0, 3, 1, 1, 2), ["Ids", []]), ((1, 1), "other"),
            ((2, 1, 6), "stale"), ((3, state[1][2][0], 2), "Rollback"),
            ((4, 1, 0), "other"), ((4, 2, "Route", 6), 21031), ((4, 3, 1), 2),
            ((4, 2, "Send"), ["helper", "send40", 21034]),
            ((5, "routes", 17, 4, 2), "West1"), ((5, "routes", 17), state[5]["routes"][16]),
        ):
            changed = deepcopy(state)
            # The model shares the offer object between the job and the Note.
            # Split the two copies before changing only one of them.
            changed[2] = deepcopy(state[2])
            replace(changed, indices, wrong)
            with self.subTest(indices=indices):
                self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_a_missing_private_read_suspends_the_join_even_if_the_other_arm_disagrees(self):
        state = self.paths["Buffer", B, 1].noted
        for table in (None, "routes"):
            changed = deepcopy(state)
            records = changed[5][table] if table else changed[5]
            del records[17]
            self.assertIsNone(self.peek(changed))
            changed[0][1] = ["Rest"]
            self.assertIsNone(self.peek(changed))
            # No offer at entry means there is no private lookup to wait for.
            changed[2] = ["Started", state[2][1], "send40"]
            self.assertEqual(self.peek(changed)[3], ["peek", []])

    def test_runner_refuses_an_unwitnessed_or_mismatched_offer(self):
        state = self.paths["Buffer", B, 1].noted
        for indices, wrong in (
            ((0, 0), "other"), ((0, 2), "event40"), ((0, 4, 2), "East1"), ((0, 5), A),
            ((1, 0), 21101), ((1, 1), 16), ((1, 2, 0, 0), "replaced"),
            ((1, 2, 1, 1, 4, 7), ["Ids", []]), ((1, 2, 1, 2), ["helper", "send40", 21034]),
            ((1, 2, 1, 3, 1, 1), True), ((1, 3, 2), "Rollback"), ((1, 3, 4, 1), "other"),
            ((1, 4), []), ((1, 4), ["Offered", self.offer]), ((1, 4, 1, 6), "other"),
        ):
            def edit(command, reply):
                if command == ["RouteOffer"]:
                    replace(reply["details"][1], indices, wrong)

            with self.subTest(indices=indices), self.assertRaises(ValueError):
                offered.recover(RUN, Reads(state, 21100, edit), [], capacity=CAPACITY)
        with self.assertRaisesRegex(ValueError, "capacity"):
            offered.recover(RUN, Reads(state, 21100), [], capacity=100)

    def test_the_original_result_identifies_the_writer_when_both_copies_change(self):
        cases = []
        for mode, client in product(self.opened, (A, B)):
            path = self.paths[mode, client, 0]
            changed = deepcopy(path.noted)
            changed[2] = deepcopy(path.noted[2])
            changed[5][17][2][4][6] = "substitute"
            changed[2][1][6] = "substitute"
            reads = Reads(changed, 21100)
            proof = offered.recover(RUN, reads, [], capacity=CAPACITY)
            self.assertEqual((proof["note"], proof["request_body"]), ("substitute", path.request["payload"].hex()))
            facts, _ = next(evidence(mode, self.prefix, path, reads.views[0], proof))
            cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            self.assertEqual(compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_offer.mm2", cases),
                             dict(withheld=4))

    def test_rendered_entry_and_exact_join(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, old, new in (
            ('["RouteOffer"]]', 'actor == "runner"', 'actor == "owner"'),
            ('["RouteOffer"]]', '@index <<- archive', '@index <- archive'),
            ('["RouteOffer"]]', 'index, height, *result', 'index, 0, *result'),
            ('["RouteOffer"]]', '*actual.toString(), record', '*actual.toString(), []'),
            ("contract routeOffer(", '["Offered", _]', '["Started", _, _]'),
            ("contract routeOffer(", 'index.nth(0), height', '1, height'),
            ("contract routeOffer(", 'journal.nth(0)', 'journal.nth(1)'),
            ("contract routeOffer(", 'job, [], height, true', 'job, [], height, false'),
            ("contract routeOffer(", 'saved == index.nth(2).get("Route")', 'true'),
            ("contract routeOffer(", 'slot == current', 'true'),
            ("contract routeOffer(", 'out!([saved, head])', 'out!([saved, view])'),
        ):
            offset = self.source.index(anchor)
            changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
            self.assertNotEqual(changed, self.source)
            with self.subTest(old=old), self.assertRaises(ValueError):
                check_replies.check(changed)
