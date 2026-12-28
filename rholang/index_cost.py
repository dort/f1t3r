"""Compare a completing Note with and without indexing, then interrupt the index. Offline only."""
import argparse
import json
from pathlib import Path

from . import batch_worker, deferred_batch, evidence, page_cost, paged_batch, task_probe
from .batch_cost import entries, size
from .probe import require


def fixture(directory, turns):
    """Start both installations at the same pending Continue with empty historical slots."""
    require(turns in (0, 1, 10, 100), "unsupported history length")
    state, run = page_cost.long_history(directory, turns)
    pending, command, view = page_cost.prepare(state, run)
    return [*pending[:4], [], []], run, command, view


def note_pair(directory, turns, run, keys):
    """Return two installation sources, one runner command and its expected public receipt.

    The synthetic initial state comes from the replayed paged Replace trace.
    The completing deploy ID is private to the two recovery fields.
    """
    seed, _, command, _ = fixture(directory, turns)
    terms = {}
    expected = None

    def cell(state):
        return "  cell!(" + ", ".join(map(json.dumps, state[:5])) + ") |"

    for name, kernel in (("inline", paged_batch), ("deferred", deferred_batch)):
        source = kernel.install(run, keys)
        original = cell(kernel.initial())
        require(source.count(original) == 1, "unexpected initial cell")
        terms[name] = source.replace(original, cell(seed))
        kind, after, effect, details = kernel.transition(seed, "runner", command, name, run=run)
        receipt = dict(run=run, kind=kind, state=after[:3], effect=effect, details=details)
        require(kind == "Note" and effect == ["Quiet"] and (expected is None or receipt == expected),
                "different Note")
        expected = receipt
    return terms, command, expected


def step(state, run, actor, command, deploy, expected):
    kind, after, effect, details = deferred_batch.transition(state, actor, command, deploy, run=run)
    require(kind == expected and (kind == "Ask" or effect == ["Quiet"]), "unexpected index branch")
    return after, dict(run=run, kind=kind, effect=effect, details=details)


def measure(state, run, command, writer, view, *, interrupt=False):
    # Both controllers start with the same live obligation. Inline indexing
    # overwrites both recovery fields, regardless of the previous contents.
    inline, _, details = page_cost.step(state, run, "runner", command, writer, "Note")
    state, note = step(state, run, "runner", command, writer, "Note")
    require(state[:4] == inline[:4] and note["details"] == details, "different live outcome")
    cell_bytes = size(state[:5])
    writes = []
    offer = None
    for position in range(inline[5][1]):
        read = f"position-{writer}-{position}"
        same, receipt = step(state, run, "runner", ["LastBatch"], read, "LastBatch")
        require(same == state, "read changed the index")
        request = task_probe.isolated(batch_worker, receipt=receipt, run=run, read=read, writer=writer)
        require(request == ["IndexBatch", writer, str(position)], "lost index progress")
        after, _ = step(state, run, "runner", request, f"write-{writer}-{position}", "IndexBatch")
        require(after[:5] == state[:5], "index changed the cell")
        state = after
        writes.append(size(state[5]))
        if interrupt and position == 0:
            # Discard the reply and advance the live conversation before the next worker starts.
            state, ask = step(state, run, "agent", ["Step"], "ask-repair", "Ask")
            offer = ask["effect"]
    require(state[5][2] == ["Indexed", inline[5]], "different page contents")

    pages = []

    def fetch(signal):
        read = f"page-{writer}-{len(pages)}"
        same, receipt = step(state, run, "runner", signal, read, signal[0])
        require(same == state, "page read changed the index")
        return [read, receipt]

    pages.append(fetch(["LastBatch"]))
    recovered = task_probe.collect_pages(pages, run, writer, fetch)
    require(recovered == dict(view, second=[writer, details[1]]), "different recovered question")
    return state, offer, dict(entries=entries(view["offer"][2][3]), inline_cell=size(inline[:5]),
                              inline_archive=size(inline[5]), deferred_cell=cell_bytes,
                              index_steps=len(writes), largest_write=max(writes),
                              final_write=writes[-1], total_writes=sum(writes))


def compare(directory, turns=100):
    state, run, command, expected = fixture(directory, turns)
    decisions = state[3]
    first, offer, costs = measure(state, run, command, "note", expected, interrupt=True)
    # Continue from the actual Step. Use the original script to check the new
    # question, proposal and comparison against an uninterrupted execution.
    reference, _, _ = page_cost.step(state, run, "runner", command, "note", "Note")
    pending, command, expected = page_cost.prepare(reference, run, repair=True)
    require(offer == expected["offer"], "different question after interruption")
    after, _ = step(first, run, "helper", expected["answer"], "repair", "Proposed")
    after, checked = step(after, run, "runner", ["Check", "repair"], "retest", "Compared")
    require(after[:4] == pending[:4] and checked["details"] == expected["first"], "different repair")
    second, _, repair = measure(after, run, command, "next", expected)
    require(second[3] == decisions, "index or repair changed a decision")
    return dict(first=costs, repair=repair)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="verified paged-batch Replace run")
    parser.add_argument("--turns", type=int, choices=(0, 1, 10, 100), default=100)
    parser.add_argument("--terms", type=Path, help="write the paired synthetic Note fixtures to a new directory")
    args = parser.parse_args()
    if args.terms:
        terms, command, receipt = note_pair(args.directory, args.turns, "0" * 32, evidence.KEYS)
        args.terms.mkdir(exist_ok=False)
        for name, source in terms.items():
            (args.terms / (name + ".rho")).write_text(source)
        (args.terms / "note.json").write_text(json.dumps(dict(actor="runner", signal=command, receipt=receipt)))
    print(json.dumps(compare(args.directory, args.turns), indent=2))
