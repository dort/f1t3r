"""Asks 2 and 3b: the two linked histories per mode, and which faults the second question exposes."""
from copy import deepcopy
from unittest.mock import patch
from rholang import learn, linked, gslt, learn_probe, mm2
from rholang import activation_race as race
ATT = [["Attention", [["Due", "Now"], ["Open", "Yes"]]]]

def run(mode, status, parent=race.OPEN, delta=ATT, drop_parent=False):
    ledger = learn_probe.Ledger()
    first = ledger.update("B", "Waiting", "Later")
    facts = gslt.initial(); facts[3] = ["Past", ["Add", ["Did", "ledger", first], ["Nil"]]]
    active = [] if drop_parent else [["open", "Open", parent, "Replace"]]
    if mode != "Keep":
        active = active + [["tick", "Attention", delta, mode]]
    state = [facts, active, []]
    def put(actor, signal):
        nonlocal state
        kind, state, effect, details = learn.transition(state, actor, signal, "x")
        return kind, effect, details
    put("agent", ["Event", "linked"])
    trace = []
    for request in ("Attention", ["B", status, "Now"], "Attention"):
        op = "ledger" if isinstance(request, list) else request
        _, eff, _ = put("agent", ["Step"]); n = eff[1]
        kind, effect, details = put("helper", ["Answer", n, ["Wants", op]])
        value = ledger.answer(request)
        if kind == "Act":
            put("helper", ["Result", n, op, value])
        trace.append([effect, details])
    _, eff, _ = put("agent", ["Step"]); put("helper", ["Answer", eff[1], ["Rests"]])
    return ["Passed", trace, state[0]]

print("== two histories per mode, reference controller against linked.branch ==")
for mode in learn.MODES:
    for status in ("Waiting", "Delivered"):
        want = linked.branch(mode, status); got = run(mode, status)
        ans = [t[1] for t in want[1]]; eff = [t[0][0] for t in want[1]]
        print(mode, status, "match" if want == got else "DIFFER", "| effects", eff, "| local values", ans)

def oldest(facts, clauses, goal):
    rows = []; h = facts[3][1]
    while h != ["Nil"]:
        _, e, h = h
        if e[:2] == ["Did", "ledger"]: rows.append(e[2][1:])
    seen = {}; 
    for k, s, d in reversed(rows): seen.setdefault(k, (s, d))
    return ["Ids", [k for k, (s, d) in seen.items() if (goal, "Yes") in mm2.derive(clauses, s, d)]]
def anymatch(facts, clauses, goal):
    ids = []; h = facts[3][1]
    while h != ["Nil"]:
        _, e, h = h
        if e[:2] == ["Did", "ledger"]:
            _, k, s, d = e[2]
            if k not in ids and (goal, "Yes") in mm2.derive(clauses, s, d): ids.append(k)
    return ["Ids", ids]
def stale_due(facts, clauses, goal):
    rows = []; h = facts[3][1]
    while h != ["Nil"]:
        _, e, h = h
        if e[:2] == ["Did", "ledger"]: rows.append(e[2][1:])
    out = []; seen = set()
    for k, s, d in rows:
        if k in seen: continue
        seen.add(k); old = [r for r in rows if r[0] == k][-1][2]
        if (goal, "Yes") in mm2.derive(clauses, s, old): out.append(k)
    return ["Ids", out]

print("== faults against the two-question check (Replace copies) ==")
faults = {
 "Attention without the Open test": dict(delta=[["Attention", [["Due", "Now"]]]]),
 "parent Open rule absent from the program": dict(drop_parent=True),
 "parent lost its Active clause": dict(parent=[["Open", [["Status", "Waiting"]]]]),
 "parent lost its Waiting clause": dict(parent=[["Open", [["Status", "Active"]]]]),
 "oldest row per ID wins": dict(q=oldest),
 "any old row may match (no shadowing)": dict(q=anymatch),
 "newest status with first-seen due date": dict(q=stale_due),
}
for name, f in faults.items():
    q = f.pop("q", None); res = []
    for mode in ("Augment", "Replace"):
        for status in ("Waiting", "Delivered"):
            want = linked.branch(mode, status)
            if q:
                with patch.object(learn, "query", q): got = run(mode, status, **f)
            else: got = run(mode, status, **f)
            if got != want: res.append(f"{mode}/{status}")
    print(f"{name}: {'exposed in ' + ', '.join(res) if res else 'NOT exposed'}")
