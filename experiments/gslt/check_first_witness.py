"""Run the ordered counterexample experiment in MORK from the repository root."""
import argparse
from collections import Counter
from itertools import product
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from rholang import learn, mm2
from rholang.learn_probe import check_mork
from rholang.probe import require


def check_lessons(mork):
    """Vary only which real discrepancy the learner receives after the seed."""
    rows = {row[0]: row[:4] for row in learn.CASES}

    def draft(keys):
        program = mm2.compile_program(mm2.synthesize([], "Open", [rows[k] for k in keys]))
        check_mork(mork, program)
        return program

    initial = draft("a")
    missed = [k for k, status, due, want in rows.values()
              if (("Open", "Yes") in mm2.derive(initial, status, due)) != (want == "Yes")]
    require(missed == ["c", "d"], "the first draft must fail exactly c and d")
    require(learn.example(initial, "Open")[1] == "c", "the serial checker must return c")
    today, later = draft("ac"), draft("ad")
    require(today == [["Open", [["Due", "Now"]]]] and learn.example(today, "Open")[1] == "b",
            "teaching c must lead to the due-date draft and a further mistake at b")
    require(later == draft("acb") and learn.example(later, "Open")[0] == "Passed",
            "teaching d must reach the same passing draft one proposal earlier")
    print("Open with seed a: c then b takes 3 drafts, d takes 2")


def check_views(mork):
    keys = [row[0] for row in learn.CASES]
    require(keys == list("abcdefgh"), "the MM2 prefix rules encode the installed row order")
    rules = Path(__file__).with_name("first_witness.mm2").read_text()
    expected, counts = set(), Counter()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        with (root / "in.mm2").open("w") as stream:
            for i, states in enumerate(product(("Agreed", "Differs", "Pending"), repeat=len(keys))):
                view = f"v{i}"
                facts = {("At", view, keys[0])}
                facts.update((state, view, k) for k, state in zip(keys, states))
                for fact in sorted(facts):
                    print("(" + " ".join(fact) + ")", file=stream)
                expected.update(facts)
                # Specification in terms of the first non-agreement in the installed order.
                failures = [k for k, state in zip(keys, states) if state == "Differs"]
                expected.update(("Refuted", view, k) for k in failures)
                end = next((j for j, state in enumerate(states) if state != "Agreed"), len(keys))
                expected.update(("At", view, k) for k in keys[:end + 1])
                if end == len(keys):
                    action, key = "Covered", "Yes"
                else:
                    action = "Teach" if states[end] == "Differs" else "Resume"
                    key = keys[end]
                expected.add((action, view, key))
                counts[action] += 1
                if failures and action == "Resume":
                    counts["refuted while waiting"] += 1
            stream.write(rules)
        subprocess.run([str(mork.resolve()), "run", "--steps", str(len(mm2.expressions(rules)) + 1),
                        "in.mm2", "out.mm2"], cwd=root, env=dict(os.environ, MORK_ACT_PATH=tmp),
                       timeout=60, check=True)
        actual = {tuple(fact) for fact in mm2.expressions((root / "out.mm2").read_text())}
    if actual != expected:
        raise ValueError(f"missing {sorted(expected - actual)[:3]}, extra {sorted(actual - expected)[:3]}")
    print(f"{len(keys)} rows, {3**len(keys)} views, {len(actual)} facts, {dict(counts)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", required=True, type=Path)
    args = parser.parse_args()
    check_lessons(args.mork)
    check_views(args.mork)
