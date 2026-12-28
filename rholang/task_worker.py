"""Read one verified observation. This process neither signs nor runs a tool."""
import json
import sys


def delivery(job, facts, store, read, *, completed=None):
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
    if completed is not None:
        identities.append(completed)
    if (len(writers) != {"Offered": 0, "Started": 1, "Held": 2}[phase]
            or not all(isinstance(i, str) and i for i in identities)
            or len(set(identities)) != len(identities)):
        raise ValueError("missing or repeated delivery writer")
    if phase == "Offered":
        return ["Start", offer]
    return ["AwaitOutcome", offer, *writers]


def recorded(history, facts, store, run, read):
    """Check the statement against the preceding local Note after a lost reply."""
    _, (_, _, statement), previous = history
    tag, (status, source, offer, winner), hold, writer = statement
    if (tag, status, source) != ("OwnerConfirmed", "Accepted", run) or not writer:
        raise ValueError("wrong confirmation")
    prior = [*facts[:3], ["Past", previous], facts[4]]
    delivery(["Held", offer, winner, hold], prior, store, read, completed=writer)
    return ["Recorded", statement]


def inspect(receipt, run, read, records=None):
    if (receipt["kind"] != "Observed" or receipt["run"] != run or receipt["details"] != [read]
            or receipt["effect"] != ["Quiet"]):
        raise ValueError("need the matching settled inspection")
    facts, store, job = receipt["state"]
    _, turn, (_, counter), (_, history), pending = facts
    revision, base, current, fallback, rows = store
    if job and job[0] in ("Offered", "Started", "Held"):
        waiting = delivery(job, facts, store, read)
        if job[0] == "Offered" and records:
            raise ValueError("unexpected destination evidence before Start")
        if job[0] == "Held" and records == [["Accepted", run, job[1], job[2]]]:
            return ["ForOwner", ["Confirm", job[3], records]]
        return waiting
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
        if not job and history[0] == "Add" and history[1][:2] == ["Did", "send.0"]:
            return recorded(history, facts, store, run, read)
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
