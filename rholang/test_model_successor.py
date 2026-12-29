"""Two attributed attempts for one MM2 query. The successor has no provider path."""
from copy import deepcopy
from itertools import permutations, product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, gslt, helpers, model_clients, model_successor,
               model_successor_worker as worker, model_transcript_worker as live)
from .test_model_resolution import ResolutionScenario
from .test_model_return import NOTE, START, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh

OWNER, WINNER, LATE = "owner-close", "second-start", "old-answer"


class SuccessorScenario(ResolutionScenario):
    controller = model_successor

    def close(self, client):
        held, old, decision, rows = self.delayed(client)
        kind, closed, effect, _ = self.issue(held, "owner", decision, OWNER, 1019)
        self.assertEqual((kind, effect), ("Superseded", ["Quiet"]))
        start = ["StartSuccessor", *decision[1:-1], OWNER]
        return held, closed, old, start, rows

    def claim(self, closed, client, start):
        kind, active, effect, details = self.issue(closed, client, start, WINNER, 1020)
        self.assertEqual((kind, effect, details), ("SuccessorStarted", ["Quiet"], [client, WINNER, 1020, start]))
        self.assertEqual(active[:2], closed[:2])
        self.assertEqual(active[3:5], closed[3:5])
        return active, ["AnswerSuccessor", start, WINNER, ["Wants", "open_tasks"]]

    def pair(self, state, rows, height=1041, read="read", step=STEP, start=START):
        kind, same, effect, details = self.issue(state, "runner", ["ModelPair", step, start], read, height)
        self.assertEqual((kind, same, effect), ("ModelPair", state, ["Quiet"]))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, run=self.run_id, read=read, step=step, start=start, owner=OWNER, records=rows)


