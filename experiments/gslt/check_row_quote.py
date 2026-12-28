"""Fit prices on Forecast c and d. Test live estimates and receipt coverage on Bounds."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from rholang import row_cost, row_quote
from rholang.probe import require
from .check_row_cost import INTERVALS, REPORT, cases, schedule
from .check_row_evidence import compare_actions

BOUNDS = REPORT.with_name("claude_shard_runs_of_bounds.md")


def calibrate(training):
    """Pool both strategies. Use the two endpoint sizes for each line."""
    checks, extra = [], []
    plans, seals = defaultdict(list), defaultdict(list)
    for interval in training:
        # The last three commands read the decisive book, seal it and
        # read the same book again. Only the last price includes recovery.
        before, seal, after = interval[-3:]
        extra.append(after[3] - before[3])
        seals[len(before[2]["details"][2][3])].append(seal[3])
        for _, _, reply, phlo in interval[:-2]:
            if reply["kind"] == "RowPlan":
                plans[len(reply["details"][2][3])].append(phlo)
            else:
                require(reply["kind"] == "Checked", "unexpected training command")
                checks.append(phlo)

    def mean(values):
        return sum(values) // len(values)

    require(len(checks) == 7 and len(extra) == 4 and set(plans) == {2, 3, 4} and set(seals) == {3, 4},
            "need only the two Forecast lessons on both strategies")
    return (mean(checks), (mean(plans[2]), (mean(plans[4]) - mean(plans[2])) // 2),
            (mean(seals[3]), mean(seals[4]) - mean(seals[3])), mean(extra))


def starts(payments, intervals):
    """The priced path starts at an unsealed plan. Keep the journal back to its own Begin."""
    for interval in intervals:
        ticket = interval[0][2]["details"][2][0]
        begin, = [i for i, (_, writer, reply, _) in enumerate(payments)
                  if writer == ticket and reply["kind"] == "Begun"]
        rows = [item for item in payments[begin:] if item[0] <= interval[-1][0]]
        require(rows[-len(interval):] == interval, "incomplete price interval")
        for i, (_, _, reply, _) in enumerate(rows):
            if reply["kind"] == "RowPlan" and not reply["details"][2][-1]:
                yield rows, i


def compare(strategy, rows, cut):
    """Quote from one verified book before counting actual checks or looking at charges."""
    batch, _, plan, _ = rows[cut]
    live, run = plan["details"][2], plan["run"]
    same, reply = row_quote.transition(live, "runner", ["RowQuote", live[0]], "quote", run=run, strategy=strategy)
    result = row_quote.observe(reply, "quote", run=run, strategy=strategy, live=live)
    require(same == live and not result["commands"], "quote changed work")
    low, high = result["phlo"]

    # For the unit-price comparison give both models the actual path.
    # Neither model gets the actual charges as input.
    rest = rows[cut:]
    counts = Counter(r["kind"] for _, _, r, _ in rest)
    n = counts["Checked"]
    first, last = result["checks"]
    groups = n - int(first == 2)
    require(first <= n <= last and counts == Counter(Checked=n, RowPlan=groups + 2, Sealed=1),
            "wrong recovery path")
    check, plan_rate, seal = row_cost.RATES[strategy]
    flat = n * check + counts["RowPlan"] * plan_rate + seal
    sized = row_quote.prices(len(live[3]), [first, n])[1]
    require(low <= sized <= high, "price outside the two model paths")
    return batch, low, high, flat, sized, sum(row[3] for row in rest)


def controls(stops):
    for rows, cut in stops:
        yield from cases([rows], cut=cut)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", required=True, type=Path)
    args = parser.parse_args()
    training = [interval for name in INTERVALS for interval in schedule(REPORT.read_text(), name)[1][:2]]
    require(calibrate(training) == (row_quote.CHECK, row_quote.PLAN, row_quote.SEAL, row_quote.RECOVERY),
            "different Forecast prices")
    print("strategy batch shortest longest flat(actual path) sized(actual path) paid")
    for name in INTERVALS:
        text = BOUNDS.read_text()
        data = schedule(text, name, bounds=True)
        require(data == schedule(text, name, reverse=True, bounds=True), "order changed the schedule")
        stops = list(starts(*data))
        for rows, cut in stops:
            print(name, *compare(name, rows, cut))
        print(dict(compare_actions(args.mork, "row_cost.mm2", controls(stops))))
