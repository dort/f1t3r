"""Recheck a successful MM2 activation run from the host's three saved records.

The two Activate calls have the same signer and term. Their queue assignment
comes from the submission journal. This checks consistency of saved evidence
offline, without contacting readers, loading private keys or sending anything.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from . import activation_race
from .bound import unique
from .probe import require


def verify(directory):
    def lines(name):
        with (directory / name).open() as source:
            for line in source:
                yield json.loads(line, object_pairs_hook=unique)

    outcome = json.loads((directory / "result.json").read_text(), object_pairs_hook=unique)
    require("result" in outcome and "refused" not in outcome, "need a completed run")
    saved = outcome["result"]
    # Concurrent workers can interleave their lines. Preserve order within each submission.
    journal = defaultdict(list)
    for entry in lines("sent.jsonl"):
        slot = entry["batch"], entry["queue"]
        journal[slot].append((entry["stage"], entry["role"], entry["deploy"]))

    trace = list(lines("trace.jsonl"))
    keys = {}
    for row in trace:
        require("raw" in row and "failed" not in row["raw"], "incomplete submission")
        # exercise regenerates the installation with these public signers and
        # checks its term digest and every subsequent signed term on all four views.
        keys.setdefault(row["role"], row["raw"]["views"]["observer"]["signer"])

    records = iter(trace)
    number = 0

    def replay(batch):
        nonlocal number
        number += 1
        results = []
        for request in batch:
            queue, role = request["queue"], request["role"]
            row = next(records, None)
            require(row and (row["batch"], row["batch_size"], row["queue"], row["role"])
                    == (number, len(batch), queue, role), f"wrong trace at batch {number} queue {queue}")
            raw = row["raw"]
            expected = [(stage, role, raw["deploy"]) for stage in ("prepared", "accepted")]
            require(journal.pop((number, queue), None) == expected,
                    f"journal mismatch at batch {number} queue {queue}")
            results.append(raw)
        return results

    result = activation_race.exercise(saved["run"], keys, outcome["scenario"], replay)
    require(next(records, None) is None and not journal, "extra trace or journal entries")
    require(set(outcome["lifecycle"]) == {row["raw"]["deploy"] for row in trace},
            "lifecycle IDs differ from submitted IDs")
    require(result == saved, "replayed result differs from host summary")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        checked = verify(args.directory)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        parser.error(f"cannot verify run ({error})")
    print(f"{checked['observations']} deploys checked, {checked['winner']} through queue {checked['queue']}")
