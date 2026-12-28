"""One-group bounds from settled Waiting results, including unsealed retirements."""
from pathlib import Path

from . import gslt, ordered_rows, row_cells, row_strategy
from .deploy import digest
from .probe import require
from .protocol import check_receipt


def replay_installation(term, recorded_hash):
    """Recognize the exact Bounds installation queued before the retirement fix."""
    if digest(term) == recorded_hash:
        return term
    current = Path(__file__).with_suffix(".rho").read_text()
    original = Path(__file__).with_name("replay") / "row_bounds_848001c.rho"
    call = "recordBounds!(ticket, progress, identity, parts, *out)"
    old_call = "recordBounds!(ticket, progress.nth(3), identity, parts, *out)"
    require(term.count(current) == term.count(call) == 1, "unexpected Bounds template")
    previous = term.replace(current, original.read_text()).replace(call, old_call)
    require(digest(previous) == recorded_hash, "unknown signed term for Bounds installation")
    return previous


def one_group(*rows):
    """Each absent result may agree or disagree. Start with only ab."""
    if "Differs" in rows:
        return "Fits"
    return "Unknown" if "Gap" in rows else "Longer"


def sample(live, retirement):
    ticket, _, _, book, seal = live

    def evidence(key):
        if key not in book:
            return ["Gap"]
        require(ordered_rows.valid_entry(key, book[key]), "unreadable retirement evidence")
        writer, verdict = book[key]
        return ["Agreed" if verdict == ["Agreed"] else "Differs", writer]

    a, b = evidence("a"), evidence("b")
    if a[0] != "Agreed" or b[0] != "Agreed":
        return None
    c, d = evidence("c"), evidence("d")
    bounds = [one_group(c[0]), one_group(c[0], d[0])]
    return [ticket, seal, retirement, a[1], b[1], c, d, bounds]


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
        try:
            entry = sample(live, deploy)
        except ValueError:
            return state, dict(run=run, kind="Ignored", effect=["Quiet"], details=[],
                               state=[gslt.initial(), [], [*live[:3], live[4]]])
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
