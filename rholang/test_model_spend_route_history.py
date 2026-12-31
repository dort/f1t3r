"""Recover the route of a displaced Note without either model client's files."""
import base64
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from types import SimpleNamespace

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, model_body, model_clients, model_flat, model_past_worker,
               model_release_race, model_repair_race, model_serial, model_spend_route as routed,
               model_spend_route_history as history,
               model_spend_supersede_worker as worker)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN, URI
from .test_model_past_repair import issue
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_record import RecordFixture, Reads as Original


class Reads(Original):
    model = history.MODEL


def evidence(grant, replacement, state, view, proof):
    """The oracle has the two verdicts and the independent exchange at 38."""
    symbols = {}

    def atom(value):
        return symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(details):
        start, (_, n), event, step, (repair, recipe, route), client, at = details
        return str(n), atom(event), step, start, client, route, str(at), atom(repair), recipe

    def debit(tag, budget):
        event, used, cap, key, _ = budget
        return tag, atom(event), str(used), str(cap), *key

    _, position, _, saved, (_, (step, note, _, (body, spent))) = view
    _, (_, _, (who, writer, at), recipe), _, _, offer, _, _ = note
    _, _, event, _, (_, n), version, author, _ = offer
    _, _, current, budget = model_flat.pack(state[4])
    item = proof["second"]
    facts = [
        ("Winning", *reservation(grant.receipt["details"])),
        ("Winning", *reservation(replacement)),
        ("Latest", *reservation(current["Route"])),
        debit("LiveDebit", budget),
        ("Saved", str(position), *reservation(saved)),
        ("Note", str(n), atom(event), step, writer, who, str(at), atom(version), recipe, author,
         atom(model_body.response_bytes(body).hex())),
        debit("Debit", spent),
        ("Rebuilt", str(item["number"]), *item["key"], item["client"], item["model_route"],
         str(item["started"]), atom(proof["repair"]), item["note"], atom(item["request_body"]),
         atom(item["client_response"]["body"]), "Unknown" if item["provider"] is None else "Known"),
    ]
    for route, rows in grant.logs.items():
        facts.append(("Count", route, str(len(rows))))
        for row in rows:
            facts.append(("Arrival", route, row["request_deploy_id"], atom(base64.b64decode(row["body"]).hex()),
                          str(row["status"]), atom(base64.b64decode(row["response_body"]).hex())))
    yield facts, ("Archived", grant.route, writer, replacement[4][2], replacement[0])
    yield from broken_relay_evidence(facts)
    # A consistent exchange of both destinations must still fail the fixed signer map.
    swap = {"East1": "West1", "West1": "East1"}
    yield [tuple(swap.get(field, field) for field in fact) for fact in facts], None


class TaggedScript(model_repair_race.Script):
    def __init__(self, source, controller):
        _, seed = model_serial.seeded_copy(source, RUN, model_release_race.MODEL)
        super().__init__(RUN, [*seed, {}, {}], None, controller=controller)
        self.verdicts, self.requests = [], []

    def issue(self, actor, signal, expected):
        if signal[0] != "StartModel":
            return super().issue(actor, signal, expected)
        command = tagged(signal, routed.ROUTES[actor])
        reply, writer = super().issue(actor, command, expected)
        self.verdicts.append(deepcopy(reply["details"]))
        # Project the checked win for the earlier warm worker.
        if reply["details"][4] != command[4]:
            raise AssertionError("different reservation")
        reply["details"][4] = signal[4]
        return reply, writer

    def grant(self):
        live, refs, payload = super().grant()
        self.requests.append(payload)
        return live, refs, payload

    def through_35(self):
        self.turns(release=True)
        self.lesson()
        self.turn()
        for _ in range(2):
            self.turn(release=True)


class HistoryFixture(RecordFixture):
    route_reads = Reads

    def pause(self, state, height):
        offer = model_flat.pack(state[2][1])
        n = offer[4][1]
        send, hold = f"send{n}", f"hold{n}"
        for at, (role, command, writer, kind) in enumerate((
            ("helper", ["Start", offer], send, "Started"),
            ("owner", ["Unknown", offer, send], hold, "Held"),
            ("owner", ["Confirm", hold, [["Accepted", RUN, offer, send]]], f"owner{n}", "Recorded"),
            ("agent", ["Step"], f"local{n + 1}", "Ask"),
            ("helper", ["Answer", ["Number", n + 1], ["Rests"]], f"pause{n + 1}", "Pause"),
        ), height):
            state = self.apply(state, role, command, writer, at, kind)
        return state


