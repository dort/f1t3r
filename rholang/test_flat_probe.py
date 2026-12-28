"""Offline flat repair replay, loss after Check and old workers with unary counters."""
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import direct_batch, evidence, flat_adapter, flat_batch, flat_cost, flat_probe, flat_worker, gslt_probe
from . import helpers, index_cost, task_model, task_probe, task_tool
from .flat_batch import encode
from .protocol import check_receipt
from .test_gslt import emitted


class RepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name) / "paged"
        gslt_probe.drive(cls.base, "Replace", protocol="paged-batch")
        cls.report, cls.rows = flat_probe.compare(cls.base)
        cls.replies = {r["deploy"]: r["receipt"] for r in cls.rows}
        seed, cls.original_run, _, _ = index_cost.fixture(cls.base, 100)
        cls.run_id = cls.replies["note"]["run"]
        cls.states = {}
        state = encode(seed[:5])
        for row in cls.rows:
            _, state, _, _ = flat_adapter.transition(
                state, row["actor"], row["signal"], row["deploy"], run=cls.run_id)
            cls.states[row["deploy"]] = state

    def apply(self, state, actor, signal, writer):
        return flat_adapter.transition(state, actor, signal, writer, run=self.run_id)

    def test_all_lengths_start_with_the_same_four_public_replies_and_finish_once(self):
        for turns, entries, number, size in ((0, 20, 10, 2178), (1, 23, 12, 2245),
                                            (10, 50, 30, 2848), (100, 320, 210, 8879)):
            with self.subTest(turns=turns):
                report, rows = flat_probe.compare(self.base, turns)
                self.assertEqual(report, dict(turns=turns, question=number, next_question=number+1,
                                              entries=entries, read_bytes=size, observations=18, max_depth=11,
                                              action=["Continue", "local-150", "repair", "retest"],
                                              second=["next", ["Ids", ["A", "D"]]], decisions=2,
                                              pending=["AwaitOwner", "repair", "retest"]))
                self.assertEqual(flat_probe.compare(self.base, turns, saved=rows)[0], report)
                _, command, note = flat_cost.note_fixture(self.base, turns, self.run_id, evidence.KEYS)
                prefix = [("runner", command, note), *flat_cost.following(self.base, turns, self.run_id, "note")]
                for row, (role, signal, expected) in zip(rows[:4], prefix, strict=True):
                    self.assertEqual((row["actor"], row["signal"]), (role, signal))
                    check_receipt(row["receipt"], expected)

    def test_model_and_replacement_only_receive_their_own_observation(self):
        with patch.object(task_probe, "isolated", wraps=task_probe.isolated) as isolated:
            flat_probe.compare(self.base, saved=self.rows)
        calls = [c for c in isolated.call_args_list if c.args[0] in (task_model, flat_worker)]
        proposal, resume = calls
        self.assertEqual(proposal.kwargs, dict(offer=self.replies["step"]["effect"], batch=True, flat=True))
        self.assertEqual(resume.kwargs, dict(receipt=self.replies["resume"], run=self.run_id, read="resume"))
        self.assertEqual(self.states["retest"], self.states["resume"])
        self.assertEqual(self.states["step"], self.states["unary"])
        self.assertEqual(self.states["early"], self.states["resume"])
        self.assertEqual(self.states["next"], self.states["duplicate"])

    def test_emitted_flat_rewrites_on_the_three_private_copies(self):
        source = flat_batch.install(self.run_id, evidence.KEYS)
        arms = source.split("match [actor, facts, signal] {")[1].split("_ =>")[0].strip().splitlines()

        def rewrite(actor, facts, signal):
            result, = [r for arm in arms if (r := emitted(arm.strip(), actor, facts, signal))]
            return result

        facts, store, job = self.states["repair"][:3]
        # compare in task_tool.rho starts three trials at a private Ask
        # with the actual Past and counter but no pending proposal call.
        copy = ["State", ["Turn", ["Think"]], facts[2], facts[3], ["Ready"]]
        kind, asked, offer, _ = rewrite("agent", copy, ["Step"])
        self.assertEqual((kind, offer), ("Ask", ["AskModel", 211, facts[3][1]]))
        original = task_tool.select(store[2][4][3], store[4])
        proposed = task_tool.select(job[2][3][3], store[4])
        for mode, want, shadow in self.replies["retest"]["details"][-1]:
            result = proposed if mode == "Replace" else original
            self.assertEqual((want, shadow), (result, proposed if mode == "Augment" else []))
            act, pending, _, _ = rewrite("helper", asked, ["Answer", 211, ["Wants", "open_tasks"]])
            note, after, effect, _ = rewrite("helper", pending, ["Result", 211, "open_tasks", result])
            again, _, prompt, _ = rewrite("agent", after, ["Step"])
            self.assertEqual((act, note, effect, again), ("Act", "Note", ["Quiet"], "Ask"))
            self.assertEqual(prompt, ["AskModel", 212, [["Did", "open_tasks", want], *facts[3][1]]])
        self.assertEqual(self.states["retest"][0][4], ["Tool", 210, "open_tasks"])

    def test_script_refuses_an_old_counter_or_a_missing_witness(self):
        offer = deepcopy(self.replies["step"]["effect"])
        for number in (["Next", ["Zero"]], 210.0, True, -1, 2**63):
            with self.assertRaises(ValueError):
                task_model.propose(["AskModel", number, offer[2]], flat=True, batch=True)
        offer[2][3] = offer[2][3][:1]
        with self.assertRaisesRegex(ValueError, "counterexample"):
            task_model.propose(offer, flat=True, batch=True)

    def test_missing_pending_or_wrong_receipts_stop_before_the_remaining_call(self):
        for i in (6, 7, 10, 12, 17):
            for rows in (self.rows[:i], [*self.rows[:i], dict(self.rows[i], status="pending"), *self.rows[i+1:]]):
                with self.assertRaises(ValueError):
                    flat_probe.compare(self.base, saved=rows)
        with self.assertRaisesRegex(ValueError, "extra observation"):
            flat_probe.compare(self.base, saved=[*self.rows, None])
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, saved=[dict(self.rows[0], installation_sha256="0"*64), *self.rows[1:]])
        for key in ("first", "complete", "retest", "decision"):
            with self.assertRaises(ValueError):
                flat_worker.resume(self.replies[key], self.run_id, key)

    def test_old_answer_bad_counters_and_false_equivalence(self):
        state = self.states["step"]
        answer = self.rows[5]["signal"]
        self.assertIn('["Answer", 210,', flat_adapter.term(answer, self.run_id, flat_probe.URI))
        self.assertEqual(self.rows[4]["signal"][1][0], "Next")
        for n in (209, 211, "210", self.rows[4]["signal"][1]):
            self.assertEqual(self.apply(state, "helper", ["Answer", n, answer[2]], "wrong"),
                             ("Ignored", state, ["Quiet"], []))
        for n in (-1, 2**63, True, False, 210.0, None, {}):
            with self.assertRaises(ValueError):
                flat_adapter.term(["Answer", n, answer[2]], self.run_id, flat_probe.URI)
        rows = deepcopy(self.rows)
        rows[5]["signal"][1] = 210.0
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, saved=rows)

    def test_read_rejects_mixed_writers_changed_rows_and_reordered_results(self):
        def wrong(path, value):
            receipt = deepcopy(self.replies["resume"])
            leaf = receipt["details"]
            for i in path[:-1]:
                leaf = leaf[i]
            leaf[path[-1]] = value
            with self.assertRaises(ValueError, msg=path):
                flat_worker.resume(receipt, self.run_id, "resume")

        for path, value in (
            ((0,), "retest"), ((1, 1), 209), ((1, 1), 210.0), ((1, 2, 0), 1),
            ((1, 2, 1), "local-20"), ((1, 2, 4, 3, 1), "done"), ((1, 3, 0, 2), ["Ids", ["A"]]),
            ((1, 3, 1, 2, 5, 1), "waiting"), ((1, 4, 1), "draft"), ((1, 4, 2), "check"),
            ((1, 4, 3), "different"), ((1, 4, 5, 2, 1, 1), ["A", "D", "C"]),
            ((1, 5), ["fake", ["Ids", ["A", "D"]]]),
        ):
            wrong(path, value)
        past = self.replies["resume"]["details"][1][3]
        wrong((1, 3), [past[1], past[0], *past[2:]])
        offers = [(i, e[2][1][2]) for i, e in enumerate(past) if e[:2] == ["Did", "send.0"]]
        self.assertEqual([o[4] for _, o in offers], [7, 2])
        self.assertNotEqual(self.original_run, self.run_id)
        for index, offer in offers:
            self.assertEqual(past[index][2][1][1], self.original_run)
            for counter in (["Zero"], offer[4] + 1, float(offer[4])):
                wrong((1, 3, index, 2, 1, 2, 4), counter)

    def test_relabeling_a_historical_confirmation_with_the_new_run_fails_replay(self):
        rows = deepcopy(self.rows)
        past = rows[7]["receipt"]["details"][1][3]
        confirmation = next(e[2] for e in past if e[:2] == ["Did", "send.0"])
        confirmation[1][1] = self.run_id
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, saved=rows)

    def test_plausible_read_alone_cannot_authenticate_the_check_writer(self):
        rows = deepcopy(self.rows)
        changed = rows[7]["receipt"]
        changed["details"][1][4][2] = "different"
        call = flat_worker.resume(changed, self.run_id, "resume")
        state = self.states["retest"]
        self.assertEqual(self.apply(state, "runner", call, "late"), ("Ignored", state, ["Quiet"], []))
        with self.assertRaises(ValueError):
            flat_probe.compare(self.base, saved=rows)

    def test_two_workers_and_a_peek_never_repeat_the_second_result(self):
        command = self.report["action"]
        for order in permutations(("one", "two", "peek")):
            state = self.states["retest"]
            winner = None
            for writer in order:
                peek = writer == "peek"
                kind, state, effect, details = self.apply(state, "runner", ["LastBatch"] if peek else command, writer)
                self.assertEqual(effect, ["Quiet"])
                if peek:
                    if winner is None:
                        self.assertEqual(details[1], self.replies["resume"]["details"][1])
                    else:
                        self.assertEqual(details[1][:3], ["Slice", winner, "0"])
                elif winner is None:
                    winner = writer
                    self.assertEqual(kind, "Note")
                else:
                    self.assertEqual(kind, "Ignored")
            self.assertEqual(state[:4], self.states["next"][:4])
            self.assertEqual(state[4][-1], winner)
            self.assertEqual(flat_adapter.read(state, ["BatchPage", "note", "19"]),
                             ["Displaced", "note", "19", winner])

    def test_refuse_a_broken_pending_wait_and_role_before_recovery(self):
        state = self.states["retest"]
        for role in ("agent", "owner", "helper"):
            self.assertEqual(self.apply(state, role, ["LastBatch"], "read"), ("Ignored", state, ["Quiet"], []))
        for path, replacement in (((0, 2), ["At", 210]), ((0, 4, 1), ["Next", 209]), ((2, 3), "old"),
                                  ((2, 4), ["Lesson", "repair"]), ((0, 3, 1, 0), ["Rested"])):
            broken = deepcopy(state)
            leaf = broken
            for i in path[:-1]:
                leaf = leaf[i]
            leaf[path[-1]] = replacement
            self.assertEqual(flat_adapter.read(broken, ["LastBatch"]), ["Incomplete"])


