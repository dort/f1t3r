"""One runner observation of a racing Start, even across Note. No dispatch."""
import json
from pathlib import Path
import sys

from . import (activation_race, check_replies, last_batch, model_allowance, model_claim_worker, model_clients,
               model_counted, model_debits_worker, model_flat, pending_query)
from .probe import require


class Claims(model_flat.Flat):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        route = last_batch.reader_route(
            run, "ModelClaim", '["ModelClaim", target]',
            "@facts, @store, @job, @decisions <<- cell & @index <<- archive",
            "readClaim!(facts, store, job, decisions, index, target, height, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            ("confirmModel, readAttempt,", "confirmModel, readClaim, readAttempt,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (history, route + history),
        ):
            require(source.count(old) == 1, f"unexpected claim route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        match signal:
            case ["ModelClaim", step]:
                if actor != "runner":
                    return "Ignored", state, ["Quiet"], []
                return "ModelClaim", state, ["Quiet"], [deploy, snapshot(state, step, height)]
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def snapshot(state, step, height):
    """Reference table over the linked GSLT state. Only the head is directly addressable here."""
    facts, store, job, decisions, index, slots = state
    count, head, _, debit = index
    if head and head[0] == step:
        found = model_allowance.lookup(index, slots, [])
        return ["Recorded", height, count, *found] if found else []
    match job, debit:
        case (["ModelJob", ["Question", event, ask] as question, _, _, [_, start, _], _],
              [source, _, _, grant, _]) if ask == step and source == event and grant == [step, start]:
            result = pending_query.read([facts, store, question, decisions])
            if len(result) == 2:
                return ["Unreported", height, count, head, debit, [job[2:], *result]]
    return []


def recover(receipt, run, read, step):
    """Given a verified ModelClaim for the Step, recover evidence without either client's journal."""
    match receipt:
        case {"details": [ref, observation]}:
            require(ref == read and receipt == dict(run=run, kind="ModelClaim", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong claim read")
        case _:
            raise ValueError("missing claim read")
    match observation:
        case ["Recorded", height, count, previous, entry]:
            history = dict(receipt, kind="ModelHistory", details=[read, [height, [], count, previous, entry]])
            proof = model_flat.recover(receipt=history, run=run, read=read, target=[])
        case ["Unreported", height, count, previous, debit,
              [[_, through, [holder, _, started], _], _, ["AwaitAnswer", ["Number", n], ["Context", store,
               ["Question", event, _], _]]] as current]:
            attempt = dict(receipt, kind="QueryAttempt", details=[read, height, current])
            payload = model_counted.original(model_flat.original(
                dict(receipt=attempt, run=run, read=read, client=holder)))
            proof = model_claim_worker.recover(**payload)
            require(type(count) is int and count >= 0, "invalid archive size")
            model_debits_worker.check_debit(debit, read, store[1], limit=2, position=count + 1,
                                            key=proof["key"], source=event, previous=previous, through=through)
            proof.update(status="Unreported", started=started, event=event, repair=store[1], number=n,
                         spent=debit[1], cap=debit[2], prior=debit[4])
        case _:
            raise ValueError("no claim established")
    require(proof["key"][0] == step, "wrong Step")
    return proof


def verify_start(payload, uri, inclusion):
    """Optional corroboration from the winning block. Neither Start receipt is required."""
    proof = recover(**payload)
    step, start = proof["key"]
    require(isinstance(inclusion, dict) and inclusion.get("deploy") == start
            and isinstance(inclusion.get("views"), dict), "missing winning block")
    command = ["StartModel", ["Number", proof["number"]], proof["event"], step,
               [proof["repair"], proof["recipe"]]]
    term = model_counted.command_term(payload["run"], uri, command)
    activation_race.check_inclusion(inclusion, model_clients.KEYS[proof["client"]], term)
    return proof


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(Claims("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