class HistoryTests(HistoryFixture):
    def path(self, first, second):
        grant = self.exchange(first, True)
        state = self.apply(grant.won, first, grant.answer, "answer38", 21061, "Note")
        self.check_rules(SimpleNamespace(source=self.source, state=self.reference.awake), grant.won, grant.answer, state)
        state = self.pause(state, 21100)
        event = ["Event", ["Number", 40], state[1][1], "query-send"]
        heard = self.apply(state, "agent", event, "event40", 21105, "Hear")
        state = self.apply(heard, "agent", ["Step"], "ask40", 21106, "Ask")
        command = tagged(start(state), routed.ROUTES[second])
        kind, won, _, details = issue(self.model, state, second, command, "s40", 21112)
        self.assertEqual((kind, won[4][3]), ("ModelStarted", ["event40", 1, 2, ["ask40", "s40"], []]))
        self.assertEqual(won[5]["routes"], {16: grant.won[4][2]["Route"]})
        self.apply(won, first, grant.answer, "duplicate38", 21113, "Ignored")
        self.apply(won, second, command, "again40", 21113, "Ignored")
        # The second response is scripted. Only the first exchange reached a handler.
        claim = [*command[1:4], command[4][:2], "s40"]
        answer = ["AnswerModel", *claim, ["Wants", "open_tasks"], model_body.reports("s40")[0]]
        held = self.apply(won, second, ["ReportModel", *claim, ["NoReply"]], "lost40", 21114, "ModelReported")
        late = self.apply(held, second, answer, "late40", 21115, "LateAnswer")
        noted = self.apply(won, second, answer, "answer40", 21114, "Note")
        for after in (held, late, noted):
            self.assertEqual(after[5]["routes"], {**won[5]["routes"], 17: details})
            self.assertEqual(after[5][16], won[5][16])
        return grant, model_flat.pack(details), won, held, late, noted

    def test_every_start_from_the_empty_archive_across_repair_and_rollback(self):
        """Exercise allocation without assuming that the first fifteen slots already exist."""
        script = TaggedScript(self.source, self.model)
        self.assertEqual(script.state[4:6], [[0, [], {}, []], {}])
        script.through_35()
        script.turn(release=True)
        script.turn()
        state, verdicts, requests = script.state, script.verdicts, script.requests
        self.assertEqual((len(verdicts), len(requests), state[4][0]), (17, 17, 17))
        self.assertEqual(model_flat.pack(state[5]["routes"]), dict(enumerate(verdicts, 1)))
        reads = Reads(state, 21300)
        for pos, verdict in enumerate(verdicts, 1):
            reads([("runner", ["RouteHistory", pos])])
            if pos in (1, 11, 13, 15):
                self.assertEqual((state[5][pos][2][0], reads.views[-1]), ("ModelReport", []))
            else:
                self.assertEqual(reads.views[-1][3], verdict)
        _, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                  recover=history.recover, height=21300)
        for pos, key in ((15, "first"), (16, "second")):
            self.assertEqual(proof[key]["request_body"], requests[pos - 1].hex())
        self.assertEqual(proof["second"]["model_route"], routed.ROUTES[A])

    def test_replacement_preserves_both_questions_on_their_own_debits(self):
        cases = []
        for first, second in product((A, B), repeat=2):
            grant, receipt, won, held, late, noted = self.path(first, second)
            for state in (won, held, late, noted):
                self.assertEqual(issue(self.model, state, "runner", ["SpendRoute"], "old", 21300)[3], ["old", []])
                reads, proof = fresh_recovery(state, dict(capacity=CAPACITY), pages=Reads,
                                              recover=history.recover, height=21300)
                self.assertEqual((len(reads.commands), reads.commands[0]), (16, ["RouteHistory", 16]))
                self.assertEqual(reads.views[0][3], grant.receipt["details"])
                item = proof["second"]
                self.assertEqual((item["model_route"], item["request_body"], item["note"], item["provider"]),
                                 (grant.route, grant.request["payload"].hex(), "answer38", None))
                self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                cases.extend(evidence(grant, receipt, state, reads.views[0], proof))
                latest = issue(self.model, state, "runner", ["RouteHistory", 17], "next", 21300)[3][1]
                if state is noted:
                    self.assertEqual(model_flat.pack(latest[3]), receipt)
                else:
                    self.assertEqual(latest, [])
            # The old head-only walk could still find 38 after Start 40,
            # but could neither check the old route nor follow the replacement Note.
            original = worker.recover(RUN, Reads(won, 21300), [], capacity=CAPACITY)
            self.assertNotIn("model_route", original["second"])
            with self.assertRaisesRegex(ValueError, "head"):
                worker.recover(RUN, Reads(noted, 21300), [], capacity=CAPACITY)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_history.mm2", cases)
            self.assertEqual(counts, dict(Archived=16, withheld=1424))

    def test_new_head_between_reads_preserves_the_old_note_but_a_regression_stops(self):
        grant, _, won, _, _, noted = self.path(A, B)
        for gap in range(1, 16):
            reads = Reads(won, 21300)

            def advance(commands):
                if len(reads.commands) == gap:
                    reads.state = noted
                return reads(commands)

            proof = history.recover(RUN, advance, [], capacity=CAPACITY)
            self.assertIs(reads.state, noted)
            self.assertEqual(proof["second"]["request_body"], grant.request["payload"].hex())
            self.assertEqual((proof["second"]["route_observed"], proof["observed"]), (21300, 21301))
            self.assertEqual(reads.views[0][2], 16)
            self.assertEqual(reads.views[1][0][2], 17 if gap == 1 else 16)
        reads = Reads(noted, 21300)

        def regress(commands):
            if reads.commands:
                reads.state = won
            return reads(commands)

        with self.assertRaisesRegex(ValueError, "regressed"):
            history.recover(RUN, regress, [], capacity=CAPACITY)
        self.assertEqual(len(reads.commands), 2)

    def test_after_another_pause_and_tool_rollback(self):
        grant, receipt, _, _, _, noted = self.path(B, A)
        paused = self.pause(noted, 21120)
        restored = self.apply(paused, "owner", ["Rollback", paused[1][1]], "restore", 21200, "Restored")
        self.assertNotEqual(restored[1], noted[1])
        reads, proof = fresh_recovery(restored, dict(capacity=CAPACITY), pages=Reads,
                                      recover=history.recover, height=21300)
        self.assertEqual(reads.views[0][3], grant.receipt["details"])
        self.assertEqual(proof["second"]["request_body"], grant.request["payload"].hex())
        self.assertEqual(proof["repair"], receipt[4][0])
        latest = Reads(restored, 21300)
        latest([("runner", ["RouteHistory", 17])])
        self.assertEqual(latest.views[0][3], receipt)

    def test_only_allocated_positions_and_matching_private_slots_can_answer(self):
        grant, _, won, _, _, noted = self.path(A, B)

        def peek(state, position, role="runner"):
            return issue(self.model, state, role, ["RouteHistory", position], "read", 21300)

        for bad in (True, 0, -1, 2**63, [], "16"):
            with self.assertRaises(ValueError):
                model_past_worker.command_term(RUN, URI, ["RouteHistory", bad])
            self.assertEqual(history.historical(noted[4], noted[5], bad, 21300), [])
        for role in set(model_clients.KEYS) - {"runner"}:
            self.assertEqual(peek(noted, 16, role), ("Ignored", noted, ["Quiet"], []))
        for state, outside in ((grant.won, 16), (won, 17), (noted, 18)):
            self.assertEqual(peek(state, outside)[3], ["read", []])
        for key in ("routes", "sends", None):
            changed = deepcopy(noted)
            del (changed[5][key] if key else changed[5])[16]
            self.assertIsNone(peek(changed, 16))
            self.assertTrue(peek(changed, 17)[3][1])
        # Once sealed, position 16 needs neither the latest reservation
        # nor the live helper grant. Do not fall back to either one.
        changed = deepcopy(noted)
        del changed[4][2]["Route"]
        changed[4][2]["Send"] = ["helper", "other", 21290]
        self.assertEqual(peek(changed, 16)[3], peek(noted, 16)[3])
        changed[5]["routes"][16] = changed[5]["routes"][17]
        self.assertEqual(peek(changed, 16)[3], ["read", []])

        for path, wrong in (((0,), "other"), ((1,), ["Zero"]), ((2,), "other"), ((3,), "other"),
                            ((4, 0), "old"), ((4, 1), "Spaced1"), ((4, 2), "West1"),
                            ((5,), B), ((6,), 21056)):
            def alter(details):
                for index in path[:-1]:
                    details = details[index]
                details[path[-1]] = wrong

            def edit(command, reply):
                if command[0] == "RouteHistory":
                    alter(reply["details"][1][3])

            with self.subTest(path=path):
                changed = deepcopy(noted)
                alter(changed[5]["routes"][16])
                self.assertEqual(peek(changed, 16)[3], ["read", []])
                reads = Reads(noted, 21300, edit)
                with self.assertRaises(ValueError):
                    history.recover(RUN, reads, [], capacity=CAPACITY)
                self.assertEqual(reads.commands, [["RouteHistory", 16]])

    def test_both_reservations_must_match_the_independent_winning_receipts(self):
        grant, receipt, _, _, _, noted = self.path(A, B)
        cases = []
        for pos in (16, 17):
            changed = deepcopy(noted)
            # Changing both private copies together passes the on-chain equality.
            # The extra comparison has the actual receipt and, for 38, handler bytes.
            changed[5]["routes"][pos][-1] += 1
            changed[5][pos][2][1][2][-1] += 1
            if pos == 17:
                changed[4][2]["Route"][-1] += 1
            self.assertTrue(issue(self.model, changed, "runner", ["RouteHistory", pos], "read", 21300)[3][1])
            reads = Reads(changed, 21300)
            proof = history.recover(RUN, reads, [], capacity=CAPACITY)
            self.assertEqual(proof["second"]["request_body"] == grant.request["payload"].hex(), pos == 17)
            facts, _ = next(evidence(grant, receipt, changed, reads.views[0], proof))
            if pos == 16:
                # Even substituting matching handler bytes cannot change the verdict.
                payload = next(row[-3] for row in facts if row[0] == "Rebuilt")
                facts = [(*row[:3], payload, *row[4:]) if row[0] == "Arrival" else row for row in facts]
            cases.append((facts, None))
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_history.mm2", cases)
            self.assertEqual(counts, dict(withheld=2))

    def test_emitted_route_writes_and_bounded_peek(self):
        for old, new in (
            ('@[*routes, pair]!(index.nth(2).get("Route")) |', ''),
            ('@[*routes, pair]!(index.nth(2).get("Route"))', '@[*routes, pair]!(record)'),
            ('["RouteHistory", position]] => {\n              for (@actor <- role) {\n                if (actor == "runner")',
             '["RouteHistory", position]] => {\n              for (@actor <- role) {\n                if (actor == "owner")'),
            ('routeHistory!(index, position, height', 'routeHistory!(index, height, position'),
            ('if (position > 0 and not (position > index.nth(0))) {\n          new selected',
             'if (position > 0) {\n          new selected'),
            ('selected!([position])', 'selected!([index.nth(0)])'),
            ('@details <<- @[*routes, pair]', '@details <- @[*routes, pair]'),
            ('lookupNote!(index, [position, step, start], *found)', 'lookupNote!(index, [], *found)'),
            ('claim == [client, start, at] and encoding == recipe', 'true'),
            ('source == input and\n                                (used == 1 or used == 2) and key == [step, start]', 'true'),
            ('out!([height, position, index.nth(0), details, slot])',
             'out!([height, position, index.nth(0), index.nth(2).get("Route"), slot])'),
        ):
            with self.subTest(old=old):
                self.assertEqual(self.source.count(old), 1)
                with self.assertRaises(ValueError):
                    check_replies.check(self.source.replace(old, new))
