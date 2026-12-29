"""Recover a prepared EndBody from verified fixture evidence. No signing or dispatch."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import activation_race, model_clients, model_counted, model_return_worker, model_saved_answer
from .probe import require


def release(receipt, run, read, limit):
    """Explain a live release to the owner. This observation supplies no wake."""
    match receipt:
        case {"details": [ref, height, [["Released", event, step, start, report, decision], spent, cap, reason]]}:
            writers = [read, event, step, start, report, decision]
            require(ref == read and receipt == dict(run=run, kind="QueryAttempt", effect=["Quiet"],
                                                    details=receipt["details"])
                    and type(height) is int and height >= 0 and all(isinstance(i, str) and i for i in writers)
                    and len(set(writers)) == len(writers), "different release read")
            require(type(limit) is int and limit in (2, 3) and type(spent) is int and spent == 2
                    and type(cap) is int and cap == limit and reason == ("Exhausted" if spent == cap else "UnitLeft"),
                    "wrong release allowance")
            return dict(status="Released", event=event, key=[step, start], report=report, decision=decision,
                        remaining=cap - spent, reason=reason)
    raise ValueError("no live release")


def saved_end(prepared, run, uri, signer):
    """Extract the submitted fields from bound.invoke's fixture text, then check the entire envelope."""
    require(isinstance(prepared, str), "missing saved EndBody")
    match json.loads(prepared):
        case {"deploy": str(writer), "term": str(term)}:
            _, found, payload = term.partition("entry!(")
            require(found, "missing invocation")
            fields, _ = json.JSONDecoder().raw_decode(payload)
        case _:
            raise ValueError("missing saved deploy")
    match fields:
        case [_, ["EndBody", _, _, _, _, _, _, str()] as end]:
            expected = dict(signer=signer, deploy=writer, term=model_counted.command_term(run, uri, end))
            require(prepared == encode(expected).decode(), "different saved deploy")
            return writer, end
    raise ValueError("missing saved EndBody")


def locate(receipt, run, read, retiring, cutoff, preferred, limit):
    """A late joiner has the installation and one read, without even the Step or Start ID."""
    match receipt:
        case {"details": [_, _, ["Partial", ["SharedContext", _, _, [_, _, _, key, _], _], _]]}:
            # Treat the debit as a hint. The full check binds it to the live
            # assignment, previous refusal, repaired tool and stored prefix.
            return recover(receipt, run, read, retiring, cutoff, preferred, key, None, limit)
    raise ValueError("no open partial answer")


def recover(receipt, run, read, retiring, cutoff, preferred, key, uri, limit,
            records=None, inclusion=None, prepared=None, submission=None):
    """The joined read describes one instant. A competing outcome can still settle later."""
    match receipt:
        case {"details": [ref, height, ["Partial", ["SharedContext", [[_, _, [_, _, started], _], _, _],
                                                    _, _, _] as snapshot,
                                        [writer, at, client, ["BeginBody", *refs, prefix] as begin]]]}:
            shared = dict(receipt, details=[ref, height, snapshot])
        case _:
            raise ValueError("no open partial answer")
    first, peer, reports = model_saved_answer.evidence(
        shared, run, read, retiring, cutoff, preferred, key, records, limit=limit)
    step, start = key
    expected = [["Number", peer["number"]], peer["event"], step, [peer["repair"], peer["recipe"]], start]
    require(type(at) is int and started <= at <= height and client == peer["client"]
            and encode(refs) == encode(expected) and any(body[:-1] == prefix for body in reports),
            "different prefix or exchange")
    # Even a full provider log and the two installed response spellings
    # are insufficient. Extract the last bytes only from a supplied copy.
    if prepared is None:
        require(submission is None, "publication evidence without a copy")
        last = None
    else:
        last, end = saved_end(prepared, run, uri, client)
        require(encode(end[1:6]) == encode(refs) and end[6] == writer and [*prefix, end[7]] in reports,
                "different saved suffix")
    writers = [writer] if last is None else [writer, last]
    model_saved_answer.check_writers(shared, run, read, first, start, *writers)

    if inclusion is not None:
        require(isinstance(inclusion, dict) and inclusion.get("deploy") == writer
                and isinstance(inclusion.get("views"), dict), "wrong prefix submission")
        activation_race.check_inclusion(inclusion, model_clients.KEYS[client],
                                        model_counted.command_term(run, uri, begin))
    result = dict(status="Partial", key=key, prefix_writer=writer, inclusion_checked=inclusion is not None,
                  provider=peer["provider"])
    if submission == {"ready": last}:
        if result["inclusion_checked"] and result["provider"] == 200:
            result["relay"] = prepared
    elif submission is not None:
        result["submission"] = model_return_worker.observed_status(submission, last)
    return result


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    operation = recover if "key" in payload else locate if "retiring" in payload else release
    print(json.dumps(operation(**payload)))
