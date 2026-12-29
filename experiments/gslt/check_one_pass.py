"""Audit the Open schedules and attribute only the reported settled charges."""
import argparse
from collections import Counter
import json
from pathlib import Path

from rholang import activation_race, ordered_rows, row_bounds, row_cells, row_quote
from rholang.probe import require
from rholang.protocol import check_receipt
from .check_row_bounds import observation
from .check_row_cost import cases, journal, observations
from .check_row_evidence import compare_actions
from .check_row_quote import BOUNDS, calibrate

ONE_PASS = BOUNDS.with_name("claude_shard_runs_of_one_pass.md")
RESUME = BOUNDS.with_name("claude_shard_runs_of_resume.md")
QUOTE = BOUNDS.with_name("claude_shard_runs_of_quote.md")
STOP = 15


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


def plan_journal(prefix):
    """Match one plan to the submissions from its Begin through this read only."""
    symbols = submission_ids(prefix)
    ticket = symbols[prefix[0][1]]
    read = symbols[prefix[-1][1]]
    facts, posted, verified = journal(prefix, symbols, ticket)
    return ("Through", ticket, str(len(prefix)), read), facts, posted, verified


def slot_facts(book, verified):
    """Only the snapshot supplies gaps. Use the check replies for completed rows."""
    yield "At", "a"
    for key in row_cells.ORDER:
        if key not in book:
            yield "Pending", key
    for _, _, kind, *details in verified:
        if kind == "Checked":
            key, verdict, writer = details
            yield verdict, key
            yield "Result", key, writer


def plan_evidence(rows, strategy):
    """Compare each reported book and the advice for that book independently."""
    matches, advice = [], []
    for prefix in plans(rows):
        through, facts, posted, verified = plan_journal(prefix)
        _, ticket, _, read = through
        matches.append(([through, *facts, *posted, *verified], ("Matched", ticket, read)))

        plan = prefix[-1][2]
        _, mode, live, keys = plan["details"]
        begun = prefix[0][2]
        require(mode == strategy and plan["run"] == begun["run"] and live[:3] == begun["state"][2][:3],
                "plan for another strategy or draft")
        book, seal = live[3:]
        evidence = [("Strategy", strategy), *slot_facts(book, verified)]
        if seal:
            require(keys == [], "sealed plan suggests work")
            expected = None
        else:
            evidence.append(("Unsealed", "Yes"))
            match keys:
                case []:
                    expected = ("SealRows",)
                case [key]:
                    expected = ("Single", key)
                case [left, right]:
                    expected = ("Pair", left, right)
                case _:
                    raise ValueError("invalid plan advice")
        advice.append((evidence, expected))
    return matches, advice


def quote_evidence(prefix, strategy, *, coverage=False):
    """Audit Begin through RowQuote without the fresh plan or any later result."""
    batches = [23, 24, 24, 25, 26, 27] if coverage else [12, 13, 13, 14, STOP, STOP + 1]
    kinds = ["Begun", "Checked", "Checked", "RowBounds" if coverage else "Checked", "RowPlan", "RowQuote"]
    require([b for b, *_ in prefix] == batches
            and [r[2]["kind"] for r in prefix] == kinds,
            "need the journal from Begin through the quote")
    ids = submission_ids(prefix)
    ticket, stop, read = (ids[prefix[i][1]] for i in (0, -2, -1))
    begun, plan, quote = (prefix[i][2] for i in (0, -2, -1))
    _, mode, live, keys = plan["details"]
    checked = "ab" if coverage else "abd"
    advice = ["c", "d"] if coverage and strategy == "BothWaiting" else ["c"]
    require(all(reply["run"] == begun["run"] for _, _, reply, _ in prefix)
            and mode == strategy and keys == advice and set(live[3]) == set(checked)
            and live[:3] == begun["state"][2][:3] and live == quote["details"][2],
            "quote and stopped plan must describe the same evaluation")
    if coverage:
        _, writer, history, _ = prefix[3]
        row_bounds.observe(history, writer, run=begun["run"], ticket=prefix[0][1])
    # journal checks the quote's identity, bounds and fitted price.
    facts, posted, verified = journal(prefix, ids, ticket, through_quote=True)
    book = live[3]
    writers = {}
    for _, writer, reply, _ in prefix[1:1 + len(checked)]:
        _, key, entry = reply["details"]
        require(key in book and entry[1] == book[key][1], "different quoted witness")
        writers[key] = ids[writer]
    require(set(writers) == set(checked), "missing check before quote")
    gaps = "cdefgh" if coverage else "c"
    audit = [("AtQuote", ticket, str(len(prefix))), *(("Pending", k) for k in gaps), *facts, *posted, *verified]
    work = [("Strategy", ticket, strategy), ("Unsealed", ticket), *slot_facts(book, verified)]
    return ((audit, ("Quoted", ticket, stop, read, *(writers[k] for k in checked))),
            (work, ("Remaining", ticket, *map(str, quote["details"][3]))))


