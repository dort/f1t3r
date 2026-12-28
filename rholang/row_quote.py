"""Estimate the phlo of resuming a live Open evaluation on an isolated RowRemaining copy."""
from . import row_remaining
from .protocol import check_receipt

# Pooled c and d intervals on Forecast. The offline comparison reconstructs
# these values from the reported charges before testing them on Bounds.
CHECK = 80917
PLAN = (101976, 11489)  # price at two rows, increment per additional row
SEAL = (160763, 13745)  # price at three rows, increment per additional row
RECOVERY = 1518         # increment over the last unsealed plan


def prices(filled, limits):
    """Price both paths. Only the first group may skip an intermediate plan."""
    low, high = limits[:2]
    estimates = []
    for checks in (low, high):
        end = filled + checks
        sizes = [n for n in range(filled, end + 1) if not (low == 2 and n == filled + 1)]
        plans = sum(PLAN[0] + (n - 2) * PLAN[1] for n in [*sizes, end])
        estimates.append(checks * CHECK + plans + SEAL[0] + (end - 3) * SEAL[1] + RECOVERY)
    return estimates


def transition(state, role, signal, deploy, *, run, strategy):
    match signal:
        case ["RowQuote", ref]:
            same, reply = row_remaining.transition(state, role, ["RowRemaining", ref], deploy,
                                                   run=run, strategy=strategy)
            if reply["kind"] == "RowRemaining":
                details = reply["details"]
                reply.update(kind="RowQuote", details=[*details, prices(len(details[2][3]), details[3])])
            return same, reply
    return row_remaining.transition(state, role, signal, deploy, run=run, strategy=strategy)


def observe(receipt, read, *, run, strategy, live):
    """Validate against the journal's live book. Never use the price as evidence of a reply."""
    match receipt:
        case {"details": [_, _, _, _, _] as details}:
            plain = dict(receipt, kind="RowRemaining", details=details[:4])
        case _:
            raise ValueError("missing live estimate")
    result = row_remaining.observe(plain, read, run=run, strategy=strategy, live=live)
    expected = prices(len(live[3]), details[3])
    check_receipt(receipt, dict(plain, kind="RowQuote", details=[*details[:4], expected]))
    return dict(result, phlo=expected)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from . import evidence, row_cells
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    print(row_cells.install("0" * 32, evidence.KEYS, "RowCells", strategy=parser.parse_args().strategy,
                            remaining=True, cost=True), end="")
