"""Reconcile the published Forecast charges, then hold out coverage and interrupt recovery."""
import argparse
from collections import Counter
from pathlib import Path
import re

from rholang import ordered_rows, row_cost, row_quote
from rholang.probe import require
from rholang.test_forecast_race import ForecastFixture
from .check_row_evidence import compare_actions

REPORT = Path(__file__).resolve().parents[2] / "docs/handoffs/claude_shard_runs_of_forecast.md"
# First plan after ab to the plan recovering the seal, inclusive.
INTERVALS = {
    "FirstGap": ((6, 10), (20, 26), (31, 45)),
    "BothWaiting": ((6, 10), (20, 24), (29, 41)),
}
BOUNDS_RERUN = {
    "BoundsFirstGap": "BoundsFirstGap at `5689136`, all 55:",
    "BoundsBothWaiting": "BoundsBothWaiting at `5689136`, all 54:",
}


def charges(text, scenario):
    """Only the four columns of the published deploy table are data."""
    label = f"{scenario}:"
    # The OnePass report also contains both repaired Bounds controls.
    # The original schedules have identical receipt kinds and positions,
    # so replay alone would accept a mixture of the two revisions.
    if scenario in BOUNDS_RERUN:
        labels = re.findall(r"^Bounds(?:FirstGap|BothWaiting)(?: at .*)?:$", text, re.MULTILINE)
        if any(" at " in item for item in labels) or "\nOnePassFirstGap:\n" in text:
            require(sorted(labels) == sorted(BOUNDS_RERUN.values()),
                    "need exactly one repaired Bounds pair at 5689136")
            label = BOUNDS_RERUN[scenario]
    parts = re.split(rf"^{re.escape(label)}$", text, flags=re.MULTILINE)
    require(len(parts) == 2, f"need exactly one {scenario} charge table")
    table = parts[1].strip().split("\n\n", 1)[0].splitlines()
    require(len(table) >= 3 and table[0] == "| Batch | Queue | Receipt | Phlo |"
            and re.fullmatch(r"\|(?: *:?-{3,}:? *\|){4}", table[1]),
            f"missing or malformed {scenario} phlo header")
    for line in table[2:]:
        match = re.fullmatch(r"\| (\d+) \| (\d+) \| (\w+) \| (\d{1,3}(?:,\d{3})*) \|", line)
        require(match, "malformed charge")
        batch, queue, kind, phlo = match.groups()
        yield int(batch), int(queue), kind, int(phlo.replace(",", ""))


def observations(scenario, reverse=False, *, text=None):
    """Replay the unsigned schedule. Only a host report can supply charges."""
    host = ForecastFixture(scenario, reverse=reverse)
    result = host.run(scenario)
    host.replay(result, host.trace)
    prices = charges(text, scenario) if text is not None else [None] * len(host.trace)
    payments = []
    for row, charge in zip(host.trace, prices, strict=True):
        raw = row["raw"]
        reply, = raw["views"]["observer"]["receipts"]
        phlo = None
        if charge is not None:
            batch, queue, kind, phlo = charge
            require((batch, queue, kind) == (row["batch"], row["queue"], reply["kind"]), "wrong charge order")
        payments.append((row["batch"], raw["deploy"], reply, phlo))
    return result, payments


def schedule(text, strategy, reverse=False, *, bounds=False):
    scenario = ("Bounds" if bounds else "Forecast") + strategy
    result, payments = observations(scenario, reverse, text=text)
    intervals = []
    for (start, end), lesson in zip(INTERVALS[strategy], result["lessons"], strict=True):
        rows = [item for item in payments if start <= item[0] <= end]
        first, last = rows[0][2], rows[-1][2]
        require(first["kind"] == last["kind"] == "RowPlan", "missing endpoint read")
        ticket, _, _, book, seal = first["details"][2]
        require(ticket == lesson["ticket"] and set(book) == {"a", "b"} and not seal, "wrong initial plan")
        final = last["details"][2]
        require(final[0] == ticket and final[-1][-1] == lesson["seal"], "wrong recovered lesson")
        intervals.append(rows)
    return payments, intervals


def measure(text, strategy, reverse=False):
    payments, intervals = schedule(text, strategy, reverse)
    # The forecast just before the third interval has the only training
    # evidence used by the copy. Replay checks it against both retirements.
    before = INTERVALS[strategy][-1][0] - 1
    forecast, = [reply for b, _, reply, _ in payments if b == before]
    require(forecast["kind"] == "RowForecast", "missing forecast before coverage")
    return sum(item[3] for item in payments), intervals, forecast


