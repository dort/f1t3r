"""One repaired query. Lose the model client independently of the agent and runner."""
from copy import deepcopy
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, activation_replay, check_replies, evidence, flat_batch, helpers, model_assignment,
               model_claim_worker, model_clients, model_counted, model_encoding_worker,
               model_flat, model_refusal, model_transcript_worker, model_window as window)
from .deploy import digest
from .test_activation_race import RUN
from .test_model_debits import DebitScenario
from .test_model_refusal import ERROR
from .test_model_return import broken_relay_evidence
from .test_model_window import WindowFixture
from .test_query_start import fresh
from .test_trial_check import receipt, row

A, B = model_clients.CLIENTS
DIRECT, OPEN, PREFERRED = SERIAL = ("ModelAtAsk", "ModelOpen", "ModelPreferred")


class Assignments(DebitScenario, unittest.TestCase):
    client = model_flat
    run_id = RUN

    @classmethod
    def setUpClass(cls):
        cls.before = window.repaired(RUN)
        cls.enterClassContext(patch.object(window, "repaired", return_value=cls.before))
        cls.fixtures = {mode: window.fixture(RUN, evidence.KEYS, mode) for mode in SERIAL}

    def issue(self, state, actor, command, writer, height):
        return self.controller.transition(state, actor, model_counted.convert(command, expand=True), writer,
                                          run=RUN, height=height, preferred=self.preferred)

    def apply(self, state, role, signal, writer, height):
        after, reply = super().apply(state, role, signal, writer, height)
        self.settled.append(reply["kind"])
        return after, flat_batch.encode(reply, counters=False)

    def ask(self, mode, at=1010):
        self.controller, self.preferred = window.settings(mode)
        self.settled = []
        event = ["Event", model_counted.convert(self.before[0][2][1]), self.before[1][1], "query-send"]
        self.heard, _ = self.apply(self.before, "agent", event, "input", at - 1)
        state, asked = self.apply(self.heard, "agent", ["Step"], "step", at)
        self.assertEqual(self.settled, ["Hear", "Ask"])
        self.assertEqual(asked["effect"], ["Quiet"])
        asked["height"] = at  # Queue omits the extra field on the four-role copy.
        return state, asked

    def test_three_serial_paths_replay_the_whole_verdict_without_dispatch(self):
        for mode, first in product(SERIAL, (1008, 1100)):
            host = WindowFixture(self.fixtures[mode], scenario=mode, first=first)
            result = host.run(mode)
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual((result["winner"], result["spent"], result["value"]), (A, 1, ["Ids", ["A", "C"]]))
            self.assertEqual(result["recipe"], "Spaced1" if first == 1008 else "Compact1")
            extra = [] if mode == DIRECT else ["QueryAttempt", "ModelStarted"]
            self.assertEqual([kind for _, kind, _ in result["heights"]],
                             ["Hear", "Ask", *extra, "QueryAttempt", "Note", "ModelHistory"])
            self.assertEqual(result["observations"], 6 + len(extra))
            step = row(host.trace, 3, 1)["deploy"]
            if mode == DIRECT:
                self.assertNotIn("start", result)
                self.assertEqual((result["step"], result["grant"]), (step, "ask." + step))
                self.assertEqual(receipt(host.trace, 3)["state"][2][4], [A, result["grant"], first + 2])
            else:
                self.assertEqual(result["start"], row(host.trace, 5, 1)["deploy"])
                self.assertEqual(receipt(host.trace, 3)["state"][2][4], [])
        self.assertEqual(self.handler.served, 0)

    def test_stopped_before_the_runner_ever_submitted(self):
        for mode in SERIAL:
            for batch in range(2, 7 if mode == DIRECT else 9):
                stopped = WindowFixture(self.fixtures[mode], scenario=mode)

                def submit(commands):
                    return stopped.submit(commands, pending_queue=1 if stopped.batch + 1 == batch else None)

                with self.assertRaisesRegex(ValueError, "DEPLOY_STATE_PENDING"):
                    activation_race.exercise(RUN, evidence.KEYS, mode, submit)
                self.assertEqual(stopped.batch, batch)
                with TemporaryDirectory() as tmp:
                    path = Path(tmp)
                    stopped.save(path, stopped.trace, scenario=mode, refused="pending")
                    result = activation_replay.diagnose(path)
                    self.assertEqual((result["last_complete_batch"], result["status"]), (batch - 1, "incomplete"))
                    self.assertNotIn("winner", result)
                    if batch == 3:
                        for reader in stopped.trace[0]["raw"]["views"].values():
                            reader["receipts"][0]["slots"]["runner"] = "04" + "9" * 128
                        stopped.save(path, stopped.trace, scenario=mode, refused="pending")
                        with self.assertRaisesRegex(ValueError, "signed term"):
                            activation_replay.diagnose(path)

    def test_reported_serial_heights_receipt_sizes_and_settled_costs(self):
        # The public tables give execution heights and sizes, not deploy IDs.
        # One set of synthetic widths reproduces all 22 compact receipts.
        report = Path(__file__).resolve().parents[1] / "docs/handoffs/claude_shard_runs_of_model_assignment.md"
        tables = report.read_text().split("## Every command")[1].split("## What this")[0]
        rows = {}
        for section in tables.split("### ")[1:]:
            mode, *lines = section.splitlines()
            rows[mode] = []
            for line in lines:
                fields = [f.strip() for f in line.strip("|").split("|")]
                if len(fields) == 6 and fields[0].isdigit():
                    batch, role, kind, height, cost, size = fields
                    rows[mode].append((int(batch), role, kind, int(height),
                                       int(cost.replace(",", "")), int(size.replace(",", ""))))

        class Serial(WindowFixture):
            def height(self, request):
                return rows[mode][self.batch - 1][3]

            def deploy_id(self, number):
                width = 142 if number in longer else 140
                return f"{number:0{width}x}"

        for mode, longer, span, subtotal, total in (
            (DIRECT, {2, 4, 5}, 15, 1075273, 1905359),
            (OPEN, {3, 6, 7, 8}, 30, 1379112, 2185216),
            (PREFERRED, {4, 8}, 31, 1378481, 2184479),
        ):
            host = Serial(self.fixtures[mode], scenario=mode)
            result = host.run(mode)
            self.assertEqual(host.replay(result, host.trace), result)
            self.assertEqual((result["winner"], result["queue"], result["spent"], result["recipe"]),
                             (A, 1, 1, "Spaced1"))
            observed = {writer: at for writer, _, at in result["heights"]}
            for (batch, role, kind, height, _, size), entry in zip(rows[mode], host.trace, strict=True):
                self.assertEqual((entry["batch"], entry["queue"], entry["role"]),
                                 (batch, 1, window.SLOTS.get(role, role)))
                reply = receipt(host.trace, batch)
                self.assertEqual((reply["kind"], len(json.dumps(reply, separators=(",", ":")))), (kind, size))
                if batch > 1:
                    self.assertEqual(observed[entry["raw"]["deploy"]], height)
            interval = rows[mode][2:-1]  # Ask through Note, including confirmation.
            self.assertEqual(interval[-1][3] - interval[0][3], span)
            self.assertEqual(sum(r[4] for r in interval), subtotal)
            self.assertEqual(sum(r[4] for r in rows[mode]), total)
        self.assertEqual(rows[PREFERRED][2][3] + model_clients.WINDOW, 181)
        self.assertEqual(rows[PREFERRED][3][3], 185)
        self.assertEqual(self.handler.served, 0)

    def test_the_first_serial_terms_still_replay(self):
        for mode in SERIAL:
            source, seed = self.fixtures[mode]
            original = source.replace(window.slot_field(evidence.KEYS), "")
            host = WindowFixture((original, seed), scenario=mode)
            report = activation_race.exercise(RUN, evidence.KEYS, mode, host.submit,
                                              replay_installation_hash=digest(original))
            self.assertEqual(host.replay(report, host.trace), report)
            self.assertNotIn("slots", receipt(host.trace, 1))
            with self.assertRaisesRegex(ValueError, "signed term"):
                window.original_installation(source, evidence.KEYS, digest(original + " "))

    def test_assigned_receipt_and_confirmation_are_both_required(self):
        fixture = self.fixtures[DIRECT]
        host = WindowFixture(fixture, scenario=DIRECT)
        report = host.run(DIRECT)
        for batch, path, value in (
            (3, ("state", 2, 4, 1), report["step"]), (3, ("state", 2, 4, 0), B),
            (4, ("details", 2, 0, 2, 2), 1011), (4, ("details", 2, 0, 3), "Compact1"),
            (6, ("details", 1, 4, 3, 1, 1), True), (6, ("details", 1, 4, 3, 1, 3, 1), report["note"]),
        ):
            changed = deepcopy(host.trace)
            for view in row(changed, batch, 1)["views"].values():
                item = view["receipts"][0]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
            with self.subTest(batch=batch, path=path), self.assertRaises(ValueError):
                host.replay(report, changed)

    def test_changed_grant_in_both_observations_is_not_a_confirmation(self):
        state, asked = self.ask(DIRECT)
        view = self.client_read(state, A, "confirm", 1014)
        for index, value in ((0, B), (1, "not-the-assignment"), (2, 1011)):
            old, new = deepcopy(asked), deepcopy(view)
            old["state"][2][4][index] = new["receipt"]["details"][2][0][2][index] = value
            with self.assertRaises(ValueError):
                self.controller.confirm(old, "step", new)
        with self.assertRaises(ValueError):
            self.controller.confirm(asked, "step", dict(view, client=B))
        with self.assertRaises(ValueError):
            self.controller.confirm(asked, "step", self.client_read(state, A, "late", self.controller.cutoff))
        self.assertEqual(self.handler.served, 0)

    def test_retirement_does_not_free_an_assignment_already_made_at_ask(self):
        state, asked = self.ask(DIRECT)
        cutoff = self.controller.cutoff
        self.controller.confirm(asked, "step", self.client_read(state, A, "before", cutoff - 1))
        for at in (cutoff, cutoff + 1):
            peer = self.client_read(state, B, "peer", at)
            fields = peer["receipt"]["details"][2][0]
            self.assertEqual(fields[2], [A, "ask.step", 1010])
            self.assertEqual(fields[-1], ["Retired", A, cutoff])
            with self.assertRaises(ValueError):
                next(model_flat.live_start(peer))
            with self.assertRaises(ValueError):
                self.controller.confirm(asked, "step", self.client_read(state, A, "late", at))
            start = ["StartModel", model_counted.convert(state[0][4][1]), "input", "step",
                     [state[1][1], state[2][-1]]]
            self.refused(state, B, start, at)
            self.refused(state, "agent", ["Step"], at)
        self.assertEqual(state[4][3], ["input", 1, 2, ["step", "ask.step"], []])
        self.assertEqual(self.handler.served, 0)

    def assigned(self, state, asked, at, step="step"):
        # Only the original scripted client is here. The claim reader by
        # itself returns evidence, never a request to submit.
        view = self.client_read(state, A, step + "-confirmation", at)
        proof = self.controller.confirm(asked, step, view)
        fields, _, wait = model_counted.original(model_flat.original(view))["receipt"]["details"][2]
        request = model_encoding_worker.reconstruct(RUN, wait, fields[:3], fields[3])
        self.assertEqual((proof["key"], proof["request_body"]), ([step, "ask." + step], request["payload"].hex()))
        return view, request

    def hold(self, state, at):
        view = self.client_read(state, B, "peer", at)
        for client in (A, B):
            with self.assertRaisesRegex(ValueError, "no eligible open question"):
                next(model_flat.live_start(dict(view, client=client)))
        payload = model_counted.original(model_flat.original(view))
        del payload["records"]
        proof = fresh(payload, model_claim_worker.__name__)
        key = proof["key"]
        self.assertEqual((proof["provider"], proof["client"]), (None, A))
        self.assertFalse({"command", "client_response"} & proof.keys())
        self.assertEqual(state[4], [0, [], {}, ["input", 1, 2, key, []]])
        self.assertEqual(state[0][3], self.heard[0][3])
        self.assertEqual(state[2][0], "ModelJob")
        start = ["StartModel", model_counted.convert(state[0][4][1]), "input", key[0],
                 [state[1][1], state[2][-1]]]
        for client in (A, B):
            self.refused(state, client, start, at + 100)
        self.refused(state, "agent", ["Step"], at + 100)
        return view, proof

    def interrupt(self, mode, stop, ask_height, first_read):
        self.provider()
        state, asked = self.ask(mode, ask_height)
        client = B if stop == "before" else A
        if mode == DIRECT:
            if stop in ("before", "grant"):
                return self.hold(state, first_read + 10)
            after, request = self.assigned(state, asked, first_read)
        else:
            self.assertEqual(state[4][3], [])
            at = first_read
            if client == B and mode == PREFERRED and first_read <= state[2][3]:
                early = self.client_read(state, B, "early", first_read)
                with self.assertRaisesRegex(ValueError, "no eligible open question"):
                    next(model_flat.live_start(early))
                at = state[2][3] + 1
            session, _, state, won = self.start(state, client, "grant", at + 1)
            if stop == "grant":
                session.close()
                return self.hold(state, first_read + 10)
            after = self.client_read(state, client, "confirmation", at + 2)
            request = session.send(("grant", won, after))
            session.close()

        body = model_transcript_worker.response(state[2][4][1])
        if stop in ("confirmed", "accepted"):
            if stop == "accepted":
                with patch.object(self.handler, "send_response", side_effect=ConnectionResetError), \
                        self.assertRaises(ConnectionResetError):
                    helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
            view, proof = self.hold(state, first_read + 10)
            self.assertEqual(proof["request_body"], request["payload"].hex())
            return view, proof

        status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
        cmd = model_flat.answer(receipt=after["receipt"], run=RUN, read=after["read"], client=client,
                                status=status, data=data)
        self.refused(state, B if client == A else A, cmd, first_read + 8)
        final, _ = self.apply(state, client, cmd, "note", first_read + 9)
        self.refused(final, client, cmd, first_read + 10)
        history = self.history(final, [], "lookup", first_read + 10)
        proof = fresh(history, model_flat.__name__)
        self.assertEqual(model_flat.recover(**history, records=helpers.read(self.log)), dict(proof, provider=200))
        self.assertEqual((proof["spent"], proof["client"], proof["note"]), (1, client, "note"))
        self.assertEqual((proof["request_body"], proof["client_response"]["body"]), (request["payload"].hex(), data.hex()))
        self.assertEqual(final[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], self.heard[0][3][1]])
        self.assertEqual(final[2][0], "Offered")
        return history, proof

    def test_single_survivor_and_stops_around_the_grant(self):
        # B first sees H, then repeat with the heights from the measured
        # Ask and B read. All subsequent execution heights are synthetic.
        for mode, (ask, first) in product(SERIAL, ((1010, 1014), (83681, 83705))):
            holds = []
            for stop in ("before", "grant", "confirmed", "accepted", "B-down"):
                with self.subTest(mode=mode, stop=stop, ask=ask):
                    view, proof = self.interrupt(mode, stop, ask, first)
                    done = stop == "B-down" or stop == "before" and mode != DIRECT
                    count = int(done or stop == "accepted")
                    self.assertEqual((self.handler.served, len(helpers.read(self.log))), (count, count))
                    self.assertEqual("note" in proof, done)
                    if not done:
                        holds.append((view, proof))
                    # Count from Ask through the peer or history read. The
                    # refused probes above ran on copies outside this path.
                    extra = 0 if mode == DIRECT else 2
                    if done:
                        probes = int(mode == PREFERRED and stop == "before" and first == 1014)
                        self.assertEqual(len(self.settled) - 1, 4 + extra + probes)
                    else:
                        self.assertEqual(len(self.settled) - 1, 2 + extra + int(stop in ("confirmed", "accepted")))
            self.assertEqual(holds, [holds[0]] * len(holds))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for independent comparison")
    def test_peer_proposals_and_holds_in_mm2(self):
        cases = []
        for mode in SERIAL:
            state, asked = self.ask(mode)
            _, store, (_, (_, event, step), priority, through, assigned, recipe) = asked["state"]
            facts = [("Installed", mode), ("Ask", "agent", event, step, store[1], recipe, priority, str(through))]
            if mode == DIRECT:
                self.assertEqual(assigned, [A, "ask." + step, asked["height"]])
                grant = ("Assigned", "agent", step, *assigned[:2], str(assigned[2]))
            else:
                self.assertEqual(assigned, [])
                session, _, claimed, won = self.start(state, A, "grant", through + 1)
                session.close()
                writer, _, _, question, _, actor, at = won["details"]
                grant = ("Started", actor, question, writer, str(at))

            for height in (through, through + 1, through + 100):
                current = state if mode == DIRECT or height <= through + 1 else claimed
                peek = self.client_read(current, B, "before-b", height)
                _, observed, (fields, _, wait) = peek["receipt"]["details"]
                role, h, claim, spelling = fields
                _, manifest, (_, source, ask), _ = wait[2]
                view = [*facts, ("Read", B, source, ask, manifest[1], spelling, role, str(h))]
                if claim:
                    view += [grant, ("Claim", ask, *claim[:2], str(claim[2]))]
                    decision = ("Hold", ask, claim[1])
                else:
                    view.append(("Open", ask))
                    if role != "Either":
                        view.append(("Interval", str(h), "Through" if observed <= h else "Past"))
                    decision = ("Wait" if role == A and observed <= h else "Propose", ask)
                live = model_flat.live_start(peek)
                if decision[0] == "Propose":
                    self.assertEqual(next(live)[:4], ["StartModel", wait[1], source, ask])
                    live.close()
                else:
                    with self.assertRaisesRegex(ValueError, "no eligible open question"):
                        next(live)
                cases.append((view, decision))
                cases.extend(broken_relay_evidence(view))
                # A verdict from the other grant design cannot corroborate this installation.
                cases.append(([("Installed", OPEN if mode == DIRECT else DIRECT), *view[1:]], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_assignment.mm2", cases)
        self.assertEqual(counts, dict(Propose=3, Wait=1, Hold=5, withheld=238))

    def test_ask_restores_an_unfunded_or_retired_job_and_never_reopens_no_reply(self):
        state, asked = self.ask(DIRECT)
        self.assertEqual(state[4][3], ["input", 1, 2, ["step", "ask.step"], []])
        for role in (A, B, "runner"):
            self.refused(self.heard, role, ["Step"], 1010)
        self.refused(self.heard, "agent", ["Step"], self.controller.cutoff)
        empty = deepcopy(self.heard)
        empty[4][3] = ["input", 2, 2, ["old", "grant"], []]
        self.refused(empty, "agent", ["Step"], 1010)
        after, request = self.assigned(state, asked, 1011)
        for code in (None, 402):
            command = model_flat.report(receipt=after["receipt"], run=RUN, read=after["read"], client=A,
                                        request=request, status=code, data=ERROR if code else None)
            self.refused(state, B, command, 1012)
            held, _ = self.apply(state, A, command, "report", 1012)
            wake = ["ResumeModel", "input", "step", "ask.step", "report"]
            due = 1012 + model_refusal.DELAY
            audit = model_flat.recover(**self.read_flat(held, B, "reader", due), limit=2)
            self.assertEqual(audit["spent"], 1)
            if code is None:
                self.assertEqual((audit["command"], audit["status"]), ([], "NoReply"))
                self.refused(held, "agent", wake, due + 100)
                continue
            self.assertEqual(audit["command"], wake)
            self.refused(held, "agent", wake, self.controller.cutoff)
            self.refused(held, "agent", wake, due - 1)
            again, reply = self.apply(held, "agent", wake, "next", due)
            self.assertEqual(again[4][3][:4], ["input", 2, 2, ["next", "ask.next"]])
            self.refused(again, A, command, due + 1)
            confirmed, second = self.assigned(again, dict(reply, height=due), due + 1, "next")
            cmd = model_flat.report(receipt=confirmed["receipt"], run=RUN, read=confirmed["read"], client=A,
                                    request=second, status=402, data=ERROR)
            exhausted, _ = self.apply(again, A, cmd, "last", due + 2)
            self.refused(exhausted, "agent", ["ResumeModel", "input", "next", "ask.next", "last"], due + 100)
            end = model_flat.recover(**self.read_flat(exhausted, B, "end", due + 100), limit=2)
            self.assertEqual((end["reason"], end["spent"], end["command"]), ("Exhausted", 2, []))

    def test_one_reservation_path_in_the_renderer(self):
        source = model_assignment.AtAsk(A, 1019).install(RUN, model_clients.KEYS, preferred=A)
        self.assertNotIn('"StartModel"', source)
        self.assertNotIn('"ModelStarted"', source)
        self.assertEqual(source.count("reserveModel!("), 1)
        self.assertIn('label!("ask." ++ identity)', source)
        self.assertIn('actor == "agent" and ask == identity and height < 1019', source)
        self.assertIn('[input, spent + 1, 2, [ask, details.nth(0)], summary]', source)
        with self.assertRaises(ValueError):
            check_replies.check(source.replace("archive!(index) | decline!", "decline!"))
        with self.assertRaises(ValueError):
            check_replies.check(source.replace('label!("ask." ++ identity)', 'label!("ask.") | label!(identity)'))
