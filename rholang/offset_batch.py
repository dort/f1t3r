"""Compare a separate flat page reader with the existing writer-bound reads. Offline only."""
import argparse
import json
from pathlib import Path

from . import evidence, flat_adapter, flat_batch, flat_cost
from .batch_worker import PAGE_WIDTH
from .deferred_batch import contract
from .probe import require
from .protocol import check_receipt


def specialize(source):
    """Change only the private slice operation, including in a seeded flat installation."""
    head, start, rest = source.partition("  contract skipPages(")
    _, end, tail = rest.partition("  contract directPage(")
    names = "skipPages, takeSlice, directPage"
    call = "skipPages!(prior, key, 0, 0, *result)"
    require(start and end and head.count(names) == tail.count(call) == 1
            and contract("flat_batch.rho", "findBatch") in head, "unexpected flat page reader")
    body = Path(__file__).with_suffix(".rho").read_text().replace("PAGE_WIDTH", str(PAGE_WIDTH))
    head = head.replace(names, "pageStart, takeAt, offsetSlice, directPage")
    return head + body + end + tail.replace(call, "offsetSlice!(prior, key, *result)")


def install(run, keys):
    return specialize(flat_batch.install(run, keys))


def note_fixture(directory, turns, run, keys):
    """Use the original Note and flat_cost.following with this term for the paired comparison."""
    source, signal, expected = flat_cost.note_fixture(directory, turns, run, keys)
    return specialize(source), signal, expected


def select(prior, key):
    """Count nominal pageStart and nth operations. This cannot predict native costs."""
    page = pos = 0
    while pos < len(prior) and str(page) != key:
        page += 1
        pos += PAGE_WIDTH
    if pos >= len(prior):
        return [], page + 1
    items = []
    while pos < len(prior) and len(items) < PAGE_WIDTH:
        items.append(prior[pos])
        pos += 1
    return ["End" if pos == len(prior) else "More", items], page + 1


def measure(directory, turns):
    run = "0" * 32
    before, command, note = flat_cost.branch(directory, turns, run)
    kind, state, effect, details = flat_adapter.transition(
        flat_batch.encode(before), "runner", command, "note", run=run)
    check_receipt(dict(run=run, kind=kind, state=state[:3], details=details, effect=effect), flat_batch.encode(note))
    second, first, *prior = state[0][3][1]
    number, offered, ticket, check, writer = state[4]
    require(first[2][1:3] == [ticket, check] and writer == "note", "wrong completed pair")
    header = [number, offered, first[2], [writer, second[2]]]
    pages = starts = selected = skipped = 0
    for offset in range(0, len(prior), PAGE_WIDTH):
        key = str(pages)
        part, calls = select(prior, key)
        flag, items = part
        page = flat_adapter.read(state, ["BatchPage", "note", key])
        check_receipt(dict(slice=page), dict(slice=["Slice", "note", key, flag, header if not pages else [], items]))
        starts += calls
        selected += len(items)
        skipped += offset
        pages += 1
    require(selected == len(prior) and pages, "lost the question")
    return dict(entries=selected, pages=pages, old_skips=skipped, page_starts=starts,
                last=dict(old_skips=offset, page_starts=calls, positions=len(items)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", help="verified paged Replace trace for the comparison")
    args = parser.parse_args()
    if args.directory is None:
        print(install("0" * 32, evidence.KEYS), end="")
    else:
        for turns in (0, 1, 10, 100):
            print(json.dumps(measure(args.directory, turns)))
