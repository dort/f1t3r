"""Separate Open copies with priorities fixed by the training set at installation."""
from functools import cache

from . import learn, ordered_rows, row_worker
from .probe import require
from .protocol import check_receipt


@cache
def errors():
    """Precompute the errors of each candidate once. The proposed draft supplies no part of this table."""
    from .search import candidates

    return tuple(frozenset(k for k in ordered_rows.TABLE if ordered_rows.verdict(program, k) != ["Agreed"])
                 for program in candidates("Open"))


def policy(training):
    """Bind the exact example set and all eight scores. The protected table supplies the labels."""
    require(isinstance(training, str) and training.startswith("a") and len(set(training)) == len(training)
            and set(training) <= ordered_rows.TABLE.keys(), "expected the seed and distinct protected keys")
    pool = [failed for failed in errors() if failed.isdisjoint(training)]
    require(pool, "no consistent Open candidate")
    keys = [k for k in ordered_rows.TABLE if k in training]
    return ["MostEliminated.v1", keys, [[k, sum(k in failed for failed in pool)] for k in ordered_rows.TABLE]]


def priority(rule):
    """Stable descending order is equivalent to the contract's strict maximum in table order."""
    return [key for key, _ in sorted(rule[2], key=lambda pair: -pair[1])]


def lesson(book, writer, rule):
    """Reject an unreadable slot even if a higher priority row would decide the lesson."""
    for key, entry in book.items():
        match entry:
            case [str() as source, ["Agreed"]] if source:
                continue
            case [str() as source, ["Witness", row, str(), str(), str(), str()]] if source and row == key:
                continue
            case _:
                return []
    return ordered_rows.lesson(book, writer, order=priority(rule))


def observe(receipt, read, *, run, ticket, program, training):
    """A verified read can identify a gap or lesson. It cannot settle outstanding submissions."""
    from . import row_cells

    match receipt:
        case {"details": [_, [_, _, _, dict() as book, seal]]}:
            pass
        case _:
            raise ValueError("missing teaching snapshot")
    binding = row_cells.scope(run, training=training)
    require(training is not None and learn.legal(program, "Open") and ticket != read
            and all(isinstance(i, str) and i for i in (ticket, read)), "wrong teaching copy")
    require(book.keys() <= ordered_rows.TABLE.keys(), "unknown row")
    check_receipt(receipt, dict(run=run, kind="RowSnapshot", effect=["Quiet"],
                                details=[read, [ticket, binding, program, book, seal]]))
    step = row_worker.sealed_action(ticket, read, priority(binding[-2]), book, seal)
    for key, (_, result) in book.items():
        require(result == ordered_rows.verdict(program, key), "wrong row evaluation")
    if step[0] == "CheckRow":
        return ["Gap", step[2]]
    return ["Ready"] if step[0] == "SealRows" else step


if __name__ == "__main__":
    from argparse import ArgumentParser
    from . import evidence, row_cells
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("training", help="seed a followed by distinct example keys, e.g. ac")
    print(row_cells.install("0" * 32, evidence.KEYS, "RowCells", training=parser.parse_args().training), end="")
