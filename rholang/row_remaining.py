"""Bound checks and batches to recover an Open lesson from an interrupted live book."""
from . import ordered_rows, row_cells, row_strategy, row_worker
from .probe import require
from .protocol import check_receipt


def limits(book, strategy):
    """Each unseen result can agree or disagree. Assume two places and complete verdicts."""
    require(strategy in row_cells.STRATEGIES, "unknown strategy")
    if not all(k in row_cells.ORDER and ordered_rows.valid_entry(k, v) for k, v in book.items()):
        return None
    if any(k not in book or book[k][1] != ["Agreed"] for k in "ab"):
        return None
    gaps = []
    for key in row_cells.ORDER[2:]:
        if key not in book:
            gaps.append(key)
        elif book[key][1][0] == "Witness":
            break
    if not gaps:
        return [0, 0, 3, 3]
    pair = strategy == "BothWaiting" and gaps[:2] == ["c", "d"]
    # Each group adds one check batch and one plan to the initial
    # plan, seal and recovery read. The pair always spends two checks.
    groups = len(gaps) - int(pair)
    return [2 if pair else 1, len(gaps), 5, 2 * groups + 3]


def transition(state, role, signal, deploy, *, run, strategy):
    match signal:
        case ["RowRemaining", ref]:
            reply = dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
            if role == "runner" and state and state[0] == ref and not state[-1]:
                bounds = limits(state[3], strategy)
                if bounds is not None:
                    reply.update(kind="RowRemaining", details=[deploy, strategy, state, bounds])
            return state, reply
    return row_strategy.transition(state, role, signal, deploy, run=run, strategy=strategy)


def observe(receipt, read, *, run, strategy, live):
    """Require the expected live book from replay. A range grants no commands."""
    match live:
        case [str() as ticket, scope, _, dict() as book, []] if scope == row_cells.scope(run):
            require(ticket and isinstance(read, str) and read and read != ticket, "missing or reused ID")
        case _:
            raise ValueError("need an open evaluation")
    row_worker.sealed_action(ticket, read, row_cells.ORDER, book, [])
    expected = limits(book, strategy)
    require(expected is not None, "need a valid book with a and b agreed")
    check_receipt(receipt, dict(run=run, kind="RowRemaining", effect=["Quiet"],
                                details=[read, strategy, live, expected]))
    return dict(checks=expected[:2], batches=expected[2:], commands=[])


if __name__ == "__main__":
    from argparse import ArgumentParser
    from .evidence import KEYS
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    print(row_cells.install("0" * 32, KEYS, "RowCells", strategy=parser.parse_args().strategy, remaining=True), end="")
