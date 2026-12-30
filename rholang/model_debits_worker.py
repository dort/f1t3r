"""Audit two linked, verified ModelHistory reads without either client's files."""
import json
import sys

from . import model_clients, model_counted, model_refusal
from .model_debits import Debits
from .probe import require


def history(receipt, run, read, target, records=None, *, limit=Debits.controller.limit):
    """Check the allowance as of Start, before the current outcome was added."""
    match receipt:
        case {"details": [ref, [height, query, count, previous,
                                [step, record, sent, [body, debit]]]]}:
            view = [height, query, count, previous, [step, record, sent, body]]
        case _:
            raise ValueError("missing archived debit")
    proof = model_counted.recover(receipt=dict(receipt, details=[ref, view]), run=run, read=read,
                                  target=target, records=records)
    return with_debit(proof, record, debit, read, limit)


def with_debit(proof, record, debit, read, limit):
    """Attach the Start snapshot to an already verified linked or flat outcome."""
    # Both record forms have passed their own writer, context, program,
    # assignment, response and (if supplied) independent exchange checks.
    if "note" in proof:
        _, fields, base, context, offer, _, at = record
        number, writer, status = offer[4], proof["note"], "Answered"
    else:
        _, (fields, base, (_, number, context)), writer, at = record
        status = proof["status"]
    priority, through, (_, _, started), _ = fields
    event, spent, cap, _, prior = check_debit(
        debit, read, writer, proof["repair"], limit=limit, position=proof["position"], key=proof["key"],
        source=context[2][1], previous=proof["previous"], through=through)
    return dict(proof, event=event, spent=spent, cap=cap, prior=prior, status=status, writer=writer,
                started=started, at=at, number=number[1], priority=priority, through=through,
                base=base, context=context)


def check_debit(debit, *writers, limit, position, key, source, previous, through):
    """Check the same reservation before publication and in the stored outcome."""
    require(isinstance(debit, list) and len(debit) == 5, "missing debit")
    event, spent, cap, grant, prior = debit
    require(type(limit) is int and limit in (2, 3) and type(cap) is int and cap == limit and type(spent) is int
            and 1 <= spent <= min(2, position) and grant == key and event == source,
            "debit disagrees with the claim")
    require(isinstance(previous, list) and len(previous) == (2 if position > 1 else 0), "invalid prior head")
    ids = [event, *key, *previous, *writers]
    if spent == 1:
        require(prior == [], "first debit has a prior refusal")
    else:
        match prior:
            case [n, [old, str(report), when] as first, last]:
                require(type(n) is int and n == 1 and type(when) is int and when >= 0
                        and first == last and type(last[2]) is int and old == previous and report
                        and through - model_clients.WINDOW >= when + model_refusal.DELAY,
                        "inconsistent prior refusal")
                # First and last describe the same refusal. Even a consistent
                # substitution cannot reuse either Start or this observation.
                ids.append(report)
            case _:
                raise ValueError("second debit needs the first refusal")
    require(all(isinstance(x, str) and x for x in ids) and len(set(ids)) == len(ids), "reused debit writer")
    return debit


def audit(retiring, cutoff, latest, earlier, *, lapse=False, limit=Debits.controller.limit):
    """Bind both debits to one input. Return evidence only, never a wake or a grant."""
    plan = Debits(retiring, cutoff)
    second = history(**latest, limit=limit)
    first = history(**earlier, limit=limit)
    require(latest["run"] == earlier["run"] and latest["read"] != earlier["read"]
            and earlier["target"] == second["earlier"] and second["earlier"]
            and (first["spent"], second["spent"]) == (1, 2), "unrelated history reads")
    require(first["status"] == "Refused" and first["client"] == plan.client != second["client"]
            and first["started"] < plan.cutoff <= second["started"], "wrong handover")
    # Use the known installation variant. Never infer its rule from a
    # changed priority in a receipt. An already expired window stays put.
    require(type(lapse) is bool, "unknown reservation rule")
    priority = first["priority"]
    if lapse and priority == retiring and second["through"] >= cutoff:
        priority = "Either"
    require(first["event"] == second["event"] and priority == second["priority"]
            and first["base"] == second["base"] and first["context"][1] == second["context"][1]
            and first["context"][3] == second["context"][3] and first["number"] + 1 == second["number"],
            "changed input, repair or question sequence")
    require(second["prior"][1] == [first["key"], first["writer"], first["at"]]
            and first["writer"] not in (*second["key"], second["writer"], *second.get("delivery", [])[1:2]),
            "different first report")
    return [first, second]


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    print(json.dumps((audit if "latest" in payload else history)(**payload)))