class FlatHistoryTests(unittest.TestCase):
    def test_replay_all_direct_choices_including_holds_decisions_and_rollback(self):
        with TemporaryDirectory() as tmp:
            for choice in ("Keep", "Augment", "Replace"):
                path = Path(tmp) / choice
                gslt_probe.drive(path, choice, protocol="direct-batch")
                header, *rows = helpers.read(path / "trace.jsonl")
                roles = {key: role for role, key in header["keys"].items()}
                state = direct_batch.initial()
                flat = encode(state)
                holds, decisions, restored = [], [], []
                for row in rows[1:]:
                    role = roles[row["signer"]]
                    cmd, deploy, run = row["signal"], row["deploy"], header["run"]
                    flat_adapter.term(encode(cmd), run, flat_probe.URI)
                    state, flat, actual = flat_adapter.paired(state, flat, role, cmd, deploy, run)
                    check_receipt(actual, encode(row["receipt"]))
                    if actual["kind"] == "Held":
                        holds.append(flat[2][1][4])
                        for signal in (["Step"], ["Start", flat[2][1]], ["Confirm", deploy, []]):
                            for actor in roles.values():
                                self.assertEqual(flat_adapter.transition(flat, actor, signal, "late", run=run),
                                                 ("Ignored", flat, ["Quiet"], []))
                    if actual["kind"] in ("Kept", "Adopted"):
                        decisions.append(deploy)
                    if actual["kind"] == "Restored":
                        restored.append(flat[1][:2])
                self.assertEqual(holds, [2, 7])
                self.assertEqual(len(decisions), 2)
                self.assertEqual(restored, [] if choice == "Keep" else [[3, "local-150"]])
