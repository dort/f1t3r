"""One historical book per installation, independent of the live Open evaluation."""
from . import learn, ordered_rows, row_cells, row_worker
from .probe import require
from .protocol import check_receipt


def transition(state, role, signal, deploy, *, run):
    live, saved = state
    match signal:
        case ["RetiredRows", ref]:
            kind, details = "Ignored", []
            if role == "runner":
                selected = saved if saved and saved[1][0] == ref else []
                kind, details = "RetiredRows", [deploy, selected]
            return state, dict(run=run, kind=kind, effect=["Quiet"], details=details)
    current, reply = row_cells.transition(live, role, signal, deploy, run=run)
    if reply["kind"] == "Retired":
        saved = [deploy, live]
    return (current, saved), reply


def history(receipt, read, run, evaluation, retirement):
    """Summarize one verified RetiredRows reply. Never issue a live worker action."""
    match receipt:
        case {"kind": "RetiredRows", "details": [writer, [owner, [ticket, scope, program, dict() as book, seal]]]}:
            pass
        case _:
            raise ValueError("no matching retirement")
    expected = row_cells.scope(run)
    require((writer, ticket, owner) == (read, evaluation, retirement) and scope == expected
            and learn.legal(program, "Open"), "wrong read, ticket, retirement or scope")
    check_receipt(receipt, dict(run=run, kind="RetiredRows", effect=["Quiet"], details=receipt["details"]))
    require(all(isinstance(i, str) and i for i in (ticket, read, owner))
            and len({ticket, read, owner}) == 3 and book.keys() <= set(row_cells.ORDER), "bad IDs or rows")
    # Check writers and the actual seal against the prefix. Discard any
    # proposed next step, since even an unsealed evaluation has ended.
    row_worker.sealed_action(ticket, read, row_cells.ORDER, book, seal)
    for key, (source, verdict) in book.items():
        require(source != owner and verdict == ordered_rows.verdict(program, key), "wrong retired row")
    require(not seal or seal[-1] != owner, "reused retirement writer")
    return dict(ticket=ticket, retirement=owner, program=program, book=book, seal=seal)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from .evidence import KEYS
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=row_cells.SCENARIOS)
    print(row_cells.install("0" * 32, KEYS, parser.parse_args().scenario, retain=True), end="")
