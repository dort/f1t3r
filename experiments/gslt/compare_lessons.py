"""Compare teaching policies on the two finite MM2 search spaces, offline."""
import argparse
from collections import Counter
from pathlib import Path

from rholang import learn, mm2
from rholang.learn_probe import check_mork
from rholang.probe import require
from rholang.test_search import candidates


def paths(pool, keys):
    """Each branch teaches one genuine error of the first consistent draft."""
    if not pool[0]:
        yield keys
        return
    for key in pool[0]:
        yield from paths([errors for errors in pool if key not in errors], keys + key)


def compare(mork, goal, base):
    # Preserve the Rholang search order. The restricted candidate generator
    # is shared with the tests of search.rho, not the larger host synthesizer.
    drafts = list(candidates(goal))
    column = 3 + learn.TARGETS.index(goal)
    errors = []
    for draft in drafts:
        program = base + draft
        check_mork(mork, program)
        errors.append([row[0] for row in learn.CASES
                       if ((goal, "Yes") in mm2.derive(program, *row[1:3])) != (row[column] == "Yes")])
    require(errors.count([]) == 1, "this comparison requires a unique passing candidate")
    order = [row[0] for row in learn.CASES]
    require(order == list("abcdefgh"), "histories use the eight single-letter row IDs")
    seed = order[0]
    initial = [rows for rows in errors if seed not in rows]
    # One draft per added example, including the labelled seed.
    lengths = Counter(len(keys) for keys in paths(initial, seed))
    print(goal, len(drafts), "candidates, drafts per complete path", dict(lengths))
    for policy in ("ordered", "most eliminated"):
        history, pool, checks = seed, initial, 0
        sizes = [len(pool)]
        while pool[0]:
            # Only consider confirmed discrepancies in the current draft.
            # Ties follow table order. Count a full scan for the second policy.
            if policy == "ordered":
                key = pool[0][0]
                checks += order.index(key) + 1
            else:
                key = max(pool[0], key=lambda k: sum(k in rows for rows in pool))
                checks += len(order)
            history += key
            pool = [rows for rows in pool if key not in rows]
            sizes.append(len(pool))
        checks += len(order)
        print(policy, history, len(history), "drafts,", checks, "row checks, pool sizes", sizes)
    return base + drafts[errors.index([])]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", required=True, type=Path)
    args = parser.parse_args()
    parent = compare(args.mork, "Open", [])
    compare(args.mork, "Attention", parent)
