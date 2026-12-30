"""Interrupt the second delivery. Reconstruct the first later Step without its receipt."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, helpers, model_buffered_reply as reply, model_clients,
               model_delivery_status as status, model_flat, model_following)
from .test_model_buffered_reply import ReplyScenario
from .test_model_claim import claim_orders
from .test_model_return import broken_relay_evidence
from .test_model_routes import A
from .test_query_start import fresh


class FollowingScenario(ReplyScenario):
    controller = model_following.Following(A, 2000)

    def interrupt_reply(self, config=(A, A, False), *, before=False, peer=True):
        payload, sent, log = self.start_reply(config, before_acceptance=before, peer=peer)
        targets = reply.recover(**payload)["targets"]
        self.assertEqual(targets, [[2, "second", "next-start"], [3, "next", "model"]])
        if peer:
            payload["outage"]["restored"] = 140
        offer = model_flat.pack(sent[2][1])
        send = ["Start", offer]
        unknown = ["Unknown", offer, "new-send"]
        # Neither a previous decision nor either old or new Start can move this job.
        for cmd in (["Unknown", offer, "send"], ["Unknown", payload["destination"][0][1][2], "new-send"]):
            self.refused(sent, "owner", cmd, 1102)
        held = self.advance(sent, payload, "owner", unknown, "new-hold", 1102, 110)
        self.assertEqual(held[2], ["Held", sent[2][1], "new-send", "new-hold"])
        self.refused(held, "owner", unknown, 1105)
        self.refused(held, "agent", ["Step"], 1105)
        self.refused(held, "helper", send, 1105)
        self.refused(held, "owner", ["Confirm", "new-hold", []], 1105)
        self.refused(held, "owner", ["Confirm", "new-hold", helpers.read(log)[:1]], 1105)
        self.observe_pair(held, payload, targets, 1103)
        return held, payload, log

    def advance(self, state, payload, role, cmd, writer, height, begin):
        after, result = self.submit(state, role, cmd, writer, height, "block-only")
        self.assertNotEqual(state, after)
        self.assertEqual(state[3:6], after[3:6])
        self.assertTrue(all("receipts" not in view for view in result["views"].values()))
        payload["reply"]["inclusions"][writer] = result
        block = result["views"]["observer"]["block"]
        payload["outage"]["observations"][writer] = [block, begin, begin + 5]
        return after

    def observe_pair(self, state, payload, targets, height):
        old, new = targets
        for key, read in (("original", self.lookup(state, old, writer="buffer", height=height)),
                          ("reply", self.read_status(state, height + 1, new))):
            payload[key].update({k: read[k] for k in ("read", "result", "target")})

    def confirm_reply(self, held, pending, log, decision="decision"):
        payload = deepcopy(pending)
        rows = helpers.read(log)[1:]
        self.assertEqual(len(rows), 1)
        cmd = ["Confirm", "new-hold", rows]
        self.refused(held, "helper", cmd, 1105)
        self.refused(held, "owner", ["Confirm", "hold", rows], 1105)
        done = self.advance(held, payload, "owner", cmd, decision, 1105, 120)
        self.assertEqual(model_flat.pack(done[0][3])[1],
                         [["Did", "send.0", ["OwnerConfirmed", rows[0], "new-hold", decision]],
                          *model_flat.pack(held[0][3])[1]])
        self.refused(done, "owner", cmd, 1108)
        self.refused(done, "helper", ["Start", rows[0][2]], 1108)
        self.observe_pair(done, payload, reply.recover(**pending)["targets"], 1106)
        return done, payload

    def follow(self, done, confirmed, winner="left"):
        payload = deepcopy(confirmed)
        asked = self.advance(done, payload, "agent", ["Step"], winner, 1108, 130)
        self.assertEqual(model_flat.pack(asked[0][4]), ["Model", ["Number", 11]])
        self.assertEqual(asked[0][3], done[0][3])
        self.assertEqual(asked[2], [])
        self.refused(asked, "agent", ["Step"], 1108)
        self.refused(asked, "helper", ["Start", payload["destination"][1][1][2]], 1111)
        self.observe_pair(asked, payload, reply.recover(**confirmed)["targets"], 1109)
        return asked, payload


class FollowingTests(FollowingScenario, unittest.TestCase):
    def test_interruption_on_either_side_of_the_new_acceptance(self):
        for config in claim_orders():
            with self.subTest(config=config):
                blocked, absent, first = self.interrupt_reply(config, before=True)
                held, pending, log = self.interrupt_reply(config)
                self.assertEqual(blocked, held)
                for key in ("original", "reply", "outage"):
                    self.assertEqual(absent[key], pending[key])
                for payload, outcome in ((absent, "Unknown"), (pending, "During")):
                    proof = fresh(payload, reply.__name__)
                    self.assertEqual(proof["phase"], ["Held", "new-send", "new-hold"])
                    self.assertEqual((proof["destination"], proof["following"]), (outcome, []))
                    self.assertFalse({"command", "relay", "offer"} & proof.keys())
                done, confirmed = self.confirm_reply(held, pending, log)
                self.assertEqual(fresh(confirmed, reply.__name__)["following"], [])
                asked, following = self.follow(done, confirmed)
                proof = fresh(following, reply.__name__)
                self.assertEqual(proof["phase"], ["OwnerConfirmed", "new-send", "new-hold", "decision"])
                self.assertEqual(proof["following"], ["Ask", *proof["phase"][1:], "left", 1108])
                self.assertEqual(proof["writers"][-3:], ["new-hold", "decision", "left"])
                self.assertEqual(proof["timing"], ["During"] * 12)
                self.assertEqual((proof["provider"], proof["destination"]), ("During", "During"))
                self.assertFalse({"command", "relay", "offer"} & proof.keys())
                # Both copies still have one model exchange for this input.
                # Neither the continued Ask nor the hold sent anything.
                self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200, 200])
                self.assertEqual((len(helpers.read(first)), len(helpers.read(log))), (1, 2))
                self.assertEqual(asked[4][3], held[4][3])

    def test_step_winner_with_identical_terms_and_verdict_blocks(self):
        held, pending, log = self.interrupt_reply()
        done, confirmed = self.confirm_reply(held, pending, log)
        for winner, rival in (("left", "right"), ("right", "left")):
            asked, payload = self.follow(done, confirmed, winner)
            same, ignored = self.submit(asked, "agent", ["Step"], rival, 1108, "block-only")
            self.assertEqual(same, asked)
            self.assertEqual(reply.recover(**payload)["following"][-2], winner)
            blocks = payload["reply"]["inclusions"]
            lost = blocks.pop(winner)["views"]["observer"]
            for key in ("block", "term_sha256", "signer"):
                self.assertEqual(ignored["views"]["observer"][key], lost[key])
            blocks[rival] = ignored
            clock = payload["outage"]["observations"]
            clock[rival] = clock.pop(winner)
            with self.assertRaisesRegex(ValueError, "attributed submissions"):
                reply.recover(**payload)

    def test_a_statement_alone_is_not_destination_evidence(self):
        held, pending, log = self.interrupt_reply()
        done, confirmed = self.confirm_reply(held, pending, log)
        _, payload = self.follow(done, confirmed)
        # An incorrect owner statement can carry the exact expected row
        # even when the helper stopped before the destination accepted.
        blocked, absent, first = self.interrupt_reply(before=True)
        statement = ["Accepted", self.run_id, model_flat.pack(blocked[2][1]), blocked[2][2]]
        claimed = self.advance(blocked, absent, "owner", ["Confirm", "new-hold", [statement]],
                               "decision", 1105, 120)
        self.assertEqual(claimed, done)
        waiting = self.advance(claimed, absent, "agent", ["Step"], "left", 1108, 130)
        self.observe_pair(waiting, absent, reply.recover(**payload)["targets"], 1109)
        self.assertEqual(len(helpers.read(first)), 1)
        self.assertEqual(absent["original"], payload["original"])
        self.assertEqual(absent["reply"], payload["reply"])
        proof = fresh(absent, reply.__name__)
        self.assertEqual(proof["destination"], "Unknown")
        self.assertEqual(proof["phase"][0], "OwnerConfirmed")
        self.assertEqual(proof["following"][-2], "left")
        later = deepcopy(payload)
        later["destination"][1][0] = 121
        with self.assertRaisesRegex(ValueError, "after Confirm"):
            reply.recover(**later)
        for restored, last in ((130, "After"), (135, "Uncertain"), (136, "During")):
            result = reply.recover(**dict(payload, outage=dict(payload["outage"], restored=restored)))
            self.assertEqual((result["timing"][-1], result["destination"]), (last, "During"))

    def test_following_step_cannot_reuse_an_earlier_writer(self):
        held, pending, log = self.interrupt_reply()
        done, confirmed = self.confirm_reply(held, pending, log)
        # A Step with otherwise matching observations cannot also be a
        # writer of the prior refusal, repair ticket or comparison.
        ticket, comparison = done[1][2][:2]
        for writer in ("start", "refusal", ticket, comparison, "continue", "turn-1109"):
            _, payload = self.follow(done, confirmed, writer)
            with self.subTest(writer=writer), self.assertRaisesRegex(ValueError, "repeated writer"):
                reply.recover(**payload)

    def test_crossed_and_incomplete_evidence(self):
        held, pending, log = self.interrupt_reply()
        done, confirmed = self.confirm_reply(held, pending, log)
        asked, payload = self.follow(done, confirmed)
        _, other = self.follow(*self.confirm_reply(held, pending, log, "other"))
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            reply.recover(**dict(payload, original=other["original"]))
        for i, value in enumerate(("Pause", "send", "hold", "owner", "continue", 1056)):
            bad = deepcopy(payload)
            for view in bad["original"]["result"]["views"].values():
                view["receipts"][0]["details"][1][1][2][i] = value
            with self.subTest(i=i), self.assertRaises(ValueError):
                reply.recover(**bad)
        for writer in ("new-hold", "decision", "left"):
            for field in ("term_sha256", "signer", "state"):
                bad = deepcopy(payload)
                for view in bad["reply"]["inclusions"][writer]["views"].values():
                    view[field] = "other"
                with self.assertRaises(ValueError):
                    reply.recover(**bad)
        unpinned = self.read_status(asked, 1110)
        with self.assertRaisesRegex(ValueError, "pin the interrupted"):
            reply.recover(**dict(payload, reply=dict(payload["reply"], target=[], result=unpinned["result"])))

    def test_displacement_and_later_steps(self):
        held, pending, log = self.interrupt_reply()
        displaced, _ = self.apply(held, "agent", ["Buffer", "new-hold", "query-send"], "second-buffer", 1105)
        old, new = reply.recover(**pending)["targets"]
        replaced = deepcopy(pending)
        self.observe_pair(displaced, replaced, [old, new], 1106)
        with self.assertRaisesRegex(ValueError, "displaced"):
            reply.recover(**replaced)
        done, confirmed = self.confirm_reply(held, pending, log)
        asked, payload = self.follow(done, confirmed)
        paused, _ = self.apply(asked, "helper", ["Answer", ["Number", 11], ["Rests"]], "pause2", 1111)
        rolled, _ = self.apply(paused, "owner", ["Rollback", held[1][1]], "rollback", 1112)
        self.assertNotEqual(rolled[1], held[1])
        self.observe_pair(rolled, payload, [old, new], 1113)
        self.assertEqual(reply.recover(**payload)["following"][-2], "left")
        self.assertEqual(status.recover(**self.read_status(rolled, 1115, old))["phase"][-1], "owner")
        self.refused(rolled, "helper", ["Start", payload["destination"][1][1][2]], 1116)

    def test_rendered_following_branch_has_one_reply(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        for text in ('out!([prior.nth(0), prior.nth(1), ["Ask", send, hold, decision, writer, height]])',
                     'trackBuffer!(prior, kind, writer, height, details, *out)',
                     'trackFollowing!(decisions.nth(1), kind, *actual.toString(), height, details, after, *progress)'):
            self.assertEqual(source.count(text), 1)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(text, "Nil"))

    @staticmethod
    def facts(payload):
        proof = reply.recover(**payload)
        _, (_, ask, model) = proof["targets"]
        note, send, hold, *later = proof["writers"][7:]
        buffer, client = proof["buffer"], proof["client"]
        times = proof["timing"]
        opening = "During" if times[:6] == ["During"] * 6 else "Outside"
        facts = [(opening, "Opening", buffer, ask),
                 ("Question", buffer, ask, client, model, note, send),
                 (times[6], client, "StartModel", ask, model),
                 (proof["provider"], "Provider", payload["provider"][0][1]["request_deploy_id"], model),
                 (times[7], client, "Note", model, note),
                 (times[8], "helper", "Start", note, send),
                 (times[9], "owner", "Unknown", send, hold)]
        if len(payload["destination"]) == 2:
            _, _, offer, writer = payload["destination"][1][1]
            facts.append((proof["destination"], "Received", offer[2], offer[3], offer[6], writer))
        if later:
            facts.extend([(times[10], "owner", "Confirm", hold, later[0]), ("Past", *proof["phase"][1:])])
        if proof["following"]:
            facts.extend([("Following", *proof["following"][1:-1]), (times[11], "agent", "Step", later[1])])
        return facts

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the continuation comparison")
    def test_mm2_credits_the_next_ask_only_with_both_effects_during_the_stop(self):
        cases = []
        for config in claim_orders():
            _, absent, _ = self.interrupt_reply(config, before=True)
            held, pending, log = self.interrupt_reply(config)
            done, confirmed = self.confirm_reply(held, pending, log)
            _, payload = self.follow(done, confirmed)
            slow = self.interrupt_reply(config, peer=False)
            _, restored = self.follow(*self.confirm_reply(*slow))
            self.assertEqual(payload["original"], restored["original"])
            self.assertEqual(payload["reply"], restored["reply"])
            self.assertEqual(fresh(restored, reply.__name__)["timing"], ["During"] * 3 + ["After"] * 9)
            facts = self.facts(payload)
            cases.append((facts, ("ContinuedDuring", "buffer", "model", "new-send", "left")))
            cases.extend(broken_relay_evidence(facts))
            for other in (absent, pending, confirmed, restored, dict(payload, destination=payload["destination"][:1]),
                          dict(payload, outage=dict(payload["outage"], restored=135))):
                cases.append((self.facts(other), None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_following.mm2", cases)
        self.assertEqual(counts, dict(ContinuedDuring=6, withheld=6 * (sum(map(len, facts)) + 6)))
