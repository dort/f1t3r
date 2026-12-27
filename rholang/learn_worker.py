"""One learner invocation. Its only input is a single controller observation on stdin."""
import json
import sys

if __package__:
    from . import mm2
else:
    # The probe copies just this script and mm2.py into an empty directory.
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mm2


def latest_rows(history):
    """Newest update first, as in the ledger's query results."""
    rows = {}
    while history != ["Nil"]:
        _, item, history = history
        if item[:2] == ["Did", "ledger"]:
            tag, key, status, due = item[2]
            if tag != "Row":
                raise ValueError("unknown ledger result")
            rows.setdefault(key, (status, due))
    return rows


def predict(history, program, goal):
    rows = latest_rows(history)
    return ["Ids", [key for key, row in rows.items() if (goal, "Yes") in mm2.derive(program, *row)]]


def plan(observation):
    if observation["kind"] != "Observed" or observation["effect"] != ["Quiet"]:
        raise ValueError("need an idle observation")
    facts, active, progress = observation["state"]
    if facts[1] != ["Turn", ["Rest"]] or facts[4] != ["Ready"]:
        raise ValueError("a turn is still running")
    _, target, seed = observation["details"]
    base = [rule for _, _, delta, _ in active for rule in delta]
    if progress[:1] == ["Practice"]:
        goal = progress[1]
        return ["Use", goal, predict(facts[3][1], base, goal)]
    if progress and progress[0] != "Learning":
        return ["Compare", progress[0]]
    if target == "Complete":
        return ["Complete", mm2.source(base)]
    examples = [seed]
    if progress:
        examples.extend([key, *row] for key, row in sorted(progress[1].items()))
    parent = active[-1][0] if active else "genesis"
    return ["Propose", parent, target, mm2.synthesize(base, target, examples)]


if __name__ == "__main__":
    print(json.dumps(plan(json.load(sys.stdin))))
