"""A pending rival, an independently confirmed winner and one read across Note."""
import base64
from contextlib import ExitStack
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, flat_batch, helpers, model_claim, model_clients,
               model_counted, model_flat, model_refusal, model_transcript_worker, model_window)
from .test_activation_race import RUN
from .test_model_debits import DebitScenario
from .test_model_return import NOTE, PENDING, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh


def claim_orders():
    for first, second in product((A, B), repeat=2):
        yield first, second, False
        if first != second:
            yield first, second, True


class Client:
    """A live session with a private journal and one simulated queue."""

    def __init__(self, test, files, asked, role, height):
        self.test, self.role = test, role
        self.queue = Queue(test, model_flat.pack)
        root = Path(files.enter_context(TemporaryDirectory()))
        test.assertEqual(list(root.iterdir()), [])
        self.journal = root / "journal"
        self.live = model_flat.live_start(self.read(asked, "before-" + role, height))
        files.callback(self.live.close)
        signal = next(self.live)
        helpers.append(self.journal, dict(writer="start-" + role, signal=signal,
                                          term=model_counted.command_term(RUN, URI, signal)))
        self.saved, = helpers.read(self.journal)

    def read(self, state, writer, height):
        signal = ["QueryAttempt"]
        term = model_counted.command_term(RUN, URI, signal)
        same, result = self.queue.submit(state, self.role, signal, writer, term, height, None)
        self.test.assertEqual(same, state)
        receipt = activation_race.agreed(result, model_clients.KEYS[self.role], term, RUN)
        return dict(receipt=receipt, read=writer, run=RUN, client=self.role, records=[])

    def submit(self, state, height, fault=None):
        return self.queue.submit(state, self.role, self.saved["signal"], self.saved["writer"],
                                 self.saved["term"], height, fault)

    def verdict(self, result):
        self.test.assertEqual(result["deploy"], self.saved["writer"])
        return activation_race.agreed(result, model_clients.KEYS[self.role], self.saved["term"], RUN)

    def request(self, state, result, height):
        won = self.verdict(result)
        if won["kind"] != "ModelStarted":
            raise ValueError("Start did not win")
        after = self.read(state, "confirm", height)
        request = self.live.send((self.saved["writer"], won, after))
        with self.test.assertRaises(StopIteration):
            next(self.live)
        helpers.append(self.journal, dict(intent=STEP, start=self.saved["writer"]))
        return request, after["receipt"]


class ClaimScenario(DebitScenario):
    controller = model_claim.Claims(A, 2000)
    client = model_flat
    run_id = RUN

    @classmethod
    def setUpClass(cls):
        cls.before = model_window.repaired(RUN)

    def apply(self, state, role, signal, writer, height):
        after, reply = super().apply(state, role, signal, writer, height)
        return after, flat_batch.encode(reply, counters=False)

    def question(self, height):
        event = ["Event", model_counted.convert(self.before[0][2][1]), self.before[1][1], "query-send"]
        heard, _ = self.apply(self.before, "agent", event, "input", height - 1)
        asked, reply = self.apply(heard, "agent", ["Step"], STEP, height)
        self.assertEqual((reply["kind"], asked[2][3]), ("Ask", height + model_clients.WINDOW))
        return asked

    def observe(self, state, at, step=STEP):
        read = f"read-{step}-{at}"
        same, receipt = self.apply(state, "runner", ["ModelClaim", step], read, at)
        self.assertEqual(same, state)
        self.assertEqual(receipt["kind"], "ModelClaim")
        return dict(receipt=receipt, read=read, run=RUN, step=step)

    def resume(self, first, *, retire=False):
        self.provider()
        self.controller = type(self.controller)(first, 1019 if retire else 2000)
        claimed, _, report = self.exchange(self.question(1010), first, "start", 1016, 402)
        stopped = self.lose_receipt(claimed, first, report, "refusal", 1018)
        wake = ["ResumeModel", "input", STEP, "start", "refusal"]
        asked, _ = self.apply(stopped, "agent", wake, "second", 1018 + model_refusal.DELAY)
        return asked


