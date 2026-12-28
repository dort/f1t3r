"""Forecast checks and submission groups from two retired, sealed Open evaluations."""
from . import row_cells, row_strategy
from .probe import require
from .protocol import check_receipt


def scores(past):
    """Cost through the decisive prefix, starting with only ab and two places."""
    remaining = row_cells.ORDER[2:]
    lengths = []
    for _, seal, _ in past:
        match seal:
            case ["Teach", key, _] if key in remaining:
                lengths.append(remaining.index(key) + 1)
            case ["Covered", _]:
                lengths.append(len(remaining))
            case _:
                raise ValueError("seal does not establish ab")
    first = sum(lengths)
    paired = sum(max(2, count) for count in lengths)
    return [["FirstGap", first, first, lengths.count(1)],
            ["BothWaiting", paired, paired - len(past), sum(n <= 2 for n in lengths)]]


def transition(state, role, signal, deploy, *, run, strategy):
    live, past = state
    require(strategy in row_cells.STRATEGIES, "unknown strategy")
    match signal:
        case ["RowForecast", ref]:
            reply = dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
            if role == "runner" and live and live[0] == ref and not live[-1]:
                reply.update(kind="RowForecast", details=[deploy, ref, live[1], past, scores(past)])
            return state, reply
    after, reply = row_strategy.transition(live, role, signal, deploy, run=run, strategy=strategy)
    if reply["kind"] == "Retired":
        seal = live[-1]
        if seal and (seal[0] == "Covered" or seal[1] in row_cells.ORDER[2:]):
            past = [[live[0], seal, deploy], *past[:1]]
    return (after, past), reply


def observe(receipt, read, *, run, ticket):
    """Check one verified read. The history cannot attest to its own provenance."""
    match receipt:
        case {"details": [_, _, _, list() as past, _]} if len(past) <= 2:
            pass
        case _:
            raise ValueError("missing or oversized forecast")
    ids = [read, ticket]
    for sample in past:
        match sample:
            case [earlier, [_, *_, writer], retirement]:
                ids.extend([earlier, writer, retirement])
            case _:
                raise ValueError("invalid sample")
    require(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids), "bad forecast IDs")
    totals = scores(past)
    check_receipt(receipt, dict(run=run, kind="RowForecast", effect=["Quiet"],
                                details=[read, ticket, row_cells.scope(run), past, totals]))
    return dict(samples=len(past), totals=totals, commands=[])


if __name__ == "__main__":
    from argparse import ArgumentParser
    from .evidence import KEYS
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    print(row_cells.install("0" * 32, KEYS, "RowCells", strategy=parser.parse_args().strategy, forecast=True), end="")
