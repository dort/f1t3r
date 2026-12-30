"""One fresh input during a stopped helper queue. Only temporary files receive effects."""
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, helpers, model_buffered_reply as reply,
               model_clients, model_counted, model_delivery_status, model_flat, model_transcript_worker, task_package)
from .test_model_buffered_turn import TurnScenario
from .test_model_claim import claim_orders
from .test_model_return import URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_pending_query import publish
from .test_query_start import fresh
from .test_task_package import control


class ReplyScenario(TurnScenario):
    def scenario(self, *args, **kwargs):
        return self.start_reply(*args, **kwargs)[0]

    def routed(self, state, role, cmd, writer, height, *, verdict):
        """Keep the same two helper queues across the buffered and fresh replies."""
        term = model_counted.command_term(self.run_id, URI, cmd)
        route = Queue(self, model_flat.pack)
        if role == "helper":
            if self.primary.stopped:
                self.assertEqual(self.primary.submit(state, role, cmd, writer, term, height, None), (state, None))
            if not self.peer:
                self.primary.stopped = False
            route = self.alternate if self.peer else self.primary
        after, evidence = route.submit(state, role, cmd, writer, term, height, None if verdict else "block-only")
        self.assertNotEqual(after, state)
        self.refused(after, role, cmd, height + 1)
        won = None
        if verdict:
            won = activation_race.agreed(evidence, model_clients.KEYS[role], term, self.run_id)
            for view in evidence["views"].values():
                del view["receipts"]
        return after, won, evidence

    def start_reply(self, config=(A, B, False), *, peer=True, lose=False, noted=None, decision="owner",
                    before_acceptance=False):
        if noted is None:
            noted = self.offered(*config)
        old = model_delivery_status.recover(**self.read_status(noted, 1036))
        target = [old["position"], *old["key"]]
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        log = Path(tmp.name) / "destination"
        _, state, prior, rows = self.interrupt(noted, "accepted", destination=log)
        self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200])
        offset = len(helpers.read(self.log))
        self.primary, self.alternate = Queue(self, model_flat.pack), Queue(self, model_flat.pack)
        self.primary.stopped = True
        self.peer = peer
        clocks = {}
        later = {}

        def issue(state, role, cmd, writer, height, *, verdict=False):
            after, won, evidence = self.routed(state, role, cmd, writer, height, verdict=verdict)
            begin = 20 + 10 * len(clocks)
            clocks[writer] = [evidence["views"]["observer"]["block"], begin, begin + 5]
            (prior if len(clocks) <= 6 else later)[writer] = evidence
            return after, won

        for height, (role, cmd, writer) in enumerate(self.opening(rows, "query-send"), 1041):
            if role == "owner":
                writer = decision
            state, _ = issue(state, role, cmd, writer, height)
        self.assertEqual(state[2][1], ["Question", "buffer", "next"])
        self.refused(state, "helper", ["Answer", ["Number", 10], ["Wants", "open_tasks"]], 1047)
        # A retired signer can no longer claim. When both are available
        # also exercise a Start after the preferred signer's window.
        client = config[1]
        session = model_flat.live_start(self.client_read(state, client, "before-model", 1051))
        start = next(session)
        live, won = issue(state, client, start, "model", 1052, verdict=True)
        request = session.send(("model", won, self.client_read(live, client, "after-model", 1053)))
        with self.assertRaises(StopIteration):
            next(session)
        self.handler.status = 200
        code, body = helpers.exchange_bytes(self.handler, self.log, **request,
                                             response_body=model_transcript_worker.response("model"))
        answer = model_flat.answer(**self.read_flat(live, client, "at-return", 1054),
                                   client=client, status=code, data=body)
        offered, _ = issue(live, client, answer, "new-note", 1055)
        offer = model_flat.pack(offered[2][1])
        self.assertEqual(offer, ["send.0", "fixture", "buffer", "next", ["Number", 10],
                                 old["repair"], "new-note", old["value"]])
        self.refused(offered, "helper", ["Start", rows[0][2]], 1056)
        sent, receipt = issue(offered, "helper", ["Start", offer], "new-send", 1057, verdict=not lose)
        if receipt is not None:
            self.assertEqual((receipt["kind"], receipt["details"]), ("Started", ["new-send"]))
            _, current = self.apply(sent, "runner", ["Inspect"], "inspect-new", 1058)
            self.assertEqual(current["state"], receipt["state"])
            self.assertEqual(current["state"][2], ["Started", offer, "new-send"])
            if not before_acceptance:
                helpers.append(log, ["Accepted", self.run_id, offer, "new-send"])
        self.assertEqual(self.primary.stopped, peer)
        self.assertEqual((self.primary if peer else self.alternate).accepted, [])
        self.assertEqual((self.alternate if peer else self.primary).accepted, [("helper", "pause"), ("helper", "new-send")])
        self.refused(sent, "helper", ["Start", offer], 1059)
        self.assertEqual(sent[3], noted[3])
        self.assertEqual(sent[4][2], {"second": ["helper", "send", 1037], "next": ["helper", "new-send", 1057]})
        self.assertEqual(sent[4][3], ["buffer", 1, 2, ["next", "model"], []])

        def evidence(read, inclusions):
            return dict(read=read["read"], target=read["target"], result=read["result"], inclusions=inclusions)

        original = evidence(self.lookup(sent, target, writer="buffer"), prior)
        recent = evidence(self.read_status(sent, 1101), later)
        records = helpers.read(self.log)[offset:]
        self.assertEqual(len(records), 1)
        accepted = helpers.read(log)
        self.assertEqual(len(accepted), 1 if lose or before_acceptance else 2)
        payload = dict(run=self.run_id, uri=URI, buffer="buffer", original=original, reply=recent,
                       provider=[[88, records[0]]], destination=[[at, row] for at, row in zip((5, 107), accepted)],
                       outage=dict(stopped=10, restored=112 if peer else 48, observations=clocks))
        return payload, sent, log


