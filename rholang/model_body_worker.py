"""Distinguish the controller record, a client's bytes and an independent log."""
import json
import sys

from . import model_body, model_clients_worker, model_transcript_worker, query_start_worker
from .probe import require


def answer(receipt, run, read, client, status, data):
    """Prepare the winner's return from its own response, without a provider log."""
    view = model_clients_worker.recover(receipt, run, read, [], client)
    require(view["claim"][:1] == [client] and type(status) is int and status == 200, "wrong holder or status")
    start = view["start"]
    report = model_body.pack(start, data)
    require(report in model_body.reports(start), "unsupported fixture body")
    _, n, (_, store, (_, event, step), _) = view["wait"]
    return ["AnswerModel", n, event, step, store[1], start, ["Wants", "open_tasks"], report]


def read_report(receipt, run, read, step):
    """Check the saved Note and response independently of the request serializer."""
    match receipt:
        case {"details": [ref, [observed, note, delivery, report]]}:
            receipt = dict(receipt, details=[ref, [observed, note, delivery]])
        case _:
            raise ValueError("missing client report")
    proof, wait = model_transcript_worker.read_note(receipt, run, read, step)
    require(report in model_body.reports(proof["start"]), "wrong client report")
    _, status, prefix, writer, first, second = report
    data = bytes.fromhex(prefix) + writer.encode("ascii") + bytes.fromhex(first + second)
    return proof, wait, dict(status=int(status), body=data.hex())


def recover(receipt, run, read, step, records, *, command_only=False):
    """Supply command_only only for the original ModelTranscript installation."""
    if command_only:
        proof, wait = model_transcript_worker.read_note(receipt, run, read, step)
        # Only the independent log is expected to have response bytes.
        data = json.dumps(model_transcript_worker.response(proof["start"])).encode()
        response = None
    else:
        proof, wait, response = read_report(receipt, run, read, step)
        data = bytes.fromhex(response["body"])
    start = proof["start"]
    expected = query_start_worker.request(run, wait, start)
    expected["payload"]["metadata"]["assignment"] = proof["assignment"]
    request = json.dumps(expected["payload"]).encode()
    provider = None
    if records != []:
        require(query_start_worker.matches_bytes(records, expected, data, status=200), "unmatched provider evidence")
        provider = records[0]["status"]
    return dict(proof, request_body=request.hex(), client_response=response, provider=provider)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
