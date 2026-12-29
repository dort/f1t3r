"""Audit a OnePass or Bounds schedule and attribute only its reported settled charges."""
import argparse
from pathlib import Path

from rholang import row_cells
from rholang.probe import require
from .check_row_cost import cases, observations
from .check_row_evidence import compare_actions


def plans(rows):
    """Each prefix begins at the current ticket's Begin, including both queues."""
    start = None
    for i, (_, _, reply, _) in enumerate(rows):
        if reply["kind"] == "Begun":
            start = i
        elif reply["kind"] == "Retired":
            start = None
        elif reply["kind"] == "RowPlan":
            require(start is not None, "plan outside a live evaluation")
            require(rows[start][1] == reply["details"][2][0], "plan on a different ticket")
            yield rows[start:i + 1]


def recoveries(rows):
    """The three complete tickets, excluding both unsealed retirements."""
    return [p for p in plans(rows) if p[-1][2]["details"][2][-1]]


def prices(rows):
    """Split each ticket at an already paid plan. Never cross a retirement."""
    require(all(type(r[3]) is int and r[3] >= 0 for r in rows), "need the complete charge table")
    completed = {p[0][1]: p for p in recoveries(rows)}
    for prefix in plans(rows):
        batch, _, reply, charge = prefix[-1]
        ticket, _, _, book, _ = reply["details"][2]
        full = completed.get(ticket)
        remaining = None
        if full is not None:
            require(full[:len(prefix)] == prefix, "plan outside recovery interval")
            remaining = sum(r[3] for r in full[len(prefix):])
        yield batch, len(book), charge, sum(r[3] for r in prefix), remaining


def check(scenario, mork, text=None):
    result, rows = observations(scenario, text=text)
    require(observations(scenario, True, text=text) == (result, rows), "order changed the comparison")
    tickets = recoveries(rows)
    require([p[0][1] for p in tickets] == [lesson["ticket"] for lesson in result["lessons"]],
            "missing or repeated recovery")
    print(scenario, dict(compare_actions(mork, "row_cost.mm2", cases(tickets))))
    if text is None:
        print("No report supplied. Phlo unknown.")
        return
    costs = list(prices(rows))
    print("batch rows plan paid_from_begin remaining_through_recovery")
    for line in costs:
        print(*line)
    print("installed", rows[0][3], "plans", sum(line[2] for line in costs),
          "peak", max(r[3] for r in rows), "settled total", sum(r[3] for r in rows))
    last = tickets[-1][-5:]
    require([r[2]["kind"] for r in last] == ["RowPlan", "Checked", "RowPlan", "Sealed", "RowPlan"]
            and last[0][2]["details"][-1] == ["h"] and last[1][2]["details"][1] == "h", "wrong final gap")
    print("plan h plan seal recovery", *(r[3] for r in last))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("OnePass", "Bounds"))
    parser.add_argument("--mork", type=Path, required=True)
    parser.add_argument("--report", type=Path, help="paired deploy tables for this family, excluding retries")
    args = parser.parse_args()
    text = args.report.read_text() if args.report else None
    for strategy in row_cells.STRATEGIES:
        check(args.family + strategy, args.mork, text)