class BufferedReply(ReplyScenario, unittest.TestCase):
    def test_replacement_distinguishes_delivery_from_catch_up(self):
        for config in claim_orders():
            with self.subTest(config=config):
                during, later = self.scenario(config), self.scenario(config, peer=False)
                for key in ("original", "reply", "destination"):
                    self.assertEqual(during[key], later[key])
                for payload, result in ((during, "During"), (later, "After")):
                    proof = fresh(payload, reply.__name__)
                    self.assertEqual(proof["timing"], ["During"] * 3 + [result] * 6)
                    self.assertEqual((proof["provider"], proof["destination"]), (result, result))
                    self.assertEqual(proof["value"], ["Ids", ["A", "C"]])
                    self.assertEqual(proof["writers"], ["buffer", "owner", "continue", "pause", "resume",
                                                        "next", "model", "new-note", "new-send"])
                    self.assertFalse({"command", "offer", "relay"} & proof.keys())

    def test_losing_the_delivery_verdict_does_not_justify_another_send(self):
        lost, delivered = self.scenario(lose=True), self.scenario()
        for key in ("original", "reply", "outage"):
            self.assertEqual(lost[key], delivered[key])
        self.assertEqual(reply.recover(**lost)["destination"], "Unknown")
        self.assertEqual(reply.recover(**delivered)["destination"], "During")

    def test_augment_sends_only_the_accepted_ids(self):
        run, state, _, _, _ = control()
        published = publish(run, state)
        choose = ["Decide", *published[2][2][1:3], "Augment"]
        kind, active, *_ = task_package.transition(published, "owner", choose, "augment", run=run)
        self.assertEqual(kind, "Adopted")
        self.before = [*active, *self.controller.initial()[4:]]
        asked = self.resume(A)
        live, _, answer = self.exchange(asked, B, "next-start", 1032, 200)
        noted = self.lose_receipt(live, B, answer, "earlier-note", 1036)
        payload = self.scenario(noted=noted)
        note = payload["reply"]["result"]["views"]["observer"]["receipts"][0]["details"][1][4][1]
        self.assertEqual(note[5], ["Ids", ["A", "C"]])
        self.assertEqual(fresh(payload, reply.__name__)["value"], ["Ids", ["A"]])
        for _, row in payload["destination"]:
            self.assertEqual(row[2][7], ["Ids", ["A"]])
        payload["destination"][1][1][2][7] = note[5]
        with self.assertRaises(ValueError):
            reply.recover(**payload)

    def test_valid_exchange_from_a_different_owner_confirmation_fails(self):
        first, second = self.scenario(), self.scenario(decision="rival")
        self.assertEqual(first["destination"], second["destination"])
        for data in (first, second):
            self.assertEqual(reply.recover(**data)["destination"], "During")
        # Both the new read and its independent exchange agree with one another.
        # The original writer inside the prompt belongs to the other history.
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            reply.recover(**dict(first, reply=second["reply"], provider=second["provider"]))

    def test_only_an_explicit_agent_request_can_use_the_buffer_id(self):
        _, held, _, rows = self.interrupt(self.offered(), "accepted")
        cmd = ["Buffer", "hold", "query-send"]
        saved = ["hold", "buffer", "query-send"]
        start = ["Resume", saved]
        for role in model_clients.KEYS.keys() - {"agent"}:
            self.refused(held, role, cmd, 1041)
        self.refused(held, "agent", ["Buffer", "send", "query-send"], 1041)
        before_repair = deepcopy(held)
        before_repair[1][3] = []
        self.refused(before_repair, "agent", cmd, 1041)
        waiting, _ = self.apply(held, "agent", cmd, "buffer", 1041)
        self.refused(waiting, "agent", start, 1042)
        self.refused(waiting, "agent", ["Buffer", "hold", "query.1"], 1042)
        self.refused(waiting, "owner", ["Confirm", "hold", []], 1042)
        done, _ = self.apply(waiting, "owner", ["Confirm", "hold", rows], "owner", 1043)
        self.refused(done, "agent", start, 1044)
        rested = self.pause(done, "end", 1044)
        for role in model_clients.KEYS.keys() - {"agent"}:
            self.refused(rested, role, start, 1046)
        for i in range(3):
            wrong = deepcopy(saved)
            wrong[i] = "query.1"
            self.refused(rested, "agent", ["Resume", wrong], 1046)
        for winner in ("left", "right"):
            heard, _ = self.apply(rested, "agent", start, winner, 1046)
            self.assertEqual(heard[2], ["Request", "buffer"])
            self.assertEqual(heard[-1][1][-1], ["Hear", winner, 1046])
            self.refused(heard, "agent", start, 1047)
            asked, _ = self.apply(heard, "agent", ["Step"], "ask", 1047)
            self.refused(asked, "helper", ["Answer", ["Number", 10], ["Wants", "open_tasks"]], 1048)
            self.refused(asked, "agent", ["Rollback", held[1][1]], 1048)
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        for text in ('hear!(facts, store, ["Request", input], "query-send", *out)',
                     'bufferReply!(actor, signal, identity, facts, store, job, *out)'):
            self.assertEqual(source.count(text), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(text, "Nil"))

    def test_two_similar_answers_cannot_share_an_acceptance_or_exchange(self):
        payload = self.scenario()
        first, second = payload["destination"]
        self.assertEqual(first[1][2][-1], second[1][2][-1])
        for rows in ([], [second], [first, first], [second, first], [first, second, second]):
            with self.assertRaises(ValueError):
                reply.recover(**dict(payload, destination=rows))
        for i in range(2, 7):
            wrong = deepcopy(payload)
            wrong["destination"][1][1][2][i] = first[1][2][i] if i != 5 else "another-repair"
            with self.assertRaises(ValueError):
                reply.recover(**wrong)
        for provider in ([], payload["provider"] * 2, [[88, helpers.read(self.log)[1]]]):
            with self.assertRaises(ValueError):
                reply.recover(**dict(payload, provider=provider))
        for field in ("body", "response_body", "session", "request_deploy_id", "attempt"):
            wrong = deepcopy(payload)
            wrong["provider"][0][1][field] = "other"
            with self.assertRaises(ValueError):
                reply.recover(**wrong)

    def test_cannot_credit_a_late_or_unrelated_delivery(self):
        payload = self.scenario()
        for restored, when in ((107, "After"), (106, "After"), (108, "During")):
            result = reply.recover(**dict(payload, outage=dict(payload["outage"], restored=restored)))
            self.assertEqual(result["timing"], ["During"] * 9)
            self.assertEqual(result["destination"], when)
        for service, i, at in (("provider", 0, 84), ("provider", 0, 91), ("destination", 0, 10),
                               ("destination", 1, 104), ("destination", 1, True)):
            wrong = deepcopy(payload)
            wrong[service][i][0] = at
            with self.assertRaises(ValueError):
                reply.recover(**wrong)
        for part in ("original", "reply"):
            for writer in payload[part]["inclusions"]:
                wrong = deepcopy(payload)
                del wrong[part]["inclusions"][writer]
                with self.assertRaises(ValueError):
                    reply.recover(**wrong)
                for field in ("term_sha256", "signer", "state"):
                    wrong = deepcopy(payload)
                    for view in wrong[part]["inclusions"][writer]["views"].values():
                        view[field] = "wrong"
                    with self.assertRaises(ValueError):
                        reply.recover(**wrong)
        for path, value in (((3, 0), "other"), ((4, 1, 1, 1), 1049), ((4, 1, 3, 3, 1), ["Rested", "again"]),
                            ((4, 1, 3, 3, 2, 2, 3), "different"), ((4, 1, 3, 3, 3, 2, 1), ["C", "A"]),
                            ((4, 3, 1, 1), 2), ((4, 2, 1), "send"), ((5, 1), "send")):
            wrong = deepcopy(payload)
            for view in wrong["reply"]["result"]["views"].values():
                data = view["receipts"][0]["details"][1]
                for i in path[:-1]:
                    data = data[i]
                data[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                reply.recover(**wrong)

    @staticmethod
    def facts(payload):
        proof = reply.recover(**payload)
        buffer, owner, carry, pause, hear, ask, model, note, send = proof["writers"]
        client = proof["client"]
        _, _, old_offer, previous = payload["destination"][0][1]
        trail = payload["original"]["result"]["views"]["observer"]["receipts"][0]["details"][1][1]
        hold = trail[0][0]
        offer = payload["reply"]["result"]["views"]["observer"]["receipts"][0]["details"][1][4][1][4]
        repair, ids = offer[5], offer[7][1]
        premises = [("Opening", hold, buffer, owner, carry, pause, hear, ask),
                    ("Earlier", previous, hold, owner, old_offer[5], *old_offer[7][1]),
                    ("Before", "Destination", previous, old_offer[5], *old_offer[7][1]),
                    ("Question", offer[2], offer[3], client, model, offer[6], send, repair, *ids),
                    (proof["provider"], "Provider", payload["provider"][0][1]["request_deploy_id"], model)]
        commands = [("agent", "Buffer", hold, buffer, "query-send"), ("owner", "Confirm", hold, owner, previous),
                    ("agent", "Step", carry), ("helper", "Pause", carry, pause),
                    ("agent", "Resume", hold, buffer, hear), ("agent", "Next", ask),
                    (client, "StartModel", buffer, ask, model), (client, "Note", model, note, repair, *ids),
                    ("helper", "Start", buffer, ask, note, send)]
        premises.extend((when, *command) for when, command in zip(proof["timing"], commands, strict=True))
        if len(payload["destination"]) == 2:
            _, _, received, writer = payload["destination"][1][1]
            premises.append((proof["destination"], "Destination", received[2], received[3], received[6],
                             writer, received[5], *received[7][1]))
        return premises

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the buffered reply comparison")
    def test_mm2_requires_both_receipts_before_restoration(self):
        cases = []
        for config in claim_orders():
            during = self.scenario(config)
            facts = self.facts(during)
            cases.append((facts, ("DeliveredDuring", "buffer", "model", "new-note", "new-send")))
            cases.extend(broken_relay_evidence(facts))
            cases.append((self.facts(self.scenario(config, peer=False)), None))
            cases.append((self.facts(self.scenario(config, lose=True)), None))
            during["outage"]["restored"] = 107
            cases.append((self.facts(during), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_buffered_reply.mm2", cases)
        self.assertEqual(counts, dict(DeliveredDuring=6, withheld=6 * (sum(map(len, facts)) + 3)))