def coverage_continuation(ticket, strategy):
    """Match both plans and the intervening quote to the first two writers at recovery."""
    ids = submission_ids(ticket)
    ref = ids[ticket[0][1]]
    facts, posted, verified = journal(ticket, ids, ref)
    _, mode, (target, scope, draft, final, seal), _ = ticket[-1][2]["details"]
    require(mode == strategy and seal[:1] == ["Covered"] and set(final) == set(row_cells.ORDER),
            "need the recovered coverage seal")
    reads = []
    for i, expected in ((4, 26), (6, 28)):
        batch, writer, plan, _ = ticket[i]
        require(batch == expected and plan["kind"] == "RowPlan", "wrong coverage plan")
        read, name, live, keys = plan["details"]
        require(read == writer and name == strategy and plan["run"] == ticket[-1][2]["run"]
                and live[:3] == [target, scope, draft] and live[-1] == [] and set(live[3]) == set("ab")
                and all(ordered_rows.valid_entry(k, live[3][k]) and live[3][k][1] == ["Agreed"] for k in "ab")
                and keys == (["c", "d"] if strategy == "BothWaiting" else ["c"]), "wrong open book")
        reads.append(("WaitingForCD", ref, ids[read], *(ids.get(live[3][k][0], "outside") for k in "ab")))
    stop, fresh = (r[2] for r in reads)
    boundary = ("QuotedInterruption", ref, str(len(ticket)), "5", "6", stop, ids[ticket[5][1]], fresh)
    expected = ("Continued", ref, ids[final["a"][0]], ids[final["b"][0]], stop, fresh,
                ids[seal[-1]], ids[ticket[-1][1]])
    return [boundary, *reads, *facts, *posted, *verified], expected


def coverage_prices(ticket, strategy):
    """Separate the stopped plan, quote fee and all submissions the quote actually prices."""
    quote_evidence(ticket[:6], strategy, coverage=True)
    _, _, live, bounds, estimates = ticket[5][2]["details"]
    rest = ticket[6:]
    pair = strategy == "BothWaiting"
    expected = []
    batch = 28
    for group in (["cd", "e", "f", "g", "h"] if pair else list("cdefgh")):
        expected.append((batch, "RowPlan", None))
        expected.extend((batch + 1, "Checked", k) for k in group)
        batch += 2
    expected.extend([(batch, "RowPlan", None), (batch + 1, "Sealed", None), (batch + 2, "RowPlan", None)])
    actual = [(b, r["kind"], r["details"][1] if r["kind"] == "Checked" else None) for b, _, r, _ in rest]
    require(actual == expected and rest[0][2]["details"][2] == live
            and rest[-1][2]["details"][2][-1] == ["Covered", rest[-2][1]], "wrong coverage path")
    predicted = list(row_quote.path(2, 6, pair=pair, one_pass=True))
    require(len(rest) == len(predicted) and len({b for b, *_ in rest}) == bounds[-1]
            and sum(predicted) == estimates[1], "wrong long path estimate")
    measured = all(type(r[3]) is int and r[3] >= 0 for r in ticket)
    require(measured or all(r[3] is None for r in ticket), "incomplete charges")
    paid = sum(r[3] for r in rest) if measured else None
    return dict(stopped_plan=ticket[4][3], quote_fee=ticket[5][3], predicted=estimates,
                batches=bounds[-1], submissions=len(rest), settled=paid,
                after_stop=paid + ticket[5][3] if measured else None)


