"""Compare settlements of independent Open rows with one writable book and eight."""
import json
from pathlib import Path

from . import gslt, learn, ordered_rows, row_teaching
from .deferred_batch import contract
from .probe import require
from .protocol import check_receipt

SCENARIOS = ("RowShared", "RowCells")
STRATEGIES = ("FirstGap", "BothWaiting")
ORDER = list(ordered_rows.TABLE)


def scope(run, *, training=None):
    rule = "FirstMismatch.v1" if training is None else row_teaching.policy(training)
    return [*ordered_rows.scope(run)[:4], rule, list(ORDER)]


def _route(run, signal, call):
    return f'''            ["{run}", {signal}] => {{
              for (@actor <- role) {{
                {call} |
                for (@kind, @details <- updated) {{
                  reply!({{"run": "{run}", "kind": kind, "effect": ["Quiet"], "details": details}})
                }}
              }}
            }}
'''


def install(run, keys, scenario, *, retain=False, strategy=None, split_c=False, forecast=False, bounds=False,
            training=None, cost=False, remaining=False, one_pass=False):
    require(scenario in SCENARIOS and ORDER == list("abcdefgh"), "unexpected row layout")
    if strategy is not None:
        require(strategy in STRATEGIES and scenario == "RowCells" and not retain, "unexpected strategy copy")
    if forecast:
        require(strategy is not None, "forecast requires a strategy copy")
    quote = cost and (remaining or (bounds and one_pass))
    if cost:
        require(forecast or quote, "cost requires a forecast or live estimate")
    if bounds:
        require(strategy is not None and not forecast, "bounds require a separate strategy copy")
    if one_pass:
        require(bounds or (remaining and cost), "one-pass plans require a Bounds or RowQuote copy")
    if remaining:
        require(strategy is not None and not forecast and not bounds, "remaining work requires a separate strategy copy")
    if split_c:
        require(scenario == "RowCells" and not retain and strategy is None, "unexpected admission copy")
    shared = scenario == "RowShared"
    slots = ["slotAll"] if shared else ["slot" + k.upper() for k in ORDER]
    parts = ["part" + str(i) for i in range(len(slots))]
    pairs = list(zip(slots, parts, strict=True))
    routes = []
    for index, (key, row) in enumerate(ordered_rows.TABLE.items()):
        if split_c and key == "c":
            continue  # Only FinishRow may evaluate c on this copy.
        slot = slots[0 if shared else index]
        routes.append(f'["runner", "{key}"] => checkOne!(ref, {json.dumps(row)}, identity, *{slot}, *out)')

    body = contract("learn.rho", "derive") + contract("learn.rho", "checkRows")
    body += "".join(contract("ordered_rows.rho", name) for name in ("openDraft", "evaluateRow"))
    if training is None:
        body += contract("ordered_rows.rho", "lesson")
        inputs = "ROW_ORDER, book, identity"
        refusal = ""
    else:
        require(not shared and not retain and not split_c and strategy is None, "use a separate teaching copy")
        body += Path(__file__).with_name("row_teaching.rho").read_text()
        inputs = 'scope.nth(4).nth(2), book, identity, 0, ["Covered", identity]'
        refusal = '\n                  [] => out!("Ignored", progress, [])'
    if shared:
        body += '  contract gather(@keys, @parts, @book, out) = { out!(parts.nth(0)) } |\n'
    else:
        body += '''  contract gather(@keys, @parts, @book, out) = {
    match [keys, parts] {
      [[], []] => out!(book)
      [[key ...tail], [part ...rest]] => {
        if (part.contains(key)) { gather!(tail, rest, book.set(key, part.get(key)), *out) }
        else { gather!(tail, rest, book, *out) }
      }
    }
  } |
'''
    body += Path(__file__).with_suffix(".rho").read_text()
    retire = 'out!("Retired", [], [ticket])'
    if retain:
        body += Path(__file__).with_name("retired_rows.rho").read_text()
        retire = 'rememberRows!(identity, progress, parts, *out)'
    if strategy is not None:
        plan_source = "one_pass.rho" if one_pass else "row_strategy.rho"
        body += Path(__file__).with_name(plan_source).read_text().replace("ROW_STRATEGY", strategy)
    if forecast:
        body += Path(__file__).with_name("row_forecast.rho").read_text()
        retire = 'sampleSeal!(ticket, progress.nth(3), identity, *out)'
        if cost:
            body += Path(__file__).with_name("row_cost.rho").read_text()
    if bounds:
        body += Path(__file__).with_name("row_bounds.rho").read_text()
        retire = 'recordBounds!(ticket, progress, identity, parts, *out)'
    if remaining:
        body += contract("row_bounds.rho", "rowEvidence")
    # The OnePass installation already has rowEvidence for retirement.
    # Share it with the quote and keep the intermediate reader private.
    if remaining or quote:
        body += Path(__file__).with_name("row_remaining.rho").read_text().replace("ROW_STRATEGY", strategy)
        if quote:
            from . import row_quote
            body += row_quote.render(one_pass=one_pass)
    reader = "SlotSnapshot" if split_c else "RowSnapshot"
    core = "[ticket, scope, program, book, seal]"
    reply = f'out!("RowSnapshot", [identity, {core}])'
    if split_c:
        body += Path(__file__).with_name("slot_admission.rho").read_text().replace(
            "WAITING_ROW", json.dumps(ordered_rows.TABLE["c"]))
        reply = f'slotView!(identity, {core}, {parts[ORDER.index("c")]}, *out)'
    for token, value in {
        "SNAPSHOT_KIND": reader, "SNAPSHOT_REPLY": reply,
        "RETIRE_ROWS": retire,
        "LESSON_INPUTS": inputs, "LESSON_REFUSAL": refusal,
        "ROW_SCOPE": json.dumps(scope(run, training=training)),
        "ROW_ORDER": json.dumps(ORDER),
        "ROW_ROUTES": "\n      ".join(routes), "BOOK_PARTS": "[" + ", ".join(parts) + "]",
        "PEEK_PARTS": " & ".join(f"_, @{p} <<- {s}" for s, p in pairs),
        "TAKE_PARTS": "; ".join(f"_, @{p} <- {s}" for s, p in pairs),
        "CLEAR_PARTS": " | ".join(f"{s}!([], {{}})" for s in slots),
        "SAVE_PARTS": " | ".join(f"{s}!(job, {p})" for s, p in pairs),
    }.items():
        require(token in body, "missing row template field")
        body = body.replace(token, value)
    names = ("derive, checkRows, openDraft, evaluateRow, lesson, checkOne, requestRow, snapshot, "
             "gather, decideRows, " + ", ".join(slots))
    if retain:
        names += ", previous, rememberRows, readRetired"
    if strategy is not None:
        names += ", rowPlan"
    if one_pass:
        names += ", planParts"
    if forecast:
        names += ", samples, sampleSeal, scoreHistory, rowForecast"
        if cost:
            names += ", priceGroups, rowCost"
    if bounds:
        names += ", recent, rowEvidence, oneGroup, recordBounds, rowBounds"
    if remaining:
        names += ", rowEvidence"
    if remaining or quote:
        names += ", countGaps, rowRemaining"
    if quote:
        names += ", countFilled, pricePath, rowQuote"
    if split_c:
        names += ", admitOne, finishOne, slotView"
    source = gslt.kernel(run, keys, names, body, runner=True)
    start, route = "  cell!([", f'            ["{run}", signal] =>'
    require(source.count(start) == source.count(route) == 1, "unexpected kernel entry")
    readers = _route(run, '["CheckRow", ref, key]', "requestRow!(actor, ref, key, *actual.toString(), *updated)")
    readers += _route(run, f'["{reader}"]', "snapshot!(actor, *actual.toString(), *updated)")
    if split_c:
        readers += _route(run, '["AdmitRow", ref, key]', "admitOne!(actor, ref, key, *actual.toString(), *updated)")
        readers += _route(run, '["FinishRow", ref, key, claim]',
                          "finishOne!(actor, ref, key, claim, *actual.toString(), *updated)")
    init = "".join(f"  {s}!([], {{}}) |\n" for s in slots)
    if retain:
        init += "  previous!([]) |\n"
        readers += _route(run, '["RetiredRows", ref]', "readRetired!(actor, ref, *actual.toString(), *updated)")
    if strategy is not None:
        readers += _route(run, '["RowPlan", ref]', "rowPlan!(actor, ref, *actual.toString(), *updated)")
    if forecast:
        init += "  samples!([]) |\n"
        readers += _route(run, '["RowForecast", ref]', "rowForecast!(actor, ref, *actual.toString(), *updated)")
        if cost:
            readers += _route(run, '["RowCost", ref]', "rowCost!(actor, ref, *actual.toString(), *updated)")
    if bounds:
        init += "  recent!([]) |\n"
        readers += _route(run, '["RowBounds", ref]', "rowBounds!(actor, ref, *actual.toString(), *updated)")
    if remaining:
        readers += _route(run, '["RowRemaining", ref]', "rowRemaining!(actor, ref, *actual.toString(), *updated)")
    if quote:
        readers += _route(run, '["RowQuote", ref]', "rowQuote!(actor, ref, *actual.toString(), *updated)")
    return source.replace(start, init + start).replace(route, readers + route)


