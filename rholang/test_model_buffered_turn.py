"""A replacement reads the successful GSLT writers. Original receipts are withheld."""
from copy import deepcopy
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, helpers, model_buffered_turn as turn, model_clients, model_counted,
               model_delivery_status as status, model_flat)
from .test_model_claim import claim_orders
from .test_model_delivery_status import StatusScenario
from .test_model_return import URI, broken_relay_evidence
from .test_model_routes import A, Queue
from .test_query_start import fresh


class TurnScenario(StatusScenario):
    controller = turn.BufferedTurn(A, 2000)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.before = [*cls.before, []]

    def lookup(self, state, target, *, height=1100, writer=None):
        read = f"turn-{height}"
        command = ["BufferedTurn", target] + ([] if writer is None else [writer])
        same, result = self.submit(state, "runner", command, read, height)
        self.assertEqual(same, state)
        return dict(result=result, read=read, target=target, run=self.run_id, uri=URI, pinned=writer is not None)

    @staticmethod
    def opening(rows, label):
        return [
            ("agent", ["Buffer", "hold", label], "buffer"),
            ("owner", ["Confirm", "hold", rows], "owner"),
            ("agent", ["Step"], "continue"),
            ("helper", ["Answer", ["Number", 9], ["Rests"]], "pause"),
            ("agent", ["Resume", ["hold", "buffer", label]], "resume"),
            ("agent", ["Step"], "next"),
        ]


