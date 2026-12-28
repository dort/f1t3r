"""One-group bounds from settled Waiting results, including unsealed retirements."""
from . import row_cells, row_strategy
from .probe import require
from .protocol import check_receipt


def one_group(*rows):
    """Each absent result may agree or disagree. Start with only ab."""
    if "Differs" in rows:
        return "Fits"
    return "Unknown" if "Gap" in rows else "Longer"


def sample(live, retirement):
    ticket, _, _, book, seal = live
    if not all(k in book and book[k][1] == ["Agreed"] for k in "ab"):
        return None

    def evidence(key):
        if key not in book:
            return ["Gap"]
        writer, verdict = book[key]
        return ["Agreed" if verdict == ["Agreed"] else "Differs", writer]

    c, d = evidence("c"), evidence("d")
    bounds = [one_group(c[0]), one_group(c[0], d[0])]
    return [ticket, seal, retirement, book["a"][0], book["b"][0], c, d, bounds]


def transition(state, role, signal, deploy, *, run, strategy):
    live, past = state
    require(strategy in row_cells.STRATEGIES, "unknown strategy")
    match signal:
        case ["RowBounds", ref]:
            reply = dict(run=run, kind="Ignored", effect=["Quiet"], details=[])
            if role == "runner" and live and live[0] == ref and not live[-1]:
                reply.update(kind="RowBounds", details=[deploy, ref, live[1], past])
            return state, reply
    after, reply = row_strategy.transition(live, role, signal, deploy, run=run, strategy=strategy)
    if reply["kind"] == "Retired":
        entry = sample(live, deploy)
        if entry:
            past = [entry, *past[:1]]
    return (after, past), reply


def observe(receipt, read, *, run, ticket):
    """Validate one verified snapshot. Only the journal can establish the order and writers."""
    match receipt:
        case {"details": [_, _, _, list() as past]} if len(past) <= 2:
            pass
        case _:
            raise ValueError("missing or oversized retirement history")
    check_receipt(receipt, dict(run=run, kind="RowBounds", effect=["Quiet"],
                                details=[read, ticket, row_cells.scope(run), past]))
    ids = [read, ticket]
    sealed = 0
    scores = {name: [] for name in row_cells.STRATEGIES}
    for entry in past:
        match entry:
            case [earlier, seal, owner, a, b, c, d, bounds]:
                ids.extend([earlier, owner, a, b])
            case _:
                raise ValueError("invalid retirement")
        for row in (c, d):
            match row:
                case ["Gap"]:
                    pass
                case ["Agreed" | "Differs", writer]:
                    ids.append(writer)
                case _:
                    raise ValueError("invalid Waiting result")
        require(bounds == [one_group(c[0]), one_group(c[0], d[0])], "inconsistent bounds")
        for name, value in zip(scores, bounds, strict=True):
            scores[name].append(value)
        if seal == []:
            continue
        # The compact record can only check the prefix through d.
        match seal:
            case ["Teach", "c", writer]:
                valid = c[0] == "Differs"
            case ["Teach", "d", writer]:
                valid = c[0] == "Agreed" and d[0] == "Differs"
            case ["Teach", "e" | "f" | "g" | "h", writer] | ["Covered", writer]:
                valid = c[0] == d[0] == "Agreed"
            case _:
                raise ValueError("invalid selection")
        require(valid, "seal disagrees with Waiting evidence")
        ids.append(writer)
        sealed += 1
    require(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids), "bad retirement IDs")
    ranges = {name: [values.count("Fits"), len(values) - values.count("Longer")] for name, values in scores.items()}
    return dict(attempts=len(past), sealed=sealed, ranges=ranges, commands=[])


if __name__ == "__main__":
    from argparse import ArgumentParser
    from .evidence import KEYS
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    print(row_cells.install("0" * 32, KEYS, "RowCells", strategy=parser.parse_args().strategy, bounds=True), end="")
