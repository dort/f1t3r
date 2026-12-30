"""Two delivery checks against one repaired Note. Neither helper dispatches."""
from copy import deepcopy
from itertools import permutations
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, check_replies, helpers, model_claim, model_clients,
               model_counted, model_delivery, model_flat)
from .test_model_claim import ClaimScenario, claim_orders
from .test_model_return import NOTE, STEP, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_query_start import fresh
from .test_task_package import control


class DeliveryScenario(ClaimScenario):
    controller = model_delivery.Delivery(A, 2000)

    def offered(self, first=A, second=B, retire=False):
        asked = self.resume(first, retire=retire)
        live, _, answer = self.exchange(asked, second, "next-start", 1032, 200)
        done = self.lose_receipt(live, second, answer, NOTE, 1036)
        self.assertEqual(done[2][0], "Offered")
        self.assertEqual(done[2][1][-1], ["Ids", ["A", "C"]])
        return done


class DeliveryRace(DeliveryScenario, unittest.TestCase):
    def compete(self, state, winner, rival):
        # Both private peeks saw Offered. One join is delayed until the
        # other has published. Compare against the serial transition too.
        signal = ["Start", state[2][1]]
        command = model_flat.pack(signal)
        term = model_counted.command_term(self.run_id, URI, command)
        original = model_claim.Claims(self.controller.client, self.controller.cutoff)
        entries = []
        current = state
        for height, writer in enumerate((winner, rival), 1037):
            expected = model_delivery.delivery(state, current, "helper", signal, writer,
                                               run=self.run_id, height=height, preferred=A)
            serial = original.transition(
                current, "helper", signal, writer, run=self.run_id, height=height, preferred=A)
            self.assertEqual(expected, serial)
            current, result = Queue(self, model_flat.pack).submit(
                current, "helper", command, writer, term, height, "block-only")
            self.assertEqual(current, expected[1])
            activation_race.check_inclusion(result, model_clients.KEYS["helper"], term)
            self.assertTrue(all("receipts" not in view for view in result["views"].values()))
            entries.append(result["deploy"])
        self.assertEqual(current[2], ["Started", state[2][1], winner])
        self.assertEqual(current[4][2], {"second": ["helper", winner, 1037]})
        self.assertEqual(current[4][3], state[4][3])
        self.assertEqual(current[5], state[5])
        self.assertEqual(current[0], state[0])
        self.refused(current, "helper", command, 1039)
        return current, entries

    def test_recover_one_delivery_writer_after_both_receipts_are_lost(self):
        for config in claim_orders():
            state = self.offered(*config)
            for order in permutations(("left", "right")):
                current, _ = self.compete(state, *order)
                lookup = ["ModelClaim", "second"]
                term = model_counted.command_term(self.run_id, URI, lookup)
                same, result = Queue(self, model_flat.pack).submit(
                    current, "runner", lookup, "read", term, 1040, None)
                self.assertEqual(same, current)
                proof = fresh(dict(result=result, run=self.run_id, uri=URI, read="read", step="second"),
                              model_claim.__name__)
                self.assertEqual((proof["spent"], proof["note"], proof["earlier"]), (2, NOTE, [1, STEP, "start"]))
                self.assertEqual(proof["delivery"], ["helper", order[0], 1037])
                self.assertFalse({"command", "relay", "offer"} & proof.keys())
                self.assertEqual([r["status"] for r in helpers.read(self.log)], [402, 200])

    def test_only_the_matching_helper_waits_for_the_head(self):
        state = self.offered()
        command = ["Start", model_flat.pack(state[2][1])]
        damaged = deepcopy(state)
        del damaged[5][2]
        before = deepcopy(damaged)
        self.assertIsNone(self.issue(damaged, "helper", command, "blocked", 1037))
        self.assertEqual(damaged, before)
        for role in model_clients.KEYS.keys() - {"helper"}:
            self.refused(damaged, role, command, 1038)
        for field in range(len(command[1])):
            old = deepcopy(command)
            old[1][field] = "stale"
            self.refused(damaged, "helper", old, 1038)
        self.assertEqual(self.issue(damaged, "runner", ["Inspect"], "cell", 1039),
                         ("Observed", before, ["Quiet"], ["cell"]))
        receipt = self.history(damaged, [1, STEP, "start"], "history", 1040)
        self.assertEqual(model_flat.recover(**receipt)["writer"], "refusal")
        # Delivery checks only the current offer. A missing predecessor
        # would block a Linked read, but is never part of this check.
        del state[5][1]
        self.assertEqual(self.issue(state, "helper", command, "current", 1041)[0], "Started")

    def test_stale_snapshot_cannot_replace_either_store(self):
        state = self.offered()
        signal = ["Start", state[2][1]]
        for i in range(5):
            altered = deepcopy(state)
            altered[i] = [] if i != 3 else {}
            outcome = model_delivery.delivery(state, altered, "helper", signal, "late",
                                               run=self.run_id, height=1040, preferred=A)
            self.assertEqual(outcome, ("Ignored", altered, ["Quiet"], []))
        self.refused(state, "helper", model_flat.pack(signal), 1035)
        for path, wrong in (((4, 1, 1), "other-start"), ((5, 2, 2, 4, 6), "other-note"),
                            ((5, 2, 2, 3, 3), ["Nil"]), ((5, 2, 3, 0, 3), "wrong-body"),
                            ((5, 2, 3, 1, 3), ["second", "wrong-grant"]), ((4, 2), {"second": ["helper", "prior", 1036]})):
            # Keep the head, key and saved debit independent for each fault.
            bad = model_counted.convert(model_flat.restore(model_flat.pack(state)), expand=True)
            item = bad
            for key in path[:-1]:
                item = item[key]
            item[path[-1]] = wrong
            self.refused(bad, "helper", model_flat.pack(signal), 1037)

        # Changing both keys still leaves the original Start in the Note.
        swapped = deepcopy(state)
        swapped[4][1] = swapped[5][2][0] = ["second", "wrong-start"]
        original = model_claim.Claims(A, 2000)
        self.assertEqual(original.transition(swapped, "helper", signal, "late",
                                            run=self.run_id, height=1037, preferred=A)[0], "Started")
        self.refused(swapped, "helper", model_flat.pack(signal), 1037)
        # The same replacement of both copies cannot relabel the input either.
        relabeled = deepcopy(state)
        relabeled[4][3][0] = relabeled[5][2][3][1][0] = "another-event"
        self.refused(relabeled, "helper", model_flat.pack(signal), 1037)

    def test_ordinary_delivery_without_a_repaired_note(self):
        run, _, _, roles, rows = control()
        state = self.controller.initial()
        for height, row in enumerate(rows[1:33], 2):
            kind, state, *_ = self.controller.transition(
                state, roles[row["signer"]], row["signal"], row["deploy"],
                run=run, height=height, preferred=A)
            self.assertEqual(kind, row["receipt"]["kind"])
        self.assertEqual(state[2][0], "Started")
        self.assertEqual(state[4:], self.controller.initial()[4:])

    def test_only_a_joint_take_after_the_private_reply(self):
        source = self.controller.install(self.run_id, model_clients.KEYS, preferred=A)
        self.assertNotIn("startDelivery", source)
        self.assertLess(source.index('["Start", offer]] =>'), source.index(f'["{self.run_id}", signal] =>'))
        private, route = source.split("contract checkDelivery(")[1].split("  // Entry peeked", 1)
        self.assertIn('actor == "helper" and job == ["Offered", offer]', private)
        self.assertIn('["Started", []] => checked!(true, [])', private)
        self.assertEqual(private.count("lookupNote!(index, [], *loaded)"), 1)
        self.assertNotIn("lookupNote!", route.split('["Start", offer]] =>')[1])
        for old, new in (
            (private, private.replace("<<- cell &", "<<- cell;")),
            (private, private.replace("<<- archive", "<- archive")),
            ("checked!(true, step)", "Nil"),
            ("@decisions <- cell & @index <- archive", "@decisions <- cell; @index <- archive"),
            ("snapshot == [facts, store, job, decisions, index]", "snapshot == snapshot"),
            ("cell!(facts, store, waiting, decisions)", "cell!(facts, [], waiting, decisions)"),
            ("archive!(index) | cell!", "cell!"),
            ("archive!(index) | cell!", "new wait in { wait!(index) | for (@v <- wait) { archive!(index) } } | cell!"),
        ):
            self.assertEqual(source.count(old), 1)
            with self.subTest(change=new[:32]), self.assertRaises(ValueError):
                check_replies.check(source.replace(old, new))

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the delivery evidence comparison")
    def test_mm2_attributes_the_recorded_helper_without_a_send(self):
        cases = []
        for config in claim_orders():
            state = self.offered(*config)
            _, _, event, ask, _, repair, note, (_, ids) = state[2][1]
            for order in permutations(("left", "right")):
                current, entries = self.compete(state, *order)
                proof = model_claim.recover(**self.observe(current, 1040, ask))
                role, writer, _ = proof["delivery"]
                winner, other = [("Included", "helper", ref, event, ask, repair, note, *ids) for ref in entries]
                facts = [winner, ("Answer", proof["event"], *proof["key"], proof["repair"], proof["note"],
                                  *proof["value"][1]), ("Delivery", *proof["key"], role, writer)]
                cases.append(([other, *facts], ("Claimed", ask, note, writer)))
                cases.extend(([other, *broken], None) for broken, _ in broken_relay_evidence(facts))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_delivery.mm2", cases)
        self.assertEqual(counts, dict(Claimed=12, withheld=264))
