"""A byte-limited reader for the four-slot ModelPast script. No signing or dispatch."""
from copy import deepcopy
import json
import re

from . import (bound, gslt, model_body, model_clients_worker, model_counted, model_encoding_worker,
               model_past, model_window, pending_query_worker)
from .probe import require
from .protocol import check_receipt, run_id

A = model_window.A
CUTOFF = model_past.MODEL.cutoff


def number(n):
    require(type(n) is int and 0 <= n < 2**63, "invalid flat number")
    return n


def command_term(run, uri, signal):
    """Check the same closed literal alphabet without expanding a number into a tree."""
    if signal[:1] == ["PastPage"]:
        return model_counted.command_term(run, uri, signal)

    def literals(item):
        if not isinstance(item, list):
            return item
        if item[:1] == ["Number"]:
            require(len(item) == 2, "malformed counter")
            return ["Number", str(number(item[1]))]
        require(item[:1] not in (["Next"], ["Zero"]), "unexpected unary number")
        return [literals(part) for part in item]

    gslt.Call(literals(signal)).term(run, uri)
    return bound.invoke(uri, [run_id(run), signal])


def wire(value, separators, capacity):
    """Only the shallow fixture grammar recurses. Write the two unbounded spines in order."""
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    comma, colon = separators
    data = bytearray()

    def write(text, times=1):
        # All string literals, including the embedded prompt, use ASCII escapes.
        require(len(data) + len(text) * times <= capacity, "request exceeds reader capacity")
        data.extend(text.encode("ascii") * times)

    def emit(item):
        if isinstance(item, dict):
            write("{")
            for i, (key, val) in enumerate(item.items()):
                if i:
                    write(comma)
                emit(key)
                write(colon)
                emit(val)
            write("}")
        elif isinstance(item, list):
            match item:
                case ["Number", n]:
                    write('["Next"' + comma, number(n))
                    write('["Zero"]')
                    write("]", n)
                case ["Context", store, question, list() as rows]:
                    write('["Context"' + comma)
                    emit(store)
                    write(comma)
                    emit(question)
                    write(comma)
                    for row in rows:
                        require(isinstance(row, list) and row and row[0] in ("User", "Did", "Nagged", "Rested"),
                                "invalid Past row")
                        write('["Add"' + comma)
                        emit(row)
                        write(comma)
                    write('["Nil"]')
                    write("]", len(rows) + 1)
                case ["Next" | "Zero" | "Number" | "Nil" | "Add" | "Checkpoint", *_]:
                    raise ValueError("unresolved or malformed request term")
                case _:
                    write("[")
                    for i, part in enumerate(item):
                        if i:
                            write(comma)
                        emit(part)
                    write("]")
        else:
            require(type(item) in (str, int), "invalid request literal")
            write(json.dumps(item, ensure_ascii=True))

    emit(value)
    return bytes(data)


def request(run, n, step, prompt, assignment, recipe, capacity):
    start = assignment[2][1]
    body = dict(model="fake", messages=[{"role": "user", "content": prompt}],
                metadata=dict(run=run, start=start, number=["Number", n], assignment=assignment))
    payload = wire(body, model_encoding_worker.SEPARATORS[recipe], capacity)
    return dict(run=run, attempt=n + 1, request_id=step, payload=payload)


def live_start(before, pages, *, capacity):
    """Require verified pages, the original win and a new read, all for one immutable question."""
    match deepcopy(before):
        case {"run": run, "read": read, "client": client, "records": [],
              "receipt": {"details": [ref, observed, [fields, base, ["AwaitAnswer", ["Number", n],
                  ["Context", store, ["Question", event, step] as question,
                   [["User", "query-send"], *tail] as past] as context]] as opened]} as receipt}:
            require(client == A and read == ref, "wrong reader or client")
        case _:
            raise ValueError("missing open question")
    check_receipt(receipt, dict(run=run_id(run), kind="QueryAttempt", effect=["Quiet"], details=[read, observed, opened]))
    number(n)
    number(n + 1)
    assignment, recipe = model_encoding_worker.assignment(fields)
    priority, through, _ = assignment
    require(not model_clients_worker.check_assignment(*assignment, observed) and priority == A and observed < CUTOFF,
            "no open priority grant")
    pending_query_worker.manifest(base, store, event, step, run, read)
    # Only this script starts at seven, releases its first question
    # once and then consumes two numbers per four-row turn.
    if n in (7, 8):
        require(len(tail) == 11, "missing initial history")
    else:
        require(len(tail) == 1, "expected the previous Pause")
        pos, count, _ = model_past.cursor_fields(tail[0])
        require(n == 2 * pos + 8 and count == 4 * pos + 11, "unrelated Pause")
    # Freeze the verified prompt before yielding. Losing or changing a
    # cached page while awaiting settlement cannot change the request.
    prompt = wire(model_past.expand(context, pages), (", ", ": "), capacity).decode("ascii")
    # The closed command alphabet accepts at most 192 unescaped ASCII
    # characters per writer. The lookup and winning height are below CUTOFF.
    request(run, n, step, prompt, [priority, through, [A, "f" * 192, CUTOFF - 1]], recipe, capacity)
    signal = ["StartModel", ["Number", n], event, step, [store[1], recipe]]
    own, won, after = yield deepcopy(signal)
    require(isinstance(own, str) and re.fullmatch(r"[A-Za-z0-9. _-]{1,192}", own), "invalid Start writer")
    match after:
        case {"run": session, "read": other, "client": reader, "records": [],
              "receipt": {"details": [_, height, [[_, _, [_, _, at], _], _, _]]} as confirmed}:
            require(session == run and reader == A and read not in (own, other)
                    and type(at) is int and type(height) is int and observed <= at <= height < CUTOFF,
                    "unconfirmed grant")
        case _:
            raise ValueError("missing confirmation")
    pending_query_worker.manifest(base, store, event, step, run, other, own)
    confirmed_fields = [priority, through, [A, own, at], recipe]
    check_receipt(confirmed, dict(run=run, kind="QueryAttempt", effect=["Quiet"],
                                  details=[other, height, [confirmed_fields, base, opened[2]]]))
    facts = ["State", ["NoTurn"], ["At", ["Number", n + 1]], ["Past", past], ["Model", ["Number", n]]]
    check_receipt(won, dict(run=run, kind="ModelStarted", effect=["Quiet"],
                            state=[facts, store, ["ModelJob", question, *confirmed_fields]],
                            details=[own, *signal[1:], A, at]))
    status, data = yield request(run, n, step, prompt, confirmed_fields[:3], recipe, capacity)
    require(type(status) is int and status == 200, "expected a scripted success")
    answer = model_body.pack(own, data)
    require(answer in model_body.reports(own), "wrong fixture response")
    yield ["AnswerModel", *signal[1:], own, ["Wants", "open_tasks"], answer]
