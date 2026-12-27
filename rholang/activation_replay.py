"""Recheck an MM2 activation run from the host's three saved records.

The two Activate calls have the same signer and term. Their queue assignment
comes from the submission journal. This checks consistency of saved evidence
offline, without contacting readers, loading private keys or sending anything.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from . import activation_race, gslt
from .bound import unique
from .probe import require


class _StoppedBatch(Exception):
    """Stop before the adapter consumes any part of the final batch."""

    def __init__(self, queues):
        super().__init__("incomplete batch")
        self.queues = queues


def _last_batch(requests, results, keys, run, uri):
    """Check individual observations only. No joint outcome or successor is inferred."""
    queues = []
    for request, raw in zip(requests, results, strict=True):
        deploy, views = raw["deploy"], raw["views"]
        require(raw["queue"] == request["queue"], "wrong submission queue")
        require(set(views) == set(activation_race.READERS), "incomplete reader set")
        state = views["observer"]["state"]
        item = dict(queue=request["queue"], state=state)
        if state in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            # observe() reads neither the block nor a receipt in these states.
            require(all(v == dict(deploy=deploy, state=state) for v in views.values()),
                    "contradictory evidence for unsettled deploy")
        else:
            receipt = activation_race.agreed(raw, keys[request["role"]], request["term"], run)
            item["receipt_kind"] = receipt["kind"]
            if receipt["kind"] in ("Stored", "Complete"):
                ticket, mode, identity, _ = receipt["details"]
                trial = gslt.Call(["Trial", ticket, mode]).term(run, uri)
                require(request["role"] == "runner" and trial == request["term"]
                        and identity == deploy and receipt["effect"] == ["Quiet"],
                        "unrelated trial receipt")
                item["mode"] = mode
        queues.append(item)
    require(any("receipt_kind" not in q for q in queues), "expected a missing verdict")
    return queues


def verify(directory):
    return _replay(directory, stopped=False)


def diagnose(directory):
    """Account for a refused run with one or more pending or expired final submissions."""
    return _replay(directory, stopped=True)


def _replay(directory, *, stopped):
    def lines(name):
        with (directory / name).open() as source:
            for line in source:
                yield json.loads(line, object_pairs_hook=unique)

    outcome = json.loads((directory / "result.json").read_text(), object_pairs_hook=unique)
    if stopped:
        require("refused" in outcome and "result" not in outcome, "need a refused run")
    else:
        require("result" in outcome and "refused" not in outcome, "need a completed run")
    # Concurrent workers can interleave their lines. Preserve order within each submission.
    journal = defaultdict(list)
    for entry in lines("sent.jsonl"):
        slot = entry["batch"], entry["queue"]
        journal[slot].append((entry["stage"], entry["role"], entry["deploy"]))

    trace = list(lines("trace.jsonl"))
    keys = {}
    for row in trace:
        require("raw" in row and "failed" not in row["raw"], "incomplete submission")
        # The installation binds all four public signers. A pending view
        # has only the deploy ID and state, so it cannot supply a signer.
        view = row["raw"]["views"]["observer"]
        if "signer" in view:
            keys.setdefault(row["role"], view["signer"])

    installation = trace[0]["raw"]["views"]["observer"]["receipts"][0]
    run = installation["run"] if stopped else outcome["result"]["run"]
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
        if stopped and number == trace[-1]["batch"]:
            # Reaching this callback means every earlier batch passed the scenario checks.
            queues = _last_batch(batch, results, keys, run, installation["uri"])
            raise _StoppedBatch(queues)
        return results

    try:
        result = activation_race.exercise(run, keys, outcome["scenario"], replay)
    except _StoppedBatch as stop:
        prefix = trace[:-len(stop.queues)]
        counts = Counter(row["raw"]["views"]["observer"]["receipts"][0]["kind"] for row in prefix)
        result = dict(status="incomplete", scenario=outcome["scenario"], last_complete_batch=number - 1,
                      checked_deploys=len(prefix), prefix_receipts=dict(counts), stopped_batch=number,
                      queues=stop.queues)
    else:
        require(not stopped, "refused run continued beyond the scenario")
        require(result == outcome["result"], "replayed result differs from host summary")
    require(next(records, None) is None and not journal, "extra trace or journal entries")
    ids = {row["raw"]["deploy"] for row in trace}
    require(len(ids) == len(trace) and all(ids), "duplicate or missing deploy ID")
    require(set(outcome["lifecycle"]) == ids, "lifecycle IDs differ from submitted IDs")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--stopped", action="store_true",
                        help="describe a refused run with missing verdicts and exit 1")
    args = parser.parse_args()
    try:
        if args.stopped:
            print(json.dumps(diagnose(args.directory), indent=2))
            raise SystemExit(1)
        checked = verify(args.directory)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        parser.error(f"cannot verify run ({error})")
    print(f"{checked['observations']} deploys checked, {checked['winner']} through queue {checked['queue']}")
