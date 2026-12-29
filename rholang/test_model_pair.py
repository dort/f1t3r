"""Compare the saved MM2 pair with block entries after losing every write receipt."""
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import unittest

from experiments.gslt.check_row_evidence import compare_actions
from . import (activation_race, gslt, helpers, model_clients, model_second_report,
               model_successor_worker as worker, model_transcript_worker as live)
from .deploy import digest
from .test_model_return import NOTE, START, URI, broken_relay_evidence
from .test_model_routes import A, B, Queue
from .test_model_second_report import SECOND, missing
from .test_model_successor import LATE, OWNER, WINNER, SuccessorScenario
from .test_query_start import fresh


def command_fact(actor, signal, writer):
    """Project the submitted terms independently of the eventual read."""
    match signal:
        case ["StartModel", _, _, step, _]:
            return "StartModel", actor, step, writer
        case ["ReportModel", _, _, step, _, start, [status]]:
            return "ReportModel", actor, step, start, status, writer
        case ["SupersedeModel", _, _, step, _, start, report, _]:
            return "SupersedeModel", actor, step, start, report, writer
        case ["AnswerModel", _, _, step, _, start, _]:
            return "AnswerModel", actor, step, start, writer
        case ["StartSuccessor", _, _, step, _, start, report, owner]:
            return "StartSuccessor", actor, step, start, report, owner, writer
        case ["ReportSuccessor", bound, winner, [status]]:
            return "ReportSuccessor", actor, bound[3], bound[7], winner, status, writer
        case ["AnswerSuccessor", bound, winner, _]:
            return "AnswerSuccessor", actor, bound[3], bound[7], winner, writer
    raise AssertionError(signal)


