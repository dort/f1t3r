"""Audit a second Start before its return. Never confirm a client or prepare a command."""
import json
from pathlib import Path
import sys

from experiments.gslt.task_changes import encode
from . import (check_replies, model_allowance, model_clients, model_clients_worker, model_counted,
               model_encoding_worker, model_flat, model_outage, model_refusal,
               model_transcript_worker, query_start_worker)
from .probe import require


class Unreported(model_flat.Flat):
    @property
    def peer(self):
        other, = set(model_clients.CLIENTS) - {self.client}
        return other

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("REFUSAL", json.dumps(model_outage.REFUSED))
        layer = layer.replace("RETIRING", self.client).replace("CUTOFF", str(self.cutoff))
        layer = layer.replace("LIMIT", str(self.controller.limit))
        # Leave the retiring holder's confirmation guard and both live
        # clients alone. Only a runner gets the additional evidence.
        arm = '            match [actor, claim] {'
        for old, new in (
            ("confirmModel, readAttempt,", "confirmModel, readDebit, readAttempt,"),
            ("  contract confirmModel(", layer + "\n  contract confirmModel("),
            (arm, arm + f'\n              ["runner", ["{self.peer}", _, _]] => readDebit!(record, index, *out)'),
        ):
            require(source.count(old) == 1, f"unexpected flat controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor == "runner" and result[0] == "QueryAttempt":
            index, slots = state[4:]
            match result[3][2], index[3]:
                case [[_, _, [holder, _, _], _], _, _] as live, [_, 2, cap, _, [1, _, _]] if (
                        holder == self.peer and cap == self.controller.limit):
                    entry = model_allowance.lookup(index, slots, [])
                    view = join(self, live, index, entry)
                    return "QueryAttempt", state, ["Quiet"], [deploy, height, view]
        return result


def join(plan, live, index, entry):
    """Independent table on the original linked history and unary question numbers."""
    (_, _, (_, start, started), _), base, (_, number, (_, store, (_, event, ask), past)) = live
    match entry:
        case [_, [step, ["ModelReport", [[_, _, [holder, old_start, _], _], origin,
                          ["AwaitAnswer", prior, context]], writer, at], [], [body, debit]]]:
            if holder != plan.client or started < plan.cutoff:
                return live
            key = [step, old_start]
            first = [key, writer, at]
            if (body == model_outage.REFUSED and debit == [event, 1, plan.controller.limit, key, []] and index[1] == key
                    and index[3] == [event, 2, plan.controller.limit, [ask, start], [1, first, first]]
                    and base == origin and number == ["Next", prior]
                    and context == ["Context", store, ["Question", event, step], past]):
                return ["Unreported", live, index[0], index[3], entry]
    return []


def recover(receipt, run, read, retiring, cutoff, preferred, records=None, *, limit=2):
    """One verified runner reply. Optional log covers just this input, in order."""
    plan = Unreported(retiring, cutoff)
    require(preferred in ("Either", *model_clients.CLIENTS), "unknown installation preference")
    require(records is None or isinstance(records, list) and len(records) in (1, 2),
            "expected the first exchange and at most one more")
    match receipt:
        case {"details": [ref, height, ["Unreported", [fields, base, wait] as live,
                                        count, budget, [previous, entry]]]}:
            require(ref == read and receipt == dict(run=run, kind="QueryAttempt", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong runner read")
        case _:
            raise ValueError("no unreported debit")

    # Project the two parts of the SAME read onto their original validators.
    archived = dict(receipt, kind="ModelHistory", details=[ref, [height, [], count, previous, entry]])
    first = model_flat.recover(receipt=archived, run=run, read=read, target=[], limit=limit,
                               records=records[:1] if records else None)
    require(first["status"] == "Refused" and first["spent"] == 1 and first["client"] == plan.client
            and first["priority"] == preferred and first["started"] < plan.cutoff, "wrong first claim")
    current = dict(receipt, details=[ref, height, live])
    projected, recipe = model_encoding_worker.project(model_counted.convert(model_flat.restore(current), expand=True))
    view = model_clients_worker.recover(projected, run, read, [], plan.peer)
    require(view["claim"] and view["claim"][0] == plan.peer and view["claim"][2] >= cutoff, "wrong peer")
    through = view["through"]
    priority = "Either" if preferred == retiring and through >= cutoff else preferred
    require(view["priority"] == priority and through - model_clients.WINDOW >= first["at"] + model_refusal.DELAY,
            "wrong reservation or early wake")

    _, (_, number), (_, store, (_, event, step), past) = wait
    key = [step, view["start"]]
    endpoint = [first["key"], first["writer"], first["at"]]
    require(encode(budget) == encode([event, 2, first["cap"], key, [1, endpoint, endpoint]]),
            "debit disagrees with the peer or the refusal")
    require(set(key).isdisjoint([*first["key"], first["writer"], *previous]), "reused claim writer")
    original = ["Context", store, ["Question", event, first["key"][0]], past]
    require(number == first["number"] + 1 and base == first["base"]
            and encode(model_flat.restore(original)) == encode(first["context"]), "changed question or repair")

    expected = model_encoding_worker.reconstruct(run, view["wait"], fields[:3], recipe)
    provider = None
    if records and records[1:]:
        rows = records[1:]
        if query_start_worker.matches_exchange(rows, expected, model_transcript_worker.response(view["start"])):
            provider = 200
        elif query_start_worker.matches_bytes(rows, expected, bytes.fromhex(model_outage.REFUSED[2]), status=402):
            provider = 402
        else:
            raise ValueError("unmatched peer exchange")
    second = dict(key=key, event=event, client=plan.peer, spent=budget[1], cap=budget[2], prior=budget[4],
                  status="Unreported", number=number, repair=store[1], recipe=recipe,
                  request_body=expected["payload"].hex(), provider=provider)
    return [first, second]


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(Unreported("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
