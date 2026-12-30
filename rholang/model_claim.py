"""One runner observation of a racing Start, even across Note. No dispatch."""
import json
from pathlib import Path
import sys

from . import (activation_race, check_replies, last_batch, model_allowance, model_claim_worker, model_clients,
               model_counted, model_debits_worker, model_flat, model_outage, pending_query)
from .probe import require


class Claims(model_flat.Flat):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("REFUSAL", json.dumps(model_outage.REFUSED))
        route = last_batch.reader_route(
            run, "ModelClaim", '["ModelClaim", target]',
            "@facts, @store, @job, @decisions <<- cell & @index <<- archive",
            "readClaim!(facts, store, job, decisions, index, target, height, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            ("confirmModel, readAttempt,", "confirmModel, readClaim, linkClaim, readAttempt,"),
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
    match job, debit:
        case (["ModelJob", ["Question", event, ask] as question, _, _, [_, start, _], _],
              [source, spent, _, grant, _]) if ask == step or (spent == 2 and head and head[0] == step):
            if source != event or grant != [ask, start]:
                return []
            result = pending_query.read([facts, store, question, decisions])
            if len(result) != 2:
                return []
            current = ["Unreported", height, count, head, debit, [job[2:], *result]]
            return link(index, slots, count, head, debit, *result, current)
    if head and head[0] == step:
        found = model_allowance.lookup(index, slots, [])
        if not found:
            return []
        previous, (_, record, _, (_, saved)) = found
        match record:
            case ["ModelNote", _, base, context, offer, _, _]:
                wait = ["AwaitAnswer", offer[4], context]
            case ["ModelReport", [_, base, wait], _, _]:
                pass
            case _:
                return []
        return link(index, slots, count - 1, previous, saved, base, wait, ["Recorded", height, count, *found])
    return []


def link(index, slots, position, key, debit, base, wait, current):
    """A second unit requires the actual first refusal for this same input and repair."""
    event, spent, cap, (ask, _), summary = debit
    if spent == 1 and cap == 2 and not summary:
        return current
    found = model_allowance.lookup(index, slots, [position, *key])
    match found:
        case [previous, [step, ["ModelReport", [fields, origin, ["AwaitAnswer", prior,
                         ["Context", store, ["Question", source, old], past]]], writer, at], [], [body, budget]]]:
            endpoint = [key, writer, at]
            if (spent == cap == 2 and summary == [1, endpoint, endpoint] and event == source and old == step
                    and key == [step, fields[2][1]] and budget == [event, 1, 2, key, []]
                    and body == model_outage.REFUSED and origin == base
                    and wait == ["AwaitAnswer", ["Next", prior], ["Context", store, ["Question", event, ask], past]]):
                return ["Linked", current, [previous, step, fields, prior, writer, at, body, budget]]
    return []


def recover_finalized(result, run, uri, read, step):
    """At the read deadline, check the signed lookup as well as its reply.

    Either Step can return identical Linked data. Only the term identifies
    which Step the runner requested. No receipt is different from [read, []].
    """
    require(isinstance(step, str) and step, "missing claim Step")
    require(isinstance(read, str) and read and isinstance(result, dict)
            and result.get("deploy") == read and isinstance(result.get("views"), dict),
            "missing or unrelated claim observation")
    term = model_counted.command_term(run, uri, ["ModelClaim", step])
    receipt = activation_race.agreed(
        result, model_clients.KEYS["runner"], term, run,
        missing_hint="Check the cell, archive, required private Notes and completeness of receipt reads.")
    return recover(receipt, run, read, step)


def recover(receipt, run, read, step):
    """Given a verified ModelClaim for the Step, recover evidence without either client's journal."""
    match receipt:
        case {"details": [ref, observation]}:
            require(ref == read and receipt == dict(run=run, kind="ModelClaim", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong claim read")
        case _:
            raise ValueError("missing claim read")
    linked = None
    if isinstance(observation, list) and observation[:1] == ["Linked"]:
        require(len(observation) == 3 and isinstance(observation[2], list), "missing refusal link")
        _, observation, linked = observation
    match observation:
        case ["Recorded", height, count, previous, entry]:
            history = dict(receipt, kind="ModelHistory", details=[read, [height, [], count, previous, entry]])
            proof = model_flat.recover(receipt=history, run=run, read=read, target=[])
            position = count - 1
            # Use the original flat Context. The history proof has already
            # expanded Past for the request serializer.
            record = entry[1]
            base = proof["base"]
            context = record[3] if record[0] == "ModelNote" else record[1][2][2]
        case ["Unreported", height, count, previous, debit,
              [[_, through, [holder, _, started], _], base, ["AwaitAnswer", ["Number", n], ["Context", store,
               ["Question", event, _], _] as context]] as current]:
            attempt = dict(receipt, kind="QueryAttempt", details=[read, height, current])
            payload = model_counted.original(model_flat.original(
                dict(receipt=attempt, run=run, read=read, client=holder)))
            proof = model_claim_worker.recover(**payload)
            require(type(count) is int and count >= 0, "invalid archive size")
            model_debits_worker.check_debit(debit, read, store[1], limit=2, position=count + 1,
                                            key=proof["key"], source=event, previous=previous, through=through)
            proof.update(status="Unreported", started=started, event=event, repair=store[1], number=n,
                         spent=debit[1], cap=debit[2], prior=debit[4])
            position = count
        case _:
            raise ValueError("no claim established")
    if proof["spent"] == 2:
        # Reconstruct only the shared fields that linkClaim compared in the same peek.
        match linked:
            case [older, old, fields, number, writer, at, body, budget]:
                original = ["Context", context[1], ["Question", proof["event"], old], context[3]]
                report = ["ModelReport", [fields, base, ["AwaitAnswer", number, original]], writer, at]
            case _:
                raise ValueError("missing first refusal")
        target = [position, *previous]
        view = [height, target, count, older, [old, report, [], [body, budget]]]
        history = dict(receipt, kind="ModelHistory", details=[read, view])
        first = model_flat.recover(receipt=history, run=run, read=read, target=target)
        require(first["spent"] == 1 and first["status"] == "Refused" and first["number"] + 1 == proof["number"]
                and proof["prior"][1] == [first["key"], first["writer"], first["at"]]
                and set(older).isdisjoint(proof["key"]), "inconsistent first refusal")
        if step == old and proof["status"] == "Unreported":
            return dict(first, successor=proof)
    else:
        require(linked is None, "unexpected refusal link")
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
        payload = json.load(sys.stdin)
        reader = recover_finalized if "result" in payload else recover
        print(json.dumps(reader(**payload)))
