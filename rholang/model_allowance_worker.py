"""Check a verified allowance read or follow a positional history link. No signer."""
import json
import sys

from . import bound, gslt, model_encoding_worker, model_refusal, model_refusal_worker
from .model_allowance import Allowance
from .probe import require
from .protocol import run_id

HISTORY_KINDS = ("ModelHistory", "ReleaseHistory", "DeliveryStatus", "BufferedTurn", "PastPair", "RepairLink")


def history_term(run, uri, target, *, kind="ModelHistory"):
    """The positional fixture admits one positive integer beside the two IDs."""
    require(kind in HISTORY_KINDS, "unknown history command")
    if target == []:
        return gslt.Call([kind, []]).term(run, uri)
    match target:
        case [int(n), str(step), str(start)] if type(n) is int and 0 < n < 2**63:
            gslt.Call([kind, [step, start]]).term(run, uri)
            return bound.invoke(uri, [run_id(run), [kind, target]])
    raise ValueError("invalid position or key")


def link(proof, position):
    previous = proof["previous"]
    require(type(position) is int and position > 0 and bool(previous) == (position > 1), "broken history link")
    return dict(proof, position=position, earlier=[position - 1, *previous] if previous else [])


def history(receipt, run, read, target, records=None):
    match receipt:
        case {"details": [ref, [height, query, count, previous, [_, [kind, *_], _, _] as entry]]}:
            require(query == target and type(count) is int and count > 0, "wrong history target")
        case _:
            raise ValueError("no indexed outcome")
    if target == []:
        position, key = count, []
    else:
        match query, target:
            case [n, _, _], [position, step, start] if type(n) is int and type(position) is int and 0 < n <= count:
                key = [step, start]
            case _:
                raise ValueError("wrong position")
    original = dict(receipt, details=[ref, [height, key, previous, entry]])
    reader = model_refusal_worker if kind == "ModelReport" else model_encoding_worker
    return link(reader.recover(original, run, read, key, records), position)


def endpoint(value):
    match value:
        case [[str(step), str(start)], str(writer), height] if type(height) is int and height >= 0:
            ids = {step, start, writer}
            require(len(ids) == 3 and all(ids), "repeated refusal writer")
            return ids, height
    raise ValueError("invalid endpoint")


def current(receipt, run, read, limit):
    """The reported job, immutable slot and budget must come from the same peek."""
    Allowance(limit)
    match receipt:
        case {"details": [ref, height, [job, entry, position, [event, spent, cap, grant, summary]]]}:
            original = dict(receipt, details=[ref, height, [job, entry]])
        case _:
            raise ValueError("missing reported allowance")
    proof = link(model_refusal_worker.recover(original, run, read), position)
    require(event == proof["event"] and grant == proof["key"] and type(spent) is int and type(cap) is int
            and cap == limit and 1 <= spent <= min(position, cap), "inconsistent allowance")
    writer, at, _ = proof["report"]
    held = proof["status"] == "NoReply"
    refusals = spent - int(held)
    if refusals == 0:
        require(summary == [], "unexpected refusal")
    else:
        match summary:
            case [count, first, last] if type(count) is int and count == refusals:
                earlier, begin = endpoint(first)
                later, end = endpoint(last)
                require((first == last if count == 1 else earlier.isdisjoint(later))
                        and end >= begin + (count - 1) * model_refusal.DELAY, "invalid refusal interval")
                if held:
                    require(last[0] == proof["previous"] and end + model_refusal.DELAY <= at,
                            "NoReply is not a refusal")
                else:
                    require(last == [grant, writer, at] and (count != 2 or first[0] == proof["previous"]),
                            "wrong last refusal")
            case _:
                raise ValueError("inconsistent refusal count")
    remaining = cap - spent
    command = model_refusal_worker.wake(original, run, read) if remaining and not held else []
    reason = "NoReply" if held else "Exhausted" if not remaining else "Due" if command else "Delay"
    return dict(proof, spent=spent, remaining=remaining, summary=summary, reason=reason, command=command)


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    operation = history if "target" in payload else current
    print(json.dumps(operation(**payload)))
