"""An interrupted send after an MM2 repair. The only destination is a temporary file."""
from copy import deepcopy
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, helpers, model_clients, model_counted,
               model_delivery_status as status, model_flat)
from .test_model_claim import claim_orders
from .test_model_delivery import DeliveryScenario
from .test_model_return import STEP, URI, broken_relay_evidence
from .test_model_routes import A, Queue
from .test_query_start import fresh


class StatusScenario(DeliveryScenario):
    controller = status.DeliveryStatus(A, 2000)

    def submit(self, state, actor, command, writer, height, fault=None):
        term = model_counted.command_term(self.run_id, URI, command)
        return Queue(self, model_flat.pack).submit(state, actor, command, writer, term, height, fault)

    def read_status(self, state, at=1050, target=None):
        target = [] if target is None else target
        read = "read-" + str(at)
        same, result = self.submit(state, "runner", ["DeliveryStatus", target], read, at)
        self.assertEqual(same, state)
        return dict(result=result, run=self.run_id, uri=URI, read=read, target=target)

    def interrupt(self, noted, stop, *, destination=None):
        """Only the original submitter sees the winning reply, if it arrives."""
        offer = model_flat.pack(noted[2][1])
        signal = ["Start", offer]
        started, won = self.submit(noted, "helper", signal, "send", 1037,
                                   "block-only" if stop == "verdict" else None)
        self.refused(started, "helper", signal, 1038)
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "destination" if destination is None else destination
            log.touch()
            term = model_counted.command_term(self.run_id, URI, signal)
            if stop == "verdict":
                with self.assertRaisesRegex(ValueError, "missing receipt"):
                    activation_race.agreed(won, model_clients.KEYS["helper"], term, self.run_id)
            else:
                reply = activation_race.agreed(won, model_clients.KEYS["helper"], term, self.run_id)
                self.assertEqual((reply["kind"], reply["details"]), ("Started", ["send"]))
                _, checked = self.apply(started, "runner", ["Inspect"], "inspect", 1039)
                self.assertEqual(checked["state"], reply["state"])
                self.assertEqual(checked["state"][2], ["Started", offer, "send"])
                if stop == "accepted":
                    helpers.append(log, ["Accepted", self.run_id, offer, "send"])
            rows = helpers.read(log)
        for view in won["views"].values():
            view.pop("receipts", None)
        held, unknown = self.submit(started, "owner", ["Unknown", offer, "send"], "hold", 1040, "block-only")
        self.assertEqual(held[2][0], "Held")
        self.refused(held, "helper", signal, 1041)
        self.refused(held, "owner", ["Rollback", offer[5]], 1041)
        return started, held, dict(send=won, hold=unknown), rows

    def confirm(self, state, rows, blocks):
        command = ["Confirm", "hold", rows]
        self.refused(state, "helper", command, 1042)
        done, blocks["decision"] = self.submit(state, "owner", command, "decision", 1043, "block-only")
        self.refused(done, "owner", command, 1044)
        self.assertEqual(done[0][3][1][1], ["Did", "send.0", ["OwnerConfirmed",
                         ["Accepted", self.run_id, state[2][1], "send"], "hold", "decision"]])
        self.assertEqual(done[0][3][1][2], state[0][3][1])
        self.assertEqual(done[4:], state[4:])
        return done

    def pause(self, done, tag, height):
        waiting, step = self.apply(done, "agent", ["Step"], tag + "-step", height)
        self.assertEqual(step["kind"], "Ask")
        rest = ["Answer", model_flat.pack(done[0][2][1]), ["Rests"]]
        rested, pause = self.apply(waiting, "helper", rest, tag + "-rest", height + 1)
        self.assertEqual(pause["kind"], "Pause")
        return rested


