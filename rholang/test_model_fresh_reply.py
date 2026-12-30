"""The first fresh input after a confirmed buffered send. In-memory services only."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_buffered_reply, model_clients,
               model_flat, model_fresh_reply as reader, model_transcript_worker)
from .test_model_claim import claim_orders
from .test_model_following import FollowingScenario
from .test_model_return import broken_relay_evidence
from .test_model_routes import A
from .test_query_start import fresh


class FreshScenario(FollowingScenario):
    controller = reader.FreshReply(A, 2000)
    rest = ["Answer", ["Number", 11], ["Rests"]]

    def continued(self, config=(A, A, False), peer=True, decision="decision"):
        held, pending, log = self.interrupt_reply(config, peer=peer)
        asked, payload = self.follow(*self.confirm_reply(held, pending, log, decision))
        self.assertEqual(asked[-1][-1], ["Ask", "new-send", "new-hold", decision, "left", 1108])
        return asked, payload, log

    def issue_fresh(self, payload, state, actor, cmd, writer, height, *, verdict=False):
        after, won, evidence = self.routed(state, actor, cmd, writer, height, verdict=verdict)
        blocks = payload["latest"]["inclusions"]
        begin = 140 + 10 * len(blocks)
        payload["outage"]["observations"][writer] = [evidence["views"]["observer"]["block"], begin, begin + 5]
        blocks[writer] = evidence
        return after, won

    def fresh_question(self, config, peer=True, pause="rest", decision="decision"):
        asked, payload, log = self.continued(config, peer, decision)
        self.assertEqual(model_buffered_reply.recover(**payload)["targets"],
                         [payload[k]["target"] for k in ("original", "reply")])
        if peer:
            payload["outage"]["restored"] = 200
        payload["latest"] = dict(inclusions={})
        event = ["Event", ["Number", 12], asked[1][1], "query-send"]
        self.refused(asked, "agent", event, 1111)
        rested, _ = self.issue_fresh(payload, asked, "helper", self.rest, pause, 1112)
        self.assertEqual(rested[-1][-1][-1], ["Pause", pause, 1112])
        heard, _ = self.issue_fresh(payload, rested, "agent", event, "fresh", 1113)
        waiting, _ = self.issue_fresh(payload, heard, "agent", ["Step"], "question", 1114)
        self.assertEqual(waiting[2][1], ["Question", "fresh", "question"])
        self.assertEqual(waiting[1], asked[1])
        self.assertEqual(waiting[5], asked[5])
        return waiting, payload, log


class FreshTests(FreshScenario, unittest.TestCase):
    def run_fresh(self, config=(A, A, False), *, peer=True, lost=False, pause="rest", decision="decision"):
        waiting, payload, log = self.fresh_question(config, peer, pause, decision)
        targets = [payload[k]["target"] for k in ("original", "reply")]
        client = config[1]
        live = model_flat.live_start(self.client_read(waiting, client, "before-fresh", 1120))
        claimed, won = self.issue_fresh(payload, waiting, client, next(live), "claim", 1121, verdict=True)
        current = self.client_read(claimed, client, "confirm-fresh", 1122)
        request = live.send(("claim", won, current))
        with self.assertRaises(StopIteration):
            next(live)
        code, body = helpers.exchange_bytes(self.handler, self.log, **request,
                                             response_body=model_transcript_worker.response("claim"))
        answer = model_flat.answer(receipt=current["receipt"], run=self.run_id, read=current["read"],
                                   client=client, status=code, data=body)
        offered, _ = self.issue_fresh(payload, claimed, client, answer, "answer", 1123)
        offer = model_flat.pack(offered[2][1])
        self.assertEqual(offer, ["send.0", "fixture", "fresh", "question", ["Number", 12],
                                 waiting[1][1], "answer", ["Ids", ["A", "C"]]])
        sent, verdict = self.issue_fresh(payload, offered, "helper", ["Start", offer], "sent", 1124, verdict=not lost)
        if verdict is not None:
            self.assertEqual((verdict["kind"], verdict["details"]), ("Started", ["sent"]))
            helpers.append(log, ["Accepted", self.run_id, offer, "sent"])
        self.assertEqual(self.primary.stopped, peer)
        self.assertEqual((self.alternate if peer else self.primary).accepted,
                         [("helper", w) for w in ("pause", "new-send", pause, "sent")])
        self.assertEqual((self.primary if peer else self.alternate).accepted, [])
        self.assertEqual(sent[4][3], ["fresh", 1, 2, ["question", "claim"], []])
        self.assertEqual(sent[5][3], waiting[5][3])
        self.assertEqual(sent[5][2], waiting[5][2])
        self.observe_pair(sent, payload, targets, 1125)
        latest = self.read_status(sent, 1127, [4, "question", "claim"])
        payload["latest"].update({k: latest[k] for k in ("read", "target", "result")})
        records, rows = helpers.read(self.log), helpers.read(log)
        self.assertEqual([r["status"] for r in records], [402, 200, 200, 200])
        self.assertEqual([r["request_deploy_id"] for r in records[2:]], ["next", "question"])
        self.assertEqual(len(rows), 2 if lost else 3)
        payload["provider"] = [[88, records[2]], [178, records[3]]]
        payload["destination"] = [[at, row] for at, row in zip((5, 107, 197), rows)]
        return payload

    def test_fresh_input_during_loss_or_after_restoration(self):
        for config in claim_orders():
            early, late = self.run_fresh(config), self.run_fresh(config, peer=False)
            for key in ("original", "reply", "latest", "destination"):
                self.assertEqual(early[key], late[key])
            for data, time in ((early, "During"), (late, "After")):
                proof = fresh(data, reader.__name__)
                self.assertEqual(proof["prior"]["targets"], [[2, "second", "next-start"], [3, "next", "model"]])
                self.assertEqual(proof["target"], [4, "question", "claim"])
                self.assertEqual(proof["writers"], ["rest", "fresh", "question", "claim", "answer", "sent"])
                self.assertEqual(proof["timing"], [time] * 6)
                self.assertEqual((proof["provider"], proof["destination"]), (time, time))
                self.assertEqual(proof["value"], proof["prior"]["value"])
                self.assertFalse({"command", "offer", "relay"} & proof.keys())

    def test_rendered_pause_has_one_reply(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        save = 'out!([prior.nth(0), prior.nth(1), prior.nth(2) ++ [["Pause", writer, height]]])'
        self.assertEqual(source.count(save), 1)
        with self.assertRaises(ValueError):
            check_replies.check(source.replace(save, "Nil"))

    def test_winning_pause_after_both_receipts_are_lost(self):
        asked, _, _ = self.continued()
        wins = []
        for first, second in (("rest", "rival"), ("rival", "rest")):
            rested, won = self.submit(asked, "helper", self.rest, first, 1112, "block-only")
            same, lost = self.submit(rested, "helper", self.rest, second, 1112, "block-only")
            self.assertEqual(same, rested)
            self.assertEqual(won["views"]["observer"]["block"], lost["views"]["observer"]["block"])
            for result in (won, lost):
                self.assertTrue(all("receipts" not in view for view in result["views"].values()))
            payload = self.run_fresh(pause=first)
            self.assertEqual(fresh(payload, reader.__name__)["pause"], ["Pause", first, 1112])
            self.assertEqual(payload["latest"]["inclusions"].pop(first), won)
            payload["latest"]["inclusions"][second] = lost
            clock = payload["outage"]["observations"]
            clock[second] = clock.pop(first)
            with self.assertRaisesRegex(ValueError, "attributed submissions"):
                reader.recover(**payload)
            wins.append(rested)
        self.assertEqual(wins[0][:-1], wins[1][:-1])
        self.assertNotEqual(wins[0][-1], wins[1][-1])

    def test_another_tool_call_then_pause_does_not_fill_the_slot(self):
        asked, _, _ = self.continued()
        task = ["Answer", ["Number", 11], ["Wants", "open_tasks"]]
        local, note = self.apply(asked, "helper", task, "local", 1111)
        self.assertEqual(note["kind"], "Note")
        waiting, _ = self.apply(local, "agent", ["Step"], "again", 1112)
        self.refused(waiting, "helper", self.rest, 1113)
        rested, pause = self.apply(waiting, "helper", ["Answer", ["Number", 12], ["Rests"]], "late-rest", 1114)
        self.assertEqual(pause["kind"], "Pause")
        self.assertEqual(rested[-1], asked[-1])
        rolled, _ = self.apply(rested, "owner", ["Rollback", rested[1][1]], "undo", 1115)
        self.assertNotEqual(rolled[1], rested[1])
        self.assertEqual(rolled[-1], asked[-1])

    def test_rollback_preserves_the_pause_but_changes_the_next_event_base(self):
        asked, payload, _ = self.continued()
        targets = model_buffered_reply.recover(**payload)["targets"]
        rested, _ = self.apply(asked, "helper", self.rest, "rest", 1112)
        rolled, result = self.apply(rested, "owner", ["Rollback", rested[1][1]], "undo", 1113)
        self.assertEqual((result["kind"], rolled[1][1]), ("Restored", "undo"))
        self.observe_pair(rolled, payload, targets, 1114)
        for view in payload["original"]["result"]["views"].values():
            trail = view["receipts"][0]["details"][1][1]
            self.assertEqual(trail[2], [*asked[-1][-1], ["Pause", "rest", 1112]])
        # The shorter reader must not silently truncate the longer record.
        with self.assertRaisesRegex(ValueError, "invalid following Ask"):
            model_buffered_reply.recover(**payload)
        self.refused(rolled, "agent", ["Event", ["Number", 12], rested[1][1], "query-send"], 1116)
        heard, event = self.apply(rolled, "agent", ["Event", ["Number", 12], "undo", "query-send"],
                                  "after-rollback", 1116)
        self.assertEqual((event["kind"], heard[2]), ("Hear", ["Request", "after-rollback"]))

    def test_missing_delivery_prevents_credit_and_crossed_logs_fail(self):
        early, absent = self.run_fresh(), self.run_fresh(lost=True)
        for key in ("original", "reply", "latest", "outage"):
            self.assertEqual(early[key], absent[key])
        proof = fresh(absent, reader.__name__)
        self.assertEqual((proof["provider"], proof["destination"]), ("During", "Unknown"))
        for channel in ("provider", "destination"):
            for change in ("double", "swap", "substitute", "early"):
                payload = deepcopy(early)
                log = payload[channel]
                if change == "double":
                    log.append(log[-1])
                elif change == "swap":
                    log[-2][1], log[-1][1] = log[-1][1], log[-2][1]
                elif change == "substitute":
                    log[-1][1] = log[-2][1]
                else:
                    log[-1][0] -= 5
                with self.subTest(channel=channel, change=change), self.assertRaises(ValueError):
                    reader.recover(**payload)
        with self.assertRaises(ValueError):
            reader.recover(**dict(early, provider=early["provider"][:-1]))
        other = self.run_fresh(decision="elsewhere")
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            reader.recover(**dict(early, latest=other["latest"], provider=other["provider"]))

    def test_exact_targets_writers_and_observations_are_required(self):
        early = self.run_fresh()
        for key in ("original", "reply", "latest"):
            item = dict(early[key], target=[])
            with self.subTest(key=key), self.assertRaises(ValueError):
                reader.recover(**dict(early, **{key: item}))
        for at in (True, 1107, 1115, 1126):
            changed = deepcopy(early)
            for view in changed["original"]["result"]["views"].values():
                view["receipts"][0]["details"][1][1][2][-1][-1] = at
            with self.subTest(at=at), self.assertRaises(ValueError):
                reader.recover(**changed)
        for writer in early["latest"]["inclusions"]:
            for field in ("term_sha256", "signer", "block", "state"):
                changed = deepcopy(early)
                for view in changed["latest"]["inclusions"][writer]["views"].values():
                    view[field] = "other"
                with self.subTest(writer=writer, field=field), self.assertRaises(ValueError):
                    reader.recover(**changed)
        for writer in ("refusal", "local-84", "left"):
            changed = self.run_fresh(pause=writer)
            with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "repeated writer"):
                reader.recover(**changed)
        for cut, expected in ((140, "After"), (145, "Uncertain"), (146, "During")):
            proof = reader.recover(**dict(early, outage=dict(early["outage"], restored=cut)))
            self.assertEqual((proof["prior"]["timing"][-1], proof["timing"][0]), ("During", expected))

    @staticmethod
    def facts(data):
        proof = reader.recover(**data)
        prior = proof["prior"]
        _, old, first = prior["targets"][1]
        buffer, sent, follow = prior["buffer"], prior["phase"][1], prior["following"][-2]
        pause, event, ask, model, note, send = proof["writers"]
        client, times = proof["client"], proof["timing"]
        prefix = "During" if prior["timing"] == ["During"] * 12 else "Outside"
        facts = [(prefix, "Continued", buffer, old, first, sent, follow),
                 (prior["provider"], "Provider", data["provider"][0][1]["request_deploy_id"], first),
                 (prior["destination"], "Received", buffer, old, sent),
                 ("Link", old, first, sent, follow, proof["pause"][1], proof["event"], *proof["target"][1:]),
                 (times[0], "helper", "Pause", follow, pause),
                 (times[1], "agent", "Hear", event, "query-send"),
                 (times[2], "agent", "Step", event, ask),
                 ("Question", event, ask, client, model, note, send),
                 (times[3], client, "StartModel", ask, model),
                 (proof["provider"], "Provider", data["provider"][1][1]["request_deploy_id"], model),
                 (times[4], client, "Note", model, note),
                 (times[5], "helper", "Start", note, send)]
        if len(data["destination"]) == 3:
            _, _, offer, writer = data["destination"][-1][1]
            facts.append((proof["destination"], "Received", offer[2], offer[3], writer))
        return facts

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the fresh reply comparison")
    def test_mm2_counts_a_further_reply_only_during_the_outage(self):
        cases = []
        for config in claim_orders():
            early = self.run_fresh(config)
            facts = self.facts(early)
            cases.append((facts, ("FreshDuring", "buffer", "rest", "fresh", "claim", "sent")))
            cases.extend(broken_relay_evidence(facts))
            for other in (self.run_fresh(config, peer=False), self.run_fresh(config, lost=True)):
                cases.append((self.facts(other), None))
            for cutoff in (140, 145, 178, 197):
                shortened = dict(early, outage=dict(early["outage"], restored=cutoff))
                cases.append((self.facts(shortened), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_fresh_reply.mm2", cases)
        self.assertEqual(counts, dict(FreshDuring=6, withheld=6 * (sum(map(len, facts)) + 6)))
