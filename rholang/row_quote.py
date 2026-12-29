"""Estimate the phlo of resuming a live Open evaluation on an isolated RowRemaining copy."""
from pathlib import Path
from string import Template

from . import row_remaining
from .protocol import check_receipt

# Pooled c and d intervals on Forecast. The offline comparison reconstructs
# these values from the reported charges before testing them on Bounds.
CHECK = 80917
PLAN = (101976, 11489)  # price at two rows, increment per additional row
SEAL = (160763, 13745)  # price at three rows, increment per additional row
RECOVERY = 1518         # increment over the last unsealed plan

# Same fit on OnePass, excluding all unsealed retirements, coverage
# and Resume. A copy's installed reader determines which prices apply.
ONE_PASS = (80949, (93293, 7836), (160969, 13445), 1020)


def rates(one_pass):
    return ONE_PASS if one_pass else (CHECK, PLAN, SEAL, RECOVERY)


def render(*, one_pass):
    check, (plan, step), (seal, increment), recovery = rates(one_pass)
    return Template(Path(__file__).with_suffix(".rho").read_text()).substitute(
        family="OnePass" if one_pass else "Forecast", check=check, recovery=recovery,
        base_plan=plan - 2 * step, plan_step=step, base_seal=seal - 3 * increment, seal_step=increment)


def path(filled, checks, *, pair, one_pass=False):
    """Estimate each submission from a fresh plan through the read recovering the seal."""
    check, (plan, step), (seal, increment), recovery = rates(one_pass)
    end = filled + checks
    for size in range(filled, end):
        if not (pair and size == filled + 1):
            yield plan + (size - 2) * step
        yield check
    final = plan + (end - 2) * step
    yield final
    yield seal + (end - 3) * increment
    yield final + recovery


def prices(filled, limits, *, one_pass=False):
    """Price both paths. Only the first group may skip an intermediate plan."""
    low, high = limits[:2]
    return [sum(path(filled, n, pair=low == 2, one_pass=one_pass)) for n in (low, high)]


def transition(state, role, signal, deploy, *, run, strategy, one_pass=False):
    match signal:
        case ["RowPlan", _] if one_pass:
            from .one_pass import transition as plan
            _, reply = plan((state, []), role, signal, deploy, run=run, strategy=strategy)
            return state, reply
        case ["RowQuote", ref]:
            same, reply = row_remaining.transition(state, role, ["RowRemaining", ref], deploy,
                                                   run=run, strategy=strategy)
            if reply["kind"] == "RowRemaining":
                details = reply["details"]
                estimates = prices(len(details[2][3]), details[3], one_pass=one_pass)
                reply.update(kind="RowQuote", details=[*details, estimates])
            return same, reply
    return row_remaining.transition(state, role, signal, deploy, run=run, strategy=strategy)


def observe(receipt, read, *, run, strategy, live, one_pass=False):
    """Validate against the journal's live book. Never use the price as evidence of a reply."""
    match receipt:
        case {"details": [_, _, _, _, _] as details}:
            plain = dict(receipt, kind="RowRemaining", details=details[:4])
        case _:
            raise ValueError("missing live estimate")
    result = row_remaining.observe(plain, read, run=run, strategy=strategy, live=live)
    expected = prices(len(live[3]), details[3], one_pass=one_pass)
    check_receipt(receipt, dict(plain, kind="RowQuote", details=[*details[:4], expected]))
    return dict(result, phlo=expected)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from . import evidence, row_cells
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    parser.add_argument("--one-pass", action="store_true", help="install the OnePass reader and its prices")
    args = parser.parse_args()
    print(row_cells.install("0" * 32, evidence.KEYS, "RowCells", strategy=args.strategy,
                            remaining=True, cost=True, one_pass=args.one_pass), end="")
