"""Estimate work through a recovered Open lesson from the sealed Forecast window."""
from . import row_forecast
from .protocol import check_receipt

# Floor the observed mean per check, plan and seal, separately per
# strategy. Only the c and d intervals of the original Forecast runs
# enter here. See docs/handoffs/claude_shard_runs_of_forecast_review_by_codex.md.
RATES = {
    "FirstGap": (243648 // 3, 795797 // 7, 335756 // 2),
    "BothWaiting": (322775 // 4, 706244 // 6, 348531 // 2),
}


def estimates(samples, scores):
    """Return totals, keeping the sample count as the denominator. No samples means no estimate."""
    if not samples:
        return []
    totals = []
    for name, checks, groups, _ in scores:
        plans = groups + 2 * samples
        batches = 2 * groups + 3 * samples
        phlo = sum(count * rate for count, rate in zip((checks, plans, samples), RATES[name], strict=True))
        totals.append([name, plans, samples, batches, phlo])
    return totals


def transition(state, role, signal, deploy, *, run, strategy):
    """The new read takes its entire input from the existing read-only forecast."""
    match signal:
        case ["RowCost", ticket]:
            same, reply = row_forecast.transition(state, role, ["RowForecast", ticket], deploy,
                                                 run=run, strategy=strategy)
            if reply["kind"] == "RowForecast":
                past, scores = reply["details"][3:]
                reply.update(kind="RowCost", details=[*reply["details"], estimates(len(past), scores)])
            return same, reply
    return row_forecast.transition(state, role, signal, deploy, run=run, strategy=strategy)


def observe(receipt, read, *, run, ticket):
    """Validate the forecast and prices. Only the journal can establish who wrote each sample."""
    match receipt:
        case {"details": [_, _, _, _, _, _] as details}:
            forecast = dict(receipt, kind="RowForecast", details=details[:5])
        case _:
            raise ValueError("missing cost forecast")
    result = row_forecast.observe(forecast, read, run=run, ticket=ticket)
    costs = estimates(result["samples"], result["totals"])
    check_receipt(receipt, dict(forecast, kind="RowCost", details=[*forecast["details"], costs]))
    return dict(result, costs=costs)


if __name__ == "__main__":
    from argparse import ArgumentParser
    from . import evidence, row_cells
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=row_cells.STRATEGIES)
    print(row_cells.install("0" * 32, evidence.KEYS, "RowCells", strategy=parser.parse_args().strategy,
                            forecast=True, cost=True), end="")