def aligned_coverage(rows, control):
    """Compare the shared synthetic receipts up to a one-to-one renaming of deploy IDs."""
    # Quote acts on 26. Coverage discards 26 and starts the same work at
    # 28. Match in submission order so a paired batch keeps both queues.
    common = [r for r in rows if r[0] not in (26, 27)]
    pairs = list(zip(common, control, strict=True))
    writers = {old[1]: new[1] for new, old in pairs}
    require(len(writers) == len(control) and len({r[1] for r in rows}) == len(rows), "reused submission ID")

    def rename(value):
        if isinstance(value, list):
            return [rename(v) for v in value]
        if isinstance(value, dict):
            return {k: rename(v) for k, v in value.items()}
        return writers.get(value, value)

    for new, old in pairs:
        require(new[0] == old[0] + (2 if old[0] >= 26 else 0), "misaligned coverage batch")
        check_receipt(new[2], rename(old[2]))
    return pairs


def coverage_comparison(rows, control, strategy):
    """Compare the fresh plan through recovery with the same work in the earlier Quote run."""
    pairs = aligned_coverage(rows, control)
    ticket = recoveries(rows)[-1]
    summary = coverage_prices(ticket, strategy)
    direct = recoveries(control)[-1][4:]
    require(direct[0][0] == 26 and direct[-1][0] + 2 == ticket[-1][0], "wrong Quote interval")
    require(all(type(r[3]) is int and r[3] >= 0 for r in control), "need the Quote control charges")
    priced = summary["settled"] is not None
    if priced:
        require(all(type(r[3]) is int and r[3] >= 0 for r in rows), "incomplete Coverage charges")
    else:
        require(all(r[3] is None for r in rows), "incomplete Coverage charges")
    prediction = row_quote.path(2, 6, pair=strategy == "BothWaiting", one_pass=True)
    lines, previous, current = [], Counter(), Counter()
    for new, old, estimate in zip(ticket[6:], direct, prediction, strict=True):
        kind = new[2]["kind"]
        label = new[2]["details"][1] if kind == "Checked" else kind
        lines.append((new[0], old[0], label, estimate, old[3], new[3]))
        previous[kind] += old[3] - estimate
        if priced:
            current[kind] += new[3] - estimate

    baseline = sum(r[3] for r in direct)
    summary.update(quote_control=baseline, control_minus_prediction=previous.total(), control_by_kind=dict(previous))
    if priced:
        fee, = [r[3] for r in rows if r[2]["kind"] == "RowQuote" and r[0] == 16]
        outside = sum(new[3] - old[3] for new, old in pairs if old[0] < 26 or old[0] > direct[-1][0])
        total = sum(r[3] for r in rows) - sum(r[3] for r in control)
        require(total == outside + summary["stopped_plan"] + summary["after_stop"] - baseline,
                "unaccounted coverage charge")
        summary.update(fee_27_minus_16=summary["quote_fee"] - fee,
                       settled_minus_prediction=current.total(), settled_by_kind=dict(current),
                       work_delta=summary["settled"] - baseline, outside_delta=outside, whole_run_delta=total)
    return lines, summary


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


def quote_position(ticket):
    positions = [i for i, row in enumerate(ticket) if row[2]["kind"] == "RowQuote"]
    if not positions:
        return None
    require(len(positions) == 1 and ticket[positions[0]][0] == STOP + 1, "wrong quote batch")
    return positions[0]


def resume_cut(ticket):
    """First predicted submission, excluding the optional price request itself."""
    position = quote_position(ticket)
    batch = STOP + 1 if position is None else STOP + 2
    cuts = [i for i, row in enumerate(ticket) if row[0] == batch and row[2]["kind"] == "RowPlan"]
    require(len(cuts) == 1 and (position is None or cuts[0] == position + 1),
            "need one fresh read after the stop")
    return cuts[0]


def continuation(ticket, *, cut=None):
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
    if cut is None:
        cut = resume_cut(ticket)
    boundary = ("Interruption", ref, str(len(ticket)), str(cut), stop, fresh)
    position = quote_position(ticket)
    if position is not None:
        quote = symbols[ticket[position][1]]
        boundary = ("QuotedInterruption", ref, str(len(ticket)), str(position), str(cut), stop, quote, fresh)
    expected = ("Continued", ref, symbols[final["d"][0]], stop, fresh,
                symbols[final["c"][0]], symbols[seal[-1]], symbols[read])
    return [boundary, *snapshots, *facts, *posted, *replies], expected