class TurnTests(TurnScenario, unittest.TestCase):
    def path(self, config=(), *, peer=True, label="query.1", check_prefixes=False):
        noted = self.offered(*config)
        answer = status.recover(**self.read_status(noted, 1036))
        target = [answer["position"], *answer["key"]]
        _, state, blocks, rows = self.interrupt(noted, "accepted")
        saved = ["hold", "buffer", label]
        steps = self.opening(rows, label)
        steps.append(("helper", ["Answer", ["Number", 10], ["Wants", "open_tasks"]], "local"))
        helper = Queue(self, model_flat.pack)
        helper.stopped = True
        alternate = Queue(self, model_flat.pack)
        clocks = {}
        # Both schedules can give the same heights and identical verdicts.
        # The helper returns between Step and Pause only in the first.
        interval = dict(stopped=10, restored=48 if not peer else 100, observations=clocks)
        original = status.DeliveryStatus(self.controller.client, self.controller.cutoff)
        states = []
        for i, (role, cmd, writer) in enumerate(steps):
            at = 1041 + i
            before = state
            term = model_counted.command_term(self.run_id, URI, cmd)
            if role == "helper":
                if helper.stopped:
                    self.assertEqual(helper.submit(state, role, cmd, writer, term, at, None), (state, None))
                if not peer:
                    helper.stopped = False
                route = alternate if peer else helper
                state, record = route.submit(state, role, cmd, writer, term, at, "block-only")
            else:
                state, record = self.submit(state, role, cmd, writer, at, "block-only")
            blocks[writer] = record
            clocks[writer] = [record["views"]["observer"]["block"], 20 + i * 10, 25 + i * 10]
            self.assertTrue(all("receipts" not in view for view in record["views"].values()))
            reference = original.transition(before[:-1], role, model_counted.convert(cmd, expand=True),
                                            writer, run=self.run_id, height=at, preferred=A)
            self.assertEqual((reference[0], reference[1]), (turn.PATH[i], state[:-1]))
            self.refused(state, role, cmd, at)
            states.append(state)
            if check_prefixes:
                proof = turn.recover(**self.lookup(state, target, height=at), buffer="buffer", inclusions=blocks)
                self.assertEqual(proof["saved"], saved)
                self.assertEqual([r[1] for r in proof["steps"]], [s[2] for s in steps[:i + 1]])
                self.assertEqual(proof["delivery"]["destination"], "Unknown")
                self.assertEqual(bool(proof["result"]), i == 6)
        self.assertEqual(helper.stopped, peer)
        self.assertEqual(len(alternate.accepted), 2 if peer else 0)
        self.assertEqual(len(helper.accepted), 0 if peer else 2)
        self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200])
        prompt = model_flat.pack(states[1][0][3])[1]
        self.assertEqual(model_flat.pack(state[0][3])[1], [
            ["Did", "open_tasks", answer["value"]], ["User", label], ["Rested"], *prompt])
        return states, dict(self.lookup(state, target), buffer="buffer", inclusions=blocks,
                            destination=rows, outage=interval)

    def test_identical_histories_with_and_without_a_live_helper_route(self):
        for config in claim_orders():
            with self.subTest(config=config):
                later, a = self.path(config, peer=False)
                during, b = self.path(config, check_prefixes=True)
                self.assertEqual(later, during)
                self.assertEqual(a["result"], b["result"])
                caught_up = fresh(a, turn.__name__)
                running = fresh(b, turn.__name__)
                self.assertEqual(caught_up.pop("timing"), ["During"] * 3 + ["After"] * 4)
                self.assertEqual(running.pop("timing"), ["During"] * 7)
                self.assertEqual(caught_up, running)
                self.assertEqual(running["result"], ["local-97", ["Ids", ["A", "C"]], []])
                self.assertEqual(running["delivery"]["destination"], "Accepted")
                self.assertFalse({"command", "offer", "relay"} & running.keys())

    def test_competing_resumes_leave_identical_history_and_different_writers(self):
        states, data = self.path()
        target = data["target"]
        resume = ["Resume", ["hold", "buffer", "query.1"]]
        for winner, other in (("left", "right"), ("right", "left")):
            state = states[3]
            blocks = dict(data["inclusions"])
            del blocks["resume"]
            state, blocks[winner] = self.submit(state, "agent", resume, winner, 1045, "block-only")
            same, lost = self.submit(state, "agent", resume, other, 1045, "block-only")
            self.assertEqual(same, state)
            self.assertEqual(state[:-1], states[4][:-1])
            self.assertEqual(self.read_status(state), self.read_status(states[4]))
            for role, cmd, writer, height in (
                    ("agent", ["Step"], "next", 1046),
                    ("helper", ["Answer", ["Number", 10], ["Wants", "open_tasks"]], "local", 1047)):
                state, blocks[writer] = self.submit(state, role, cmd, writer, height, "block-only")
            self.assertEqual(state[:-1], states[-1][:-1])
            recorded = self.lookup(state, target)
            proof = turn.recover(**recorded, buffer="buffer", inclusions=blocks)
            self.assertEqual(proof["steps"][4], ["Hear", winner, 1045])
            # Even the same term, signer and verdict block do not make
            # the other submission the writer of the successful Hear.
            blocks[other] = lost
            del blocks[winner]
            with self.assertRaises(ValueError):
                turn.recover(**recorded, buffer="buffer", inclusions=blocks)

    def test_one_resume_in_two_blocks_uses_only_the_verdict_block(self):
        _, data = self.path()
        resume = ["Resume", ["hold", "buffer", "query.1"]]
        entry = SimpleNamespace(sig="resume", deployer=model_clients.KEYS["agent"], errored=False,
                                systemDeployError="", term=model_counted.command_term(self.run_id, URI, resume))
        blocks = {name: SimpleNamespace(blockInfo=SimpleNamespace(blockHash=name), deploys=[entry])
                  for name in ("aa", "bb")}
        node = Mock()
        node.show_block.side_effect = blocks.__getitem__
        for verdict in blocks:
            node.deploy_finalization_status.return_value = SimpleNamespace(state=1, latestBlockHash=bytes.fromhex(verdict))
            node.show_block.reset_mock()
            view = activation_race.observe_inclusion(node, "resume", {1: "DEPLOY_STATE_FINALIZED"})
            node.show_block.assert_called_once_with(verdict)
            data["inclusions"]["resume"]["views"] = dict.fromkeys(activation_race.READERS, view)
            times = data["outage"]["observations"]["resume"]
            with self.assertRaisesRegex(ValueError, "unrelated"):
                turn.recover(**data)
            times[0] = verdict
            self.assertEqual(turn.recover(**data)["steps"][4], ["Hear", "resume", 1045])

    def test_pending_and_crossed_observations_do_not_establish_progress(self):
        _, payload = self.path()
        for key, value in (("buffer", "rival"), ("read", "other"), ("target", []),
                           ("destination", []), ("destination", payload["destination"] * 2)):
            with self.assertRaises(ValueError):
                turn.recover(**dict(payload, **{key: value}))
        for writer in payload["inclusions"]:
            short = dict(payload["inclusions"])
            del short[writer]
            with self.assertRaises(ValueError):
                turn.recover(**dict(payload, inclusions=short))
            for field in ("block", "state", "term_sha256", "signer"):
                wrong = deepcopy(payload)
                wrong["inclusions"][writer]["views"]["validator1"][field] = "wrong"
                with self.assertRaises(ValueError):
                    turn.recover(**wrong)
        for path, change in (((0, 0), "other"), ((0, 2), "query.2"), ((1, 0, 1), "rival"),
                             ((1, 1, 1), "different"), ((1, 3, 2), False), ((1, 4, 2), 1037),
                             ((1, 5, 0), "Pause"), ((1, 6, 2), 1101), ((1, 6, 1), "local-97"),
                             ((2, 1, 1), ["C", "A"]), ((2, 2), ["Ids", ["C"]])):
            wrong = deepcopy(payload)
            for view in wrong["result"]["views"].values():
                trail = view["receipts"][0]["details"][1][1]
                for key in path[:-1]:
                    trail = trail[key]
                trail[path[-1]] = change
            with self.subTest(path=path), self.assertRaises(ValueError):
                turn.recover(**wrong)

    def test_clock_boundaries_and_missing_independent_times(self):
        _, payload = self.path()
        interval = payload.pop("outage")
        self.assertNotIn("timing", turn.recover(**payload))
        for key, time, i in (("stopped", 20, 0), ("restored", 85, -1), ("restored", 82, -1)):
            proof = turn.recover(**payload, outage=dict(interval, **{key: time}))
            self.assertEqual(proof["timing"][i], "Uncertain")
        seen = interval["observations"]
        for wrong in (["wrong", 80, 85], [seen["local"][0], 85, 80], [seen["local"][0], 0, 30],
                      [seen["local"][0], True, 85], []):
            with self.assertRaises(ValueError):
                turn.recover(**payload, outage=dict(interval, observations=dict(seen, local=wrong)))
        del seen["local"]
        with self.assertRaises(ValueError):
            turn.recover(**payload, outage=interval)

    def test_diversion_missing_slot_and_no_destination(self):
        states, payload = self.path()
        target = payload["target"]
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.refused(states[2], role, ["BufferedTurn", target], 1090)

        def empty(state, key):
            for view in self.lookup(state, key)["result"]["views"].values():
                self.assertEqual(view["receipts"][0]["details"][1], [])

        empty(states[-1], [1, "ask", "start"])
        missing = deepcopy(states[-1])
        del missing[5][2]
        self.assertIsNone(self.issue(missing, "runner", ["BufferedTurn", target], "lost", 1100))
        self.assertEqual(self.issue(missing, "runner", ["Inspect"], "alive", 1101)[0], "Observed")
        # Another local query in place of Pause is legal. A later Pause
        # cannot retroactively fill the missing step of the expected path.
        diverted, reply = self.apply(states[2], "helper", ["Answer", ["Number", 9], ["Wants", "open_tasks"]],
                                     "intervening", 1050)
        self.assertEqual(reply["kind"], "Note")
        empty(self.pause(diverted, "extra", 1051), target)
        _, held, blocks, rows = self.interrupt(self.offered(), "before")
        saved, blocks["buffer"] = self.submit(held, "agent", ["Buffer", "hold", "query.1"], "buffer", 1041,
                                               "block-only")
        self.assertEqual(rows, [])
        self.refused(saved, "owner", ["Confirm", "hold", rows], 1042)
        self.refused(saved, "agent", ["Resume", ["hold", "buffer", "query.1"]], 1043)
        proof = turn.recover(**self.lookup(saved, target), buffer="buffer", inclusions=blocks)
        self.assertEqual((proof["delivery"]["phase"], proof["result"]), (["Held", "send", "hold"], []))

    def test_later_buffer_replaces_attribution_even_for_the_same_label(self):
        states, data = self.path(label="query.2")
        target = data["target"]
        rested = self.pause(states[-1], "end", 1051)
        rolled, reply = self.apply(rested, "owner", ["Rollback", rested[1][1]], "roll", 1053)
        self.assertEqual(reply["kind"], "Restored")
        self.assertEqual(self.lookup(rolled, target)["result"], data["result"])
        event = ["Event", model_flat.pack(rested[0][2][1]), rested[1][1], "query-send"]
        heard, _ = self.apply(rested, "agent", event, "again", 1053)
        asked, _ = self.apply(heard, "agent", ["Step"], "another-ask", 1054)
        claimed, _, answer = self.exchange(asked, A, "another-start", 1060, 200)
        later = self.lose_receipt(claimed, A, answer, "another-note", 1062)
        offer = model_flat.pack(later[2][1])
        self.assertEqual(offer[-1], data["destination"][0][2][-1])
        historical = turn.recover(**dict(data, **self.lookup(later, target)))
        self.assertEqual(historical["steps"], states[-1][-1][1])
        blocks = {}
        for i, (actor, cmd, writer) in enumerate((
                ("helper", ["Start", offer], "another-send"),
                ("owner", ["Unknown", offer, "another-send"], "another-hold"),
                ("agent", ["Buffer", "another-hold", "query.2"], "another-buffer")), 1064):
            later, blocks[writer] = self.submit(later, actor, cmd, writer, i, "block-only")
        old = self.lookup(later, target)
        with self.assertRaisesRegex(ValueError, "no buffered turn"):
            turn.recover(**dict(data, **old))
        pinned = self.lookup(later, target, writer="buffer")
        for view in pinned["result"]["views"].values():
            self.assertEqual(view["receipts"][0]["details"][1],
                             ["Displaced", target, "buffer", "another-buffer"])
        with self.assertRaisesRegex(ValueError, "buffer writer displaced"):
            turn.recover(**dict(data, **pinned))
        proof = turn.recover(**self.lookup(later, []), buffer="another-buffer", inclusions=blocks)
        self.assertEqual(proof["saved"], ["another-hold", "another-buffer", "query.2"])
        self.assertEqual(proof["result"], [])
        self.assertEqual(status.recover(**self.read_status(later, 1071, target))["phase"],
                         ["OwnerConfirmed", "send", "hold", "owner"])

    def test_writer_bound_lookup_distinguishes_empty_and_wrong_keys(self):
        states, data = self.path()
        target = data["target"]
        pinned = dict(data, **self.lookup(states[-1], target, writer="buffer"))
        self.assertEqual(turn.recover(**pinned), turn.recover(**data))
        for change in (dict(pinned=False), dict(buffer="other")):
            with self.assertRaisesRegex(ValueError, "signed term"):
                turn.recover(**dict(pinned, **change))
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.refused(states[-1], role, ["BufferedTurn", target, "buffer"], 1101)
        for state, key in ((self.before, target), (states[-1], [2, "other", "next-start"])):
            with self.assertRaisesRegex(ValueError, "no buffered turn"):
                turn.recover(**dict(data, **self.lookup(state, key, writer="buffer")))
        for message in (["Displaced", target, "buffer", "buffer"], ["Displaced", target, "other", "rival"],
                        ["Displaced", [], "buffer", "rival"]):
            for view in pinned["result"]["views"].values():
                view["receipts"][0]["details"][1] = message
            with self.assertRaises(ValueError) as raised:
                turn.recover(**pinned)
            self.assertNotIn("writer displaced", str(raised.exception))

    def test_joint_read_and_publication_of_the_trail(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        self.assertIn("@journal <<- cell & @index <<- archive", source)
        self.assertIn("cell!(after, chosen, waiting, [records, trail])", source)
        self.assertIn("decisions.nth(0).set(signal.nth(1)", source)
        self.assertEqual(source.count("trackBuffer!("), 1)
        for old in ('out!([details, [[kind, writer, height]], []])', 'out!([saved, rows ++ [[kind, writer, height]], details])',
                    'out!(["Displaced", target, expected, writer])',
                    'readDelivery!(facts, store, job, index, target, height, *found)'):
            self.assertIn(old, source)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(old, "Nil"))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the buffered turn comparison")
    def test_mm2_requires_each_timed_writer_and_the_original_destination(self):
        cases = []
        for config in claim_orders():
            for peer in (False, True):
                _, data = self.path(config, peer=peer)
                proof = turn.recover(**data)
                _, send, hold, owner = proof["delivery"]["phase"]
                _, buffer, label = proof["saved"]
                writers = [step[1] for step in proof["steps"]]
                _, _, ask, pause, resume, later, note = writers
                repair, (_, ids), _ = proof["result"]
                _, _, offer, accepted = data["destination"][0]
                premises = [("BufferedPath", hold, writers[0], label, *writers[1:]),
                            ("Original", send, hold, owner, repair, *ids),
                            ("Received", accepted, offer[5], *offer[7][1])]
                commands = [("agent", "Buffer", hold, buffer, label), ("owner", "Confirm", hold, owner, send),
                            ("agent", "Step", ask), ("helper", "Pause", ask, pause),
                            ("agent", "Resume", hold, buffer, label, resume), ("agent", "Next", later),
                            ("helper", "Note", later, note, repair, *ids)]
                premises.extend((when, *command) for when, command in zip(proof["timing"], commands, strict=True))
                if peer:
                    cases.append((premises, ("LocalNote", buffer, resume, note)))
                    cases.extend(broken_relay_evidence(premises))
                else:
                    cases.append((premises, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_buffered_turn.mm2", cases)
        # Per client history, ten omissions, 52 substitutions and one
        # otherwise identical path ending after restoration.
        self.assertEqual(counts, dict(LocalNote=6, withheld=6 * (10 + 52 + 1)))
