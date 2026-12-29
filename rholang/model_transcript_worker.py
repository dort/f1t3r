"""One closed fake exchange per live winner. Historical verification returns no command."""
import json
import sys

from . import model_clients_worker as clients, query_result_worker, query_start_worker as model
from .probe import require


def response(start):
    # The same open_tasks call on both repairs, with distinguishable response bytes.
    return {"id": "fixture." + start, **model.ANSWER}


def matches(records, run, wait, start, *, assignment):
    expected = model.request(run, wait, start)
    expected["payload"]["metadata"]["assignment"] = assignment
    return model.matches_exchange(records, expected, response(start))


def live_start(before):
    """Propose a Start. Only the original submitter with a surviving claim gets a request."""
    live = clients.live_start(before)
    settled = yield next(live)
    request = live.send(settled)
    _, reply, _ = settled
    # The verified ModelStarted state supplies the role and execution height.
    request["payload"]["metadata"]["assignment"] = reply["state"][2][2:]
    yield request


def answer(receipt, run, read, records, client):
    """Recover the one scripted AnswerModel command from a pending claim and its log."""
    view = clients.recover(receipt, run, read, [], client)
    assignment = [view["priority"], view["through"], view["claim"]]
    if (view["claim"][:1] != [client] or
            not matches(records, run, view["wait"], view["start"], assignment=assignment)):
        return []
    _, number, (_, store, (_, event, step), _) = view["wait"]
    return ["AnswerModel", number, event, step, store[1], view["start"], ["Wants", "open_tasks"]]


def verify(receipt, run, read, step, records):
    """One verified runner peek, one independent fake receipt, no worker history."""
    proof, wait = read_note(receipt, run, read, step)
    require(matches(records, run, wait, proof["start"], assignment=proof["assignment"]),
            "missing independent provider evidence")
    return proof


def read_note(receipt, run, read, step):
    """Recover the recorded action without inferring a provider response."""
    match receipt:
        case {"details": [ref, [observed, ["ModelNote", [priority, through, claim] as assignment,
                                           base, context, offer, prediction, noted], delivery]]}:
            require(ref == read and receipt == dict(run=run, kind="ModelTranscript", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong transcript read")
        case _:
            raise ValueError("no completed transcript")
    start = clients.check_assignment(priority, through, claim, noted)
    require(start and type(observed) is int and noted <= observed, "missing or late model claim")
    match delivery:
        case []:
            writers = []
        case ["helper", writer, height] if type(height) is int and noted <= height <= observed:
            writers = [writer]
        case _:
            raise ValueError("invalid delivery claim")
    result = ["Complete", start, base, context, offer, prediction]
    proof, wait = query_result_worker.read_result(result, run, read, step, *writers)
    return dict(proof, assignment=assignment, context=context, noted=noted, delivery=delivery), wait


if __name__ == "__main__":
    print(json.dumps(verify(**json.load(sys.stdin))))
