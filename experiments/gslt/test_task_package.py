"""Compare settled publication reports with independently read local copies."""
from collections import Counter
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rholang import package_worker, task_package
from rholang.test_task_package import control, ready
from . import task_changes
from .check_row_evidence import compare_actions


def cases(root):
    run, start, decision, _, _ = control()
    workers = task_package.WORKERS
    # Short symbols identify the entire candidate (including its scope)
    # and the rollback manifest. This test uses just one installation.
    _, base, comparison, _ = start[2]
    scope = [base, *comparison[1:3]]
    parts = {"candidate": [run, scope, comparison[4]], "rollback": [run, start[1][2]]}
    for mask in range(4):
        directory = root / str(mask)
        directory.mkdir()
        for bit, (name, term) in enumerate(parts.items()):
            if mask & (1 << bit):
                (directory / name).write_bytes(package_worker.encode(term))

    for statuses in product(("Unknown", "Ready", "Missing"), repeat=3):
        state = start
        facts = [("Paused", *scope, "program", "original")]
        for worker, status in zip(workers, statuses, strict=True):
            if status == "Unknown":
                continue
            writer = "by-" + worker
            cmd = ready(state, worker)
            kind, state, *_ = task_package.transition(state, worker, cmd, writer, run=run)
            assert kind == "Reported"
            facts.append(("Ready", worker, writer, *scope, "program", "original"))
            if status == "Missing":
                cmd = ["Missing", *scope, writer]
                kind, state, *_ = task_package.transition(state, worker, cmd, "lost-" + worker, run=run)
                assert kind == "Reported"
            facts.append(("Latest", worker, state[2][3][worker][1]))
        kind, *_ = task_package.transition(state, "owner", decision, "choice", run=run)
        reported = kind == "Adopted"
        yield [("Require", "Reports"), *facts], reported

        kind, _, effect, details = task_package.transition(state, "runner", ["Inspect"], "read", run=run)
        receipt = dict(run=run, kind=kind, effect=effect, details=details, state=state[:3])
        checks = {(w, m): package_worker.verify(receipt, run, "read", w, root / str(m))
                  for w in workers for m in range(4)}
        for masks in product(range(4), repeat=3):
            count = 0
            view = [("Require", "Files"), *facts]
            for worker, mask in zip(workers, masks, strict=True):
                if mask & 1:
                    view.append(("Candidate", worker, "program"))
                if mask & 2:
                    view.append(("Rollback", worker, "original"))
                check = checks[worker, mask]
                if check["reports"][worker][0] == "Ready" and not check["missing"]:
                    count += 1
            yield view, count >= 2


class PackageEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            cls.views = list(cases(Path(tmp)))

    def test_two_reports_do_not_establish_two_readable_copies(self):
        pairs = Counter()
        for view, answer in self.views:
            if view[0][1] == "Reports":
                reported = answer
            else:
                pairs[reported, answer] += 1
        self.assertEqual(pairs, {(True, True): 34, (True, False): 414, (False, False): 1280})

    def test_two_reports_and_two_readable_copies_can_name_different_workers(self):
        # The earlier specification can read all three directories at selection.
        # It needs no reports. Use its own package format and activation check.
        model = task_changes.initial()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            task_changes.propose(model, "old", 0, "create", task_changes.draft("open"))
            task_changes.test_draft(model, "old")
            for worker in task_changes.WORKERS:
                task_changes.publish(model, "old", root, worker)
            self.assertEqual(task_changes.activate(model, "old", root), "activated")
            model["rows"].append(["C", "waiting"])
            task_changes.propose(model, "new", 1, "include-waiting", task_changes.draft("open", "waiting"))
            task_changes.test_draft(model, "new")
            files = list(task_changes.required(model, "new"))
            self.assertEqual(len(files), 2)
            available = {}
            for masks in product(range(4), repeat=3):
                for worker, mask in zip(task_changes.WORKERS, masks, strict=True):
                    for bit, (name, data) in enumerate(files):
                        (root / worker / name).write_bytes(data if mask & (1 << bit) else data[:-1])
                copies = set(task_changes.copies(model, "new", root))
                outcome = task_changes.activate(task_changes.snapshot(model), "new", root)
                self.assertEqual(outcome, "activated" if len(copies) >= 2 else "incomplete")
                available[masks] = copies

        counts = Counter()
        for view, answer in self.views:
            if view[0][1] == "Reports":
                reported = answer
                continue
            present = {(kind, worker) for kind, worker, *_ in view}
            masks = tuple(int(("Candidate", w) in present) + 2 * int(("Rollback", w) in present)
                          for w in task_changes.WORKERS)
            latest = {fact[1:3] for fact in view if fact[0] == "Latest"}
            current = {fact[1] for fact in view if fact[0] == "Ready" and fact[1:3] in latest}
            self.assertEqual(answer, len(current & available[masks]) >= 2)
            counts[reported, len(available[masks]) >= 2, answer] += 1
        self.assertEqual(counts, {(True, True, True): 34, (True, True, False): 36, (True, False, False): 378,
                                  (False, True, False): 200, (False, False, False): 1080})

    @unittest.skipUnless(os.getenv("MORK_BIN"), "set MORK_BIN for the independent publication check")
    def test_each_pair_needs_two_current_writers_and_both_parts_per_worker(self):
        scenarios = [(facts, ("Pair",) if answer else None) for facts, answer in self.views]
        # Two complete workers and a silent third. Withhold every input
        # in turn, then change every field on each report and file.
        pair = next(facts for facts, answer in self.views if answer and facts[0][1] == "Files"
                    and len(facts) == 10)
        for i, fact in enumerate(pair):
            scenarios.append((pair[:i] + pair[i+1:], None))
            if fact[0] in ("Ready", "Candidate", "Rollback"):
                for j in range(1, len(fact)):
                    changed = (*fact[:j], "other", *fact[j+1:])
                    scenarios.append(([*pair[:i], changed, *pair[i+1:]], None))
        counts = compare_actions(Path(os.environ["MORK_BIN"]), "task_package.mm2", scenarios)
        self.assertEqual(counts, dict(Pair=41, withheld=1746))
