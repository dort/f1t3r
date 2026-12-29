"""Lose a model client after fake acceptance and before its AnswerModel settles."""
import base64
from copy import deepcopy
from itertools import permutations
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (activation_race, check_replies, gslt, helpers, model_clients, model_return,
               model_return_worker as worker, model_transcript_worker as winner)
from .test_model_transcript import A, B, TranscriptScenario
from .test_query_start import fresh

URI = "rho:id:" + "a" * 54
STEP, START, NOTE = "local-101", "model-101", "local-104"
PENDING, EXPIRED = "DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"


def broken_relay_evidence(facts):
    """Drop each premise in turn, then change each argument in isolation."""
    for i, fact in enumerate(facts):
        yield facts[:i] + facts[i + 1:], None
        for j in range(1, len(fact)):
            changed = (*fact[:j], "other", *fact[j + 1:])
            yield [*facts[:i], changed, *facts[i + 1:]], None


class Returns(TranscriptScenario, unittest.TestCase):
    controller = model_return

    def prepare(self, client, note, answer):
        # Stand-in for a verified original submission, never signed by the peer.
        term = gslt.Call(answer).term(self.run_id, URI)
        return encode(dict(signer=client, deploy=note, term=term)).decode()

    def observe(self, state, rows, height, *, step=STEP, start=START, read="return-read", prepared=None):
        before = deepcopy(state)
        kind, same, effect, details = self.issue(state, "runner", ["ModelReturn", step, start], read, height)
        self.assertEqual((kind, same, effect), ("ModelReturn", before, ["Quiet"]))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, run=self.run_id, read=read, step=step, start=start, uri=URI,
                    records=rows, prepared=prepared)

    def apply_copy(self, state, copy, answer, height):
        deploy = json.loads(copy)
        self.assertEqual(deploy["term"], gslt.Call(answer).term(self.run_id, URI))
        return self.issue(state, deploy["signer"], answer, deploy["deploy"], height)

    def call(self, asked, client, start, at, note, height):
        other = A if client == B else B
        with TemporaryDirectory() as provider, TemporaryDirectory() as peer:
            log = Path(provider) / "provider.jsonl"
            copy = Path(peer) / "saved"
            with TemporaryDirectory() as original:
                claimed, answer, rows, handler = self.dispatch(asked, client, start, at, log, original)
                prepared = self.prepare(client, note, answer)
                copy.write_text(prepared)
            self.assertFalse(Path(original).exists())
            # Same settled job and log. Only the second process has the original return.
            pending = self.observe(claimed, helpers.read(log), at + 2, step=answer[3], start=start)
            self.assertEqual(fresh(pending, worker.__name__), {"status": "Pending"})
            decision = fresh(dict(pending, prepared=copy.read_text(), submission={"ready": note}), worker.__name__)
            self.assertEqual(decision, {"status": "Pending", "relay": prepared})
            self.refused(claimed, other, answer, height)
            kind, noted, effect, details = self.apply_copy(claimed, decision["relay"], answer, height)
            self.assertEqual((kind, effect, details[-2:]), ("Note", ["Quiet"], [start, client]))
            self.assertEqual(noted[2][1][6], note)
            self.assertEqual(handler.served, 1)
            self.assertEqual(helpers.read(log), rows)
        return claimed, answer, noted, rows

    def test_lost_note_receipt_and_delayed_copy_through_rollback(self):
        states, answer, rows = self.replay()
        prepared = self.prepare(B, NOTE, answer)
        self.assertEqual(states[104][2][1][-1], ["Ids", ["A", "C"]])
        self.assertEqual(states[104][0][3][1][2], states[101][0][3][1])
        self.assertEqual(states[134][1][0], 3)
        for i in (104, 110, 114, 123, 134, 143, 178):
            state = states[i]
            seen = self.observe(state, rows, i * 10 + 1, prepared=prepared)
            self.assertEqual(fresh(seen, worker.__name__), {"status": "Applied", "writer": NOTE})
            self.assertEqual(self.apply_copy(state, prepared, answer, 2000), ("Ignored", state, ["Quiet"], []))
        for who in (A, B):
            pending = self.attempt(states["claim"], who, "check", 1038)
            with self.assertRaises(ValueError):
                next(winner.live_start(pending))

    def test_both_orders_of_original_and_relay_with_read_and_peer(self):
        states, answer, rows = self.replay()
        prepared = self.prepare(B, NOTE, answer)
        for order in permutations(("original", "relay", "read", "peer")):
            state, applied = states["claim"], 0
            for item in order:
                if item == "read":
                    seen = self.observe(state, rows, 1040, prepared=prepared)
                    expected = ({"status": "Applied", "writer": NOTE} if applied
                                else {"status": "Pending", "relay": prepared})
                    self.assertEqual(worker.recover(**seen, submission={"ready": NOTE}), expected)
                elif item == "peer":
                    self.refused(state, A, answer, 1040)
                else:
                    # Even if the transition runs twice, the second sees a spent claim.
                    kind, state, *_ = self.apply_copy(state, prepared, answer, 1040)
                    self.assertEqual(kind, "Ignored" if applied else "Note")
                    applied += kind == "Note"
            self.assertEqual((state, applied), (states[104], 1))

    def test_stale_pending_read_does_not_identify_which_submission_settled(self):
        states, answer, rows = self.replay()
        original = self.prepare(B, NOTE, answer)
        earlier = self.observe(states["claim"], rows, 1039, prepared=original)
        # Same client and Start, different Note ID. This is a separate
        # fixture submission by the winner, never manufactured by the peer.
        alternate = self.prepare(B, "other-note", answer)
        kind, noted, *_ = self.apply_copy(states["claim"], alternate, answer, 1040)
        self.assertEqual(kind, "Note")
        delayed = worker.recover(**earlier, submission={"ready": NOTE})["relay"]
        self.assertEqual(self.apply_copy(noted, delayed, answer, 1041), ("Ignored", noted, ["Quiet"], []))
        now = self.observe(noted, rows, 1042, prepared=original, read="later")
        self.assertEqual(worker.recover(**now), {"status": "Applied", "writer": "other-note"})

    def verdict(self, status, deploy=NOTE):
        # A carrier hash can survive in a status response. It supplies no receipt.
        node = Mock()
        node.deploy_finalization_status.return_value = SimpleNamespace(state=1, latestBlockHash=b"old")
        views = {name: activation_race.observe(node, deploy, {1: status}, None)
                 for name in activation_race.READERS}
        node.show_block.assert_not_called()
        node.get_data_at_deploy_id.assert_not_called()
        return dict(deploy=deploy, views=views)

    def test_expiry_cannot_reopen_start_or_create_a_return(self):
        # Fork the one recorded exchange immediately before Note. B made
        # both submissions before the interruption. Neither is a retry by A.
        with patch.object(helpers, "exchange", wraps=helpers.exchange) as requests:
            states, answer, rows = self.replay()
            state, original = deepcopy(states["claim"]), deepcopy(rows)
            saved = self.prepare(B, NOTE, answer)
            competing = self.prepare(B, "other-note", answer)
            before = self.observe(state, rows, 1039, prepared=saved)
            self.assertEqual(fresh(before, worker.__name__), {"status": "Pending"})
            for status in (PENDING, EXPIRED):
                verdict = self.verdict(status)
                later = self.observe(state, rows, 1040, prepared=saved, read="later-" + status)
                for view in (before, later):
                    result = fresh(dict(view, submission=verdict), worker.__name__)
                    self.assertEqual(result, dict(status="Pending", submission=dict(deploy=NOTE, state=status)))
                for actor in (A, B):
                    held = self.attempt(state, actor, "after", 1040)
                    with self.assertRaises(ValueError):
                        next(winner.live_start(held))
                    self.refused(state, actor, ["StartModel", *answer[1:5]], 1040)
            self.assertEqual(state, states["claim"])
            self.assertEqual(state[2][4], [B, START, 1035])
            kind, noted, effect, _ = self.apply_copy(state, competing, answer, 1041)
            self.assertEqual((kind, effect), ("Note", ["Quiet"]))
            self.assertEqual(noted[0], states[104][0])
            self.assertEqual(noted[2][1][6:], ["other-note", ["Ids", ["A", "C"]]])
            after = self.observe(noted, rows, 1042, prepared=saved, read="later")
            for status in (PENDING, EXPIRED):
                result = fresh(dict(after, submission=self.verdict(status)), worker.__name__)
                self.assertEqual(result, dict(status="Applied", writer="other-note",
                                              submission=dict(deploy=NOTE, state=status)))
            self.assertEqual((requests.call_count, rows), (1, original))

    def test_pending_view_can_predate_its_own_note_but_expired_cannot_have_written_it(self):
        states, answer, rows = self.replay()
        for index in (104, 110, 134, 178):
            view = self.observe(states[index], rows, index * 10 + 1, prepared=self.prepare(B, NOTE, answer))
            seen = worker.recover(**view, submission=self.verdict(PENDING))
            self.assertEqual(seen, dict(status="Applied", writer=NOTE, submission=dict(deploy=NOTE, state=PENDING)))
            with self.assertRaisesRegex(ValueError, "expired"):
                worker.recover(**view, submission=self.verdict(EXPIRED))

    def test_verdict_must_be_for_the_saved_copy_without_a_receipt(self):
        states, answer, rows = self.replay()
        for index in ("claim", 104):
            view = self.observe(states[index], rows, 1042, prepared=self.prepare(B, "other-note", answer))
            for bad in ({"ready": NOTE}, self.verdict(EXPIRED), self.verdict("unknown", "other-note"),
                        dict(self.verdict(EXPIRED, "other-note"), ready="other-note")):
                with self.assertRaises(ValueError):
                    worker.recover(**view, submission=bad)
            with self.assertRaisesRegex(ValueError, "without a prepared return"):
                worker.recover(**dict(view, prepared=None, submission=self.verdict(EXPIRED)))
            for node in activation_race.READERS:
                for change in (None, dict(deploy=NOTE), dict(state=PENDING), dict(receipts=[]), dict(block="old")):
                    bad = self.verdict(EXPIRED, "other-note")
                    if change is None:
                        del bad["views"][node]
                    else:
                        bad["views"][node].update(change)
                    with self.assertRaises(ValueError):
                        worker.recover(**view, submission=bad)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the return evidence")
    def test_mork_distinguishes_the_applied_writer_from_the_saved_submission(self):
        states, answer, rows = self.replay()
        saved = self.prepare(B, NOTE, answer)
        _, competing, *_ = self.apply_copy(states["claim"], self.prepare(B, "other-note", answer), answer, 1040)
        row, = rows
        request = json.loads(base64.b64decode(row["body"]))
        response = json.loads(base64.b64decode(row["response_body"]))
        client, start, _ = request["metadata"]["assignment"][2]
        exchange = ("Exchange", row["request_deploy_id"], start, client, response["id"])
        copy = ("Copy", answer[3], answer[5], B, "fixture." + answer[5], NOTE)
        cases = []
        for state in (states["claim"], states[104], states[134], competing):
            view = self.observe(state, rows, 1400, prepared=saved)
            record = view["receipt"]["details"][1]
            match record:
                case ["Pending", _, [[_, _, [who, ref, _]], _, ["AwaitAnswer", _, context]]]:
                    _, _, (_, _, ask), _ = context
                    memory = ("Awaiting", ask, ref, who)
                case ["Applied", _, [_, [_, _, [who, ref, _]], _, _, offer, _, _], _]:
                    memory = ("Noted", offer[3], ref, who, offer[6])
                case _:
                    self.fail("missing model claim")
            for status, submission in ((None, None), ("Ready", {"ready": NOTE}),
                                       (PENDING, self.verdict(PENDING)), (EXPIRED, self.verdict(EXPIRED))):
                facts = [memory, exchange, copy]
                if status:
                    facts.append(("Publication", NOTE, status))
                conflict = memory[0] == "Noted" and memory[-1] == NOTE and status == EXPIRED
                if conflict:
                    with self.assertRaisesRegex(ValueError, "expired"):
                        worker.recover(**view, submission=submission)
                else:
                    result = worker.recover(**view, submission=submission)
                    expected = None
                    if "relay" in result:
                        expected = ("Relay", json.loads(result["relay"])["deploy"])
                        cases.extend(broken_relay_evidence(facts))
                    elif result["status"] == "Applied":
                        expected = ("Applied", result["writer"])
                    cases.append(([("Check", "Memory"), *facts], expected))
                if memory[0] == "Noted":
                    cases.append(([("Check", "Verdict"), *facts], ("Conflict", NOTE) if conflict else None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_return.mm2", cases)
        self.assertEqual(counts, dict(Relay=1, Applied=10, Conflict=2, withheld=31))

    def test_exchange_returns_between_two_starts_of_the_same_step(self):
        states, answer, rows = self.replay()
        # Alternate history with the same step, model signer and call, but another Start.
        rival, other, _, log = self.call(states[101], B, "rival", 1035, "other", 1040)
        self.assertEqual(answer[:5], other[:5])
        left = self.observe(states["claim"], rows, 1039, prepared=self.prepare(B, NOTE, answer))
        right = self.observe(rival, log, 1039, start="rival", prepared=self.prepare(B, "other", other))
        for live, foreign in ((left, right), (right, left)):
            with self.assertRaisesRegex(ValueError, "different prepared"):
                worker.recover(**dict(live, prepared=foreign["prepared"]))
            with self.assertRaisesRegex(ValueError, "pending Start"):
                worker.recover(**dict(live, start=foreign["start"]))
            row, = live["records"]
            alternate, = foreign["records"]
            for bad in ([], [row, row], [alternate], [dict(row, body=alternate["body"])],
                        [dict(row, response_body=alternate["response_body"])], [dict(row, status=402)]):
                ready = {"ready": json.loads(live["prepared"])["deploy"]}
                self.assertEqual(worker.recover(**dict(live, records=bad), submission=ready), {"status": "Pending"})
        self.refused(states["claim"], B, other, 1040)
        self.refused(rival, B, answer, 1040)

    def test_displacement_by_a_second_repaired_note(self):
        states, answer, rows = self.replay()
        first = self.prepare(B, NOTE, answer)
        for mode in ("Augment", "Replace"):
            asked = self.new_question(self.publish(states[178], 1790), mode)
            pending, new, noted, log = self.call(asked, A, "again", 1830, "later", 1840)
            self.refused(pending, B, answer, 1839)
            old = self.observe(pending, rows, 1839, prepared=first)
            self.assertEqual(worker.recover(**old), {"status": "Applied", "writer": NOTE})
            self.assertEqual(worker.recover(**self.observe(noted, rows, 1841, prepared=first)), {"status": "Missing"})
            second = self.observe(noted, log, 1841, step=new[3], start="again", prepared=first)
            self.assertEqual(worker.recover(**second), {"status": "Applied", "writer": "later"})
            self.assertEqual(noted[2][1][-1], ["Ids", ["A", "D"] if mode == "Augment" else ["A", "C", "D"]])

    def test_wrong_writer_term_and_read(self):
        states, answer, rows = self.replay()
        prepared = self.prepare(B, NOTE, answer)
        view = self.observe(states["claim"], rows, 1039, prepared=prepared)
        for changes in (dict(signer=A), dict(deploy=START), dict(deploy=STEP), dict(deploy=view["read"]),
                        dict(deploy=""), dict(extra=True), dict(term=json.loads(prepared)["term"] + " ")):
            with self.assertRaises(ValueError):
                worker.recover(**dict(view, prepared=encode(dict(json.loads(prepared), **changes)).decode()))
        for changes in (dict(step="different"), dict(uri="rho:id:" + "b" * 54), dict(read="another"),
                        dict(run="1" * 32), dict(prepared=prepared + " "), dict(prepared="{}")):
            with self.assertRaises(ValueError):
                worker.recover(**dict(view, **changes))
        done = self.observe(states[104], rows, 1041)
        with self.assertRaisesRegex(ValueError, "applied Start"):
            worker.recover(**dict(done, start="different"))

    def test_empty_or_inconsistent_evidence_never_grants_a_relay(self):
        states, answer, rows = self.replay()
        broken = deepcopy(states["claim"])
        broken[3].clear()
        for state, kwargs in ((states[101], {}), (broken, {}), ([*states["claim"][:4], ["broken"]], {}),
                              (states["claim"], dict(step="wrong")),
                              (states[104], dict(start="wrong")), (states["claim"], dict(start="wrong"))):
            payload = self.observe(state, rows, 1041, prepared=self.prepare(B, NOTE, answer), **kwargs)
            self.assertEqual(worker.recover(**payload), {"status": "Missing"})
        for actor in model_clients.KEYS.keys() - {"runner"}:
            self.refused(states["claim"], actor, ["ModelReturn", STEP, START], 1039)

    def test_rendered_join_and_silent_paths(self):
        for priority in ("Either", A, B):
            source = model_return.install(self.run_id, model_clients.KEYS, preferred=priority)
            route = source.split('["ModelReturn", step, start]] =>')[1].split('["ModelTranscript", step]] =>')[0]
            self.assertEqual(route.count("<<- cell & @saved <<- archive"), 1)
            self.assertNotRegex(route, "cell!|archive!|govern!")
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for output in ('out!(["Applied", height, prior.nth(0), delivery])', 'out!(["Pending", height, attempt])'):
                with self.assertRaisesRegex(ValueError, "silent arm"):
                    check_replies.check(source.replace(output, "Nil"))
