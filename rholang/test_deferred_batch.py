"""A late index write must never publish a page for a different MM2 question."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import batch_worker, deferred_batch, evidence, gslt, gslt_probe, helpers, index_cost, page_cost, paged_batch


class DeferredTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.directory = Path(tmp.name) / "paged"
        gslt_probe.drive(cls.directory, "Replace", protocol="paged-batch")
        cls.seed, cls.run_id, cls.command, cls.view = index_cost.fixture(cls.directory, 100)
        cls.first, _ = cls.step(cls.seed, cls.command, "note", "Note")
        cls.pending, cls.resume, cls.repair = page_cost.prepare(cls.first, cls.run_id, repair=True)
        cls.second, _ = cls.step(cls.pending, cls.resume, "next", "Note")
        cls.path = Path(tmp.name) / "deferred"
        cls.report = gslt_probe.drive(cls.path, "Replace", protocol="deferred-batch")
        cls.header, *cls.rows = helpers.read(cls.path / "trace.jsonl")

    @classmethod
    def step(cls, state, command, name, kind=None):
        return index_cost.step(state, cls.run_id, "runner", command, name, kind or command[0])

    def observe(self, state, command=None):
        same, receipt = self.step(state, command or ["LastBatch"], "read")
        self.assertEqual(same, state)
        return receipt["details"][1]

    def advance(self, state, writer, i):
        after, receipt = self.step(state, ["IndexBatch", writer, str(i)], f"write-{writer}-{i}")
        self.assertEqual(after[:5], state[:5])
        return after, receipt["details"][1]

    def test_only_the_index_route_takes_the_archive_and_never_takes_the_cell(self):
        source = deferred_batch.install(self.run_id, evidence.KEYS)
        self.assertNotRegex(source, r"findBatch|splitPast|countNext|PAGE_WIDTH|PEEK|COMPLETED_BATCH|RUN_ID|\w+_PK")
        self.assertEqual(source.count("cell!("), 2)
        self.assertEqual(source.count(" <- cell)"), 1)
        self.assertEqual(source.count(" <- archive)"), 1)
        self.assertEqual(source.count("@saved <<- cell & @previous <<- archive)"), 2)
        self.assertIn("for (@previous <- archive)", source)
        self.assertIn("for (@facts, _, _, _, @saved <<- cell)", source)
        self.assertIn("items.length() == 16", source)
        self.assertIn("skipped == 16", source)
        self.assertNotIn("archive", source.split('["' + self.run_id + '", signal] =>')[1])
        with self.assertRaisesRegex(ValueError, "local only"):
            gslt_probe.drive(self.path, "Replace", protocol="deferred-batch", shard=True)

    def test_matched_note_fixtures_have_identical_live_inputs_and_outputs(self):
        for turns in (0, 1, 10, 100):
            terms, command, receipt = index_cost.note_pair(self.directory, turns, self.run_id, evidence.KEYS)
            self.assertEqual(command, self.command)
            self.assertEqual(receipt["details"], ["local-150", ["Ids", ["A", "D"]], []])
            lines = [next(line for line in source.splitlines() if line.startswith("  cell!(["))
                     for source in terms.values()]
            self.assertEqual(lines[0], lines[1])
            before = json.loads("[" + lines[0][len("  cell!("):-3] + "]")
            self.assertEqual(before[2][:4], ["NextCall", *command[1:]])
            self.assertEqual(before[4], [])
            self.assertEqual(receipt["state"], self.step([*before, []], command, "x", "Note")[0][:3])
            self.assertIn("splitPast!", terms["inline"])
            self.assertNotIn("splitPast!", terms["deferred"])

    def test_smoke_cases_reach_decimal_keys_after_note_and_match_both_page_ends(self):
        writer = "a" * 128
        for turns, last in ((0, 1), (1, 1), (10, 2), (100, 19)):
            terms, _, _ = index_cost.note_pair(self.directory, turns, self.run_id, evidence.KEYS, include_direct=True)
            self.assertEqual(set(terms), {"inline", "deferred", "direct"})
            self.assertIn("contract directPage(", terms["direct"])
            checks = {k: list(index_cost.page_checks(self.directory, turns, self.run_id, k, writer)) for k in terms}
            for cases in checks.values():
                for signal, _ in cases:
                    gslt.Call(signal).term(self.run_id, "rho:id:" + "a" * 54)
            for i in range(last):
                self.assertEqual(checks["deferred"][i], (["IndexBatch", writer, str(i)],
                                                         ["Indexing", writer, str(i+1)]))
            self.assertEqual(checks["deferred"][last], (["IndexBatch", writer, str(last)], ["Indexed", writer]))
            self.assertEqual(checks["inline"], checks["deferred"][last+1:])
            for i, flag in ((0, "More"), (1, "End")):
                signal, page = checks["inline"][i]
                self.assertEqual(page[:4], ["Page", writer, str(i * last), last+1])
                self.assertEqual(checks["direct"][i], (signal, ["Slice", writer, page[2], flag, *page[4:]]))

    def test_cold_restart_after_page_zero_and_live_step_measures_all_archive_writes(self):
        self.assertEqual(index_cost.compare(self.directory), dict(
            first=dict(entries=318, inline_cell=13357, inline_archive=8974, deferred_cell=15446,
                       index_steps=20, largest_write=12586, final_write=8998, total_writes=207962),
            repair=dict(entries=320, inline_cell=13938, inline_archive=9290, deferred_cell=16038,
                        index_steps=20, largest_write=12927, final_write=9314, total_writes=214703)))

    def test_duplicate_workers_never_skip_a_position_or_read_a_partial_result(self):
        state = self.first
        for i in range(20):
            progress = ["Indexing", "note", str(i)]
            self.assertEqual(self.observe(state), progress)
            self.assertEqual(self.observe(state, ["BatchPage", "note", "0"]), progress)
            for key in ("00", "-1", [], str(i+1)):
                self.assertEqual(self.step(state, ["IndexBatch", "note", key], "early")[0], state)
            before = deepcopy(state)
            after, result = self.advance(state, "note", i)
            self.assertEqual(before, state)
            self.assertEqual(self.advance(after, "note", i), (after, result))
            if i < 19:
                self.assertEqual(result, ["Indexing", "note", str(i+1)])
                self.assertEqual(len(after[5][2][-1]), i+1)
            state = after
        self.assertEqual(result, ["Indexed", "note"])
        self.assertEqual(self.observe(state)[:4], ["Page", "note", "0", 20])
        self.assertEqual(self.advance(state, "note", 20), (state, result))

    def test_late_start_walks_newer_entries_in_bounded_steps(self):
        # Replay the old installation's commands through the new live route.
        # Do not index the pair at 104 until 100 further turns have completed.
        header, *rows = helpers.read(self.directory / "trace.jsonl")
        roles = {key: role for role, key in header["keys"].items()}
        state = deferred_batch.initial()
        for row in rows[1:150]:
            _, state, _, _ = deferred_batch.transition(
                state, roles[row["signer"]], row["signal"], row["deploy"], run=self.run_id)
        for n in range(100):
            for i, (actor, command, kind) in enumerate(page_cost.query(state[0][2][1])):
                state, _ = index_cost.step(state, self.run_id, actor, command, f"query-{n}-{i}", kind)
        for i in range(19):
            state, _ = self.advance(state, "local-104", i)
            self.assertEqual(state[5][2][0], "Seek")
            self.assertEqual(page_cost.entries(state[5][2][1]), 317 - 16*(i+1))
        state, answer = self.advance(state, "local-104", 19)
        self.assertEqual(answer, ["Indexed", "local-104"])
        self.assertEqual(self.observe(state), rows[104]["receipt"]["details"][1])

    def test_all_orders_of_old_and_new_index_commands_and_repair_at_every_position(self):
        current = self.pending
        for i in range(20):
            self.assertEqual(self.observe(current)[0], "Continue")
            for order in permutations(("old", "note", "new", "read")):
                state = current
                for action in order:
                    replaced = state[4][4] == "next"
                    if action == "note":
                        before = state[5]
                        state, _ = self.step(state, self.resume, "next", "Note")
                        self.assertEqual(state[5], before)
                        self.assertEqual(self.observe(state), ["Indexing", "next", "0"])
                    elif action == "read":
                        record = self.observe(state, ["BatchPage", "note", "0"])
                        if replaced:
                            self.assertEqual(record, ["Displaced", "note", "0", "next"])
                        else:
                            self.assertEqual(record[0], "Page" if state[5][1:2] == [20] else "Indexing")
                    else:
                        writer, pos = ("note", i) if action == "old" else ("next", 0)
                        after, result = self.advance(state, writer, pos)
                        if writer != state[4][4]:
                            self.assertEqual(after, state)
                            self.assertEqual(result, ["Displaced", writer, str(pos), state[4][4]])
                        state = after
                self.assertEqual(state[:5], self.second[:5])
                if state[5][:1] == ["next"]:
                    self.assertEqual(state[5][2][-1]["0"][:2], ["next", "0"])
                    self.assertEqual(state, self.advance(self.second, "next", 0)[0])
                else:
                    self.assertEqual(self.observe(state), ["Indexing", "next", "0"])
            current, _ = self.advance(current, "note", i)

    def test_old_write_finishing_after_note_is_invisible_to_replacements(self):
        # Pause an index command after taking archive and peeking at the old
        # cell. No newer index can take archive until this one restores it.
        old = self.pending
        new = self.second
        for i in range(20):
            old, _ = self.advance(old, "note", i)
            late = [*self.second[:5], old[5]]
            self.assertEqual(self.observe(late), ["Indexing", "next", "0"])
            self.assertEqual(self.advance(late, "next", 0)[0], self.advance(self.second, "next", 0)[0])
            self.assertEqual(self.advance(new, "note", i)[0], new)
            new, _ = self.advance(new, "next", i)
        self.assertEqual(self.observe(new)[:4], ["Page", "next", "0", 20])
        self.assertEqual(self.observe(new, ["BatchPage", "note", "1"]), ["Displaced", "note", "1", "next"])

    def test_peeking_before_taking_archive_would_erase_the_repair_progress(self):
        # Negative control. An old command peeks at the cell and then stops.
        # In the gap a repair both completes and successfully indexes page zero.
        snapshot = self.pending[:5]
        live, _ = self.advance(self.second, "next", 0)
        self.assertEqual(self.observe(live), ["Indexing", "next", "1"])
        # Let that old command take the NEW archive with its OLD snapshot.
        stale, _ = self.advance([*snapshot, live[5]], "note", 0)
        self.assertEqual(self.observe([*live[:5], stale[5]]), ["Indexing", "next", "0"])
        # Taking archive first excludes this combination. A delayed request
        # now sees the new writer and returns the actual archive unchanged.
        self.assertEqual(self.advance(live, "note", 0), (live, ["Displaced", "note", "0", "next"]))

    def test_wrong_role_and_injected_page_contents_cannot_write_an_index(self):
        self.assertEqual(self.observe(deferred_batch.initial()), [])
        for role in ("owner", "helper", "agent"):
            for command in (["IndexBatch", "note", "0"], ["LastBatch"], ["BatchPage", "note", "0"]):
                self.assertEqual(deferred_batch.transition(self.first, role, command, "x", run=self.run_id),
                                 ("Ignored", self.first, ["Quiet"], []))
        self.assertEqual(self.step(self.first, ["IndexBatch", "note", "0", ["User", "other"]],
                                   "inject", "Ignored")[0], self.first)

    def test_broken_history_or_counter_cannot_undo_note_or_reopen_the_call(self):
        for fault in ("history", "check", "counter"):
            state = deepcopy(self.first)
            if fault == "history":
                state[0][3][1][2][2] = ["Broken"]
            elif fault == "check":
                state[4][3] = "other"
            else:
                state[4][0] = ["Broken"]
            broken, result = self.advance(state, "note", 0)
            self.assertEqual(result, ["Incomplete"])
            self.assertEqual(self.observe(broken), ["Incomplete"])
            self.assertEqual(self.step(broken, self.command, "retry", "Ignored")[0], broken)
            index_cost.step(broken, self.run_id, "agent", ["Step"], "live", "Ask")

    def test_worker_requires_verified_progress_for_its_own_writer(self):
        receipt = self.rows[86]["receipt"]
        self.assertEqual(batch_worker.index_request(receipt, self.header["run"], "local-87", "local-86"),
                         ["IndexBatch", "local-86", "0"])
        for value in ("", "00", "1.0", [], "-1", "٠"):
            changed = deepcopy(receipt)
            changed["details"][1][2] = value
            with self.assertRaises(ValueError):
                batch_worker.index_request(changed, self.header["run"], "local-87", "local-86")
        with self.assertRaises(ValueError):
            batch_worker.index_request(receipt, self.header["run"], "local-87", "other")
        with self.assertRaises(ValueError):
            batch_worker.recover(receipt, self.header["run"], "local-87")

    def test_replay_refuses_missing_fabricated_and_unsettled_writes(self):
        self.assertEqual(self.report["observations"], 210)
        for n in (87, 88, 89, 107, 108, 109):
            for fault in ("missing", "pending", "changed"):
                rows = self.rows.copy()
                rows[n-1] = deepcopy(rows[n-1])
                if fault == "missing":
                    del rows[n-1]
                elif fault == "pending":
                    rows[n-1]["status"] = "pending"
                else:
                    rows[n-1]["receipt"]["details"][1][1] = "other"
                with self.assertRaises(ValueError):
                    gslt_probe.execute(self.path, self.header, saved=iter(rows))
        with self.assertRaisesRegex(ValueError, "wrong deploy term"):
            gslt_probe.execute(self.path, dict(self.header, protocol="paged-batch"), saved=iter(self.rows))


if __name__ == "__main__":
    unittest.main()
