"""Compare the work of one saved page and its unread tail with fresh walks of Past."""
import argparse
import json
from pathlib import Path

from . import direct_batch, index_cost, page_cost, task_probe, window_batch
from .batch_cost import entries, size
from .probe import require


def step(state, run, actor, signal, deploy, expected):
    kind, after, effect, details = window_batch.transition(state, actor, signal, deploy, run=run)
    require(kind == expected and (kind == "Ask" or effect == ["Quiet"]), "unexpected window branch")
    return after, dict(run=run, kind=kind, effect=effect, details=details)


def measure(state, run, writer, view, *, interrupt=False):
    count = entries(view["offer"][2][3])
    live, offer = size(state[:5]), None
    writes, work, direct = [], [], []
    same, status = step(state, run, "runner", ["LastBatch"], "status", "LastBatch")
    require(same == state and status["details"][1] == ["Available", writer], "wrong Note")

    def fetch(request):
        nonlocal state, offer
        key = str(len(writes))
        require(request == ["BatchPage", writer, key], "wrong next position")
        save = ["SavePage", writer, key]
        deploy = f"save-{writer}-{key}"
        oracle, repeated = direct_batch.read(state[:5], request)
        record, part, cost = window_batch.page(state, save)
        after, receipt = step(state, run, "runner", save, deploy, "SavePage")
        require(after == [*state[:5], record] and part == oracle and part[0] == "Slice"
                and receipt["details"] == [deploy, part], "wrong saved slice")
        state = after
        writes.append(size(record))
        work.append(cost)
        direct.append(repeated)
        # Drop page zero of the draft and the full final reply of the repair.
        if (interrupt and key == "0") or (not interrupt and part[3] == "End"):
            if interrupt:
                state, ask = step(state, run, "agent", ["Step"], "ask-repair", "Ask")
                offer = ask["effect"]
            deploy = f"reread-{writer}-{key}"
            _, _, reread = window_batch.page(state, request)
            same, receipt = step(state, run, "runner", request, deploy, "BatchPage")
            require(same == state and not any(reread.values()) and receipt["details"] == [deploy, oracle],
                    "lost last slice")
        return [deploy, receipt]

    pages = [fetch(["BatchPage", writer, "0"])]
    recovered = task_probe.collect_pages(pages, run, writer, fetch)
    require(recovered == dict(view, second=[writer, ["Ids", ["A", "D"]]]), "different recovered question")
    return state, offer, dict(entries=count, note_cell=live, saves=len(writes), total_writes=sum(writes),
                              largest_write=max(writes), last_write=writes[-1],
                              direct_skips=sum(w["skipped"] for w in direct),
                              work={k: sum(w[k] for w in work) for k in work[0]})


def compare(directory, turns=100):
    seed, run, command, draft = index_cost.fixture(directory, turns)
    first, _ = step(seed, run, "runner", command, "note", "Note")
    pending, resume, repair = page_cost.prepare(first, run, repair=True)
    live, offer, costs = measure(first, run, "note", draft, interrupt=True)
    require(offer == repair["offer"], "changed Step after dropped reply")
    live, _ = step(live, run, "helper", repair["answer"], "repair", "Proposed")
    live, checked = step(live, run, "runner", ["Check", "repair"], "retest", "Compared")
    require(live[:5] == pending[:5] and checked["details"] == repair["first"], "different repair")
    second, _ = step(live, run, "runner", resume, "next", "Note")
    require(second[5] == live[5], "Note changed the window")
    after, _, repaired = measure(second, run, "next", repair)
    require(after[3] == seed[3], "changed owner decisions")
    return dict(first=costs, repair=repaired)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="verified paged-batch Replace run")
    parser.add_argument("--turns", type=int, choices=(0, 1, 10, 100), default=100)
    args = parser.parse_args()
    print(json.dumps(compare(args.directory, args.turns), indent=2))