def prepare_check(state, role, signal, deploy, *, run):
    """Model checkOne's private evaluation, then recheck the slot at the take."""
    match role, signal, state:
        case "runner", ["CheckRow", ref, str() as key], [ticket, _, program, book, []]:
            if ref != ticket or key not in ORDER or key in book:
                return None
        case _:
            return None
    entry = [deploy, ordered_rows.verdict(program, key)]

    def finish(current):
        if current and current[:3] == state[:3] and not current[4] and key not in current[3]:
            after = [*current[:3], {**current[3], key: entry}, []]
            return after, dict(run=run, kind="Checked", effect=["Quiet"], details=[ticket, key, entry])
        return current, dict(run=run, kind="Ignored", effect=["Quiet"], details=[])

    return finish


def transition(state, role, signal, deploy, *, run, training=None):
    """Logical view for both layouts. A row writer and a seal writer are distinct."""
    if state:
        check_receipt({"scope": state[1]}, {"scope": scope(run, training=training)})
    kind, after, details = "Ignored", state, []
    match role, signal, state:
        case "agent", ["Begin", "genesis", "Open", program], [] if learn.legal(program, "Open"):
            kind, after = "Begun", [deploy, scope(run, training=training), program, {}, []]
        case "runner", ["CheckRow", _, _], _:
            finish = prepare_check(state, role, signal, deploy, run=run)
            if finish:
                return finish(state)
        case "runner", ["RowSnapshot"], _:
            kind, details = "RowSnapshot", [deploy, state]
        case "runner", ["SealRows", ref], [ticket, binding, program, book, []] if ref == ticket:
            action = (ordered_rows.lesson(book, deploy, order=ORDER) if training is None
                      else row_teaching.lesson(book, deploy, binding[-2]))
            match action:
                case ["Resume", key]:
                    kind, details = "Gap", [ticket, key]
                case ["Teach", _, _] | ["Covered", _]:
                    after = [ticket, binding, program, book, action]
                    kind, details = "Sealed", [ticket, action, book[action[1]] if action[0] == "Teach" else []]
        case "owner", ["RetireTest", ref], [ticket, _, _, _, _] if ref == ticket:
            kind, after, details = "Retired", [], [ticket]
    reply = dict(run=run, kind=kind, effect=["Quiet"], details=details)
    if signal != ["RowSnapshot"] and not (len(signal) == 3 and signal[0] == "CheckRow"):
        reply["state"] = [gslt.initial(), [], [*after[:3], after[4]] if after else []]
    return after, reply


if __name__ == "__main__":
    from argparse import ArgumentParser
    from .evidence import KEYS
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    print(install("0" * 32, KEYS, parser.parse_args().scenario), end="")
