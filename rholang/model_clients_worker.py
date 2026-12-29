"""A verified read may suggest a Start. Only the live winner can yield a request."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import query_start_worker
from .model_clients import CLIENTS, WINDOW
from .probe import require


def recover(receipt, run, read, records, client):
    require(client in CLIENTS, "unknown model client")
    match receipt:
        case {"details": [_, _, [[_, _, _, ["Retired", _, _, _]], _, _]]}:
            raise ValueError("retired holder cannot confirm a Start")
        case {"details": [ref, height, [[priority, through, claim], base, wait]]}:
            pass
        case _:
            raise ValueError("missing model job")
    require(receipt == dict(run=run, kind="QueryAttempt", effect=["Quiet"], details=receipt["details"])
            and ref == read, "invalid assignment")
    start = check_assignment(priority, through, claim, height)
    # Reuse the original checks on the two MM2 files, writer IDs and provider bytes.
    projected = dict(receipt, details=[ref, [start, base, wait]])
    view = query_start_worker.recover(projected, run, read, records)
    if claim:
        if claim[0] != client:
            view["command"] = []
    elif priority not in ("Either", client) and height <= through:
        view["command"] = []
    return dict(view, priority=priority, through=through, claim=claim, height=height)


def check_assignment(priority, through, claim, height):
    require(priority in ("Either", *CLIENTS) and type(height) is int and type(through) is int
            and 0 <= through - WINDOW <= height, "invalid assignment")
    start = []
    if claim != []:
        match claim:
            case [who, writer, at] if who in CLIENTS and type(at) is int:
                require(through - WINDOW <= at <= height and (priority in ("Either", who) or at > through),
                        "invalid claim height")
                require(isinstance(writer, str) and writer, "missing Start ID")
                start = writer
            case _:
                raise ValueError("invalid claim")
    return start


def live_start(before):
    first = recover(**before)
    if first["command"][:1] != ["StartModel"]:
        raise ValueError("no eligible open question")
    own, reply, after = yield first["command"]
    current = recover(**after)
    client = before["client"]
    require(after["client"] == client and after["run"] == before["run"] and after["records"] == []
            and before["read"] not in (own, after["read"]) and current["claim"][:2] == [client, own],
            "unconfirmed Start")
    at = current["claim"][2]
    require(first["height"] <= at and encode(current) == encode(dict(
        first, start=own, claim=[client, own, at], height=current["height"], command=[])), "changed assignment")
    _, number, (_, store, question, past) = first["wait"]
    facts = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", past], ["Model", number]]
    job = ["ModelJob", question, first["priority"], first["through"], current["claim"]]
    expected = dict(run=before["run"], kind="ModelStarted", state=[facts, store, job], effect=["Quiet"],
                    details=[own, *first["command"][1:], client, at])
    require(encode(reply) == encode(expected), "unconfirmed receipt")
    yield query_start_worker.request(before["run"], first["wait"], own)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
