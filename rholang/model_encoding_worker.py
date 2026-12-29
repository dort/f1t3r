"""Check the recipe frozen at Ask before dispatch or historical reconstruction."""
import json
import sys

from . import (model_body_worker, model_clients, model_encoding, model_history_worker,
               model_transcript_worker, query_start_worker)
from .probe import require

SEPARATORS = {"Spaced1": (", ", ": "), "Compact1": (",", ":")}


def assignment(fields):
    """Both the live and historical readers know this installation's version schedule."""
    match fields:
        case [_, _, _, _, ["Retired", _, _]]:
            raise ValueError("retired role cannot start or confirm")
        case [priority, through, claim, str(recipe)] if type(through) is int and recipe in SEPARATORS:
            asked = through - model_clients.WINDOW
            expected = "Spaced1" if asked < model_encoding.SWITCH else "Compact1"
            require(recipe == expected, "recipe disagrees with Ask height")
            return [priority, through, claim], recipe
    raise ValueError("missing or unknown request recipe")


def project(receipt):
    """Check the extra field before using the original claim and MM2 checks."""
    match receipt:
        case {"details": [ref, height, [fields, base, wait]]}:
            original, recipe = assignment(fields)
            return dict(receipt, details=[ref, height, [original, base, wait]]), recipe
    raise ValueError("missing model job")


def serialize(request, recipe):
    require(isinstance(recipe, str) and recipe in SEPARATORS, "unknown request recipe")
    data = json.dumps(request["payload"], ensure_ascii=True, sort_keys=False,
                      separators=SEPARATORS[recipe], allow_nan=False).encode("utf-8")
    return dict(request, payload=data)


def live_start(before):
    """Require the same format on both verified reads and the signer's winning verdict."""
    opened, recipe = project(before["receipt"])
    live = model_transcript_worker.live_start(dict(before, receipt=opened))
    *prefix, repair = next(live)
    own, reply, after = yield [*prefix, [repair, recipe]]
    confirmed, current = project(after["receipt"])
    require(current == recipe, "changed request recipe")
    match reply:
        case {"state": [facts, store, ["ModelJob", question, priority, through, claim, saved]],
              "details": [writer, n, event, step, target, client, at]}:
            require(saved == recipe and target == [repair, recipe], "wrong Start recipe")
            original = dict(reply, state=[facts, store, ["ModelJob", question, priority, through, claim]],
                            details=[writer, n, event, step, repair, client, at])
        case _:
            raise ValueError("missing versioned Start")
    request = live.send((own, original, dict(after, receipt=confirmed)))
    yield serialize(request, recipe)


def answer(receipt, run, read, client, status, data):
    original, recipe = project(receipt)
    signal = model_body_worker.answer(original, run, read, client, status, data)
    signal[4] = [signal[4], recipe]
    return signal


def reconstruct(run, wait, original, recipe):
    """Rebuild the fixture bytes from a checked, nonempty assignment."""
    request = query_start_worker.request(run, wait, original[2][1])
    request["payload"]["metadata"]["assignment"] = original
    return serialize(request, recipe)


def recover(receipt, run, read, target, records=None):
    """Follow one versioned link. The log, when supplied, must match both bodies exactly."""
    transcript, step, previous = model_history_worker.unpack(receipt, run, read, target)
    match transcript["details"]:
        case [ref, [height, ["ModelNote", fields, *rest], delivery, report]]:
            original, recipe = assignment(fields)
            note = ["ModelNote", original, *rest]
            projected = dict(transcript, details=[ref, [height, note, delivery, report]])
        case _:
            raise ValueError("missing versioned Note")
    proof, wait, response = model_body_worker.read_report(projected, run, read, step)
    expected = reconstruct(run, wait, proof["assignment"], recipe)
    provider = None
    if records is not None and records != []:
        require(query_start_worker.matches_bytes(records, expected, bytes.fromhex(response["body"]),
                                                 status=response["status"]), "unmatched provider evidence")
        provider = response["status"]
    proof.update(request_body=expected["payload"].hex(), client_response=response, provider=provider)
    return dict(model_history_worker.link(proof, read, target, step, previous), recipe=recipe)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