def compare(strategy, intervals, forecast):
    """Estimate the next interval before using its own charges or number of groups."""
    c, d, coverage = intervals
    paid, counts = Counter(), Counter()
    for _, _, reply, cost in c + d:
        paid[reply["kind"]] += cost
        counts[reply["kind"]] += 1
    rates = tuple(paid[k] // counts[k] for k in ("Checked", "RowPlan", "Sealed"))
    require(rates == row_cost.RATES[strategy], "different calibration")
    _, ticket, scope, past, scores = forecast["details"]
    first = coverage[0][2]
    live, run = first["details"][2], first["run"]
    require(forecast["run"] == run and live[:2] == [ticket, scope], "different test")
    _, reply = row_cost.transition((live, past), "runner", ["RowCost", live[0]], "read",
                                   run=run, strategy=strategy)
    projection = row_cost.observe(reply, "read", run=run, ticket=live[0])
    require(projection["samples"] == 2 and projection["totals"] == scores and not projection["commands"],
            "wrong window or authority")
    estimate, = [row for row in projection["costs"] if row[0] == strategy]
    # A second calculation gives the same rates the actual command mix.
    # This separates wrong work counts from the errors in the unit prices.
    prices = dict(zip(("Checked", "RowPlan", "Sealed"), rates, strict=True))
    repriced = sum(prices[reply["kind"]] for _, _, reply, _ in coverage)
    return dict(batches_twice=estimate[-2], phlo_twice=estimate[-1],
                actual_batches=len({r[0] for r in coverage}), repriced=repriced,
                actual_phlo=sum(r[3] for r in coverage))


def seal_receipt(reply, ticket, writer, symbols, ref):
    """Extract the seal independently of the plan that reports it."""
    match reply["details"]:
        case [target, ["Teach", key, closer], [source, ["Witness", row, *_]] as entry]:
            require(key == row and ordered_rows.valid_entry(key, entry) and source in symbols,
                    "unbound witness in seal")
            decision = ("Teach", key, symbols[source])
        case [target, ["Covered", closer], []]:
            decision = ("Covered",)
        case _:
            raise ValueError("unreadable seal")
    require(target == ticket and closer == writer, "unbound seal receipt")
    return ("Verified", ref, "Sealed", *decision, symbols[writer])


def journal(rows, symbols, ref, *, through_quote=False):
    """Collect book facts from one plan and receipt facts from its journal."""
    # At a second stop immediately after RowQuote, the last plan is
    # the one *before* the estimate. Keep the quote's own posting.
    require(2 <= len(rows) <= 32, "interval needs two spans of 1 to 16 submissions")
    if through_quote:
        require(rows[-1][2]["kind"] == "RowQuote", "missing quote at the stop")
    _, read, plan, _ = rows[-2 if through_quote else -1]
    require(plan["kind"] == "RowPlan" and plan["details"][0] == read, "wrong book read")
    ticket, _, _, book, seal = plan["details"][2]
    require(len(symbols) == len(rows), "reused submission ID")
    if rows[0][2]["kind"] == "Begun":
        # MM2 proves that each check has a matching entry. Starting at
        # Begin also lets us exclude extra entries with no submission.
        require(ticket == rows[0][1] and len(book) == sum(r[2]["kind"] == "Checked" for r in rows),
                "wrong ticket or row count")
    facts = [("At", "a")]
    if seal:
        require(seal[-1] in symbols, "seal outside journal")
        facts.append(("Read", ref, symbols[read], *seal[:-1], symbols[seal[-1]]))
    for key, (writer, verdict) in book.items():
        require(ordered_rows.valid_entry(key, [writer, verdict]), "unreadable row result")
        facts.append(("Agreed" if verdict == ["Agreed"] else "Differs", key))
        if writer in symbols:
            facts.append(("Result", key, symbols[writer]))
    posted, receipts = [], []
    for i, (_, writer, reply, _) in enumerate(rows):
        item = reply["kind"], symbols[writer]
        posted.append(("Posted", ref, str(i), str(i + 1), *item))
        if reply["kind"] == "Checked":
            # Take the row from its own receipt, independently of the
            # final plan. Replay has checked the full witness payload.
            target, row, entry = reply["details"]
            require(target == ticket and ordered_rows.valid_entry(row, entry) and entry[0] == writer,
                    "unbound checked receipt")
            label = "Agreed" if entry[1] == ["Agreed"] else "Differs"
            receipts.append(("Verified", ref, "Checked", row, label, symbols[writer]))
        elif reply["kind"] == "Sealed":
            receipts.append(seal_receipt(reply, ticket, writer, symbols, ref))
        elif reply["kind"] == "RowQuote":
            # Extract the quoted writers independently of the final book.
            live = reply["details"][2]
            row_quote.observe(reply, writer, run=plan["run"], strategy=plan["details"][1],
                              live=live, one_pass=True)
            keys = "".join(sorted(live[3]))
            require(live[:3] == plan["details"][2][:3] and
                    (keys == "ab" or (keys == "abd" and live[3]["d"][1][0] == "Witness")),
                    "wrong quoted evaluation")
            sources = [symbols.get(live[3][k][0], "outside") for k in keys]
            receipts.append(("Verified", ref, "RowQuote", *sources, symbols[writer]))
        else:
            receipts.append(("Verified", ref, *item))
        if reply["kind"] == "RowPlan" and not reply["details"][2][-1]:
            facts.append(("OpenPlan", ref, symbols[writer]))
    return facts, posted, receipts


def cases(intervals, *, cut=None):
    """Keep the final book even in controls that lose a receipt from the journal."""
    for number, rows in enumerate(intervals):
        # Use small, unique symbols for the already verified synthetic deploy IDs.
        symbols = {writer: f"w{i}" for i, (_, writer, _, _) in enumerate(rows)}
        _, _, plan, _ = rows[-1]
        read, _, (ticket, _, _, book, seal), _ = plan["details"]
        require(seal, "recovery needs a sealed plan")
        ref = symbols.get(ticket, f"t{number}")
        facts, posted, receipts = journal(rows, symbols, ref)
        if cut is None:
            boundary = ("End", ref, str(len(rows)))
        else:
            require(0 < cut <= 16 and 0 < len(rows) - cut <= 16, "span exceeds the four MM2 passes")
            _, writer, start, _ = rows[cut]
            require(rows[0][1] == ticket and start["kind"] == "RowPlan" and
                    start["details"][2][0] == ticket and not start["details"][2][-1], "wrong cut")
            boundary = ("PriceFrom", ref, str(len(rows)), str(cut), symbols[writer])
        facts.insert(0, boundary)
        closing, recovery = symbols[seal[-1]], symbols[read]
        key = seal[1] if seal[0] == "Teach" else "Covered"
        witness = symbols[book[key][0]] if key != "Covered" else "None"
        complete = facts + posted + receipts
        yield complete, ("Recovered", ref, key, witness, closing, recovery)
        unread = [f for f in complete if f[0] != "Read"]
        yield unread + [("Read", ref, "w0", *seal[:-1], closing)], None
        yield unread + [("Read", ref, recovery, *seal[:-1], "different")], None
        if cut is not None:
            # Moving both the writer and the position to the final read
            # preserves every submission and receipt. That read is sealed.
            yield [(*boundary[:-1], recovery), *complete[1:]], None
            yield [(*boundary[:3], str(len(rows) - 1), recovery), *complete[1:]], None
            opened = ("OpenPlan", ref, boundary[-1])
            yield [fact for fact in complete if fact != opened], None
        for i, receipt in enumerate(receipts):
            yield facts + posted[:i] + posted[i + 1:] + receipts, None
            missing = facts + posted + receipts[:i] + receipts[i + 1:]
            yield missing, None
            yield missing + [("Verified", "other", *receipt[2:])], None
            yield missing + [(*receipt[:-1], "different")], None
            if receipt[2] == "Checked":
                _, _, _, row, label, writer = receipt
                yield missing + [("Verified", ref, "Checked", writer)], None
                opposite = "Differs" if label == "Agreed" else "Agreed"
                yield missing + [("Verified", ref, "Checked", row, opposite, writer)], None
                # All submissions and replies still match. Change only
                # the writer evidence in the book, leaving its verdict.
                without = [f for f in complete if f != ("Result", row, writer)]
                yield without, None
                yield without + [("Result", row, "different")], None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", type=Path, required=True)
    args = parser.parse_args()
    text = REPORT.read_text()
    for name in INTERVALS:
        total, intervals, forecast = measure(text, name)
        require(measure(text, name, True) == (total, intervals, forecast), "order changed the comparison")
        print(name, total, compare(name, intervals, forecast))
        print(dict(compare_actions(args.mork, "row_cost.mm2", cases(intervals))))
