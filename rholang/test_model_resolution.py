"""Race a delayed fixture answer with an owner decision. No network or signing."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (check_replies, gslt, helpers, model_clients, model_outage, model_resolution,
               model_resolution_worker as worker, model_transcript_worker as live)
from .test_model_outage import OutageScenario
from .test_model_return import NOTE, START, STEP, broken_relay_evidence
from .test_model_routes import A, B
from .test_query_start import fresh


class ResolutionScenario(OutageScenario):
    controller = model_resolution

    def delayed(self, client):
        # The handler logged a 200 and the connection broke. Model a later
        # copy of this exact answer reaching only the original signer.
        session, claimed, command, report = self.exchange(client, 200, True)
        # Retain the winner's verified pre-report view only for preparing
        # its own submission. The replacement gets neither this nor a key.
        proof = self.attempt(claimed, client, "original", 1017)
        held = self.record(session, claimed, report)
        rows = helpers.read(self.log)
        answer = live.answer(**dict(proof, records=rows))
        self.assertEqual(answer, ["AnswerModel", *command[1:], START, ["Wants", "open_tasks"]])
        decision = ["SupersedeModel", *command[1:], START, "report", "owner"]
        return held, answer, decision, rows

    def observe(self, state, rows, height=1040, read="read", step=STEP, start=START):
        cmd = ["ModelResolution", step, start]
        kind, same, effect, details = self.issue(state, "runner", cmd, read, height)
        self.assertEqual((kind, same, effect), ("ModelResolution", state, ["Quiet"]))
        receipt = dict(run=self.run_id, kind=kind, effect=effect, details=deepcopy(details))
        return dict(receipt=receipt, run=self.run_id, step=step, start=start, read=read, records=rows)


class Resolutions(ResolutionScenario, unittest.TestCase):
    def test_all_orders_after_losing_both_write_receipts(self):
        for client in (A, B):
            held, answer, decision, rows = self.delayed(client)
            for order in permutations(("answer", "decision", "peek")):
                state = held
                kinds = []
                for item in order:
                    if item == "peek":
                        # Delay delivery of the read until both writers finish.
                        view = self.observe(state, [], read="racing")
                        continue
                    actor, signal, writer = ((client, answer, NOTE) if item == "answer"
                                             else ("owner", decision, "owner-close"))
                    kind, state, effect, _ = self.issue(state, actor, signal, writer, 1040)
                    kinds.append(kind)
                    self.assertEqual(effect, ["Quiet"])
                applied = order.index("answer") < order.index("decision")
                self.assertEqual(kinds, ["Note", "Ignored"] if applied else ["Superseded", "LateAnswer"])
                earlier = fresh(view, worker.__name__)
                now = self.observe(state, rows, 1041)
                proof = fresh(now, worker.__name__)
                final = "Applied" if applied else "Superseded"
                self.assertEqual(earlier["status"], "Held" if order[0] == "peek" else final)
                self.assertEqual(bool(earlier["late"]), order == ("decision", "answer", "peek"))
                self.assertEqual(proof["status"], final)
                self.assertEqual(proof["writer"], NOTE if applied else "owner-close")
                self.assertEqual(proof["provider"], 200)
                self.assertEqual(worker.recover(**dict(now, records=[])), dict(proof, provider=None))
                for result in (earlier, proof):
                    self.assertEqual(result["report"], ["report", 1018, ["NoReply"]])
                    self.assertEqual(result["assignment"], [A, 1014, [client, START, 1016]])
                    self.assertEqual(result["wait"][2], self.context)
                    self.assertEqual(result["command"], [])
                if applied:
                    self.assertEqual(proof["late"], [])
                    self.assertEqual(proof["offer"], state[2][1])
                    self.assertEqual(proof["offer"][6:], [NOTE, ["Ids", ["A", "C"]]])
                    self.assertEqual(state[0][3], ["Past", ["Add", ["Did", "open_tasks", proof["offer"][7]],
                                                           held[0][3][1]]])
                else:
                    self.assertEqual(state[:2], held[:2])
                    self.assertEqual(state[2][1], held[2])
                    self.assertEqual(state[3:], held[3:])
                    self.assertEqual(proof["offer"], [])
                    self.assertEqual(proof["late"], [NOTE, 1040, client, answer])
                    self.refused(state, "helper", ["Start", self.rows[103]["receipt"]["state"][2][1]], 1042)
                self.refused(state, "owner", decision, 1042)
                self.refused(state, client, answer, 1042)
                for who in (A, B):
                    self.refused(state, who, ["StartModel", *answer[1:5]], 1042)
                    with self.assertRaises(ValueError):
                        next(live.live_start(self.attempt(state, who, "attempt", 1042)))
                self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))

    def through_rollback(self):
        state, answer, decision, rows = self.delayed(B)
        for i, row in enumerate(self.rows[103:178], 104):
            actor, cmd = (B, answer) if i == 104 else (self.actors[row["signer"]], row["signal"])
            kind, state, *_ = self.issue(state, actor, cmd, row["deploy"], i * 10)
            self.assertEqual(kind, row["receipt"]["kind"], i)
            if i in (104, 110, 134, 143, 178):
                history = fresh(self.read(state, STEP, i * 10 + 1, rows), live.__name__)
                proof = fresh(self.observe(state, rows, i * 10 + 1), worker.__name__)
                self.assertEqual(proof["delivery"], [] if i == 104 else ["helper", "local-110", 1100])
                self.assertEqual(history["delivery"], proof["delivery"])
                self.assertEqual(history["offer"], proof["offer"])
                self.assertEqual(proof["report"], ["report", 1018, ["NoReply"]])
                self.assertEqual(proof["writer"], NOTE)
                self.refused(state, B, answer, i * 10 + 2)
                self.refused(state, "owner", decision, i * 10 + 2)
        self.assertEqual(state[1][0], 3)
        self.assertEqual(proof["wait"][2][1][0], 2)
        self.assertEqual(self.handler.served, 1)
        return state, answer, decision, rows

    def test_a_filled_late_slot_cannot_establish_provider_acceptance(self):
        held, answer, decision, rows = self.delayed(A)

        def closed_read(state):
            _, closed, *_ = self.issue(state, "owner", decision, "owner-close", 1019)
            kind, late, *_ = self.issue(closed, A, answer, NOTE, 1020)
            self.assertEqual(kind, "LateAnswer")
            return self.observe(late, [])

        served = closed_read(held)
        self.assertEqual(worker.recover(**dict(served, records=rows))["provider"], 200)
        # On another copy the signer submits the same command even though
        # the exchange failed before the handler saw the request.
        session, claimed, _, report = self.exchange(A, None, True)
        unseen = closed_read(self.record(session, claimed, report))
        self.assertEqual((self.handler.served, helpers.read(self.log)), (0, []))
        self.assertEqual(unseen, served)
        proof = fresh(unseen, worker.__name__)
        self.assertEqual(proof["late"], [NOTE, 1020, A, answer])
        self.assertEqual((proof["provider"], proof["offer"], proof["command"]), (None, [], []))

    def test_only_a_new_repaired_note_displaces_the_record_after_rollback(self):
        state, old, decision, rows = self.through_rollback()
        for mode in ("Augment", "Replace"):
            asked = self.new_question(self.publish(state, 1790), mode)
            self.provider()
            claim, answer, log, handler = self.dispatch(asked, A, "again", 1830, self.log)
            report = ["ReportModel", *answer[1:-1], ["NoReply"]]
            kind, held, *_ = self.issue(claim, A, report, "second-report", 1832)
            self.assertEqual(kind, "ModelReported")
            supersede = ["SupersedeModel", *answer[1:-1], "second-report", "owner"]
            kind, closed, *_ = self.issue(held, "owner", supersede, "second-close", 1833)
            self.assertEqual(kind, "Superseded")
            for point in (claim, held, closed):
                prior = worker.recover(**self.observe(point, rows, 1834))
                self.assertEqual(prior["writer"], NOTE)
                self.refused(point, B, old, 1835)
                self.refused(point, "owner", decision, 1835)
            for point, status in ((held, "Held"), (closed, "Superseded")):
                current = self.observe(point, log, 1834, step=answer[3], start="again")
                self.assertEqual(worker.recover(**current)["status"], status)
            kind, noted, *_ = self.issue(held, A, answer, "later", 1840)
            self.assertEqual(kind, "Note")
            self.refused(noted, B, old, 1841)
            self.refused(noted, "owner", decision, 1841)
            with self.assertRaisesRegex(ValueError, "missing resolution"):
                worker.recover(**self.observe(noted, rows, 1842))
            view = self.observe(noted, log, 1842, step=answer[3], start="again")
            proof = fresh(view, worker.__name__)
            self.assertEqual((proof["writer"], proof["report"][0]), ("later", "second-report"))
            self.assertEqual(proof["offer"][7], ["Ids", ["A", "D"] if mode == "Augment" else ["A", "C", "D"]])
            self.assertEqual(handler.served, 1)

    def test_owner_and_signer_are_bound_to_one_start_and_report(self):
        held, answer, decision, rows = self.delayed(B)
        _, closed, *_ = self.issue(held, "owner", decision, "owner-close", 1019)
        _, rival, *_ = self.issue(self.asked, B, ["StartModel", *answer[1:5]], "rival", 1016)
        report = ["ReportModel", *answer[1:5], "rival", ["NoReply"]]
        _, other, *_ = self.issue(rival, B, report, "report", 1018)
        self.assertEqual(other[2][0], "ModelReport")
        for state in (self.asked, rival, other):
            self.refused(state, "owner", decision, 1020)
            self.refused(state, B, answer, 1020)
        for actor, signal, state, earliest in (("owner", decision, held, 1018), (B, answer, held, 1018),
                                               (B, answer, closed, 1019)):
            for role in model_clients.KEYS.keys() - {actor}:
                self.refused(state, role, signal, 1020)
            for i in range(1, len(signal)):
                self.refused(state, actor, [*signal[:i], "other", *signal[i+1:]], 1020)
            self.refused(state, actor, signal, earliest - 1)
        for state in (held, closed):
            self.refused(state, "agent", ["Step"], 1020)
            self.refused(state, "owner", ["Rollback", held[1][1]], 1020)
            self.refused(state, B, ["ModelResolution", STEP, START], 1020)
            for change in (dict(step="other"), dict(start="rival")):
                with self.assertRaises(ValueError):
                    worker.recover(**self.observe(state, rows, **change))
        session, claimed, _, refusal = self.exchange(B, 402, False)
        refused = self.record(session, claimed, refusal)
        self.assertEqual(refused[2][2][2], model_outage.REFUSED)
        self.refused(refused, "owner", decision, 1020)
        self.refused(refused, B, answer, 1020)

    def test_a_missing_or_inconsistent_read_cannot_identify_a_writer(self):
        state, answer, decision, rows = self.delayed(A)
        _, closed, *_ = self.issue(state, "owner", decision, "owner-close", 1019)
        _, late, *_ = self.issue(closed, A, answer, NOTE, 1020)
        _, noted, *_ = self.issue(state, A, answer, NOTE, 1020)
        wrong = self.observe(late, rows)
        for change in (dict(read="owner-close"), dict(start="rival"), dict(step="another"),
                       dict(records=rows * 2), dict(run="other")):
            with self.assertRaises(ValueError):
                worker.recover(**dict(wrong, **change))
        for point, edits in (
                (late, [((1, 0), "report"), ((1, 1), 1017), ((1, 2, 5), "rival"), ((1, 2, 6), "prior"),
                        ((2, 0), "owner-close"), ((2, 1), 1018), ((2, 2), B), ((2, 3, 3), "another")]),
                (noted, [((1, 6), START), ((1, 7), ["Ids", ["A"]]), ((2,), ["Ids", ["A", "C"]]),
                         ((3,), 1041), ((4,), ["helper", NOTE, 1021]), ((4,), ["helper", "send", 1019])])):
            for path, value in edits:
                view = self.observe(point, rows)
                target = view["receipt"]["details"][1][2]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    worker.recover(**view)
        broken = deepcopy(state)
        broken[3].clear()
        with self.assertRaises(ValueError):
            worker.recover(**self.observe(broken, rows))
        # Same frozen question and winner, but a contradictory provider row.
        session, *_ = self.exchange(A, 402, True)
        session.stop()
        for point in (late, noted):
            with self.assertRaisesRegex(ValueError, "conflicting"):
                worker.recover(**self.observe(point, helpers.read(self.log)))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare the winning writers")
    def test_mm2_reconstructs_only_the_supported_writer(self):
        cases = []
        for client in (A, B):
            held, answer, decision, rows = self.delayed(client)
            _, applied, *_ = self.issue(held, client, answer, NOTE, 1020)
            _, closed, *_ = self.issue(held, "owner", decision, "owner-close", 1019)
            _, late, *_ = self.issue(closed, client, answer, NOTE, 1020)
            for state in (held, applied, closed, late):
                view = self.observe(state, rows)
                proof = worker.recover(**view)
                _, ((_, _, (signer, start, _), report), _, (_, _, context)), result = view["receipt"]["details"][1]
                step = context[2][2]
                facts = [("Claim", signer, step, start), ("NoReply", client, STEP, START, "report")]
                if state == held:
                    facts.append(("Held", step, start, report[0]))
                elif state == applied:
                    facts.extend([("Answer", client, answer[3], answer[5], NOTE),
                                  ("Offered", result[1][3], report[0], result[1][6])])
                else:
                    writer, _, command = result[1]
                    facts.append(("Owner", command[3], command[5], command[6], "owner-close"))
                    if state == closed:
                        facts.append(("Closed", step, writer))
                    else:
                        facts.extend([("Answer", client, answer[3], answer[5], NOTE),
                                      ("Archived", writer, result[2][0])])
                conclusion = (("LateAnswer", proof["late"][0]) if proof["late"]
                              else (proof["status"], proof["writer"] or start))
                cases.append((facts, conclusion))
                cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_resolution.mm2", cases)
        self.assertEqual(counts, dict(Held=2, Applied=2, Superseded=2, LateAnswer=2, withheld=140))

    def test_rendered_read_joins_both_stores_and_each_outcome_replies(self):
        for priority in (A, B, "Either"):
            source = self.controller.install(self.run_id, model_clients.KEYS, preferred=priority)
            self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))
            self.assertIn("@job, @decisions <<- cell & @saved <<- archive", source)
            self.assertIn("saveModel!(report, facts, store, original,", source)
            for rule in gslt.RULES:
                self.assertIn(gslt.compile_rule(rule), source)
            for outcome in ("LateAnswer", "Superseded"):
                send = source.index(f'out!("{outcome}",')
                end = source.index("\n", source.index('["Quiet"]', send))
                with self.assertRaisesRegex(ValueError, "silent arm"):
                    check_replies.check(source[:send] + "Nil" + source[end:])

    def test_join_checks_both_producers_and_the_query_attempt_reply(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        for send, contract in (('current!(job, ["Held"])', "resolution"),
                               ("_ => history!([])", "resolution"),
                               ("unpack!(question, [preferred, through, claim, report])", "queryAttempt"),
                               ("out!(record)", "queryAttempt"),
                               ("out!([height, attempt, outcome])", "resolution")):
            with self.subTest(send=send):
                self.assertEqual(source.count(send), 1)
                broken = source.replace(send, "_ => Nil" if send.startswith("_") else "Nil")
                with self.assertRaisesRegex(ValueError, f"{contract}: silent arm"):
                    check_replies.check(broken)
