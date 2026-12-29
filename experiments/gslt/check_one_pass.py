"""Audit OnePass, Resume or Bounds and attribute only the reported settled charges."""
import argparse
from collections import Counter
import json
from pathlib import Path

from rholang import ordered_rows, row_cells
from rholang.probe import require
from .check_row_cost import cases, journal, observations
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
    """Only tickets that reached a plan recovering the seal."""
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


def continuation(ticket):
    """Compare three intermediate books with the replies and the recovered d lesson."""
    symbols = {writer: f"w{i}" for i, (_, writer, _, _) in enumerate(ticket)}
    ref = symbols[ticket[0][1]]
    facts, posted, replies = journal(ticket, symbols, ref)
    _, read, last, _ = ticket[-1]
    _, strategy, (target, scope, draft, final, seal), _ = last["details"]
    require(seal[:2] == ["Teach", "d"] and set(final) == set("abcd"), "need the sealed d lesson")
    snapshots = []
    for _, writer, reply, _ in ticket[:-1]:
        if reply["kind"] != "RowPlan":
            continue
        identity, name, live, keys = reply["details"]
        require(identity == writer and name == strategy and reply["run"] == last["run"]
                and live[:3] == [target, scope, draft] and live[4:] == [[]], "unbound intermediate read")
        book = live[3]
        require(all(ordered_rows.valid_entry(k, entry) and (entry[1] == ["Agreed"]) == (k != "d")
                    for k, entry in book.items()), "wrong intermediate verdict")
        if set(book) == set("abd") and keys == ["c"]:
            kind, order = "WaitingForC", "abd"
        elif set(book) == set("abcd") and keys == []:
            kind, order = "ReadyForD", "abcd"
        else:
            raise ValueError("unexpected intermediate book or advice")
        # A writer outside the ticket cannot match any posted submission.
        writers = [symbols.get(book[key][0], "outside") for key in order]
        snapshots.append((kind, ref, symbols[writer], *writers))
    require(len(snapshots) == 3, "need the stopped, fresh and ready reads")
    stop, fresh = snapshots[0][2], snapshots[1][2]
    boundary = ("Interruption", ref, str(len(ticket)), stop, fresh)
    expected = ("Continued", ref, symbols[final["d"][0]], stop, fresh,
                symbols[final["c"][0]], symbols[seal[-1]], symbols[read])
    return [boundary, *snapshots, *facts, *posted, *replies], expected


def after_stop(rows):
    """Compare paths to the second lesson, including any retirement and new Begin."""
    def size(value):
        return len(json.dumps(value, separators=(",", ":")).encode())

    stopped, = [p for p in plans(rows) if p[-1][0] == 15]
    _, second, _ = recoveries(rows)
    start, end = stopped[-1], second[-1]
    before, after = (r[2]["details"][2] for r in (start, end))
    require(before[1:3] == after[1:3] and set(before[3]) == set("abd") and before[4] == []
            and start[2]["details"][-1] == ["c"] and after[4][:2] == ["Teach", "d"],
            "wrong interruption or lesson")
    path = [r for r in rows if start[0] < r[0] <= end[0]]
    counts = Counter(r[2]["kind"] for r in path)
    kept = [key for key, entry in before[3].items() if after[3].get(key) == entry]
    repeated = [r[2]["details"][1] for r in path if r[2]["kind"] == "Checked" and r[2]["details"][1] in before[3]]
    charges = [r[3] for r in path]
    measured = all(type(c) is int and c >= 0 for c in charges)
    require(measured or all(c is None for c in charges), "incomplete charges")
    return dict(same_ticket=before[0] == after[0], batches=len({r[0] for r in path}),
                submissions=len(path), commands=dict(counts), receipt_bytes=sum(size(r[2]) for r in path),
                stopped_book_bytes=size(before[3]), retained=sorted(kept), rechecked=repeated,
                phlo=sum(charges) if measured else None, peak=max(charges) if measured else None)


def check(scenario, mork, text=None):
    result, rows = observations(scenario, text=text)
    require(observations(scenario, True, text=text) == (result, rows), "order changed the comparison")
    tickets = recoveries(rows)
    require([p[0][1] for p in tickets] == [lesson["ticket"] for lesson in result["lessons"]],
            "missing or repeated recovery")
    print(scenario, dict(compare_actions(mork, "row_cost.mm2", cases(tickets))))
    summary = after_stop(rows)
    if summary["same_ticket"]:
        print(dict(compare_actions(mork, "row_cost.mm2", [continuation(tickets[1])])))
    print("after plan 15 through recovery of d", summary)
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
    parser.add_argument("family", choices=("OnePass", "Resume", "Bounds"))
    parser.add_argument("--mork", type=Path, required=True)
    parser.add_argument("--report", type=Path, help="paired deploy tables for this family, excluding retries")
    args = parser.parse_args()
    text = args.report.read_text() if args.report else None
    for strategy in row_cells.STRATEGIES:
        check(args.family + strategy, args.mork, text)
