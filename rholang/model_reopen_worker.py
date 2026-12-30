"""Verify the closure and optionally the linked third Note. No Start or dispatch."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import model_clients, model_counted, model_delayed_answer_worker as prior, model_flat
from .probe import require


def recover(latest, earlier, retiring, cutoff, preferred, limit, successor=None, records=None):
    """Limit comes from the installation. A proposal still has to pass the live job check."""
    require(records is None or isinstance(records, list) and len(records) == (3 if successor else 2),
            "wrong exchange count")
    result = prior.recover(latest, earlier, retiring, cutoff, preferred, limit=limit,
                           records=records[:2] if records else None)
    second = result["second"]
    require(result["status"] == "Superseded", "no owner release")
    decision = result["decision"][0]
    wake = ["ResumeModel", second["event"], *second["key"], second["writer"], decision]
    if successor is None:
        # The head can already be stale. Even a current read of the head
        # cannot distinguish an unused wake from a new Ask awaiting return.
        require(latest["target"] == [], "wake needs a head read")
        return dict(result, proposal=wake if second["spent"] < limit else [])

    require(limit == 3, "unexpected successor")
    return check_successor(result, latest, earlier, successor, records, joined=False)


def check_successor(result, latest, earlier, successor, records, *, joined):
    """Check historical projections. Count each actual receipt once in the writer check."""
    first, second = result["first"], result["second"]
    decision, closed, _ = result["decision"]
    match successor:
        case {"run": run, "read": read, "target": target,
              "receipt": {"details": [ref, [observed, query, count, previous,
                  [step, ["ModelNote", [priority, through, _, _], base, context, offer, _, _] as note,
                   sent, [body, debit]]]]} as receipt}:
            require(run == latest["run"] and (read == latest["read"] if joined else target == []),
                    "unexpected successor")
        case _:
            raise ValueError("missing successor Note")
    # The first refusal remains in the summary. The owner decision is
    # reached through the previous pair, never counted as another 402.
    view = [observed, query, count, previous, [step, note, sent, body]]
    payload = dict(run=run, read=read, target=target, receipt=dict(receipt, details=[ref, view]))
    answer = model_counted.recover(**model_flat.original(payload), records=records[2:] if records else None)
    original = model_flat.restore(context)
    require(answer["earlier"] == latest["target"] and second["key"] == previous
            and encode(debit) == encode([second["event"], 3, 3, answer["key"], second["prior"]])
            and answer["client"] == second["client"] and priority == second["priority"]
            and through - model_clients.WINDOW >= closed and base == second["base"]
            and original[1] == second["context"][1] and original[3] == second["context"][3]
            and original[2] == ["Question", second["event"], step]
            and offer[4] == ["Number", second["number"] + 1], "unrelated successor")
    writers = [read, earlier["read"], second["event"], *first["key"], first["writer"],
               *second["key"], second["writer"], decision, *result["late"][:1], *answer["key"],
               answer["note"], *sent[1:2]]
    if not joined:
        writers.append(latest["read"])
    require(len(set(writers)) == len(writers), "reused writer")
    return dict(result, successor=answer, proposal=[])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