def after_stop(rows):
    """Compare paths to the second lesson, including any retirement and new Begin."""
    def size(value):
        return len(json.dumps(value, separators=(",", ":")).encode())

    stopped, = [p for p in plans(rows) if p[-1][0] == STOP]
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


def phases(rows):
    """Align settled runs at the recovery of d, even when the batch numbers differ."""
    end = recoveries(rows)[1][-1][0]
    costs = Counter()
    for batch, _, reply, paid in rows:
        require(type(paid) is int and paid >= 0, "need the complete charge table")
        if batch == 1:
            phase = "installation"
        elif batch <= STOP:
            phase = "through stop after installation"
        elif batch <= end:
            phase = "through recovery of d"
        elif reply["kind"] == "Retired":
            phase = "later retirements"
        elif reply["kind"] == "RowBounds":
            phase = "later history reads"
        else:
            phase = "other work after recovery"
        costs[phase] += paid
    return dict(costs)


def submission_ids(rows):
    """Use the same short name for each writer across tickets and windows."""
    ids = {writer: f"w{i}" for i, (_, writer, _, _) in enumerate(rows)}
    require(len(ids) == len(rows), "reused submission ID")
    return ids


def retirement_facts(ticket, owner, ids):
    """Use check replies for results and the last plan for explicit gaps."""
    target = ticket[0][1]
    ref = ids[target]
    _, _, replies = journal(ticket, {r[1]: ids[r[1]] for r in ticket}, ref)
    _, _, _, book, seal = ticket[-1][2]["details"][2]
    facts = [("At", "a"), ("Retired", ref, ids[owner])]
    facts.extend(("Pending", key) for key in row_cells.ORDER if key not in book)
    for _, _, kind, *details in replies:
        if kind == "Checked":
            key, verdict, writer = details
            require(key in row_cells.ORDER and key in book and ids.get(book[key][0]) == writer,
                    "wrong retirement writer")
            require((book[key][1] == ["Agreed"]) == (verdict == "Agreed"), "wrong retirement verdict")
            facts.extend([(verdict, key), ("Result", key, writer)])
    if seal:
        require(ticket[-2][2]["kind"] == "Sealed" and ticket[-2][2]["details"][1] == seal,
                "wrong seal before retirement")
        facts.append(("Sealed", ref, *seal[:-1], ids[seal[-1]]))
    else:
        require(all(r[2]["kind"] != "Sealed" for r in ticket), "lost seal before retirement")
        facts.append(("Unsealed", ref))
    return facts


def retirement_windows(rows):
    """Pair both slots in each replayed read with their source journals, newest first."""
    ids = submission_ids(rows)
    start = None
    recent, cases = [], []
    reads = {}
    for i, (batch, writer, reply, _) in enumerate(rows):
        if reply["kind"] == "Begun":
            require(start is None, "overlapping retirement tickets")
            start = i
        elif reply["kind"] == "Retired":
            require(start is not None and reply["details"] == [rows[start][1]], "wrong retirement")
            # The final ab ticket has no later read. Count its charge
            # without claiming that we have observed a saved record.
            reads[batch] = []
            recent = [(batch, rows[start:i], writer), *recent[:1]]
            start = None
        elif reply["kind"] == "RowBounds":
            require(start is not None, "history outside a ticket")
            row_bounds.observe(reply, writer, run=rows[0][2]["run"], ticket=rows[start][1])
            history = reply["details"][3]
            require(len(history) == len(recent), "missing or extra retirement record")
            for entry, (retired, ticket, owner) in zip(history, recent, strict=True):
                reads[retired].append(batch)
                cases.append((retirement_facts(ticket, owner, ids), observation(entry, ids=ids)))
    return reads, cases