class ClaimRace(ClaimScenario, unittest.TestCase):
    def race(self, pair, height, stop, early):
        """Lose the rival's first carrier. The two clients share no journal or completion barrier."""
        self.provider()
        winner, rival = pair
        asked = self.question(height)
        at = asked[2][3] + 3
        with ExitStack() as files:
            clients = {role: Client(self, files, asked, role, at - 2 + i) for i, role in enumerate((A, B))}
            left, right = clients[winner], clients[rival]
            winning = left.saved
            self.assertEqual(winning["term"], right.saved["term"])
            same, pending = right.submit(asked, at, "carrier")
            self.assertEqual(same, asked)
            with self.assertRaisesRegex(ValueError, PENDING):
                right.request(same, pending, at + 1)
            claimed, verdict = left.submit(asked, at, "block-only" if stop == "verdict" else None)
            self.assertEqual(claimed[2][4], [winner, winning["writer"], at])
            if stop == "verdict":
                with self.assertRaisesRegex(ValueError, "missing receipt"):
                    left.request(claimed, verdict, at + 1)
            else:
                request, reply = left.request(claimed, verdict, at + 1)
                body = model_transcript_worker.response(winning["writer"])
                if stop == "accepted":
                    with patch.object(self.handler, "send_response", side_effect=ConnectionResetError), \
                            self.assertRaises(ConnectionResetError):
                        helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
                else:
                    status, data = helpers.exchange_bytes(self.handler, self.log, **request, response_body=body)
                    answer = model_flat.answer(receipt=reply, run=RUN, read="confirm", client=winner,
                                               status=status, data=data)

            # One pending carrier. Its later execution is not a new submission.
            before = self.observe(claimed, at + 2)
            final = claimed
            if stop == "finish" and not early:
                final = self.lose_receipt(claimed, winner, answer, NOTE, at + 4)
            same, retry = right.queue.carry(final, right.saved["writer"], at + 5)
            self.assertEqual(same, final)
            self.assertEqual(right.queue.accepted.count((rival, right.saved["writer"])), 1)
            with self.assertRaisesRegex(ValueError, "did not win"):
                right.request(final, retry, at + 6)
            ignored = right.verdict(retry)
            self.assertEqual(ignored["kind"], "Ignored")
            self.assertEqual(ignored["state"][2][0], "Offered" if stop == "finish" and not early else "ModelJob")
            if stop == "finish" and early:
                final = self.lose_receipt(claimed, winner, answer, NOTE, at + 6)

        self.assertFalse(any(c.journal.parent.exists() for c in clients.values()))
        for client in pair:
            restarted = self.client_read(final, client, "restart-" + client, at + 8)
            with self.assertRaises(ValueError):
                next(model_flat.live_start(restarted))
            self.refused(final, client, winning["signal"], at + 9)
        count = int(stop != "verdict")
        self.assertEqual((self.handler.served, len(helpers.read(self.log))), (count, count))
        self.assertEqual(final[4][3], ["input", 1, 2, [STEP, winning["writer"]], []])
        end = self.observe(final, at + 10)
        if stop == "finish":
            self.assertEqual(final[0][3][1], ["Add", ["Did", "open_tasks", ["Ids", ["A", "C"]]], asked[0][3][1]])
            history = self.history(final, [], "history", at + 11)
            checked = model_flat.recover(**history, records=helpers.read(self.log))
            self.assertEqual((checked["provider"], checked["note"], checked["delivery"]), (200, NOTE, []))
            self.assertEqual(checked["client_response"]["body"], data.hex())
        else:
            self.assertEqual(final, claimed)
            self.assertEqual(final[0], asked[0])
        return before, end, verdict, retry, pending, winning

    def test_one_or_no_exchange_and_a_late_retry_on_either_side_of_note(self):
        for pair, height in product(permutations((A, B)), (1010, 1015)):
            holds = []
            for stop, early in (("verdict", False), ("accepted", False), ("finish", True), ("finish", False)):
                with self.subTest(winner=pair[0], height=height, stop=stop, early=early):
                    before, end, won, lost, pending, command = self.race(pair, height, stop, early)
                    prior = fresh(before, model_claim.__name__)
                    proof = fresh(end, model_claim.__name__)
                    self.assertEqual(prior["status"], "Unreported")
                    self.assertEqual(prior["request_body"], proof["request_body"])
                    self.assertEqual((proof["key"], proof["client"], proof["spent"]),
                                     ([STEP, command["writer"]], pair[0], 1))
                    if stop != "verdict":
                        row, = helpers.read(self.log)
                        self.assertEqual(proof["request_body"], base64.b64decode(row["body"]).hex())
                    self.assertIsNone(proof["provider"])
                    self.assertFalse({"command", "offer", "relay"} & proof.keys())
                    if stop == "finish":
                        self.assertEqual((proof["note"], proof["value"]), (NOTE, ["Ids", ["A", "C"]]))
                    else:
                        holds.append((end, proof))
                    # Even a matching inclusion is evidence alone. Remove
                    # every Start receipt before checking the runner reply.
                    for view in won["views"].values():
                        view.pop("receipts", None)
                    self.assertEqual(model_claim.verify_start(end, URI, won), proof)
                    for other in (lost, pending, None):
                        with self.assertRaises(ValueError):
                            model_claim.verify_start(end, URI, other)
            self.assertEqual(*holds)

    def test_earlier_refusal_beside_a_new_claim_and_after_the_head_moves(self):
        first = self.question(1010)
        claimed, _, report = self.exchange(first, A, "start", 1016, 402)
        stopped = self.lose_receipt(claimed, A, report, "refusal", 1018)
        due = 1018 + model_refusal.DELAY
        wake = ["ResumeModel", "input", STEP, "start", "refusal"]
        second, _ = self.apply(stopped, "agent", wake, "second", due)
        stale = self.observe(second, due + 1)
        self.assertEqual(self.observe(second, due + 1, "second")["receipt"]["details"][1], [])
        claimed, _, answer = self.exchange(second, B, "other", due + 6, 200)
        old = fresh(self.observe(claimed, due + 8), model_claim.__name__)
        pending = self.observe(claimed, due + 9, "second")
        new = fresh(pending, model_claim.__name__)
        self.assertEqual(old.pop("successor"), new)
        self.assertEqual(fresh(stale, model_claim.__name__), old)
        self.assertEqual(self.observe(claimed, due + 9)["receipt"]["details"][1], pending["receipt"]["details"][1])
        self.assertEqual(self.observe(claimed, due + 9, "unknown")["receipt"]["details"][1], [])
        self.assertEqual((old["spent"], old["status"], old["writer"]), (1, "Refused", "refusal"))
        self.assertEqual((new["spent"], new["status"], new["prior"][1][0]), (2, "Unreported", old["key"]))
        final = self.lose_receipt(claimed, B, answer, NOTE, due + 10)
        self.assertEqual(self.observe(final, due + 12)["receipt"]["details"][1], [])
        completed = self.observe(final, due + 13, "second")
        saved = fresh(completed, model_claim.__name__)
        self.assertEqual(saved["request_body"], new["request_body"])
        self.assertEqual(saved["earlier"], [1, *old["key"]])
        earlier = self.history(final, saved["earlier"], "older", due + 14)
        self.assertEqual(model_flat.recover(**earlier), old)
        for payload in (pending, completed):
            writers = [*old["key"], *new["key"], "input", new["repair"], payload["read"]]
            if payload is completed:
                writers.append(saved["note"])
            for writer in writers:
                changed = deepcopy(payload)
                record = changed["receipt"]["details"][1][1][4]
                debit = record if payload is pending else record[3][1]
                for endpoint in debit[4][1:]:
                    endpoint[1] = writer
                with self.assertRaisesRegex(ValueError, "reused debit writer"):
                    model_claim.recover(**changed)
            changed = deepcopy(payload)
            _, observation, _ = changed["receipt"]["details"][1]
            debit = observation[4] if payload is pending else observation[4][3][1]
            for endpoint in debit[4][1:]:
                endpoint[1] = "unseen"
            with self.assertRaisesRegex(ValueError, "inconsistent first refusal"):
                model_claim.recover(**changed)
            changed["receipt"]["details"][1] = observation
            with self.assertRaisesRegex(ValueError, "missing first refusal"):
                model_claim.recover(**changed)

    def test_both_steps_identify_one_unreported_grant_even_if_the_holder_changes(self):
        for first, second, retire in claim_orders():
            observations = []
            for code, lost, outcome in ((None, True, "NoReply"), (200, True, "NoReply"),
                                         (402, False, "Refused"), (200, False, "Answered")):
                asked = self.resume(first, retire=retire)
                live, start, cmd = self.exchange(asked, second, "other", 1032, code, lost)
                payload = self.observe(live, 1034)
                observations.append(payload)
                previous = fresh(payload, model_claim.__name__)
                current = previous["successor"]
                self.assertEqual((previous["status"], previous["spent"], previous["client"], previous["recipe"]),
                                 ("Refused", 1, first, "Spaced1"))
                self.assertEqual((current["status"], current["spent"], current["client"], current["recipe"]),
                                 ("Unreported", 2, second, "Compact1"))
                self.assertEqual(current, model_claim.recover(**self.observe(live, 1034, "second")))
                self.assertEqual(current["key"], ["second", "other"])
                self.assertEqual(current["prior"][1], [previous["key"], "refusal", 1018])
                self.assertIsNone(current["provider"])
                self.assertFalse({"command", "offer", "relay"} & (previous.keys() | current.keys()))
                rows = helpers.read(self.log)
                self.assertEqual(len(rows), 1 + int(code is not None))
                for row, proof in zip(rows, (previous, current)[:len(rows)], strict=True):
                    self.assertEqual(base64.b64decode(row["body"]).hex(), proof["request_body"])
                for role in (A, B):
                    self.refused(live, role, start, 1035)
                recorded = self.lose_receipt(live, second, cmd, NOTE, 1036)
                self.assertEqual(self.observe(recorded, 1037)["receipt"]["details"][1], [])
                saved = self.observe(recorded, 1037, "second")
                proof = model_claim.recover(**saved)
                self.assertEqual((proof["status"], proof["spent"], proof["request_body"]),
                                 (outcome, 2, current["request_body"]))
                with self.assertRaisesRegex(ValueError, "wrong Step"):
                    model_claim.recover(**dict(saved, step=STEP))
            self.assertEqual(observations, observations[:1] * 4)

    def test_refusal_evidence_cannot_be_taken_from_another_question(self):
        session, _, live, _ = self.start(self.resume(A), B, "other", 1032)
        session.close()
        for path, value in (
            ((2, 1, 1), "other-base"), ((2, 1, 2, 1), ["Zero"]),
            ((2, 1, 2, 2, 1, 1), "other-repair"), ((2, 1, 2, 2, 2, 1), "other-input"),
            ((2, 1, 2, 2, 3), ["Nil"]), ((2, 2), "unseen"), ((3, 0), ["NoReply"]),
        ):
            altered = deepcopy(live)
            item = altered[5][1]
            for index in path[:-1]:
                item = item[index]
            item[path[-1]] = value
            for target in (STEP, "second"):
                self.assertEqual(self.observe(altered, 1034, target)["receipt"]["details"][1], [])
        for index, wrong in enumerate((["old", "older"], "other-step", [], ["Number", 0],
                                       "unseen", 1017, ["NoReply"], [])):
            altered = self.observe(live, 1034)
            altered["receipt"]["details"][1][2][index] = wrong
            with self.subTest(index=index), self.assertRaises(ValueError):
                model_claim.recover(**altered)

    def test_no_reply_is_a_recorded_hold_even_after_the_restart(self):
        reports = []
        for status in (None, 200):
            self.provider()
            question = self.question(1010)
            claimed, cmd, report = self.exchange(question, A, "winner", 1016, status, lost=True)
            final = self.lose_receipt(claimed, A, report, "report", 1018)
            payload = self.observe(final, 1100)
            proof = fresh(payload, model_claim.__name__)
            self.assertEqual((proof["status"], proof["key"], proof["provider"]), ("NoReply", [STEP, "winner"], None))
            self.assertNotIn("command", proof)
            self.assertEqual(len(helpers.read(self.log)), int(status == 200))
            self.refused(final, B, cmd, 1101)
            self.refused(final, "agent", ["ResumeModel", "input", STEP, "winner", "report"], 1102)
            reports.append(payload)
        self.assertEqual(*reports)

    def test_no_claim_or_wrong_authority_and_incomplete_reads(self):
        asked = self.question(1010)
        for client in (A, B, "agent", "owner"):
            self.refused(asked, client, ["ModelClaim", STEP], 1011)
        for target in (STEP, [], "missing"):
            with self.assertRaisesRegex(ValueError, "no claim"):
                model_claim.recover(**self.observe(asked, 1012, target))
        session, _, claimed, _ = self.start(asked, A, "start", 1016)
        session.close()
        for field in ("decision", "debit"):
            bad = deepcopy(claimed)
            if field == "decision":
                bad[3].clear()
            else:
                bad[4][3][3][1] = "other"
            self.assertEqual(self.observe(bad, 1017)["receipt"]["details"][1], [])

    def test_consistent_readers_cannot_substitute_a_block_or_a_debit(self):
        live, saved, won, _, _, _ = self.race((A, B), 1010, "finish", False)
        for payload in (live, saved):
            for field, value in (("state", PENDING), ("term_sha256", "other"), ("signer", model_clients.KEYS[B])):
                altered = deepcopy(won)
                for view in altered["views"].values():
                    view[field] = value
                with self.assertRaises(ValueError):
                    model_claim.verify_start(payload, URI, altered)
            for field in ("step", "read", "run"):
                with self.assertRaises(ValueError):
                    model_claim.recover(**dict(payload, **{field: "other"}))
            for index, wrong in enumerate(("other", True, 3, [STEP, "start-" + B], ["other"])):
                altered = deepcopy(payload)
                observation = altered["receipt"]["details"][1]
                debit = observation[4] if payload is live else observation[4][3][1]
                debit[index] = wrong
                with self.assertRaises(ValueError):
                    model_claim.recover(**altered)

    def test_finalized_lookup_binds_the_requested_step_before_interpreting_absence(self):
        live, _, answer = self.exchange(self.resume(A), B, "other", 1032, 200)
        done = self.lose_receipt(live, B, answer, NOTE, 1036)
        for state, step, at in ((live, STEP, 1034), (live, "second", 1035),
                                (done, "second", 1037), (done, STEP, 1038)):
            signal = ["ModelClaim", step]
            term = model_counted.command_term(RUN, URI, signal)
            read = f"read-{step}-{at}"
            same, result = Queue(self, model_flat.pack).submit(state, "runner", signal, read, term, at, None)
            self.assertEqual(same, state)
            payload = dict(result=result, run=RUN, uri=URI, read=read, step=step)
            if state is done and step == STEP:
                for view in result["views"].values():
                    self.assertEqual(view["receipts"][0]["details"], [read, []])
                with self.assertRaisesRegex(ValueError, "no claim established"):
                    model_claim.recover_finalized(**payload)
            else:
                expected = model_claim.recover(**self.observe(state, at, step))
                self.assertEqual(fresh(payload, model_claim.__name__), expected)

            other = STEP if step == "second" else "second"
            with self.assertRaisesRegex(ValueError, "signed term"):
                model_claim.recover_finalized(**dict(payload, step=other))
            with self.assertRaisesRegex(ValueError, "missing claim Step"):
                model_claim.recover_finalized(**dict(payload, step=[]))
            with self.assertRaisesRegex(ValueError, "unrelated claim"):
                model_claim.recover_finalized(**dict(payload, read="wrong"))

            receipt, = result["views"]["observer"]["receipts"]
            for view in result["views"].values():
                view["receipts"] = []
            with self.assertRaisesRegex(ValueError, f"{read} at finalized block .*private Notes"):
                model_claim.recover_finalized(**payload)
            for change, message in ((dict(receipts=[receipt]), "exactly one|disagrees"),
                                    (dict(state=PENDING), PENDING), (dict(block="other"), "disagrees"),
                                    (dict(signer=model_clients.KEYS[A]), "signed term")):
                partial = deepcopy(result)
                partial["views"]["validator1"].update(change)
                with self.assertRaisesRegex(ValueError, message):
                    model_claim.recover_finalized(**dict(payload, result=partial))
            del result["views"]["observer"]["receipts"]
            with self.assertRaisesRegex(ValueError, "missing receipt observations"):
                model_claim.recover_finalized(**payload)
        self.assertEqual(self.handler.served, 2)

    def test_rendered_read_has_a_single_joint_peek_and_no_write(self):
        source = self.controller.install(RUN, model_clients.KEYS, preferred=A)
        route = source.split('["ModelClaim", target]] =>')[1].split('["ModelHistory", target]] =>')[0]
        self.assertIn('if (actor == "runner")', route)
        self.assertEqual(route.count("@decisions <<- cell & @index <<- archive"), 1)
        body = source.split("  contract readClaim(")[1].split("  contract entry(")[0]
        self.assertNotIn("archive!", body)
        self.assertNotIn("cell!", body)
        self.assertEqual(body.count("lookupNote!(index, [], *found)"), 1)
        for old in ("archived!(false, false)", "queryAttempt!(facts, store, job, decisions, *live)",
                    "lookupNote!(index, [], *found)", "lookupNote!(index, [position, old, start], *found)",
                    "question!([])"):
            self.assertIn(old, body)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(body, body.replace(old, "Nil")))
        call = "lookupNote!(index, [position, old, start], *found)"
        outside = "lookupNote!([position + 1, [], {}, []], [position + 1, old, start], *found)"
        self.assertEqual(source.count(call), 1)
        with self.assertRaises(ValueError):
            check_replies.check(source.replace(call, outside))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare linked claims")
    def test_mm2_requires_the_actual_report_writer_for_a_hold(self):
        cases = []
        for first, second, retire in claim_orders():
            session, _, live, _ = self.start(self.resume(first, retire=retire), second, "second-start", 1032)
            session.close()
            payload = self.observe(live, 1034)
            previous = model_claim.recover(**payload)
            current = previous["successor"]
            _, pending, archived = payload["receipt"]["details"][1]
            event, used, limit, key, (_, (prior, writer, at), _) = pending[4]
            source, spent, cap, old, _ = archived[-1]
            facts = [("First", previous["event"], *previous["key"], archived[4], str(archived[5]),
                      previous["repair"], previous["status"]),
                     ("Spend", source, *old, str(spent), str(cap)),
                     ("Prior", event, *key, *prior, writer, str(at)),
                     ("Spend", event, *key, str(used), str(limit)),
                     ("Live", current["event"], *current["key"], current["repair"], current["status"])]
            cases.append((facts, ("Hold", STEP, "second", "second-start")))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_claim.mm2", cases)
        self.assertEqual(counts, dict(Hold=6, withheld=204))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare attribution")
    def test_mm2_matches_the_same_winning_term_before_and_after_note(self):
        cases = []
        for pair, height in product(permutations((A, B)), (1010, 1015)):
            live, saved, won, retry, _, command = self.race(pair, height, "finish", False)
            _, (_, n), event, step, (repair, recipe) = command["signal"]
            blocks = []
            for role, result in zip(pair, (won, retry), strict=True):
                activation_race.check_inclusion(result, model_clients.KEYS[role], command["term"])
                blocks.append(("Included", role, result["deploy"], str(n), event, step, repair, recipe))
            winner, rival = blocks
            for payload in (live, saved):
                proof = model_claim.verify_start(payload, URI, won)
                observation = payload["receipt"]["details"][1]
                if payload is live:
                    _, _, _, _, debit, (fields, _, (_, number, context)) = observation
                else:
                    _, _, _, _, (_, (_, fields, _, context, offer, _, _), _, (_, debit)) = observation
                    number = offer[4]
                _, store, (_, source, ask), _ = context
                _, _, (client, writer, _), spelling = fields
                facts = [winner, ("Claim", client, writer, str(number[1]), source, ask, store[1], spelling),
                         ("Debit", debit[0], *debit[3])]
                decision = ("Attributed", ask, proof["client"], proof["key"][1])
                cases.append((facts, decision))
                cases.append(([rival, *facts], decision))
                cases.append(([*facts, rival], decision))
                cases.append(([("Carrier", *winner[1:]), rival, *facts[1:]], None))
                cases.extend(([rival, *broken], None) for broken, _ in broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_claim.mm2", cases)
        self.assertEqual(counts, dict(Attributed=24, withheld=168))
