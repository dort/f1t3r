"""Propose a Start or recover a recorded answer. No signer or dispatch in this worker."""
import base64
import json
import sys

from experiments.gslt.task_changes import encode

from . import pending_query_worker
from .turn_worker import ANSWER


def request(run, wait, start):
    """The original prompt stays fixed. Only the metadata names the later Start."""
    _, number, context = wait
    attempt = 1
    while number != ["Zero"]:
        number = number[1]
        attempt += 1
    # The embedded prompt retains this spelling even when the surrounding
    # request switches to compact separators.
    prompt = json.dumps(context, ensure_ascii=True, separators=(", ", ": "), sort_keys=False)
    body = dict(model="fake", messages=[{"role": "user", "content": prompt}],
                metadata=dict(run=run, start=start, number=wait[1]))
    return dict(run=run, attempt=attempt, request_id=context[2][2], payload=body)


def matches(records, run, wait, start):
    """Require one independent receipt for this exact request and closed fixture answer."""
    return matches_exchange(records, request(run, wait, start), ANSWER)


def matches_exchange(records, expected, answer, *, status=200):
    return matches_bytes(records, expected, json.dumps(answer).encode(), status=status)


def matches_bytes(records, expected, body, *, status):
    """Compare the response as received, including its original JSON spacing."""
    if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
        return False
    row = records[0]
    payload = expected["payload"]
    request_body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return (row.get("path") == "/chat/completions" and type(row.get("status")) is int and row["status"] == status
            and row.get("has_authorization") is False and row.get("session") == expected["run"]
            and row.get("request_deploy_id") == expected["request_id"]
            and row.get("attempt") == str(expected["attempt"])
            and row.get("body") == base64.b64encode(request_body).decode()
            and row.get("response_body") == base64.b64encode(body).decode())


def recover(receipt, run, read, records):
    match receipt:
        case {"details": [ref, [start, base, wait]]}:
            expected = dict(run=run, kind="QueryAttempt", effect=["Quiet"], details=receipt["details"])
            if receipt != expected or ref != read:
                raise ValueError("wrong attempt read")
        case _:
            raise ValueError("no outstanding attempt established")
    writers = [] if start == [] else [start]
    view = pending_query_worker.package(base, wait, run, read, *writers)
    _, number, (_, store, (_, event, step), _) = wait
    refs = [number, event, step, store[1]]
    command = []
    if start == [] and records == []:
        command = ["StartModel", *refs]
    elif start != [] and matches(records, run, wait, start):
        command = ["AnswerModel", *refs, start, ["Wants", "open_tasks"]]
    return dict(**view, start=start, command=command)


def live_start(before):
    """One live proposal. Only its own verified reply and a later read can yield the fake request."""
    first = recover(**before)
    if first["command"][:1] != ["StartModel"]:
        raise ValueError("no unclaimed question")
    own, reply, after = yield first["command"]
    current = recover(**after)
    run = before["run"]
    _, number, (_, store, job, past) = first["wait"]
    facts = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", past], ["Model", number]]
    expected = dict(run=run, kind="ModelStarted", effect=["Quiet"],
                    state=[facts, store, ["ModelStarted", job, own]],
                    details=[own, *first["command"][1:]])
    if (encode(reply) != encode(expected) or after["run"] != run or before["read"] in (own, after["read"])
            or after["records"] != [] or encode(current) != encode(dict(first, start=own, command=[]))):
        raise ValueError("unconfirmed Start")
    yield request(run, first["wait"], own)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
