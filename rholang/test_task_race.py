"""Two MM2 programs with identical answers must still have distinct evidence."""
from copy import deepcopy
from itertools import permutations, product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import evidence, gslt_probe, helpers, task_decision, task_probe, task_race, task_worker
from .test_task_tool import definition, programs


class TaskRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name) / "Replace"
        cls.result = gslt_probe.drive(cls.path, "Replace", protocol="task-race")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")
        cls.run_id = cls.header["run"]
        cls.states = {1: task_race.initial()}
        roles = {key: actor for actor, key in evidence.KEYS.items()}
        for i, row in enumerate(cls.rows[1:], 2):
            _, cls.states[i], _, _ = task_race.transition(
                cls.states[i-1], roles[row["signer"]], row["signal"], row["deploy"], run=cls.run_id)
        _, _, cls.first, cls.second = cls.states[106][2]

    def apply(self, state, actor, command, writer="late"):
        return task_race.transition(state, actor, command, writer, run=self.run_id)

    def refuse(self, state, actor, *commands):
        before = deepcopy(state)
        for command in commands:
            self.assertEqual(self.apply(state, actor, command), ("Ignored", before, ["Quiet"], []), command)

    def receipt(self, n):
        return deepcopy(self.rows[n-1]["receipt"])

    def test_only_the_new_installation_can_hold_both_comparisons(self):
        source = task_race.install(self.run_id, evidence.KEYS)
        self.assertNotIn('"Pair"', task_decision.install(self.run_id, evidence.KEYS))
        self.assertNotRegex(source, r"RUN_ID|EXTENSION_|[A-Z]+_PK")
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertEqual(source.count(" <<- cell)"), 3)
        self.assertEqual(source.count("contract compare("), 1)
        self.assertIn('["Pair", base, first, waiting]', source)
        self.assertIn('["Lesson", ticket]', source)
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="task-race", shard=True)
        self.assertEqual(self.first[:4], ["Compared", "local-84", "local-88", "local-74"])
        self.assertEqual(self.second[:4], ["Compared", "local-95", "local-99", "local-84"])
        self.assertEqual(self.first[4], definition("open", "waiting"))
        self.assertEqual(self.second[4], definition("waiting", "open"))
        self.assertEqual(self.first[5], self.second[5])
        self.assertEqual(self.first[5][-1], ["Replace", ["Ids", ["A", "C"]], []])
        for n in range(84, 110):
            self.assertEqual(self.states[n][1], self.states[84][1])

    def test_second_proposal_requires_the_next_question_and_a_new_draft(self):
        state = self.states[92]
        signal = self.rows[94]["signal"]
        _, number, (_, base, prior, draft) = signal
        for role in ("agent", "runner", "owner"):
            self.refuse(state, role, signal)
        self.refuse(state, "helper", ["Answer", ["Zero"], signal[2]])
        for writer, parent, program in ((base, [], draft), (base, "local-88", draft),
                                        ("other", prior, draft), (base, prior, self.first[4]),
                                        (base, prior, definition("waiting", "waiting"))):
            self.refuse(state, "helper", ["Answer", number, ["Define", writer, parent, program]])
        # An answer cannot open a third slot, or compete to create the first tool.
        for n in (15, 103):
            facts, store, job, _ = self.states[n]
            ref = job[1] if n == 15 else job[3][1]
            self.refuse(self.states[n], "helper",
                        ["Answer", facts[4][1], ["Define", store[1], ref, definition("done")]])

    def test_all_second_programs_go_through_the_original_checker(self):
        state = self.states[92]
        n = state[0][4][1]
        for statuses, code in programs():
            signal = ["Answer", n, ["Define", state[1][1], self.first[1], definition(*statuses)]]
            if code == self.first[4][3]:
                self.refuse(state, "helper", signal)
                continue
            kind, testing, *_ = self.apply(state, "helper", signal, "draft")
            self.assertEqual(kind, "Proposed")
            self.refuse(testing, "runner", ["Check", self.first[1]], ["Check", "draft", self.first[5]])
            kind, after, effect, details = self.apply(testing, "runner", ["Check", "draft"], "test")
            self.assertEqual((effect, after[1], after[3]), (["Quiet"], state[1], state[3]))
            if code == self.second[4][3]:
                self.assertEqual((kind, after[2][2:]), ("Compared", [self.first, details]))
                continue
            self.assertEqual((kind, details[-1][0], after[2]), ("Revise", "Witness", self.first))
            _, asked, offer, _ = self.apply(after, "agent", ["Step"])
            self.assertEqual(offer[-1][-1][1], ["Did", "propose", details])
            self.refuse(asked, "helper", ["Answer", offer[1], self.rows[94]["signal"][2]])
            _, ready, *_ = self.apply(asked, "helper", ["Answer", offer[1], ["Rests"]])
            self.refuse(ready, "owner", ["Decide", "draft", "test", "Replace"])
            self.assertEqual(self.apply(ready, "owner", ["Decide", *self.first[1:3], "Replace"])[0], "Adopted")

    def test_exact_pairs_only_at_rest_and_only_for_the_owner(self):
        for left, right in permutations((self.first, self.second)):
            command = ["Decide", *left[1:3], "Replace"]
            for n in (95, 99, 103):
                self.refuse(self.states[n], "owner", command)
            for role in ("agent", "helper", "runner"):
                self.refuse(self.states[106], role, command)
            self.refuse(self.states[106], "owner", ["Decide", left[1], right[2], "Replace"],
                        ["Decide", *left[1:3], "Extend"])
            changed = deepcopy(self.states[106])
            changed[1][1] = "rollback"
            self.refuse(changed, "owner", command)

    def test_both_orders_and_all_modes_close_only_the_right_comparisons(self):
        start = self.states[106]
        for left, right in permutations((self.first, self.second)):
            for a, b in product(("Keep", "Augment", "Replace"), repeat=2):
                one, two = ["Decide", *left[1:3], a], ["Decide", *right[1:3], b]
                k1, first, *_ = self.apply(start, "owner", one, "one")
                k2, final, *_ = self.apply(first, "owner", two, "two")
                expected = "Kept" if b == "Keep" else "Adopted"
                if a == "Keep":
                    self.assertEqual((k1, first[2], k2), ("Kept", right, expected))
                    self.assertEqual(final[3][right[1]][1], "two")
                else:
                    self.assertEqual((k1, k2, final), ("Adopted", "Ignored", first))
                    self.assertNotIn(right[1], final[3])
                self.assertEqual((final[0], final[2]), (start[0], []))
                if a == b == "Keep":
                    self.assertEqual(final[1], start[1])
                else:
                    won, mode, writer = (right, b, "two") if a == "Keep" else (left, a, "one")
                    self.assertEqual(final[1][:3], [2, writer, [*won[1:3], writer, mode, won[4]]])
                self.assertEqual(self.apply(final, "owner", one), ("Recalled", final, ["Quiet"], final[3][left[1]]))

    def test_rollback_with_identical_rows_still_requires_a_new_check_for_the_loser(self):
        start = self.states[106]
        for winner, loser in permutations((self.first, self.second)):
            one, two = (["Decide", *job[1:3], "Replace"] for job in (winner, loser))
            _, chosen, *_ = self.apply(start, "owner", one, "winner")
            self.refuse(chosen, "owner", two)
            _, restored, *_ = self.apply(chosen, "owner", ["Rollback", "winner"], "rollback")
            self.assertEqual(restored[1][2:], start[1][2:])
            for state in (chosen, restored):
                self.assertEqual(self.apply(state, "owner", one), ("Recalled", state, ["Quiet"], chosen[3][one[1]]))
                self.refuse(state, "owner", two)
                for read in ("reader-a", "reader-b"):
                    k, same, e, d = self.apply(state, "runner", ["Refresh"], read)
                    receipt = dict(kind=k, effect=e, details=d, run=self.run_id)
                    view = task_probe.isolated(task_worker, receipt=receipt, read=read, run=self.run_id, cached=None)
                    self.assertEqual(same, state)
                    self.assertEqual([view["revision"], view["base"], view["manifest"]], state[1][:3])
            _, heard, *_ = self.apply(restored, "agent", ["Event", restored[0][2][1], "rollback", "include-waiting"])
            _, asked, offer, _ = self.apply(heard, "agent", ["Step"])
            self.refuse(asked, "helper", ["Answer", offer[1], ["Define", "local-20", [], loser[4]]])
            answer = ["Answer", offer[1], ["Define", "rollback", [], loser[4]]]
            _, proposed, *_ = self.apply(asked, "helper", answer, "again")
            fresh = ["Decide", "again", "new-check", "Replace"]
            self.refuse(proposed, "owner", two, fresh)
            self.refuse(proposed, "runner", ["Check", loser[1]])
            _, tested, _, details = self.apply(proposed, "runner", ["Check", "again"], "new-check")
            self.assertEqual(details[4:], loser[4:])
            _, asked, offer, _ = self.apply(tested, "agent", ["Step"])
            _, ready, *_ = self.apply(asked, "helper", ["Answer", offer[1], ["Rests"]])
            self.refuse(ready, "owner", two, ["Decide", "again", loser[2], "Replace"],
                        ["Decide", loser[1], "new-check", "Replace"])
            kind, done, *_ = self.apply(ready, "owner", fresh, "new-writer")
            self.assertEqual((kind, done[1][:2]), ("Adopted", [4, "new-writer"]))
            self.assertEqual(done[3]["again"][3], [3, "rollback"])
            self.assertNotIn(loser[1], done[3])

    def test_a_new_input_can_preempt_both_choices(self):
        start = self.states[106]
        event = ("agent", ["Event", start[0][2][1], "local-20", "query"], "input")
        choices = [("owner", ["Decide", *job[1:3], "Replace"], job[1] + "-choice")
                   for job in (self.first, self.second)]
        for order in permutations([event, *choices]):
            state, kinds = start, []
            for command in order:
                kind, state, *_ = self.apply(state, *command)
                kinds.append(kind)
            expected = "Hear" if order[0] == event else "Adopted"
            self.assertEqual(kinds, [expected, "Ignored", "Ignored"])
            self.assertEqual(state[2], [])
            self.assertEqual(len(state[3]) - len(start[3]), kinds.count("Adopted"))

    def test_if_both_arrive_before_pause_a_replacement_still_finds_both(self):
        pause = ("helper", self.rows[104]["signal"], "pause")
        choices = [("owner", ["Decide", *job[1:3], "Replace"], job[1] + "-choice")
                   for job in (self.first, self.second)]
        for order in permutations([pause, *choices]):
            state = self.states[103]
            eligible = order[order.index(pause)+1:]
            for command in order:
                kind, state, *_ = self.apply(state, *command)
                if command == pause:
                    self.assertEqual(kind, "Pause")
                elif eligible and command == eligible[0]:
                    self.assertEqual(kind, "Adopted")
                    self.assertEqual(state[1][1], command[2])
                else:
                    self.assertEqual(kind, "Ignored")
            if not eligible:
                self.assertEqual(state, self.states[106])
                self.assertEqual(self.apply(state, *choices[0][:2], "retry")[0], "Adopted")

    def test_reader_requires_both_ordered_results_and_the_matching_base(self):
        for n in (97, 101, 103, 106):
            for field in ("base", "parent", "program", "history"):
                receipt = self.receipt(n)
                facts, _, pair = receipt["state"]
                if field == "base":
                    pair[1] = "other"
                elif field == "parent":
                    pair[3][3 if n != 97 else 2] = pair[2][2]
                elif field == "program":
                    pair[3][4 if n != 97 else 3] = pair[2][4]
                else:
                    facts[3][1] = facts[3][1][2]
                with self.assertRaises(ValueError):
                    task_worker.inspect(receipt, self.run_id, f"local-{n}")

    def test_a_consistently_relabelled_check_needs_the_earlier_trace(self):
        rows = deepcopy(self.rows)
        receipt = rows[105]["receipt"]
        facts, _, pair = receipt["state"]
        # 100 is the refused duplicate of 99. One read has no way to see that.
        pair[3][2] = facts[3][1][2][1][2][2] = "local-100"
        pairs = task_worker.inspect(receipt, self.run_id, "local-106")
        self.assertEqual(pairs, ["Alternatives", self.first[1:3], ["local-95", "local-100"]])
        self.refuse(self.states[106], "owner", ["Decide", *pairs[2], "Replace"])
        with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
            gslt_probe.execute(self.path, self.header, saved=iter(rows))

    def test_both_offers_and_decision_survive_losing_the_winning_receipt(self):
        self.assertEqual(self.result["observations"], 208)
        self.assertEqual(self.result["queries"], [[1, ["A"]], [2, ["A", "C"]], [3, ["A", "D"]]])
        self.assertEqual(self.result["rival"], ["Unknown", *self.first[1:3]])
        record = self.result["outcomes"][1][1]
        self.assertEqual(record[1:], ["local-110", "Adopted", [1, "local-20"], [2, "local-110"]])
        for n in (111, 151, 195):
            self.assertEqual(self.receipt(n)["details"], record)
        self.assertEqual(self.receipt(202)["details"][2], record)
        self.assertEqual(self.result["final"], ["AwaitOwner", "local-184", "local-188"])
        self.assertEqual(self.states[208][2][4], self.first[4])
        self.assertEqual(self.states[208][2][5][-1], ["Replace", ["Ids", ["A", "C", "D"]], []])
        for kind in ("Adopted", "Started", "Recorded"):
            self.assertEqual(sum(r["receipt"]["kind"] == kind for r in self.rows), 2)

    def test_keep_and_augment_offline(self):
        for choice, count in (("Keep", 187), ("Augment", 208)):
            result = gslt_probe.drive(self.path.parent / choice, choice, protocol="task-race")
            self.assertEqual(result["observations"], count)
            self.assertEqual(result["queries"][1][1], ["A"])
            if choice == "Keep":
                self.assertEqual(result["rival"][1][2], "Kept")
                self.assertEqual(result["outcomes"][1][1][2], "Kept")
            else:
                self.assertEqual(result["rival"], ["Unknown", *self.first[1:3]])

    def test_replay_requires_each_verdict_and_the_exact_winning_program(self):
        def verify(rows):
            gslt_probe.execute(self.path, self.header, saved=iter(rows))
        for n in (84, 88, 95, 99, 106, 110, 111, 112, 148, 151, 188, 202, 207):
            with self.assertRaises(ValueError):
                verify(self.rows[:n-1])
            rows = self.rows.copy()
            rows[n-1] = dict(rows[n-1], status="pending")
            with self.assertRaises(ValueError):
                verify(rows)
        for n in (99, 110, 111, 112, 202):
            rows = deepcopy(self.rows)
            receipt = rows[n-1]["receipt"]
            if n == 99:
                receipt["details"][4] = self.first[4]
            elif n == 110:
                receipt["details"][-1] = self.first[4]
            elif n == 112:
                receipt["kind"] = "Adopted"
            else:
                record = receipt["details"] if n == 111 else receipt["details"][2]
                record[0][1:3] = self.first[1:3]
            with self.assertRaisesRegex(ValueError, "unexpected deploy receipt"):
                verify(rows)
