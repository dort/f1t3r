"""Read one writer-bound slice of Past directly, with no index writes. Offline only."""
from pathlib import Path

from . import last_batch, paged_batch
from .batch_worker import PAGE_WIDTH
from .deferred_batch import contract
from .last_batch import initial
from .paged_batch import lookup


def page_contracts():
    contracts = Path(__file__).with_name("last_batch.rho").read_text()
    contracts += contract("paged_batch.rho", "countNext")
    contracts += Path(__file__).with_suffix(".rho").read_text().replace("PAGE_WIDTH", str(PAGE_WIDTH))
    return contracts, "saveBatch, findBatch, countNext, skipPages, takeSlice, directPage"


def install(run, keys):
    contracts, names = page_contracts()
    completed = 'directPage!(facts.nth(3).nth(1), saved, [], "0", *out)'
    readers = (
        last_batch.reader_route(run, "LastBatch", '["LastBatch"]', "@facts, @store, @job, _, @saved <<- cell",
                                "readBatch!(facts, store, job, saved, *result)") +
        last_batch.reader_route(run, "BatchPage", '["BatchPage", writer, key]', "@facts, _, _, _, @saved <<- cell",
                                "directPage!(facts.nth(3).nth(1), saved, [writer], key, *result)")
    )
    return last_batch.render(run, keys, contracts, names, "facts", completed, readers)


def direct_page(past, saved, requested, key, work):
    """Count newer entries skipped, earlier entries traversed and unary Nexts separately."""
    if not saved:
        return []
    if len(saved) != 5:
        return ["Incomplete"]
    writer = saved[4]
    if requested and requested != [writer]:
        return ["Displaced", requested[0], key, writer]
    pair, calls = last_batch.find_batch(past, saved)
    work["newer"] = calls - 1
    if pair[0] != "Complete":
        return ["Incomplete"]
    _, number, store, prior, first, second = pair
    page = 0
    while str(page) != key:
        for _ in range(PAGE_WIDTH):
            match prior:
                case ["Add", _, prior]:
                    work["skipped"] += 1
                case _:
                    return ["Incomplete"]
        page += 1
    return cut_slice(prior, writer, key, work, (number, store, first, second) if page == 0 else None)[0]


def cut_slice(prior, writer, key, work, metadata=None):
    """Return the public slice and the private remainder of the list."""
    items = []
    while len(items) < PAGE_WIDTH:
        match prior:
            case ["Add", item, prior]:
                items.append(item)
            case ["Nil"]:
                break
            case _:
                return ["Incomplete"], []
    work["taken"] = len(items)
    if not items:
        return ["Incomplete"], []
    match prior:
        case ["Add", _, _]:
            flag = "More"
        case ["Nil"]:
            flag = "End"
        case _:
            return ["Incomplete"], []
    header = []
    if metadata is not None:
        number, store, first, second = metadata
        while number != ["Zero"]:
            match number:
                case ["Next", number]:
                    work["nexts"] += 1
                case _:
                    return ["Incomplete"], []
        header = [work["nexts"], store, first, second]
    return ["Slice", writer, key, flag, header, items], prior


def read(state, signal):
    facts, store, job, _, saved = state
    work = dict(newer=0, skipped=0, taken=0, nexts=0)
    if signal == ["LastBatch"]:
        if job[:1] in (["Batch"], ["NextCall"]):
            return last_batch.recover(facts, store, job, saved), work
        requested, key = [], "0"
    else:
        requested, key = [signal[1]], signal[2]
    return direct_page(facts[3][1], saved, requested, key, work), work


def transition(state, actor, signal, deploy, *, run):
    if signal != ["LastBatch"] and not paged_batch.is_page(signal):
        return last_batch.transition(state, actor, signal, deploy, run=run)
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []
    record, _ = read(state, signal)
    return signal[0], state, ["Quiet"], [deploy, record]


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
