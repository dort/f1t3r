"""Read one verified observation. This process neither signs nor runs a tool."""
import json
import sys


def inspect(receipt, run, read):
    if (receipt["kind"] != "Observed" or receipt["run"] != run or receipt["details"] != [read]
            or receipt["effect"] != ["Quiet"]):
        raise ValueError("need the matching settled inspection")
    facts, store, job = receipt["state"]
    _, turn, (_, counter), (_, history), pending = facts
    revision, base, current, fallback, rows = store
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