class StatusTests(StatusScenario, unittest.TestCase):
    def test_loss_on_either_side_of_acceptance_and_after_confirmation(self):
        for config in claim_orders():
            noted = self.offered(*config)
            self.assertEqual(status.recover(**self.read_status(noted, 1036))["phase"], ["Offered"])
            held_reads = []
            for stop in ("verdict", "before", "accepted"):
                started, held, blocks, rows = self.interrupt(noted, stop)
                self.assertEqual(len(rows), int(stop == "accepted"))
                self.assertEqual(self.observe(started, 1050, "second"), self.observe(held, 1050, "second"))
                active = status.recover(**self.read_status(started, 1039), inclusions={"send": blocks["send"]})
                self.assertEqual(active["phase"], ["Started", "send"])
                payload = self.read_status(held)
                held_reads.append(payload)
                recovered = fresh(dict(payload, inclusions=blocks), status.__name__)
                self.assertEqual((recovered["phase"], recovered["destination"], recovered["checked"]),
                                 (["Held", "send", "hold"], "Unknown", ["send", "hold"]))
                self.assertFalse({"command", "offer", "relay"} & recovered.keys())
                if not rows:
                    self.refused(held, "owner", ["Confirm", "hold", rows], 1051)
                    continue
                evidence = status.recover(**payload, destination=rows)
                self.assertEqual(evidence, dict(recovered, checked=[], destination="Accepted"))
                done = self.confirm(held, rows, blocks)
                self.assertEqual(self.observe(started, 1050, "second"), self.observe(done, 1050, "second"))
                data = self.read_status(done)
                proof = fresh(data, status.__name__)
                self.assertEqual(proof["phase"], ["OwnerConfirmed", "send", "hold", "decision"])
                self.assertEqual(proof["destination"], "Unknown")
                checked = status.recover(**data, destination=rows, inclusions=blocks)
                self.assertEqual(checked, dict(proof, destination="Accepted", checked=list(blocks)))
            self.assertEqual(held_reads, [held_reads[0]] * 3)
            self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200])

    def test_later_identical_answer_then_rollback_with_two_confirmations(self):
        noted = self.offered()
        _, held, blocks, rows = self.interrupt(noted, "accepted")
        done = self.confirm(held, rows, blocks)
        rested = self.pause(done, "first", 1045)
        event = ["Event", model_flat.pack(rested[0][2][1]), rested[1][1], "query-send"]
        heard, _ = self.apply(rested, "agent", event, "again", 1050)
        asked, _ = self.apply(heard, "agent", ["Step"], "third", 1051)
        live, _, answer = self.exchange(asked, A, "third-start", 1058, 200)
        later = self.lose_receipt(live, A, answer, "another-note", 1060)
        offer = model_flat.pack(later[2][1])
        self.assertEqual(offer[7], rows[0][2][7])
        self.assertEqual(status.recover(**self.read_status(later, 1061))["phase"], ["Offered"])
        target = [2, "second", "next-start"]
        before = status.recover(**self.read_status(later, 1061, target))
        self.assertEqual(before["phase"], ["OwnerConfirmed", "send", "hold", "decision"])
        other = [["Accepted", self.run_id, offer, "new-send"]]
        for at, (role, cmd, writer) in enumerate((
            ("helper", ["Start", offer], "new-send"),
            ("owner", ["Unknown", offer, "new-send"], "new-hold"),
            ("owner", ["Confirm", "new-hold", other], "new-owner"),
        ), 1062):
            later = self.lose_receipt(later, role, cmd, writer, at)
        rest = self.pause(later, "last", 1066)
        rolled, reply = self.apply(rest, "owner", ["Rollback", offer[5]], "rolled", 1068)
        self.assertEqual(reply["kind"], "Restored")
        latest = self.read_status(rolled, 1070)
        self.assertEqual(status.recover(**latest)["phase"], ["OwnerConfirmed", "new-send", "new-hold", "new-owner"])
        old = self.read_status(rolled, 1071, target)
        self.assertEqual(fresh(old, status.__name__), before)
        self.assertEqual(status.recover(**old, destination=rows, inclusions=blocks)["checked"], list(blocks))
        for payload, wrong in ((old, other), (latest, rows)):
            with self.assertRaises(ValueError):
                status.recover(**payload, destination=wrong)
        self.refused(rolled, "helper", ["Start", rows[0][2]], 1072)

    def test_buffered_hold_missing_slot_and_empty_lookup(self):
        noted = self.offered()
        _, held, blocks, rows = self.interrupt(noted, "accepted")
        buffered, reply = self.apply(held, "agent", ["Buffer", "hold", "query.1"], "buffer", 1041)
        self.assertEqual(reply["kind"], "Buffered")
        self.assertEqual(self.read_status(held), self.read_status(buffered))
        done, reply = self.apply(buffered, "owner", ["Confirm", "hold", rows], "decision", 1042)
        self.assertEqual(reply["kind"], "Recorded")
        self.assertEqual(status.recover(**self.read_status(done))["phase"],
                         ["OwnerConfirmed", "send", "hold", "decision"])
        self.assertEqual(done[2], ["Buffered", ["hold", "buffer", "query.1"], []])
        missing = deepcopy(done)
        del missing[5][2]
        self.assertIsNone(self.issue(missing, "runner", ["DeliveryStatus", []], "absent", 1050))
        self.assertEqual(self.issue(missing, "runner", ["Inspect"], "cell", 1051)[0], "Observed")
        for role in model_clients.KEYS.keys() - {"runner"}:
            self.refused(missing, role, ["DeliveryStatus", []], 1052)
        for target in ([1, STEP, "start"], [2, "second", "different"], [3, "second", "next-start"]):
            data = self.read_status(done, target=target)
            for view in data["result"]["views"].values():
                self.assertEqual(view["receipts"][0]["details"], [data["read"], []])
            with self.assertRaisesRegex(ValueError, "no delivery status"):
                status.recover(**data)
        unread = self.read_status(done)
        for view in unread["result"]["views"].values():
            view["receipts"] = []
        with self.assertRaisesRegex(ValueError, "all four reads empty"):
            status.recover(**unread)

    def test_confirmation_position_requires_the_entire_original_suffix(self):
        _, held, blocks, rows = self.interrupt(self.offered(), "accepted")
        done = self.confirm(held, rows, blocks)
        packed = model_flat.pack(done)
        confirmation, *noted = packed[0][3][1]
        expected = self.read_status(done)

        def read(past):
            packed[0][3][1] = past
            return self.read_status(model_counted.convert(model_flat.restore(packed), expand=True))

        # A newer copy with different writers cannot displace this one.
        newer = deepcopy(confirmation)
        newer[2][2:] = ["other-hold", "other-decision"]
        for count in (1, 2, 128):
            self.assertEqual(read([newer, *([["Rested"]] * (count - 1)), confirmation, *noted]), expected)
        for past in ([], noted[1:], [confirmation, *noted[:-1]],
                     [confirmation, ["Rested"], *noted], [confirmation, *noted[:-1], ["User", "different"]]):
            with self.subTest(length=len(past)), self.assertRaisesRegex(ValueError, "no delivery status"):
                status.recover(**read(past))

    def buffered_hold(self, stop):
        noted = self.offered()
        head = status.recover(**self.read_status(noted, 1036))
        target = [head["position"], *head["key"]]
        _, held, blocks, rows = self.interrupt(noted, stop)
        buffered, reply = self.apply(held, "agent", ["Buffer", "hold", "query.1"], "buffer", 1041)
        saved = ["hold", "buffer", "query.1"]
        self.assertEqual((reply["kind"], reply["details"]), ("Buffered", saved))
        evidence = self.read_status(buffered, 1042, target)
        proof = fresh(dict(evidence, inclusions=blocks), status.__name__)
        self.assertEqual((proof["phase"], proof["destination"]), (["Held", "send", "hold"], "Unknown"))
        self.refused(buffered, "agent", ["Resume", saved], 1043)
        self.refused(buffered, "agent", ["Step"], 1043)
        return buffered, blocks, rows, target, saved

    def test_returning_helper_cannot_clear_a_hold_without_evidence(self):
        buffered, blocks, rows, target, saved = self.buffered_hold("before")
        self.assertEqual(rows, [])
        self.refused(buffered, "owner", ["Confirm", "hold", rows], 1044)
        offer = model_flat.pack(buffered[2][2][1])
        self.refused(buffered, "helper", ["Start", offer], 1045)
        self.refused(buffered, "agent", ["Resume", saved], 1046)
        proof = status.recover(**self.read_status(buffered, 1047, target), inclusions=blocks)
        self.assertEqual((proof["phase"], proof["destination"]), (["Held", "send", "hold"], "Unknown"))
        self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200])

    def test_buffered_question_waits_for_helper_even_after_confirmation(self):
        buffered, blocks, rows, target, saved = self.buffered_hold("accepted")
        helper = Queue(self, model_flat.pack)
        helper.stopped = True
        command = ["Confirm", "hold", rows]
        done, blocks["decision"] = self.submit(buffered, "owner", command, "decision", 1044, "block-only")
        waiting, ask = self.apply(done, "agent", ["Step"], "after-confirm", 1045)
        self.assertEqual(ask["kind"], "Ask")
        original = model_flat.pack(done[0][3])[1]
        self.assertEqual(ask["effect"][2][3], original)
        proof = fresh(dict(self.read_status(waiting, 1046, target), inclusions=blocks, destination=rows),
                      status.__name__)
        self.assertEqual(proof["checked"], ["send", "hold", "decision"])
        self.assertEqual(proof["phase"], ["OwnerConfirmed", "send", "hold", "decision"])
        self.assertEqual(proof["destination"], "Accepted")

        # The current question still needs Pause. Neither model client
        # nor any other role can supply the missing helper's answer.
        rest = ["Answer", ask["effect"][1], ["Rests"]]
        term = model_counted.command_term(self.run_id, URI, rest)
        self.assertEqual(helper.submit(waiting, "helper", rest, "pause", term, 1047, None), (waiting, None))
        self.assertFalse(helper.accepted)
        for role in model_clients.KEYS.keys() - {"helper"}:
            self.refused(waiting, role, rest, 1048)
        self.refused(waiting, "agent", ["Resume", saved], 1048)

        helper.stopped = False
        paused, result = helper.submit(waiting, "helper", rest, "pause", term, 1049, None)
        pause = activation_race.agreed(result, model_clients.KEYS["helper"], term, self.run_id)
        self.assertEqual(pause["kind"], "Pause")
        heard, reply = self.apply(paused, "agent", ["Resume", saved], "resume", 1050)
        self.assertEqual(reply["kind"], "Hear")
        self.refused(heard, "agent", ["Resume", saved], 1051)
        asked, reply = self.apply(heard, "agent", ["Step"], "next", 1052)
        prompt = [["User", saved[2]], ["Rested"], *original]
        self.assertEqual(reply["effect"][2][3], prompt)
        answer = ["Answer", reply["effect"][1], ["Wants", "open_tasks"]]
        later, note = self.apply(asked, "helper", answer, "local", 1053)
        self.assertEqual((note["kind"], note["details"]), ("Note", [proof["repair"], proof["value"], []]))
        final = self.pause(later, "last", 1054)
        history = [["Rested"], ["Did", "open_tasks", proof["value"]], *prompt]
        self.assertEqual(model_flat.pack(final[0][3])[1], history)
        self.assertEqual(status.recover(**self.read_status(final, 1056, target),
                                        destination=rows, inclusions=blocks), proof)
        self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200])

    def test_reject_crossed_evidence_and_inconsistent_memory(self):
        noted = self.offered()
        started, held, blocks, rows = self.interrupt(noted, "accepted")
        done = self.confirm(held, rows, blocks)
        payload = self.read_status(done)
        for key, value in (("target", [2, "second", "next-start"]), ("read", "other"),
                           ("uri", "rho:id:" + "b" * 54), ("run", "1" * 32)):
            with self.assertRaises(ValueError):
                status.recover(**dict(payload, **{key: value}))
        for phase in (["Started", "wrong"], ["Held", "send", "refusal"], ["Offered"],
                      ["OwnerConfirmed", "send", "hold", "hold"], ["OwnerConfirmed", "send", "hold", "local-97"],
                      ["OwnerConfirmed", "send", "hold", "other"]):
            bad = deepcopy(payload)
            for view in bad["result"]["views"].values():
                view["receipts"][0]["details"][1][-1] = phase
            with self.assertRaises(ValueError):
                status.recover(**bad, inclusions=blocks)
        for key in blocks:
            short = dict(blocks)
            del short[key]
            with self.assertRaises(ValueError):
                status.recover(**payload, inclusions=short)
            for field in ("signer", "block", "term_sha256"):
                altered = deepcopy(blocks)
                altered[key]["views"]["observer"][field] = "wrong"
                with self.assertRaises(ValueError):
                    status.recover(**payload, inclusions=altered)
        for altered in ([], rows * 2, [[*rows[0][:3], "other"]], [["Accepted", self.run_id,
                         [*rows[0][2][:7], ["Ids", ["C", "A"]]], "send"]]):
            with self.assertRaises(ValueError):
                status.recover(**payload, destination=altered)
        for state, path in ((started, (2, 2)), (held, (2, 1, 5)), (done, (4, 2, "second", 1)),
                            (done, (0, 3, 1, 1, 2, 1, 1)), (done, (0, 3, 1, 1, 2, 1, 3)),
                            (done, (0, 3, 1, 2, 1, 1))):
            damaged = model_counted.convert(model_flat.restore(model_flat.pack(state)), expand=True)
            item = damaged
            for field in path[:-1]:
                item = item[field]
            item[path[-1]] = "changed"
            with self.assertRaisesRegex(ValueError, "no delivery status"):
                status.recover(**self.read_status(damaged))

    def test_one_join_and_no_store_write_on_the_read_path(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        start = source.index('["DeliveryStatus", target]] =>')
        route = source[start:source.index('["ModelClaim", target]] =>', start)]
        self.assertIn('if (actor == "runner")', route)
        self.assertIn('for (@facts, @store, @job, _ <<- cell & @index <<- archive)', route)
        self.assertEqual(route.count("readDelivery!(facts, store, job, index, target, height, *result)"), 1)
        self.assertEqual(source.count("findConfirmation!("), 1)
        self.assertIn("tail == noted and sent == offer and writer == winner", source)
        for old, new in (("lookupNote!(index, target, *loaded) |\n      for (@entry", "Nil |\n      for (@entry"),
                         ("phase!([\"Held\", winner, hold])", "Nil"),
                         ("findConfirmation(@past, @noted", "findConfirmation(@noted, @past"),
                         ("past.length() > noted.length()", "past.length() < noted.length()"),
                         ("(noted.length() + 1)", "noted.length()"),
                         ('out!(["OwnerConfirmed", winner, hold, decision])',
                          "findConfirmation!(tail, noted, offer, winner, *out)")):
            self.assertIn(old, source)
            with self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the destination evidence comparison")
    def test_mm2_requires_the_independent_record_and_both_owner_submissions(self):
        cases = []
        for config in claim_orders():
            noted = self.offered(*config)
            _, held, blocks, rows = self.interrupt(noted, "accepted")
            done = self.confirm(held, rows, blocks)
            proof = status.recover(**self.read_status(done), inclusions=blocks, destination=rows)
            _, send, hold, decision = proof["phase"]
            step, _ = proof["key"]
            note = proof["note"]
            _, _, event, ask, (_, n), repair, ref, (_, ids) = rows[0][2]
            helper, unknown, owner = proof["checked"]
            number = str(proof["number"])
            facts = [("Answer", proof["event"], step, number, proof["repair"], note, *proof["value"][1]),
                     ("Start", "helper", note, helper),
                     ("Unknown", "owner", note, helper, unknown), ("Confirm", "owner", unknown, helper, owner),
                     ("Past", step, send, hold, decision),
                     ("Received", event, ask, str(n), repair, ref, *ids, rows[0][3])]
            cases.append((facts, ("Corroborated", step, note, send, decision)))
            cases.extend(broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_delivery_status.mm2", cases)
        self.assertEqual(counts, dict(Corroborated=6, withheld=216))
