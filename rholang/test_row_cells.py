"""Both layouts on synthetic queues, including a stopped read and a lost writer."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import activation_race, activation_replay, evidence, gslt, learn, row_cells, row_race, row_worker
from .test_activation_race import RUN, URI
from .test_search import candidates
from .test_trial_check import row, receipt
from .test_trial_collection import TrialFixture


class RowFixture(TrialFixture):
    def __init__(self, scenario, reverse=False):
        super().__init__(reverse=reverse)
        self.scenario = scenario
        self.state = []

    def reply(self, request, deploy):
        if self.batch == 1:
            assert request["term"] == row_cells.install(RUN, evidence.KEYS, self.scenario)
            return dict(run=RUN, kind="Installed", uri=URI, version=1)
        (run, signal), _ = json.JSONDecoder().raw_decode(request["term"].split("entry!(", 1)[1])
        assert run == RUN and request["term"] == gslt.Call(signal).term(run, URI)
        self.state, result = row_cells.transition(self.state, request["role"], signal, deploy, run=run)
        return result


def command(state, signal, writer, role="runner"):
    return row_cells.transition(state, role, signal, writer, run=RUN)


def start(program):
    return command([], ["Begin", "genesis", "Open", program], "draft", "agent")[0]


def resume(state):
    _, reply = command(state, ["RowSnapshot"], "read")
    return row_worker.resume(reply, "read", row_cells.scope(RUN), "draft")


class RowCellsTests(unittest.TestCase):
    def test_only_snapshot_joins_and_each_check_takes_one_slot_after_evaluation(self):
        for scenario in row_cells.SCENARIOS:
            term = row_cells.install(RUN, evidence.KEYS, scenario)
            self.assertNotRegex(term, r"ROW_|_PARTS|RUN_ID|_PK|EXTENSION_|Reviewed|Adopted")
            self.assertIn("FirstMismatch.v1", term)
            count = 8 if scenario == "RowCells" else 1
            self.assertEqual(term.count(" & "), count)
            self.assertEqual(term.count(" <<- slot"), count + 1)
            self.assertEqual(term.count(" <- slot"), count + 1)
            self.assertEqual(term.count(" <- cell"), 1)
            check = term.split("contract checkOne(")[1].split("contract requestRow(")[0]
            self.assertNotIn("cell", check)
            self.assertIn("for (@key, @entry <- result; @current, @book <- slot)", check)
            self.assertIn("current == job and not book.contains(key)", check)
            for key, *data in learn.CASES:
                slot = key.upper() if count == 8 else "All"
                self.assertIn(f'["runner", "{key}"] => checkOne!(ref, {json.dumps([key, *data])}, '
                              f'identity, *slot{slot}, *out)', term)

    def test_every_joined_slot_exists_even_before_begin_and_after_retirement(self):
        for layout in row_cells.SCENARIOS:
            slots = ["slotAll"] if layout == "RowShared" else ["slot" + k.upper() for k in row_cells.ORDER]
            for retain in (False, True):
                term = row_cells.install(RUN, evidence.KEYS, layout, retain=retain)
                initial, body = term.split("  cell!([", 1)
                # The peek includes every slot. Governance must restore the
                # same set in both the clear and the preserve branches.
                for slot in slots:
                    self.assertEqual(initial.count(slot + "!([], {})"), 1)
                for text in ("if (next == []) { " + " | ".join(s + "!([], {})" for s in slots) + " }",
                             "else { " + " | ".join(f"{s}!(job, part{i})" for i, s in enumerate(slots)) + " }",
                             " & ".join(f"_, @part{i} <<- {s}" for i, s in enumerate(slots))):
                    self.assertIn(text, body)
                self.assertIn("slot!(current, book.set(key, entry))", body)
                self.assertIn('slot!(current, book) | out!("Ignored", [])', body)

    def test_both_orders_and_layouts_match_the_serial_learner_at_replacement(self):
        reference = None
        for scenario in row_cells.SCENARIOS:
            for reverse in (True, False):
                host = RowFixture(scenario, reverse)
                report = host.run(scenario)
                self.assertEqual(report, host.replay(report, host.trace))
                self.assertEqual(report["observations"], 37)
                self.assertEqual([r["outcome"] for r in report["lessons"]], ["c", "d", "Covered"])
                self.assertEqual(report["lessons"][0]["witness"], row(host.trace, 5, 1)["deploy"])
                self.assertEqual(report["lessons"][1]["witness"], row(host.trace, 15)["deploy"])
                self.assertEqual(report["lessons"][1]["seal"], row(host.trace, 20)["deploy"])
                self.assertEqual(receipt(host.trace, 16)["details"][1], "c")
                closing = row(host.trace, 18)["deploy"]
                self.assertEqual(receipt(host.trace, 18)["details"][1:], ["c", [closing, ["Agreed"]]])
                self.assertEqual(set(host.state[3]), set("abcdefgh"))
                if reference is None:
                    reference = report["lessons"]
                self.assertEqual(report["lessons"], reference)

    def test_mixed_pair_order_keeps_the_earlier_d_writer_until_retirement(self):
        # Model the surviving writer first in each shared-book pair from
        # the shard report. Equal heights in RowCells imply no such order.
        host = RowFixture("RowShared")
        host.orders = {batch: (1, 0) for batch in (5, 14, 24, 26, 27)}
        report = host.run(host.scenario)
        trace = host.trace
        self.assertEqual(report, host.replay(report, trace))
        for batch, verdicts in ((5, ["Witness", "Witness"]), (25, ["Agreed", "Agreed"])):
            siblings = [receipt(trace, batch, queue)["details"] for queue in (1, 2)]
            self.assertEqual([r[1] for r in siblings], ["c", "d"])
            self.assertEqual([r[2][1][0] for r in siblings], verdicts)
        ticket = row(trace, 12)["deploy"]
        witness = receipt(trace, 15)["details"][2]
        self.assertEqual(receipt(trace, 16)["details"], [ticket, "c"])
        decision = ["Teach", "d", row(trace, 20)["deploy"]]
        self.assertEqual(receipt(trace, 20)["details"], [ticket, decision, witness])
        for batch, keys in ((17, "abd"), (19, "abcd"), (21, "abcd")):
            ref, _, _, book, seal = receipt(trace, batch)["details"][1]
            self.assertEqual((ref, set(book), book["d"]), (ticket, set(keys), witness))
            self.assertEqual(seal, decision if batch == 21 else [])
        retired = receipt(trace, 22)
        self.assertEqual((retired["kind"], retired["details"], retired["state"][2]), ("Retired", [ticket], []))

    def test_a_gap_or_late_witness_never_steals_the_seal(self):
        for program in (row_race.ACTIVE, row_race.ACTIVE + row_race.NOW):
            for order in permutations("abcd"):
                state = start(program)
                for k in order:
                    state, _ = command(state, ["CheckRow", "draft", k], "test-" + k)
                    expected = resume(state)
                    after, reply = command(state, ["SealRows", "draft"], "seal-" + k)
                    if expected[0] == "CheckRow":
                        self.assertEqual((after, reply["kind"], reply["details"]), (state, "Gap", expected[1:]))
                        continue
                    self.assertEqual(expected, ["SealRows", "draft"])
                    self.assertEqual(reply["kind"], "Sealed")
                    chosen = learn.example(program, "Open")
                    self.assertEqual(resume(after), ["Teach", "draft", "seal-" + k, "test-" + chosen[1], chosen])
                    for signal in (["SealRows", "draft"], ["CheckRow", "draft", "h"]):
                        same, ignored = command(after, signal, "late")
                        self.assertEqual((same, ignored["kind"]), (after, "Ignored"))
                    break
                else:
                    self.fail("no lesson")

    def test_every_candidate_checked_in_reverse_order(self):
        for program in candidates("Open"):
            state = start(program)
            for key in reversed(row_cells.ORDER):
                state, _ = command(state, ["CheckRow", "draft", key], "test-" + key)
            done, _ = command(state, ["SealRows", "draft"], "seal")
            expected = learn.example(program, "Open")
            if expected[0] == "Passed":
                self.assertEqual(resume(done), ["Covered", "draft", "seal"])
            else:
                self.assertEqual(resume(done)[-1], expected)

    def test_retiring_and_reopening_identical_text_rejects_the_previous_ticket(self):
        program = row_race.ACTIVE
        previous = start(program)
        done, _ = command(previous, ["CheckRow", "draft", "d"], "one")
        retired, _ = command(done, ["RetireTest", "draft"], "retired", "owner")
        self.assertEqual(retired, [])
        again, _ = command(retired, ["Begin", "genesis", "Open", program], "again", "agent")
        for role, signal in (("runner", ["CheckRow", "draft", "c"]), ("runner", ["SealRows", "draft"]),
                             ("runner", ["CheckRow", "again", "c", ["Agreed"]]),
                             ("helper", ["CheckRow", "again", "c"]), ("agent", ["RowSnapshot"]),
                             ("runner", ["RetireTest", "again"]), ("owner", ["Decide", "again", "Replace"])):
            same, ignored = command(again, signal, "late", role)
            self.assertEqual((same, ignored["kind"]), (again, "Ignored"))

    def test_worker_rejects_a_seal_at_a_gap_and_reused_row_or_seal_writers(self):
        state = start(row_race.ACTIVE)
        for key in "abd":
            state, _ = command(state, ["CheckRow", "draft", key], "check-" + key)
        with self.assertRaises(ValueError):
            resume([*state[:4], ["Teach", "d", "seal"]])
        state, _ = command(state, ["CheckRow", "draft", "c"], "check-c")
        for seal in (["Teach", "d", "seal"], ["Covered", "seal"], ["Teach", "c", "check-c"],
                     ["Teach", "c", "draft"], ["Teach", "c", "read"]):
            with self.assertRaises(ValueError):
                resume([*state[:4], seal])
        state[3]["c"][0] = "check-d"
        with self.assertRaises(ValueError):
            resume(state)

    def test_replay_rejects_substitutions_even_when_all_readers_agree(self):
        host = RowFixture("RowCells")
        result = host.run(host.scenario)
        for number, queue, path, value in (
            (1, 1, ["version"], True), (5, 2, ["details", 1], "c"),
            (7, 1, ["details", 1, 1, 4], "AnotherPolicy"),
            (8, 1, ["details", 1, 1], "d"), (13, 1, ["kind"], "Checked"),
            (17, 1, ["details", 0], row(host.trace, 7)["deploy"]),
            (20, 1, ["details", 2, 0], row(host.trace, 18)["deploy"]),
            (21, 1, ["details", 1, 3, "d", 1, 5], "Yes"),
            (30, 1, ["details", 1, 4, 1], row(host.trace, 28)["deploy"]),
        ):
            trace = deepcopy(host.trace)
            for view in row(trace, number, queue)["views"].values():
                part = view["receipts"][0]
                for key in path[:-1]:
                    part = part[key]
                part[path[-1]] = value
            with self.subTest(batch=number), self.assertRaises(ValueError):
                host.replay(result, trace)
        with self.assertRaises(ValueError):
            host.replay(dict(result, scenario="RowShared"), host.trace)

    def test_pending_pair_stops_before_a_read_and_replay_cannot_claim_a_lesson(self):
        for queue in (1, 2):
            host = RowFixture("RowShared")

            def submit(requests):
                return host.submit(requests, pending_queue=queue if host.batch == 4 else None)

            with self.assertRaisesRegex(ValueError, "PENDING"):
                activation_race.exercise(RUN, evidence.KEYS, host.scenario, submit)
            self.assertEqual(host.batch, 5)
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario=host.scenario, refused="pending")
                report = activation_replay.diagnose(Path(tmp))
            self.assertEqual(report["last_complete_batch"], 4)
            self.assertNotIn("lessons", report)
            self.assertEqual(report["queues"][queue - 1]["state"], "DEPLOY_STATE_PENDING")
            survivor = report["queues"][2 - queue]
            self.assertEqual(survivor["key"], "d" if queue == 1 else "c")
            self.assertEqual(survivor["writer"], row(host.trace, 5, 3 - queue)["deploy"])
            for view in row(host.trace, 5, 3 - queue)["views"].values():
                view["receipts"][0]["details"][2][1] = ["Agreed"]
            with TemporaryDirectory() as tmp:
                host.save(Path(tmp), host.trace, scenario=host.scenario, refused="pending")
                with self.assertRaises(ValueError):
                    activation_replay.diagnose(Path(tmp))
