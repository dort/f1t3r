"""Keep one page and the unread tail on a separate channel between runner commands."""
from pathlib import Path

from . import direct_batch, last_batch, paged_batch
from .archived_batch import initial
from .batch_worker import PAGE_WIDTH
from .probe import require


def install(run, keys):
    contracts, names = direct_batch.page_contracts()
    contracts += Path(__file__).with_suffix(".rho").read_text().replace("PAGE_WIDTH", str(PAGE_WIDTH))
    names += ", archive, readWindow, cutWindow, packWindow, startWindow, moveWindow, saveWindow"
    completed = """{ match saved {
        [] => out!([])
        [_, _, _, _, writer] => out!(["Available", writer])
        _ => out!(["Incomplete"])
      } }"""
    route = last_batch.reader_route
    readers = (
        route(run, "LastBatch", '["LastBatch"]', "@facts, @store, @job, _, @saved <<- cell",
              "readBatch!(facts, store, job, saved, *result)") +
        route(run, "BatchPage", '["BatchPage", writer, key]', "@facts, _, _, _, @saved <<- cell & @previous <<- archive",
              "readWindow!(facts.nth(3).nth(1), saved, previous, writer, key, *result)") +
        route(run, "SavePage", '["SavePage", writer, key]', "@previous <- archive",
              "saveWindow!(previous, writer, key, *result)")
    )
    source = last_batch.render(run, keys, contracts, names, "facts", completed, readers)
    require(source.count("  cell!([") == 1, "unexpected LastBatch initial cell")
    return source.replace("  cell!([", "  archive!([]) |\n  cell!([")


def is_save(signal):
    return len(signal) == 3 and signal[0] == "SavePage"


def lookup(signal):
    return is_save(signal) or paged_batch.lookup(signal)


def page(state, signal):
    """A miss on a read walks Past. A write accepts only the next position or the last one."""
    facts, _, _, _, saved, previous = state
    work = dict(newer=0, skipped=0, taken=0, nexts=0)
    _, writer, key = signal
    if not saved:
        return previous, [], work
    if len(saved) != 5:
        return previous, ["Incomplete"], work
    if saved[4] != writer:
        return previous, ["Displaced", writer, key, saved[4]], work
    match previous:
        case [position, tail, ["Slice", ref, old_key, flag, _, _] as last] if ref == writer:
            if old_key == key:
                return previous, last, work
        case [] | [_, _, ["Slice", _, _, _, _, _]]:
            position, flag = 0, "More"
        case _:
            if is_save(signal):
                return previous, ["Incomplete"], work

    if not is_save(signal):
        record, work = direct_batch.read(state[:5], signal)
        return previous, record, work
    if flag != "More" or key != str(position):
        return previous, ["Incomplete"], work
    metadata = None
    if position == 0:
        pair, calls = last_batch.find_batch(facts[3][1], saved)
        work["newer"] = calls - 1
        if pair[0] != "Complete":
            return previous, ["Incomplete"], work
        _, number, store, tail, first, second = pair
        metadata = number, store, first, second
    part, rest = direct_batch.cut_slice(tail, writer, key, work, metadata)
    if part[0] != "Slice":
        return previous, part, work
    return [position + 1, rest, part], part, work


def transition(state, actor, signal, deploy, *, run):
    *cell, previous = state
    if signal != ["LastBatch"] and not (paged_batch.is_page(signal) or is_save(signal)):
        kind, after, effect, details = last_batch.transition(cell, actor, signal, deploy, run=run)
        return kind, [*after, previous], effect, details
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []
    if signal == ["LastBatch"]:
        saved = cell[4]
        available = ["Available", saved[4]] if len(saved) == 5 else ["Incomplete"]
        if not saved:
            available = []
        result = last_batch.recover(*cell[:3], available, retain=True)
    else:
        previous, result, _ = page(state, signal)
    return signal[0], [*cell, previous], ["Quiet"], [deploy, result]


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