def remembered(rows):
    """Follow the sealed d ticket into both subsequent retirement windows."""
    _, ticket, coverage = recoveries(rows)
    end, _, recovery, _ = ticket[-1]
    target, _, _, book, seal = recovery["details"][2]
    require(seal[:2] == ["Teach", "d"], "need the recovered d lesson")
    later = [r for r in rows if r[0] > end]
    _, owner, retired, _ = later[0]
    require(retired["kind"] == "Retired" and retired["details"] == [target], "wrong retirement")
    first, second = [r for r in later if r[2]["kind"] == "RowBounds"]
    start, last = [r for r in later if r[2]["kind"] == "Begun"]
    require(start == coverage[0] and start[0] < first[0] < coverage[-1][0] < last[0] < second[0],
            "need history reads around coverage")

    ids = submission_ids(rows)
    ref = ids[target]
    facts, posted, replies = journal(ticket, {r[1]: ids[r[1]] for r in ticket}, ref)
    reads = ids[first[1]], ids[second[1]]
    facts.extend([("Follow", ref, str(len(ticket)), *reads), ("Retired", ref, ids[owner])])
    for begin, (_, read, reply, _) in ((start, first), (last, second)):
        row_bounds.observe(reply, read, run=recovery["run"], ticket=begin[1])
        history = reply["details"][3]
        for slot, (old, choice, retirement, a, b, c, d, _) in enumerate(history):
            if choice[:2] == ["Teach", "d"]:
                writers = (old, choice[-1], retirement, a, b, c[1], d[1])
                facts.append(("SavedD", ids[read], str(slot), *(ids.get(w, "outside") for w in writers)))
    expected = ("Remembered", ref, ids[book["d"][0]], ids[seal[-1]], ids[owner], *reads)
    return [*facts, *posted, *replies], expected


def calibration(runs):
    """Use only the completed OnePass c and d lessons, from the first plan after ab."""
    training = []
    for rows in runs:
        first, second, _ = recoveries(rows)
        for ticket, key in ((first, "c"), (second, "d")):
            start = next(i for i, row in enumerate(ticket) if row[2]["kind"] == "RowPlan")
            live = ticket[start][2]["details"][2]
            require(set(live[3]) == set("ab") and ticket[-1][2]["details"][2][-1][:2] == ["Teach", key],
                    "wrong OnePass training interval")
            training.append(ticket[start:])
    return calibrate(training)


def resume_prices(ticket, cut):
    """Check the prediction against the paid plan, excluding any quote from the five charges."""
    require(0 < cut < len(ticket), "cut outside the ticket")
    position = quote_position(ticket)
    first = cut if position is None else position
    require(first > 0 and cut == resume_cut(ticket), "wrong stopped plan")
    batch, _, stopped, _ = ticket[first - 1]
    require(batch == STOP and stopped["kind"] == "RowPlan", "wrong stopped plan")
    _, strategy, live, _ = stopped["details"]
    options = dict(run=stopped["run"], strategy=strategy, one_pass=True)
    if position is None:
        read = "quote"
        same, reply = row_quote.transition(live, "runner", ["RowQuote", live[0]], read, **options)
        require(same == live, "quote changed the live book")
    else:
        batch, read, reply, _ = ticket[position]
    result = row_quote.observe(reply, read, live=live, **options)
    require(not result["commands"] and result["checks"] == [1, 1]
            and result["batches"] == [5, 5], "unexpected work after the stop")
    predicted = list(row_quote.path(len(live[3]), 1, pair=False, one_pass=True))
    require(result["phlo"] == [sum(predicted)] * 2, "inconsistent path prices")
    rest = ticket[cut:]
    require([row[0] for row in rest] == list(range(batch + 1, batch + 6))
            and [row[2]["kind"] for row in rest] == ["RowPlan", "Checked", "RowPlan", "Sealed", "RowPlan"],
            "wrong five submissions")
    return [(batch, receipt["kind"], estimate, paid)
            for (batch, _, receipt, paid), estimate in zip(rest, predicted, strict=True)]


