"""Collect the complete Open book and the first gap in the same traversal."""
from . import ordered_rows, row_bounds, row_cells
from .probe import require


def assemble(parts, seal, strategy):
    """Only an empty slot is a gap. A later result can still rule out a pair."""
    require(strategy in row_cells.STRATEGIES, "unknown strategy")
    book, keys = {}, []
    scanning = not seal
    for key, part in zip(row_cells.ORDER, parts, strict=True):
        if part == {}:
            if scanning:
                keys = [key]
                scanning = False
        else:
            if not ordered_rows.valid_entry(key, part.get(key)):
                return None
            book[key] = part[key]
            if part[key][1][0] == "Witness":
                scanning = False
    if strategy == "BothWaiting" and keys == ["c"] and "d" not in book:
        keys.append("d")
    return book, keys


def transition(state, role, signal, deploy, *, run, strategy):
    """Offline fixture. The coordinator still checks replies with the original Bounds model."""
    live, _ = state
    match signal:
        case ["RowPlan", ref]:
            reply = dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
            if role == "runner" and live and live[0] == ref:
                ticket, scope, program, rows, seal = live
                require(rows.keys() <= set(row_cells.ORDER), "unassigned row")
                parts = ({key: rows[key]} if key in rows else {} for key in row_cells.ORDER)
                result = assemble(parts, seal, strategy)
                if result is not None:
                    book, keys = result
                    reply.update(kind="RowPlan", details=[deploy, strategy, [ticket, scope, program, book, seal], keys])
            return state, reply
    return row_bounds.transition(state, role, signal, deploy, run=run, strategy=strategy)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from .evidence import KEYS
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    print(row_cells.install("0" * 32, KEYS, "RowCells", strategy=parser.parse_args().strategy,
                            bounds=True, one_pass=True), end="")
