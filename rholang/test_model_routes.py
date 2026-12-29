"""Lose either queue at the repaired Ask. All verdicts and HTTP traffic are local fixtures."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race as race, gslt, helpers, model_clients, model_clients_worker,
               model_routes, model_transcript, model_transcript_worker as worker)
from .test_model_return import NOTE, PENDING, STEP, URI, broken_relay_evidence
from .test_model_transcript import A, B, TranscriptScenario
from .test_pending_query import publish
from .test_query_start import CHECKOUT, fresh
from .test_task_package import control


class Queue:
    """One client's synthetic route. Admission, execution and delivery of a verdict are distinct."""

    def __init__(self, test, client):
        self.test, self.client = test, client
        self.directory = TemporaryDirectory()
        test.addCleanup(self.directory.cleanup)
        self.journal = Path(self.directory.name) / "submissions"
        self.accepted = []
        self.live = model_routes.live_start(test.run_id, URI, client)
        self.signal = next(self.live)

    def submit(self, state, writer, height, fault=None):
        term = gslt.Call(self.signal).term(self.test.run_id, URI)
        helpers.append(self.journal, dict(deploy=writer, term=term))
        if fault == "stopped":
            return state, None
        self.accepted.append(writer)
        if fault == "unbonded":
            return state, dict(deploy=writer)  # admission only

        kind, after, effect, details = self.test.issue(state, self.client, self.signal, writer, height)
        receipt = dict(kind=kind, run=self.test.run_id, effect=effect, details=details)
        if kind != "QueryAttempt":
            receipt["state"] = after[:3]
        if fault == "lost":
            return after, None

        # A first carrier can have a plausible winning receipt even when
        # that execution will be discarded. It must never be consulted.
        block = height.to_bytes(32, "big")
        node = Mock()
        node.deploy_finalization_status.return_value = SimpleNamespace(state=1, latestBlockHash=block)
        item = SimpleNamespace(sig=writer, deployer=model_clients.KEYS[self.client], term=term,
                               errored=False, systemDeployError="")
        node.show_block.return_value = SimpleNamespace(blockInfo=SimpleNamespace(blockHash=block.hex()),
                                                       deploys=[item])
        node.get_data_at_deploy_id.return_value = SimpleNamespace(par=[receipt])
        status = PENDING if fault == "carrier" else "DEPLOY_STATE_FINALIZED"
        views = {name: race.observe(node, writer, {1: status}, deepcopy) for name in race.READERS}
        if fault == "carrier":
            self.test.assertEqual(kind, "ModelStarted")
            node.show_block.assert_not_called()
            node.get_data_at_deploy_id.assert_not_called()
            after = state
        return after, dict(deploy=writer, views=views)

    def receive(self, result):
        own = helpers.read(self.journal)[-1]["deploy"]
        self.signal = self.live.send((own, result))
        return self.signal

    def stop(self):
        self.live.close()
        self.directory.cleanup()
        self.test.assertFalse(self.journal.parent.exists())


