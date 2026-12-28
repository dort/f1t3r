"""Index the latest task batch after Note, one runner command at a time. Offline only."""
from pathlib import Path

from . import last_batch, paged_batch
from .archived_batch import initial
from .batch_worker import PAGE_WIDTH
from .probe import require


def contract(filename, name):
    """Reuse one top-level contract without changing existing installation terms."""
    source = Path(__file__).with_name(filename).read_text()
    start, end = "  contract " + name + "(", "\n  } |\n"
    _, _, tail = source.partition(start)
    body, closing, _ = tail.partition(end)
    require(source.count(start) == 1 and closing and "contract " not in body, "unexpected batch contract")
    return start + body + closing


def install(run, keys):
    # Share the LastBatch write and the paged reader without either unbounded walk.
    contracts = contract("last_batch.rho", "saveBatch") + contract("paged_batch.rho", "readPage")
    contracts += Path(__file__).with_suffix(".rho").read_text().replace("PAGE_WIDTH", str(PAGE_WIDTH))
    names = ("archive, saveBatch, readPage, indexStatus, seekBatch, cutPage, buildPage, "
             "indexStep, advanceBatch, indexedPage, readIndex")
    join = "@saved <<- cell & @previous <<- archive"
    route = last_batch.reader_route
    readers = (
        route(run, "LastBatch", '["LastBatch"]', "@facts, @store, @job, _, " + join,
              "readIndex!(facts, store, job, saved, previous, *result)") +
        route(run, "BatchPage", '["BatchPage", writer, key]', "_, _, _, _, " + join,
              "indexedPage!(saved, previous, [writer], key, *result)") +
        route(run, "IndexBatch", '["IndexBatch", writer, key]', "@previous <- archive",
              "advanceBatch!(previous, writer, key, *result)")
    )
    source = last_batch.render(run, keys, contracts, names, "facts", "out!(saved)", readers)
    require(source.count("  cell!([") == 1, "unexpected LastBatch initial cell")
    return source.replace("  cell!([", "  archive!([]) |\n  cell!([")


def is_index(signal):
    return len(signal) == 3 and signal[0] == "IndexBatch"


def lookup(signal):
    return paged_batch.lookup(signal) or is_index(signal)


def status(saved, record, requested, key):
    if not saved:
        return []
    writer = saved[4]
    if requested and requested != [writer]:
        return ["Displaced", requested[0], key, writer]
    if not record:
        return ["Indexing", writer, "0"]
    match record:
        case [ref, _, _] if ref != writer:
            return ["Indexing", writer, "0"]
        case [_, _, ["Indexed", _]]:
            return ["Indexed", writer]
        case [_, step, ["Seek", _] | ["Build", _, _, _, _, _, _, _]]:
            return ["Indexing", writer, str(step)]
    return ["Incomplete"]


def seek(past, saved):
    number, _, ticket, check, _ = saved
    for _ in range(PAGE_WIDTH):
        match past:
            case ["Add", ["Did", "open_tasks", value],
                  ["Add", ["Did", "propose", [_, ref, tested, _, _, _] as first], prior]]:
                if (ref, tested) == (ticket, check):
                    return ["Build", prior, number, 0, first, value, 0, {}]
                return ["Incomplete"]
            case ["Add", _, past]:
                pass
            case _:
                return ["Incomplete"]
    return ["Seek", past]


def advance(work, saved):
    if work[0] == "Seek":
        work = seek(work[1], saved)
    if work[0] != "Build":
        return work
    _, past, number, depth, first, value, page, pages = work
    items = []
    for _ in range(PAGE_WIDTH):
        if past == ["Nil"]:
            break
        match past:
            case ["Add", item, past]:
                items.append(item)
            case _:
                return ["Incomplete"]
        match number:
            case ["Next", number]:
                depth += 1
            case ["Zero"]:
                pass
            case _:
                return ["Incomplete"]
    key, writer = str(page), saved[4]
    pages = {**pages, key: [writer, key, items]}
    if past != ["Nil"]:
        return ["Build", past, number, depth, first, value, page + 1, pages]
    if not items or number != ["Zero"]:
        return ["Incomplete"]
    return ["Indexed", [[depth, saved[1], first, [writer, value]], page + 1, pages]]


def transition(state, actor, signal, deploy, *, run):
    *cell, record = state
    if signal != ["LastBatch"] and not (paged_batch.is_page(signal) or is_index(signal)):
        kind, after, effect, details = last_batch.transition(cell, actor, signal, deploy, run=run)
        return kind, [*after, record], effect, details
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []

    saved = cell[4]
    requested, key = ([], "0") if signal == ["LastBatch"] else ([signal[1]], signal[2])
    answer = status(saved, record, requested, key)
    if is_index(signal):
        writer = signal[1]
        if answer == ["Indexing", writer, key]:
            step, work = record[1:] if record and record[0] == writer else (0, ["Seek", cell[0][3][1]])
            record = [writer, step + 1, advance(work, saved)]
            answer = status(saved, record, requested, key)
    else:
        if answer[:1] == ["Indexed"]:
            answer = paged_batch.read_page([saved[4]], record[2][1], requested, key)
        if signal == ["LastBatch"]:
            answer = last_batch.recover(*cell[:3], answer, retain=True)
    return signal[0], [*cell, record], ["Quiet"], [deploy, answer]


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
