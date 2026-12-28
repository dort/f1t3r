"""Measure repeated reads of Past against the deferred archive writes. Offline only."""
import argparse
import json
from pathlib import Path

from . import direct_batch, index_cost, page_cost, task_probe
from .batch_cost import entries, size
from .probe import require


def step(state, run, actor, signal, deploy, expected):
    kind, after, effect, details = direct_batch.transition(state, actor, signal, deploy, run=run)
    require(kind == expected and (kind == "Ask" or effect == ["Quiet"]), "unexpected direct branch")
    return after, dict(run=run, kind=kind, effect=effect, details=details)


def measure(state, run, writer, view, *, interrupt=False):
    # The deferred controller has the same five fields after Note. Build
    # its index independently for a byte count and an oracle for each page.
    indexed = [*state, []]
    writes = []
    count = entries(view["offer"][2][3])
    for position in range(0, count, direct_batch.PAGE_WIDTH):
        signal = ["IndexBatch", writer, str(len(writes))]
        indexed, _ = index_cost.step(indexed, run, "runner", signal, f"write-{writer}-{position}", "IndexBatch")
        writes.append(size(indexed[5]))
    require(indexed[:5] == state and indexed[5][2][0] == "Indexed", "unfinished index")

    walks, pages = [], []
    cell_size = size(state)

    def fetch(request):
        deploy = f"{writer}-{len(pages):02}"
        same, receipt = step(state, run, "runner", request, deploy, request[0])
        record, work = direct_batch.read(state, request)
        require(same == state and receipt["details"] == [deploy, record], "read changed state or reply")
        _, oracle = index_cost.step(indexed, run, "runner", request, deploy, request[0])
        tag, ref, key, total, header, items = oracle["details"][1]
        flag = "End" if len(pages) + 1 == total else "More"
        require(tag == "Page" and record == ["Slice", ref, key, flag, header, items], "different page")
        walks.append(work)
        return [deploy, receipt]

    pages.append(fetch(["LastBatch"]))
    offer = None
    if interrupt:
        state, ask = step(state, run, "agent", ["Step"], "ask-repair", "Ask")
        offer = ask["effect"]
    recovered = task_probe.collect_pages(pages, run, writer, fetch)
    require(recovered == dict(view, second=[writer, ["Ids", ["A", "D"]]]), "wrong recovered batch")
    require(len(pages) == len(writes), "wrong number of reads")
    return state, offer, dict(entries=count, pages=len(pages), note_cell=cell_size,
                              avoided_writes=sum(writes), last=walks[-1],
                              total={k: sum(w[k] for w in walks) for k in walks[0]},
                              largest_reply=max(size(r) for _, r in pages))


def compare(directory, turns=100):
    seed, run, command, view = index_cost.fixture(directory, turns)
    first, _ = step(seed[:5], run, "runner", command, "note", "Note")
    pending, resume, repair = page_cost.prepare([*first, []], run, repair=True)
    live, offer, draft_cost = measure(first, run, "note", view, interrupt=True)
    require(offer == repair["offer"], "different prompt after page zero")
    live, _ = step(live, run, "helper", repair["answer"], "repair", "Proposed")
    live, check = step(live, run, "runner", ["Check", "repair"], "retest", "Compared")
    require(live == pending[:5] and check["details"] == repair["first"], "different repair")
    delayed = ["BatchPage", "note", str(draft_cost["pages"] - 1)]
    before, work = direct_batch.read(live, delayed)
    require(before[:4] == ["Slice", "note", delayed[2], "End"] and work["newer"] == 1, "lost old page")
    second, _ = step(live, run, "runner", resume, "next", "Note")
    after, _ = direct_batch.read(second, delayed)
    require(after == ["Displaced", "note", delayed[2], "next"], "missed displacement")
    second, _, repair_cost = measure(second, run, "next", repair)
    require(second[3] == seed[3], "owner decisions changed")
    return dict(first=draft_cost, repair=repair_cost, delayed=after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="verified paged-batch Replace run")
    parser.add_argument("--turns", type=int, choices=(0, 1, 10, 100), default=100)
    args = parser.parse_args()
    print(json.dumps(compare(args.directory, args.turns), indent=2))