class Routes(TranscriptScenario, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_id, state, _, actors, rows = control()
        state = [*publish(cls.run_id, state), []]
        for i, row in enumerate(rows[95:99], 96):
            kind, state, effect, _ = model_transcript.transition(
                state, actors[row["signer"]], row["signal"], row["deploy"],
                run=cls.run_id, preferred=A, height=i * 10)
            if kind != row["receipt"]["kind"] or effect != ["Quiet"]:
                raise AssertionError(i)
        cls.before = state
        cls.event = rows[99]["signal"]
        cls.context = rows[100]["receipt"]["effect"][2]

    def ask(self):
        kind, state, *_ = self.issue(self.before, "agent", self.event, "local-100", 1000)
        self.assertEqual(kind, "Hear")
        kind, asked, effect, _ = self.issue(state, "agent", ["Step"], STEP, 1010)
        self.assertEqual((kind, effect), ("Ask", ["Quiet"]))
        return asked

    def setUp(self):
        self.asked = self.ask()

    def provider(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.log = Path(directory.name) / "provider"
        self.log.touch()
        self.handler = helpers.provider_handler(CHECKOUT)

    def propose(self, state, client, height):
        self.assertEqual(state[2], ["ModelJob", ["Question", "local-100", STEP], A, 1014, []])
        queue = Queue(self, client)
        same, read = queue.submit(state, client + "-before", height)
        self.assertEqual(same, state)
        self.assertEqual(queue.receive(read)[0], "StartModel")
        return queue

    def check_stopped(self, queue, result, reason):
        with self.assertRaisesRegex(ValueError, reason):
            queue.receive(result)
        with self.assertRaises(StopIteration):
            next(queue.live)
        queue.stop()

    def finish(self, queue, claimed, verdict, height):
        """Count the independent acceptance and recover the transcript after client loss."""
        self.assertEqual(queue.receive(verdict), ["QueryAttempt"])
        same, read = queue.submit(claimed, "after", height)
        self.assertEqual(same, claimed)
        request = queue.receive(read)
        with self.assertRaises(StopIteration):
            next(queue.live)
        client, start, at = claimed[2][4]
        self.assertEqual((client, request["request_id"]), (queue.client, STEP))
        helpers.append(queue.journal, dict(intent=STEP, start=start))
        helpers.exchange(self.handler, self.log, **request, response_body=worker.response(start))
        rows = helpers.read(self.log)
        self.assertEqual((self.handler.served, len(rows)), (1, 1))
        peek, = read["views"]["observer"]["receipts"]
        answer = worker.answer(peek, self.run_id, "after", rows, client)
        kind, noted, _, details = self.issue(claimed, client, answer, NOTE, height + 1)
        self.assertEqual((kind, details[-2:]), ("Note", [start, client]))
        queue.stop()
        proof = fresh(self.read(noted, STEP, height + 2, helpers.read(self.log)), worker.__name__)
        self.assertEqual(proof["assignment"], [A, 1014, [client, start, at]])
        self.assertEqual(proof["context"], self.context)
        self.assertEqual(proof["offer"][6:], [NOTE, ["Ids", ["A", "C"]]])
        self.refused(noted, client, answer, height + 3)
        self.assertEqual(helpers.read(self.log), rows)

    def test_one_client_absent_before_the_input(self):
        for first, peer in permutations((A, B)):
            with self.subTest(absent=first):
                self.provider()
                Queue(self, first).stop()
                asked = self.ask()
                # The preferred client can still start before H. B waits until H + 1.
                height = 1011 if peer == A else 1015
                survivor = self.propose(asked, peer, height)
                claimed, verdict = survivor.submit(asked, "winner", height + 1)
                self.finish(survivor, claimed, verdict, height + 2)

    def test_loss_before_commit_leaves_an_open_job_even_after_a_carrier(self):
        for first, peer in permutations((A, B)):
            for fault in ("stopped", "unbonded", "carrier"):
                with self.subTest(first=first, fault=fault):
                    self.provider()
                    queue = self.propose(self.asked, first, 1015)
                    delayed = queue.signal
                    state, result = queue.submit(self.asked, "delayed", 1016, fault)
                    accepted = [first + "-before"] if fault == "stopped" else [first + "-before", "delayed"]
                    self.assertEqual(queue.accepted, accepted)
                    self.assertEqual(state, self.asked)
                    self.check_stopped(queue, result, PENDING if fault == "carrier" else "missing")
                    self.assertEqual(helpers.read(self.log), [])
                    other = self.propose(state, peer, 1020)
                    claimed, verdict = other.submit(state, "winner", 1021)
                    self.assertEqual(claimed[2][4], [peer, "winner", 1021])
                    if fault != "stopped":
                        self.assertEqual(self.issue(claimed, first, delayed, "delayed", 1022),
                                         ("Ignored", claimed, ["Quiet"], []))
                    self.finish(other, claimed, verdict, 1023)

    def test_loss_after_commit_leaves_zero_acceptances_and_no_second_start(self):
        for first, peer in permutations((A, B)):
            for lost in ("start", "read"):
                with self.subTest(first=first, lost=lost):
                    self.provider()
                    queue = self.propose(self.asked, first, 1015)
                    command = queue.signal
                    state, verdict = queue.submit(self.asked, "winner", 1016, "lost" if lost == "start" else None)
                    if lost == "read":
                        self.assertEqual(queue.receive(verdict), ["QueryAttempt"])
                        state, verdict = queue.submit(state, "after", 1017, "lost")
                    self.check_stopped(queue, verdict, "missing")
                    for who in (peer, first):
                        replacement = Queue(self, who)
                        same, read = replacement.submit(state, "new", 1020)
                        self.assertEqual(same, state)
                        self.check_stopped(replacement, read, "eligible")
                        view = fresh(self.attempt(state, who, "recover", 1021), model_clients_worker.__name__)
                        self.assertEqual((view["claim"], view["command"]), ([first, "winner", 1016], []))
                        self.refused(state, who, command, 1022)
                    self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))

    def test_two_live_proposals_only_the_settled_winner_can_finish(self):
        for winner, loser in permutations((A, B)):
            self.provider()
            left = self.propose(self.asked, winner, 1015)
            right = self.propose(self.asked, loser, 1016)
            self.assertEqual(left.signal, right.signal)
            claim, verdict = left.submit(self.asked, "won", 1017)
            same, refusal = right.submit(claim, "lost", 1018)
            self.assertEqual(same, claim)
            self.check_stopped(right, refusal, "did not win")
            self.finish(left, claim, verdict, 1019)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the route evidence")
    def test_mm2_joins_the_live_proposal_to_the_actual_verdict_and_fresh_claim(self):
        cases = []
        for client in (A, B):
            queue = self.propose(self.asked, client, 1015)
            _, _, _, step, _ = queue.signal
            state, verdict = queue.submit(self.asked, client + "-start", 1016)
            own = helpers.read(queue.journal)[-1]["deploy"]
            live = ("Live", client, step, own)
            queued = ("Queued", client, step, queue.accepted[-1])
            self.assertEqual(queue.receive(verdict), ["QueryAttempt"])
            receipt, = verdict["views"]["observer"]["receipts"]
            writer, _, _, ask, _, who, at = receipt["details"]
            settled = ("Settled", who, ask, writer, str(at))
            _, result = queue.submit(state, client + "-after", 1017)
            request = queue.receive(result)
            read, = result["views"]["observer"]["receipts"]
            _, _, ((_, _, (signer, ref, height)), _, (_, _, context)) = read["details"]
            claim = ("Claim", signer, context[2][2], ref, str(height))
            # A queue or even a speculative winning receipt cannot replace
            # any of the three independent pieces of evidence.
            tentative = [queued, ("Carrier", *settled[1:])]
            required = [live, settled, claim]
            cases.append(([live], None))
            cases.append(([live, queued], None))
            cases.append(([live, *tentative], None))
            cases.append(([*tentative, *required], ("Dispatch", request["payload"]["metadata"]["start"])))
            cases.extend(([*tentative, *broken], None) for broken, _ in broken_relay_evidence(required))
            queue.stop()
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_routes.mm2", cases)
        self.assertEqual(counts, dict(Dispatch=2, withheld=34))

    def test_the_wrong_submission_or_an_incomplete_verdict_never_releases_a_request(self):
        self.provider()
        faults = {"deploy": "unrelated", "signer": "signed term", "term_sha256": "signed term",
                  "missing": "all three validators", "pending": PENDING,
                  "empty": "all four reads empty", "block": "block reused"}
        for signal in ("StartModel", "QueryAttempt"):
            for change, reason in faults.items():
                with self.subTest(signal=signal, change=change):
                    queue = self.propose(self.asked, B, 1015)
                    state, result = queue.submit(self.asked, "winner", 1016)
                    if signal == "QueryAttempt":
                        queue.receive(result)
                        _, result = queue.submit(state, "after", 1017)
                    views = result["views"]
                    if change == "deploy":
                        result["deploy"] = "other"
                        for view in views.values():
                            view["deploy"] = "other"
                    elif change == "missing":
                        del views["validator2"]
                    elif change == "pending":
                        views["validator2"]["state"] = PENDING
                    else:
                        for view in views.values():
                            if change == "empty":
                                view["receipts"] = []
                            elif change == "block":
                                view["block"] = (1015).to_bytes(32, "big").hex()
                            else:
                                view[change] = "other"
                    self.check_stopped(queue, result, reason)
        self.assertEqual(helpers.read(self.log), [])