def check(scenario, mork, text=None, *, restart=None):
    result, rows = observations(scenario, text=text)
    require(observations(scenario, True, text=text) == (result, rows), "order changed the comparison")
    tickets = recoveries(rows)
    require([p[0][1] for p in tickets] == [lesson["ticket"] for lesson in result["lessons"]],
            "missing or repeated recovery")
    strategy = activation_race.PLAN_SCENARIOS[scenario]
    coverage = scenario in activation_race.COVERAGE_SCENARIOS
    if scenario in activation_race.QUOTE_SCENARIOS or coverage:
        prefix = [r for r in rows if 12 <= r[0] <= STOP + 1]
        audit, work = quote_evidence(prefix, strategy)
        print("through quote", dict(compare_actions(mork, "row_cost.mm2", [audit])))
        print("quoted work", dict(compare_actions(mork, "row_remaining.mm2", [work])))
    if coverage:
        ticket = tickets[-1]
        audit, work = quote_evidence(ticket[:6], strategy, coverage=True)
        print("through the second quote", dict(compare_actions(mork, "row_cost.mm2", [audit])))
        print("work after ab", dict(compare_actions(mork, "row_remaining.mm2", [work])))
        full = coverage_continuation(ticket, strategy)
        print("through coverage", dict(compare_actions(mork, "row_cost.mm2", [full])))
        _, control = observations("Quote" + strategy, text=QUOTE.read_text())
        lines, comparison = coverage_comparison(rows, control, strategy)
        cuts = ((recoveries(control)[-1], 4), (ticket, 6))
        audits = (case for journal_rows, cut in cuts for case in cases([journal_rows], cut=cut))
        print("Quote and Coverage from their own plans", dict(compare_actions(mork, "row_cost.mm2", audits)))
        print("Coverage_batch Quote_batch command predicted Quote_settled Coverage_settled")
        for line in lines:
            print(*line)
        print("coverage from fresh plan 28", comparison)
    matches, advice = plan_evidence(rows, strategy)
    print(scenario, "plans", dict(compare_actions(mork, "row_cost.mm2", matches)))
    print("plan advice", dict(compare_actions(mork, "row_strategy.mm2", advice)))
    print(scenario, dict(compare_actions(mork, "row_cost.mm2", cases(tickets))))
    print(dict(compare_actions(mork, "row_cost.mm2", [remembered(rows)])))
    reads, windows = retirement_windows(rows)
    print("visible records", dict(compare_actions(mork, "row_bounds.mm2", windows)))
    print("retirement batch to later reads", reads)
    summary = after_stop(rows)
    if summary["same_ticket"]:
        ticket = tickets[1]
        cut = resume_cut(ticket)
        print(dict(compare_actions(mork, "row_cost.mm2", [continuation(ticket, cut=cut)])))
        comparison = resume_prices(ticket, cut)
        position = quote_position(ticket)
        if position is not None:
            print("separate RowQuote charge", ticket[position][3])
        print("batch receipt predicted settled")
        for line in comparison:
            print(*line)
        prediction = sum(line[2] for line in comparison)
        print("predicted from fresh plan", prediction)
        if restart is not None:
            print("OnePass restart including retirement", restart)
        if summary["phlo"] is not None:
            settled = sum(line[3] for line in comparison)
            fee = ticket[position][3] if position is not None else 0
            require(settled + fee == summary["phlo"], "different recovery charges")
            print("five settled", settled, "settled minus prediction", settled - prediction)
            if restart is not None:
                print("restart minus all charges after the stop", restart - summary["phlo"])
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
    print("retirements by batch", [(b, c) for b, _, r, c in rows if r["kind"] == "Retired"])
    print("settled by phase", phases(rows))
    last = tickets[-1][-5:]
    require([r[2]["kind"] for r in last] == ["RowPlan", "Checked", "RowPlan", "Sealed", "RowPlan"]
            and last[0][2]["details"][-1] == ["h"] and last[1][2]["details"][1] == "h", "wrong final gap")
    print("plan h plan seal recovery", *(r[3] for r in last))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=("OnePass", "Resume", "Quote", "Coverage", "Bounds"))
    parser.add_argument("--mork", type=Path, required=True)
    parser.add_argument("--report", type=Path, help="paired deploy tables for this family, excluding retries")
    args = parser.parse_args()
    restarts = {}
    if args.family in ("Resume", "Quote", "Coverage"):
        training = ONE_PASS.read_text()
        runs = {name: observations("OnePass" + name, text=training)[1] for name in row_cells.STRATEGIES}
        require(calibration(runs.values()) == row_quote.ONE_PASS, "different OnePass prices")
        restarts = {name: after_stop(rows)["phlo"] for name, rows in runs.items()}
    text = args.report.read_text() if args.report else None
    for strategy in row_cells.STRATEGIES:
        check(args.family + strategy, args.mork, text, restart=restarts.get(strategy))
