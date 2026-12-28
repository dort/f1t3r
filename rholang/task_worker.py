"""Read one verified observation. This process neither signs nor runs a tool."""
import json
import sys


def delivery(job, facts, store, read):
    phase, offer, *writers = job
    slot, route, event, question, number, base, note, value = offer
    _, turn, counter, (_, history), pending = facts
    _, entry, previous = history
    if ((slot, route) != ("send.0", "fixture") or not store[2] or store[1] != base
            or turn != ["Turn", ["Think"]] or pending != ["Ready"] or counter != ["At", ["Next", number]]
            or history[0] != "Add" or entry != ["Did", "open_tasks", value]
            or previous[:2] != ["Add", ["User", "query-send"]]
            or len(value) != 2 or value[0] != "Ids" or not isinstance(value[1], list)):
        raise ValueError("delivery does not match the current Note")
    identities = [event, question, base, note, *writers, read]
    if (len(writers) != {"Offered": 0, "Started": 1, "Held": 2}[phase]
            or not all(isinstance(i, str) and i for i in identities)
            or len(set(identities)) != len(identities)):
        raise ValueError("missing or repeated delivery writer")
    if phase == "Offered":
        return ["Start", offer]
    return ["AwaitOutcome", offer, *writers]


def inspect(receipt, run, read):
    if (receipt["kind"] != "Observed" or receipt["run"] != run or receipt["details"] != [read]
            or receipt["effect"] != ["Quiet"]):
        raise ValueError("need the matching settled inspection")
    facts, store, job = receipt["state"]
    _, turn, (_, counter), (_, history), pending = facts
    revision, base, current, fallback, rows = store
    if job and job[0] in ("Offered", "Started", "Held"):
        return delivery(job, facts, store, read)
    if pending[0] == "Tool":
        if pending[2] != "propose" or len(job) != 4 or job[0] != "Testing":
            raise ValueError("no matching draft")
        return ["Check", job[1]]
    if pending[0] == "Model":
        # Recover the original offer for comparison. Never request another call.
        return ["AwaitAnswer", pending[1], ["Context", store, job, history]]
    if pending != ["Ready"]:
        raise ValueError("unknown obligation")
    if turn == ["Turn", ["Think"]]:
        return ["Step"]
    if turn != ["Turn", ["Rest"]]:
        raise ValueError("unknown turn")
    if job:
        if len(job) != 6 or job[0] != "Compared":
            raise ValueError("no matching comparison")
        return ["AwaitOwner", job[1], job[2]]
    return ["Idle", counter, revision, base, current, fallback, rows]


if __name__ == "__main__":
    print(json.dumps(inspect(**json.load(sys.stdin))))
