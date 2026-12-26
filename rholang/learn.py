"""Two successive learned queries over iter's settled tool history."""
import json
from pathlib import Path

from . import gslt, mm2
from .gslt import Call

CASES = json.loads(Path(__file__).with_name("ledger_cases.json").read_text())
TARGETS = ("Open", "Attention")
MODES = ("Keep", "Augment", "Replace")
NAMES = "derive, valid, checkRows, selectRows, localRule"


def contracts():
    body = Path(__file__).with_suffix(".rho").read_text()
    return body.replace("PROTECTED_CASES", json.dumps(CASES))


def install(run, keys):
    return gslt.kernel(run, keys, NAMES, contracts())


def program(active):
    return [clause for ticket, goal, delta, mode in active for clause in delta]


def legal(delta, goal):
    if not isinstance(delta, list) or not 1 <= len(delta) <= 2:
        return False
    for clause in delta:
        if not (isinstance(clause, list) and len(clause) == 2 and clause[0] == goal
                and isinstance(clause[1], list) and 1 <= len(clause[1]) <= 2):
            return False
        for test in clause[1]:
            if not (isinstance(test, list) and len(test) == 2 and isinstance(test[1], str)
                    and (test[0] in ("Status", "Due") or (goal == "Attention" and test == ["Open", "Yes"]))):
                return False
    return True


def example(clauses, goal):
    """Trusted test oracle supplied at installation. Return one separating input."""
    for row in CASES:
        key, status, due, first, second = row
        want = first if goal == "Open" else second
        got = "Yes" if (goal, "Yes") in mm2.derive(clauses, status, due) else "No"
        if want != got:
            return ["Witness", key, status, due, want, got]
    return ["Passed", "Act", "Augment", "Replace"]


def query(facts, clauses, goal):
    history = facts[3][1]
    seen, ids = set(), []
    while history != ["Nil"]:
        _, entry, history = history
        if entry[:2] != ["Did", "ledger"]:
            continue
        row = entry[2]
        if not (isinstance(row, list) and len(row) == 4 and row[0] == "Row"):
            continue
        _, key, status, due = row
        if key in seen:
            continue
        seen.add(key)
        if (goal, "Yes") in mm2.derive(clauses, status, due):
            ids.append(key)
    return ["Ids", ids]


def transition(state, actor, signal, deploy):
    facts, active, pending = state
    rest = facts[1] == ["Turn", ["Rest"]]
    ignored = ("Ignored", state, ["Quiet"], [])
    if signal[0] == "Propose":
        if not (actor == "agent" and rest and not pending and len(signal) == 4 and len(active) < 2):
            return ignored
        _, base, goal, delta = signal
        if (base != (active[-1][0] if active else "genesis") or goal != TARGETS[len(active)]
                or not legal(delta, goal)):
            return ignored
        report = example(program(active) + delta, goal)
        if report[0] == "Witness":
            return "Revise", state, ["Quiet"], report
        return "Reviewed", [facts, active, [deploy, goal, delta]], ["Quiet"], report
    if actor == "owner" and rest and signal[0] == "Decide" and len(signal) == 3 and pending:
        if signal[1] != pending[0] or signal[2] not in MODES:
            return ignored
        if signal[2] == "Keep":
            return "Kept", [facts, active, []], ["Quiet"], []
        return "Adopted", [facts, active + [pending + [signal[2]]], []], ["Quiet"], []
    if actor == "owner" and rest and active and signal == ["Retire", active[-1][0]]:
        return "Retired", [facts, active[:-1], []], ["Quiet"], []

    kind, next_facts, effect, details = gslt.reduce(actor, facts, signal)
    if kind == "Ignored":
        return ignored
    if kind == "Act":
        _, number, tool = effect
        for _, goal, _, mode in active:
            if tool == goal:
                details = query(facts, program(active), goal)
                if mode == "Replace":
                    kind, next_facts, effect, _ = gslt.reduce(
                        "helper", next_facts, ["Result", number, tool, details])
                break
    return kind, [next_facts, active, []], effect, details


if __name__ == "__main__":
    from .bound import LOCAL_KEYS
    print(install("0" * 32, LOCAL_KEYS))