class Successors(SuccessorScenario, unittest.TestCase):
    def test_one_note_in_every_order_even_when_the_signer_and_answer_are_identical(self):
        for original in (A, B):
            held, closed, old, start, rows = self.close(original)
            for client in (A, B):
                active, answer = self.claim(closed, client, start)
                self.assertEqual(answer[-1], old[-1])
                for order in permutations(("old", "note", "read")):
                    state = active
                    for action in order:
                        if action == "read":
                            racing = self.pair(state, [], 1040, "racing")
                            continue
                        if action == "old":
                            kind, after, effect, _ = self.issue(state, original, old, LATE, 1040)
                            self.assertEqual((kind, after[:5]), ("LateAnswer", state[:5]))
                        else:
                            kind, after, effect, details = self.issue(state, client, answer, NOTE, 1040)
                            self.assertEqual((kind, details[-2:]), ("Note", [WINNER, client]))
                        self.assertEqual(effect, ["Quiet"])
                        state = after

                    # Lose both returns and the Start receipt. Deliver the
                    # older read last, each to a different empty directory.
                    latest = self.pair(state, rows)
                    now = fresh(latest, worker.__name__)
                    before = fresh(racing, worker.__name__)
                    seen = order[:order.index("read")]
                    self.assertEqual(before["status"], "Applied" if "note" in seen else "Pending")
                    self.assertEqual(bool(before["original"]["late"]), "old" in seen)
                    self.assertIsNone(before["original"]["provider"])
                    self.assertEqual((now["status"], now["note"]), ("Applied", NOTE))
                    self.assertEqual(now["application"][:4], [NOTE, 1040, client, answer])
                    self.assertEqual(now["original"]["late"], [LATE, 1040, original, old])
                    self.assertEqual(now["original"]["provider"], 200)
                    no_log = worker.recover(**dict(latest, records=[]))
                    self.assertEqual(no_log, dict(now, original=dict(now["original"], provider=None)))
                    for proof in (now, before):
                        first = proof["original"]
                        self.assertEqual(first["assignment"][2], [original, START, 1016])
                        self.assertEqual(first["wait"][2], self.context)
                        self.assertEqual(first["report"], ["report", 1018, ["NoReply"]])
                        self.assertEqual((first["status"], first["writer"]), ("Superseded", OWNER))
                        self.assertEqual(proof["decision"], closed[2][2])
                        self.assertEqual(proof["successor"], [client, WINNER, 1020, start])
                        self.assertEqual((first["command"], proof["command"]), ([], []))
                    self.assertEqual(state[2], ["Offered", now["offer"]])
                    self.assertEqual(now["offer"][6:], [NOTE, ["Ids", ["A", "C"]]])
                    self.assertEqual(state[0][3], ["Past", ["Add", ["Did", "open_tasks", now["offer"][7]],
                                                           held[0][3][1]]])
                    self.assertEqual(state[4][1][1][2], [client, WINNER, 1020])
                    self.refused(state, original, old, 1042)
                    self.refused(state, client, answer, 1042)
                    self.refused(state, client, start, 1042)
                    self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def test_two_claimants_and_a_delayed_start_for_a_different_closure(self):
        held, closed, old, start, rows = self.close(A)
        supersede = closed[2][2][2]
        _, other, *_ = self.issue(held, "owner", supersede, "other-close", 1019)
        for point in (self.asked, held, other):
            self.refused(point, B, start, 1020)
        for client, peer in permutations((A, B)):
            active, answer = self.claim(closed, client, start)
            self.refused(active, peer, start, 1021)
            self.refused(active, peer, ["AnswerSuccessor", start, "loser", old[-1]], 1021)
            self.refused(active, client, ["AnswerModel", *old[1:5], WINNER, old[-1]], 1021)
            self.refused(active, B, old, 1021)
            self.refused(active, A, old, 1019)
            for state in (held, closed, active):
                self.refused(state, "owner", ["Rollback", state[1][1]], 1021)
                # The actual next repair becomes eligible only after rollback,
                # comparison and publication in the continuation below.
                self.refused(state, "owner", ["Decide", "local-169", "local-173", "Replace"], 1021)
                self.refused(state, "agent", ["Step"], 1021)
                self.refused(state, "helper", ["Answer", old[1], old[-1]], 1021)
                self.refused(state, peer, ["ModelPair", STEP, START], 1021)
                for who in (A, B):
                    self.refused(state, who, ["StartModel", *old[1:5]], 1021)
                    with self.assertRaises(ValueError):
                        next(live.live_start(self.attempt(state, who, "check", 1021)))
            proof = fresh(self.pair(active, rows), worker.__name__)
            self.assertEqual((proof["status"], proof["note"], proof["command"]), ("Pending", None, []))
            self.assertEqual(proof["successor"][0], client)
            for state, signal, allowed, earliest in ((closed, start, {A, B}, 1019), (active, answer, {client}, 1020)):
                for actor in model_clients.KEYS.keys() - allowed:
                    self.refused(state, actor, signal, 1021)
                self.refused(state, client, signal, earliest - 1)
                for i in range(1, len(signal)):
                    self.refused(state, client, [*signal[:i], "other", *signal[i+1:]], 1021)
            for i in range(1, len(start)):
                wrong = [*start[:i], "other", *start[i+1:]]
                self.refused(active, client, ["AnswerSuccessor", wrong, WINNER, old[-1]], 1021)
        broken = deepcopy(closed)
        broken[3].clear()
        self.refused(broken, A, start, 1021)
        self.assertEqual(self.handler.served, 1)

    def test_old_answer_after_delivery_rollback_and_the_next_repaired_note(self):
        _, closed, old, start, rows = self.close(B)
        active, answer = self.claim(closed, A, start)
        _, state, *_ = self.issue(active, A, answer, NOTE, 1040)

        def delayed(point, height):
            kind, after, effect, _ = self.issue(point, B, old, LATE, height)
            self.assertEqual((kind, after[:5], effect), ("LateAnswer", point[:5], ["Quiet"]))
            proof = fresh(self.pair(after, rows, height + 1), worker.__name__)
            self.assertEqual((proof["note"], proof["original"]["late"]), (NOTE, [LATE, height, B, old]))
            self.refused(after, B, old, height + 2)
            self.refused(after, A, answer, height + 2)

        for i, row in enumerate(self.rows[104:178], 105):
            kind, state, *_ = self.issue(state, self.actors[row["signer"]], row["signal"], row["deploy"], i * 10)
            self.assertEqual(kind, row["receipt"]["kind"], i)
            if i in (110, 134, 143, 178):
                self.assertEqual(state[4][2], ["helper", "local-110", 1100])
                delayed(state, i * 10 + 1)
        self.assertEqual(state[1][0], 3)
        self.assertEqual(state[2][2][1:3], ["local-169", "local-173"])
        for mode in ("Augment", "Replace"):
            asked = self.new_question(self.publish(state, 1790), mode)
            command = ["StartModel", asked[0][4][1], "event", "step", "adoption"]
            _, claimed, *_ = self.issue(asked, B, command, "again", 1830)
            delayed(claimed, 1831)
            current = ["AnswerModel", *command[1:], "again", old[-1]]
            kind, noted, *_ = self.issue(claimed, B, current, "new-note", 1840)
            self.assertEqual((kind, noted[4][0]), ("Note", "step"))
            self.assertEqual(noted[2][1][7], ["Ids", ["A", "D"] if mode == "Augment" else ["A", "C", "D"]])
            delayed(noted, 1841)
            # A second closure cannot overwrite the occupied pair.
            _, held, *_ = self.issue(claimed, B, ["ReportModel", *current[1:-1], ["NoReply"]], "lost", 1832)
            decision = ["SupersedeModel", *current[1:-1], "lost", "owner"]
            kind, another, *_ = self.issue(held, "owner", decision, "new-close", 1833)
            self.assertEqual(kind, "Superseded")
            self.refused(another, A, ["StartSuccessor", *current[1:-1], "lost", "new-close"], 1834)
            delayed(another, 1835)
        self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def test_a_late_reply_already_in_the_closed_job_stays_attributed(self):
        _, closed, old, start, rows = self.close(B)
        _, late, *_ = self.issue(closed, B, old, LATE, 1020)
        active, answer = self.claim(late, B, start)
        _, after, *_ = self.issue(active, B, answer, NOTE, 1040)
        for point in (active, after):
            self.refused(point, B, old, 1041)
            first = worker.recover(**self.pair(point, rows))["original"]
            self.assertEqual(first["late"], [LATE, 1020, B, old])

    def test_inconsistent_pair_does_not_support_a_recovery(self):
        held, closed, old, start, rows = self.close(A)
        active, answer = self.claim(closed, B, start)
        _, noted, *_ = self.issue(active, B, answer, NOTE, 1030)
        _, after, *_ = self.issue(noted, A, old, LATE, 1040)
        for point in (held, closed):
            with self.assertRaisesRegex(ValueError, "missing pair"):
                worker.recover(**self.pair(point, rows))
        view = self.pair(after, rows)
        for change in (dict(owner="other"), dict(read=NOTE), dict(start=WINNER), dict(run="other"),
                       dict(step="other"), dict(records=rows * 2)):
            with self.assertRaises(ValueError):
                worker.recover(**dict(view, **change))
        for wrong in (dict(start=WINNER), dict(step="other")):
            with self.assertRaisesRegex(ValueError, "missing pair"):
                worker.recover(**self.pair(after, rows, **wrong))
        edits = [
            ((0, 0, 2, 0), B), ((0, 0, 2, 1), WINNER), ((0, 0, 3, 0), "another-report"),
            ((1, 0), "another-owner"), ((1, 1), 1021), ((1, 2, 5), WINNER),
            ((2, 0), NOTE), ((2, 2), B), ((2, 3, 5), WINNER),
            ((3, 0), A), ((3, 1), START), ((3, 2), 1018), ((3, 2), 1042),
            ((4, 0), LATE), ((4, 1), 1019), ((4, 1), 1042), ((4, 2), A),
            ((4, 3, 2), START), ((4, 4, 3), "other"), ((4, 4, 6), LATE),
            ((4, 4, 7), ["Ids", ["A"]]), ((4, 5), ["Ids", ["A", "C"]]),
        ]
        for i in range(len(start)):
            edits.extend([((3, 3, i), "other"), ((4, 3, 1, i), "other")])
        for path, value in edits:
            with self.subTest(path=path, value=value):
                changed = deepcopy(view)
                target = changed["receipt"]["details"][1][1]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    worker.recover(**changed)

    def test_inclusion_checks_the_successor_signer_after_both_write_receipts_are_lost(self):
        _, closed, old, start, rows = self.close(A)
        queue = Queue(self)

        def submit(point, command, writer, height):
            term = gslt.Call(command).term(self.run_id, URI)
            state, observation = queue.submit(point, B, command, writer, term, height, None)
            for view in observation["views"].values():
                view["receipts"].clear()
            # Empty receipt sets still fail the ordinary effect check.
            with self.assertRaisesRegex(ValueError, "all four reads empty"):
                activation_race.agreed(observation, model_clients.KEYS[B], term, self.run_id)
            return state, observation

        active, claimed = submit(closed, start, WINNER, 1020)
        answer = ["AnswerSuccessor", start, WINNER, old[-1]]
        noted, applied = submit(active, answer, NOTE, 1030)
        _, after, *_ = self.issue(noted, A, old, LATE, 1040)
        pending = dict(self.pair(active, []), uri=URI, inclusions=[claimed])
        self.assertEqual(fresh(pending, worker.__name__)["checked_inclusions"], [WINNER])
        payload = self.pair(after, rows)
        proof = worker.recover(**payload)
        self.assertEqual(proof["checked_inclusions"], [])
        verified = dict(payload, uri=URI, inclusions=[claimed, applied])
        self.assertEqual(fresh(verified, worker.__name__), dict(proof, checked_inclusions=[WINNER, NOTE]))

        changed = deepcopy(payload)
        pair = changed["receipt"]["details"][1][1]
        pair[3][0] = pair[4][2] = A
        # The original log says nothing about the second signer.
        self.assertEqual(worker.recover(**changed)["successor"][0], A)
        with self.assertRaisesRegex(ValueError, "signed term"):
            worker.recover(**changed, uri=URI, inclusions=[claimed, applied])
        for change in (dict(uri="rho:id:" + "b" * 54), dict(inclusions=[claimed]),
                       dict(inclusions=[applied, claimed]), dict(inclusions=None),
                       dict(receipt=self.pair(closed, [])["receipt"])):
            with self.assertRaises(ValueError):
                worker.recover(**dict(verified, **change))
        for i in (0, 1):
            for field in ("deploy", "signer", "block", "term_sha256", "state", "missing", "pending"):
                wrong = deepcopy(verified)
                observed = wrong["inclusions"][i]
                views = observed["views"]
                if field == "missing":
                    del views["observer"]
                elif field == "pending":
                    views["observer"] = dict(deploy=observed["deploy"], state="DEPLOY_STATE_PENDING")
                else:
                    views["validator2"][field] = "other"
                with self.assertRaises(ValueError):
                    worker.recover(**wrong)
        self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the two attempts")
    def test_mm2_keeps_the_closed_answer_separate_from_the_successor_note(self):
        cases = []

        def compare(facts, action):
            cases.append((facts, action))
            cases.extend(broken_relay_evidence(facts))

        for original, client in product((A, B), repeat=2):
            held, closed, old, start, rows = self.close(original)
            active, answer = self.claim(closed, client, start)
            _, noted, *_ = self.issue(active, client, answer, NOTE, 1030)
            _, after, *_ = self.issue(noted, original, old, LATE, 1040)
            # Independent commands and settled writers, even though both
            # model roles submitted exactly the same open_tasks payload.
            (who, first, _), report = held[2][1][4], held[2][2]
            step = held[2][1][1][2]
            owner, _, decision = closed[2][2]
            prior = [("Claim", who, step, first), ("NoReply", original, STEP, START, report[0]),
                     ("Closed", decision[3], decision[5], decision[6], owner)]
            signer, winner, _, command = active[5][3]
            link = ("Successor", command[3], *command[5:], signer, winner)
            pending = worker.recover(**self.pair(active, rows))
            compare([*prior, link, ("Pending", active[2][1][1][2], *active[2][1][4][:2])],
                    (pending["status"], pending["successor"][1]))
            proof = worker.recover(**self.pair(after, rows))
            note, _, actor, (_, bound, claimed, _), offer, _ = after[5][4]
            compare([*prior, link, ("Answer", actor, bound[3], bound[7], claimed, note),
                     ("Offered", offer[3], offer[6])], (proof["status"], proof["note"]))
            # Even an internally consistent offer for the old writer cannot
            # turn the original Start into the one the successor cited.
            cases.append(([*prior, link, ("Answer", original, old[3], owner, old[5], LATE),
                           ("Offered", offer[3], LATE)], None))
            late = proof["original"]["late"]
            compare([*prior, ("Archived", after[5][1][0], after[5][2][0]),
                     ("OldAnswer", original, old[3], old[5], LATE)], ("LateAnswer", late[0]))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_successor.mm2", cases)
        self.assertEqual(counts, dict(Pending=4, Applied=4, LateAnswer=4, withheld=312))

    def test_render_requires_a_reply_and_restores_the_link_store(self):
        for priority in (A, B, "Either"):
            source = self.controller.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("_, _, _, _ <<- cell & @pair <<- links", source)
            self.assertIn("saveModel!([], facts, store, current,", source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for put in ("links!([attempt, job.nth(2)", "links!([attempt, decision", "links!([pair.nth(0)"):
                begin = source.index(put)
                end = source.index("|", begin) + 1
                with self.assertRaisesRegex(ValueError, "linkStep: unmatched"):
                    check_replies.check(source[:begin] + source[end:])
            start = source.index('out!("SuccessorStarted",')
            end = source.index("\n", source.index('["Quiet"]', start))
            with self.assertRaisesRegex(ValueError, "linkStep: silent arm"):
                check_replies.check(source[:start] + "Nil" + source[end:])
