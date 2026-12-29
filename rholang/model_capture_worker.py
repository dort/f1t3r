"""Recover client-reported bytes from verified reads. Never complete a missing suffix."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import (activation_race, model_body, model_capture, model_clients, model_clients_worker,
               model_counted, model_delayed_answer_worker as prior, model_encoding_worker,
               model_flat, pending_query_worker, query_start_worker)
from .probe import require


def locate(receipt, run, read, client):
    """The other client can discover the current Start with no local files."""
    current = model_counted.convert(model_flat.restore(receipt), expand=True)
    projected, recipe = model_encoding_worker.project(current)
    view = model_clients_worker.recover(projected, run, read, [], client)
    require(view["claim"] and view["claim"][0] != client, "expected the other client's claim")
    return view, recipe


def captured_piece(capture, run, read, holder, start, started):
    match capture:
        case {"details": [ref, observed, target, [writer, at, client, command]]}:
            require(ref == read and target == start and holder == client
                    and capture == dict(run=run, kind="ModelCapture", effect=["Quiet"], details=capture["details"])
                    and type(at) is int and type(observed) is int and started <= at <= observed,
                    "different capture")
            return writer, at, client, command
        case _:
            raise ValueError("missing first fragment")


def recover(live, capture, read, records=None):
    """A prefix is historical. These two reads cannot establish that the job is still open."""
    view, recipe = locate(**live)
    run = live["run"]
    holder, start, started = view["claim"]
    writer, at, client, command = captured_piece(capture, run, read, holder, start, started)
    pending_query_worker.package(view["candidate"][1][0], view["wait"], run, live["read"], read, start, writer)
    _, number, (_, store, (_, event, ask), _) = view["wait"]
    refs = [model_counted.convert(number), event, ask, [store[1], recipe], start]
    match command:
        case ["BeginBody", *fields, ["HTTP", "200", prefix, embedded, data] as part]:
            require(encode(fields) == encode(refs) and embedded == start
                    and part in [body[:-1] for body in model_body.reports(start)], "different prefix")
        case _:
            raise ValueError("invalid first fragment")
    captured = bytes.fromhex(prefix) + start.encode("ascii") + bytes.fromhex(data)
    assignment = [view["priority"], view["through"], view["claim"]]
    expected = model_encoding_worker.reconstruct(run, view["wait"], assignment, recipe)
    provider = None
    if records is not None:
        # A matching log can corroborate the prefix. It adds no bytes to
        # the controller's record and grants no right to finish the upload.
        require(any(query_start_worker.matches_bytes(records, expected, model_body.response_bytes(body), status=200)
                    for body in model_body.reports(start) if body[:-1] == part), "different peer exchange")
        provider = 200
    return dict(key=[ask, start], client=client, writer=writer, at=at, prefix=captured.hex(),
                request_body=expected["payload"].hex(), provider=provider)


def check_upload(latest, earlier, retiring, cutoff, preferred, capture, read, uri, inclusions, *, limit=2):
    """Check the two original submissions. The assembled AnswerModel was never submitted."""
    run = latest["run"]
    match latest:
        case {"receipt": {"details": [_, [_, _, _, _, [_, [kind, *_], delivery, list() as proof]]]}}:
            pass
        case _:
            raise ValueError("missing model history")
    extra = []
    if kind == "ModelNote" and len(proof) == 2:
        first, second = model_flat.recover(latest=latest, earlier=earlier, retiring=retiring, cutoff=cutoff,
                                           limit=limit)
        require(first["priority"] == preferred, "wrong installation")
        last, response = second["note"], second["client_response"]
    else:
        result = prior.recover(latest, earlier, retiring, cutoff, preferred, limit=limit)
        first, second = result["first"], result["second"]
        response = result["client_response"]
        require(response, "missing complete answer")
        last = result["offer"][6] if result["offer"] else result["late"][0]
        extra = [second["writer"], *result["decision"][:1]]
    target = second["key"][1]
    writer, at, client, command = captured_piece(capture, run, read, second["client"], target, second["started"])
    require(at <= second["at"], "prefix after report or Note")
    wait = ["AwaitAnswer", ["Number", second["number"]], second["context"]]
    pending_query_worker.package(second["base"], model_counted.convert(wait, expand=True), run, read,
                                 latest["read"], earlier["read"], *first["key"], first["writer"], target,
                                 *extra, writer, last, *delivery[1:2])
    body = model_body.pack(target, bytes.fromhex(response["body"]))
    answer = ["AnswerModel", wait[1], second["event"], second["key"][0], [second["repair"], second["recipe"]],
              target, ["Wants", "open_tasks"], body]
    begin, end = model_capture.pieces(answer, writer)
    require(encode(command) == encode(begin) and isinstance(inclusions, dict)
            and set(inclusions) == {writer, last}, "wrong pieces or missing block observations")
    for key, signal in ((writer, begin), (last, end)):
        block = inclusions[key]
        require(isinstance(block, dict) and block.get("deploy") == key and isinstance(block.get("views"), dict),
                "unrelated submission")
        activation_race.check_inclusion(block, model_clients.KEYS[client], model_counted.command_term(run, uri, signal))
    return [writer, last]


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    if "latest" in payload:
        print(json.dumps(check_upload(**payload)))
    elif "live" in payload:
        print(json.dumps(recover(**payload)))
    else:
        print(json.dumps(locate(**payload)[0]["start"]))
