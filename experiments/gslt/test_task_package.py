"""Compare settled publication reports with independently read local copies."""
from collections import Counter
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rholang import package_worker, task_package
from rholang.test_task_package import control, ready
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
