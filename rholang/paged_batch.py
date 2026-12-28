"""Read the latest completed MM2 question in writer-bound pages. Offline only."""
from pathlib import Path

from . import archived_batch, last_batch
from .archived_batch import initial
from .batch_worker import PAGE_WIDTH
from .probe import require


def install(run, keys):
    contracts = Path(__file__).with_suffix(".rho").read_text().replace("PAGE_WIDTH", str(PAGE_WIDTH))
    names = "publishBatch, countNext, splitPast, indexBatch, readPage, readArchive"
    source = archived_batch.render(run, keys, contracts, names)
    page = last_batch.reader_route(run, "BatchPage", '["BatchPage", writer, key]',
                                   "_, _, _, _, @latest <<- cell & @previous <<- archive",
                                   "readPage!(latest, previous, [writer], key, *result)")
    route = f'            ["{run}", ["Decision", ticket]] =>'
    require(source.count(route) == 1, "unexpected archive reader")
    return source.replace(route, page + route)


def is_page(signal):
    return len(signal) == 3 and signal[0] == "BatchPage"


def lookup(signal):
    return archived_batch.lookup(signal) or is_page(signal)


def index_batch(record):
    match record:
        case ["Complete", number, store, past, first, [writer, _] as second]:
            pass
        case _:
            return ["Incomplete"]
    depth = 0
    while isinstance(number, list) and len(number) == 2 and number[0] == "Next":
        depth += 1
        number = number[1]
    if number != ["Zero"]:
        return ["Incomplete"]
    pages = {}
    while past != ["Nil"]:
        key = str(len(pages))
        items = []
        for _ in range(PAGE_WIDTH):
            match past:
                case ["Add", item, past]:
                    items.append(item)
                case ["Nil"]:
                    break
                case _:
                    return ["Incomplete"]
        pages[key] = [writer, key, items]
    return [[depth, store, first, second], len(pages), pages] if pages else ["Incomplete"]


def read_page(latest, record, requested, key):
    match latest, record:
        case [], []:
            return []
        case [writer], [[_, _, _, [ref, _]] as header, total, dict() as pages] if writer == ref:
            if requested and requested != latest:
                return ["Displaced", requested[0], key, writer]
            match pages.get(key) if isinstance(key, str) else None:
                case [saved, position, items] if saved == writer and position == key:
                    return ["Page", writer, key, total, header if key == "0" else [], items]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    if signal == ["LastBatch"] or is_page(signal):
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        if signal == ["LastBatch"]:
            page = read_page(*state[4:], [], "0")
            page = last_batch.recover(*state[:3], page, retain=True)
        else:
            page = read_page(*state[4:], [signal[1]], signal[2])
        return signal[0], state, ["Quiet"], [deploy, page]

    kind, after, effect, details = archived_batch.transition(state, actor, signal, deploy, run=run)
    if kind == "Note" and state[2][:1] == ["NextCall"]:
        after[5] = index_batch(after[5])
    return kind, after, effect, details


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