class PairChecks(SuccessorScenario, unittest.TestCase):
    controller = model_second_report

    def interrupted(self, first, second):
        session, claimed, initial, report = self.exchange(first, 200, True)
        rows = helpers.read(self.log)
        old = live.answer(**self.attempt(claimed, first, "original", 1017, rows))
        session.stop()
        decision = ["SupersedeModel", *initial[1:], START, "report", "owner"]
        start = ["StartSuccessor", *decision[1:-1], OWNER]
        answer = ["AnswerSuccessor", start, WINNER, old[-1]]

        # Replay the client's actual Start on a fresh copy without dispatch.
        # Take the block terms from the inputs before reading the pair.
        queue = Queue(self)
        blocks = {}
        self.submissions = {}

        def submit(before, actor, signal, writer, height):
            term = gslt.Call(signal).term(self.run_id, URI)
            after, blocks[writer] = queue.submit(before, actor, signal, writer, term, height, "block-only")
            self.submissions[writer] = actor, signal
            return after

        self.assertEqual(submit(self.asked, first, initial, START, 1016), claimed)
        held = submit(claimed, first, report, "report", 1018)
        closed = submit(held, "owner", decision, OWNER, 1019)
        active = submit(closed, second, start, WINNER, 1020)
        lost = submit(active, second, missing(start), SECOND, 1040)
        late = submit(lost, first, old, LATE, 1042)
        final = submit(late, second, answer, NOTE, 1042)
        self.assertEqual(final[:5], active[:5])
        self.assertEqual((self.handler.served, helpers.read(self.log)), (1, rows))
        return self.pair(final, [], 1043), blocks

    def test_one_read_and_seven_block_entries_without_log_or_write_receipts(self):
        for first, second in product((A, B), repeat=2):
            view, blocks = self.interrupted(first, second)
            self.assertTrue(all("receipts" not in row for block in blocks.values() for row in block["views"].values()))
            checked = fresh(dict(view, uri=URI, pair_inclusions=dict(reversed(blocks.items()))), worker.__name__)
            self.assertEqual(checked["checked_inclusions"], [START, "report", OWNER, LATE, WINNER, SECOND, NOTE])
            self.assertEqual(checked["original"]["assignment"][2][0], first)
            self.assertEqual(checked["successor"][0], second)
            self.assertEqual((checked["original"]["late"][0], checked["late"][0]), (LATE, NOTE))
            self.assertEqual((checked["original"]["provider"], checked["status"], checked["note"]),
                             (None, "NoReply", None))
            self.assertEqual((checked["original"]["command"], checked["offer"], checked["command"]), ([], [], []))
            self.assertEqual(worker.recover(**view), dict(checked, checked_inclusions=[]))

    def test_a_different_owner_target_even_with_four_matching_views(self):
        view, blocks = self.interrupted(A, A)
        # A real command for a different Start has the same shape, signer
        # and Step. Keep the lookup ID fixed to simulate contradictory data.
        _, decision = self.submissions[OWNER]
        wrong = [*decision[:5], WINNER, *decision[6:]]
        term = gslt.Call(wrong).term(self.run_id, URI)
        for row in blocks[OWNER]["views"].values():
            row["term_sha256"] = digest(term)
        with self.assertRaisesRegex(ValueError, f"signed term for {OWNER}"):
            worker.recover(**view, uri=URI, pair_inclusions=blocks)

    def test_each_entry_must_confirm_its_own_signer_and_term(self):
        view, blocks = self.interrupted(A, A)
        for writer, field in product(blocks, ("signer", "term_sha256")):
            with self.subTest(writer=writer, field=field):
                wrong = deepcopy(blocks)
                substitute = model_clients.KEYS[B] if field == "signer" else digest("other")
                for row in wrong[writer]["views"].values():
                    row[field] = substitute
                with self.assertRaisesRegex(ValueError, f"signed term for {writer}"):
                    worker.recover(**view, uri=URI, pair_inclusions=wrong)

    def test_missing_history_does_not_reduce_the_requested_comparison(self):
        view, blocks = self.interrupted(A, B)
        short = [blocks[key] for key in (WINNER, SECOND, NOTE)]
        for writer in blocks:
            with self.subTest(writer=writer):
                partial = blocks.copy()
                del partial[writer]
                with self.assertRaisesRegex(ValueError, "exactly"):
                    worker.recover(**view, uri=URI, pair_inclusions=partial)
                unavailable = deepcopy(blocks)
                row = unavailable[writer]["views"].pop("validator3")
                with self.assertRaisesRegex(ValueError, f"{writer}: need all three validators"):
                    worker.recover(**view, uri=URI, pair_inclusions=unavailable)
                del row["block"]
                unavailable[writer]["views"]["validator3"] = row
                with self.assertRaisesRegex(ValueError, f"validator3 missing block for {writer}"):
                    worker.recover(**view, uri=URI, pair_inclusions=unavailable)
        full = dict(view, uri=URI, pair_inclusions=blocks)
        for change in (dict(uri=None), dict(inclusions=short), dict(pair_inclusions={}),
                       dict(pair_inclusions=dict(blocks, extra=blocks[OWNER])),
                       dict(pair_inclusions=dict(blocks, report=blocks[SECOND]))):
            with self.assertRaises(ValueError):
                worker.recover(**(full | change))
        partial = worker.recover(**view, uri=URI, inclusions=short)
        self.assertEqual(partial["checked_inclusions"], [WINNER, SECOND, NOTE])
        self.assertEqual(fresh(view, worker.__name__), dict(partial, checked_inclusions=[]))
        self.assertEqual((partial["status"], partial["command"]), ("NoReply", []))

    def test_changing_the_original_signer_everywhere_passes_only_the_narrower_checks(self):
        view, blocks = self.interrupted(A, B)
        attempt, _, late, *_ = view["receipt"]["details"][1][1]
        attempt[0][2][0] = late[2] = B
        short = [blocks[key] for key in (WINNER, SECOND, NOTE)]
        proof = worker.recover(**view, uri=URI, inclusions=short)
        self.assertEqual(proof["original"]["assignment"][2][0], B)
        with self.assertRaisesRegex(ValueError, "signed term"):
            worker.recover(**view, uri=URI, pair_inclusions=blocks)

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN to compare both sets of writers")
    def test_mm2_requires_a_common_step_start_report_and_closure(self):
        cases = []
        for first, second in product((A, B), repeat=2):
            view, blocks = self.interrupted(first, second)
            proof = worker.recover(**view, uri=URI, pair_inclusions=blocks)
            attempt, decision, late, (actor, winner, _, bound), result = view["receipt"]["details"][1][1]
            (_, _, (original, start, _), report), _, (_, _, (_, _, question, _)) = attempt
            earlier = [("First", question[2], original, start, report[0], decision[0], late[0])]
            later = [("Second", bound[3], *bound[5:], actor, winner, result[0], result[4][0])]
            for writer, (role, signal) in self.submissions.items():
                term = gslt.Call(signal).term(self.run_id, URI)
                activation_race.check_inclusion(blocks[writer], model_clients.KEYS[role], term)
                side = later if signal[0].endswith("Successor") else earlier
                side.append(command_fact(role, signal, writer))

            facts = earlier + later
            cases.append((facts, ("Attributed", proof["original"]["late"][0], proof["late"][0])))
            cases.extend(broken_relay_evidence(facts))
            # Change a shared ID consistently throughout the second half.
            # Each half still checks in isolation.
            for target in later[0][1:5]:
                other = [tuple("other" if value == target else value for value in fact) for fact in later]
                cases.append((earlier + other, None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_pair.mm2", cases)
        self.assertEqual(counts, dict(Attributed=4, withheld=244))
