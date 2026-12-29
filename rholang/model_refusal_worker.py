"""Prepare a winning client's observation or read one immutable report. No dispatch."""
import json
import sys

from . import (model_clients_worker, model_encoding_worker, model_history_worker, model_outage, model_refusal,
               model_transcript_worker, pending_query_worker, query_start_worker)
from .probe import require


def report(receipt, run, read, client, request, status, data):
    projected, recipe = model_encoding_worker.project(receipt)
    view = model_clients_worker.recover(projected, run, read, [], client)
    require(view["claim"][:1] == [client], "not the model holder")
    assignment = [view["priority"], view["through"], view["claim"]]
    require(request == model_encoding_worker.reconstruct(run, view["wait"], assignment, recipe),
            "different attempted request")
    if status is None and data is None:
        observation = ["NoReply"]
    else:
        require(type(status) is int and status == 402 and isinstance(data, bytes)
                and data.hex() == model_outage.REFUSED[2], "unsupported refusal")
        observation = ["HTTP", str(status), data.hex()]
    _, n, (_, store, (_, event, step), _) = view["wait"]
    return ["ReportModel", n, event, step, [store[1], recipe], view["start"], observation]


def recover(receipt, run, read, target=None, records=None):
    """Check a peer's QueryAttempt or a runner's ModelHistory after the turn moves on."""
    job = None
    if target is None:
        match receipt:
            case {"details": [ref, height, [list() as pending, [previous, entry]]]}:
                require(ref == read and receipt == dict(run=run, kind="QueryAttempt", effect=["Quiet"],
                                                         details=receipt["details"]), "wrong attempt read")
                job = pending
                target = []
                receipt = dict(receipt, kind="ModelHistory", details=[ref, [height, target, previous, entry]])
            case _:
                raise ValueError("missing reported attempt")
    transcript, step, previous = model_history_worker.unpack(receipt, run, read, target)
    match transcript["details"]:
        case [_, [height, ["ModelReport", [fields, base, wait], writer, at], [], observation]]:
            require(type(height) is int and type(at) is int and at <= height, "invalid report height")
            require(observation in (model_outage.REFUSED, ["NoReply"]), "unexpected observation")
        case _:
            raise ValueError("missing model report")

    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, at)
    require(start and target in ([], [step, start]), "different Start")
    require(isinstance(previous, list) and len(previous) in (0, 2), "invalid history link")
    pending_query_worker.package(base, wait, run, read, start, writer, *previous)
    _, _, (_, store, (_, event, ask), _) = wait
    require(step == ask, "different Step")
    if job is not None:
        require(job == ["Reported", event, step, start, writer, at, observation] and type(job[5]) is int,
                "changed report")

    expected = model_encoding_worker.reconstruct(run, wait, assignment, recipe)
    provider = None
    if records is not None and records != []:
        if query_start_worker.matches_bytes(records, expected, bytes.fromhex(model_outage.REFUSED[2]), status=402):
            provider = 402
        elif query_start_worker.matches_exchange(records, expected, model_transcript_worker.response(start)):
            require(observation == ["NoReply"], "conflicting provider evidence")
            provider = 200
        else:
            raise ValueError("unmatched provider evidence")
    return dict(key=[step, start], previous=previous, client=assignment[2][0], event=event, repair=store[1],
                recipe=recipe, request_body=expected["payload"].hex(), report=[writer, at, observation],
                status="NoReply" if observation == ["NoReply"] else "Refused", provider=provider)


def wake(receipt, run, read):
    """Suggest one agent command from a current QueryAttempt. No clock or signer here."""
    proof = recover(receipt, run, read)
    writer, at, observation = proof["report"]
    if observation == model_outage.REFUSED and receipt["details"][1] >= at + model_refusal.DELAY:
        return ["ResumeModel", proof["event"], *proof["key"], writer]
    return []


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    operation = wake if payload.pop("wake", False) else recover
    print(json.dumps(operation(**payload)))
