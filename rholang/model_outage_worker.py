"""Compare a verified QueryAttempt with an optional independent fake-provider row."""
import json
import sys

from . import (model_clients_worker, model_outage, model_transcript_worker,
               pending_query_worker, query_start_worker)
from .probe import require


def recover(receipt, run, read, step, start, records):
    match receipt:
        case {"details": [ref, height, [[priority, through, claim, *reports], base, wait]]}:
            require(ref == read and receipt == dict(run=run, kind="QueryAttempt", effect=["Quiet"],
                                                     details=receipt["details"]), "wrong attempt read")
        case _:
            raise ValueError("missing attempt")
    winner = model_clients_worker.check_assignment(priority, through, claim, height)
    require(winner and winner == start, "different Start")
    match reports:
        case []:
            status, report = "Unreported", []
        case [[_, at, observation] as report]:
            require(type(at) is int and claim[2] <= at <= height, "invalid report height")
            require(observation in (["NoReply"], model_outage.REFUSED), "invalid observation")
            status = "NoReply" if observation == ["NoReply"] else "Refused"
        case _:
            raise ValueError("invalid report")
    pending_query_worker.package(base, wait, run, read, start, *report[:1])
    _, _, (_, _, (_, _, ask), _) = wait
    require(ask == step, "different Step")

    # A provider row can establish what the handler logged, even when no
    # response reached the client. Keep those two observations separate.
    assignment = [priority, through, claim]
    provider = None
    if records != []:
        expected = query_start_worker.request(run, wait, start)
        expected["payload"]["metadata"]["assignment"] = assignment
        if query_start_worker.matches_exchange(records, expected, model_outage.REFUSAL, status=402):
            provider = 402
        elif query_start_worker.matches_exchange(records, expected, model_transcript_worker.response(start)):
            require(status != "Refused", "conflicting provider response")
            provider = 200
        else:
            raise ValueError("unmatched provider evidence")
    return dict(assignment=assignment, wait=wait, report=report, status=status, provider=provider, command=[])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
