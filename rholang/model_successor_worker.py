"""Recover a linked pair from one verified runner read. Neither attempt can be dispatched."""
import json
import sys

from . import model_clients_worker, model_resolution_worker, pending_query_worker
from .probe import require


def recover(receipt, run, read, step, start, owner, records):
    match receipt:
        case {"details": [ref, [height, [[_, base, wait] as attempt, decision, late,
                                         [client, winner, at, command] as successor, result]]]}:
            require(ref == read and receipt == dict(run=run, kind="ModelPair", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong pair read")
        case _:
            raise ValueError("missing pair")

    # Only the original attempt has a provider exchange. Reuse the complete
    # NoReply, owner, late signer and optional independent receipt checks.
    old = [height, attempt, ["Superseded", decision, late]]
    prior = dict(receipt, kind="ModelResolution", details=[read, old])
    proof = model_resolution_worker.recover(prior, run, read, step, start, records)
    priority, through, _ = proof["assignment"]
    model_clients_worker.check_assignment(priority, through, successor[:3], height)
    report = proof["report"][0]
    _, number, (_, store, (_, event, _), _) = wait
    require(proof["writer"] == owner and decision[1] <= at and
            command == ["StartSuccessor", number, event, step, store[1], start, report, owner],
            "wrong successor")
    writers = [start, report, owner, winner, *late[:1]]
    match result:
        case []:
            status, note, offer = "Pending", None, []
        case [note, noted, actor, signal, offer, prediction]:
            require(type(noted) is int and at <= noted <= height and actor == client
                    and signal == ["AnswerSuccessor", command, winner, ["Wants", "open_tasks"]],
                    "wrong successor answer")
            writers.append(note)
            model_resolution_worker.check_offer(wait, note, offer, prediction)
            status = "Applied"
        case _:
            raise ValueError("invalid successor result")
    pending_query_worker.package(base, wait, run, read, *writers)
    return dict(original=proof, decision=decision, successor=successor, status=status,
                application=result, note=note, offer=offer, command=[])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
