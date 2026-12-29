"""Recover a linked pair from one verified runner read. Neither attempt can be dispatched."""
import json
import sys

from . import (activation_race, gslt, model_clients, model_clients_worker,
               model_resolution_worker, pending_query_worker)
from .probe import require


def check_submissions(run, uri, original, following, inclusions, pair_inclusions):
    """Keep the ordered successor check separate from a whole pair indexed by deploy ID."""
    if pair_inclusions is not None:
        expected = original + following
        require(inclusions is None and isinstance(pair_inclusions, dict)
                and set(pair_inclusions) == {writer for writer, _, _ in expected},
                "expected exactly the pair's inclusions")
        inclusions = [pair_inclusions[writer] for writer, _, _ in expected]
    elif uri is None and inclusions is None:
        return []
    else:
        expected = following
    require(isinstance(uri, str) and isinstance(inclusions, list) and len(inclusions) == len(expected),
            "incomplete inclusions")
    checked = []
    for (writer, role, signal), observed in zip(expected, inclusions, strict=True):
        require(isinstance(observed, dict) and observed.get("deploy") == writer
                and isinstance(observed.get("views"), dict), f"wrong inclusion for {writer}")
        term = gslt.Call(signal).term(run, uri)
        activation_race.check_inclusion(observed, model_clients.KEYS[role], term)
        checked.append(writer)
    return checked


def recover(receipt, run, read, step, start, owner, records, *, uri=None, inclusions=None, pair_inclusions=None):
    match receipt:
        case {"details": [ref, [height, [[_, base, wait] as attempt, decision, late,
                                         [client, winner, at, command] as successor, result]]]}:
            require(ref == read and receipt == dict(run=run, kind="ModelPair", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong pair read")
        case _:
            raise ValueError("missing pair")

    # Only the original attempt has a provider exchange. Reuse the complete
    # NoReply, owner, late signer and optional independent receipt checks.
    old = [height, attempt, ["Superseded", decision, late]]
    prior = dict(receipt, kind="ModelResolution", details=[read, old])
    proof = model_resolution_worker.recover(prior, run, read, step, start, records)
    priority, through, (first, _, _) = proof["assignment"]
    model_clients_worker.check_assignment(priority, through, successor[:3], height)
    report = proof["report"][0]
    _, number, (_, store, (_, event, _), _) = wait
    refs = [number, event, step, store[1]]
    require(proof["writer"] == owner and decision[1] <= at and
            command == ["StartSuccessor", *refs, start, report, owner],
            "wrong successor")
    # Reconstruct the first two commands from the frozen question. The
    # decision and any late command were preserved and checked above.
    original = [(start, first, ["StartModel", *refs]),
                (report, first, ["ReportModel", *refs, start, proof["report"][2]]),
                (owner, "owner", decision[2])]
    if late:
        original.append((late[0], first, late[3]))
    following = [(winner, client, command)]
    note, offer, application, second_report, delayed = None, [], [], [], []
    match result:
        case []:
            status = "Pending"
        case [writer, reported, actor, ["ReportSuccessor", _, _, _] as signal, *returns]:
            require(type(reported) is int and at <= reported <= height and actor == client
                    and signal == ["ReportSuccessor", command, winner, ["NoReply"]],
                    "wrong successor report")
            following.append((writer, client, signal))
            status, second_report = "NoReply", result[:4]
            match returns:
                case []:
                    pass
                case [[answer, arrived, who, reply] as delayed]:
                    require(type(arrived) is int and reported <= arrived <= height and who == client
                            and reply == ["AnswerSuccessor", command, winner, ["Wants", "open_tasks"]],
                            "wrong late successor answer")
                    following.append((answer, client, reply))
                case _:
                    raise ValueError("invalid late successor evidence")
        case [note, noted, actor, signal, offer, prediction]:
            require(type(noted) is int and at <= noted <= height and actor == client
                    and signal == ["AnswerSuccessor", command, winner, ["Wants", "open_tasks"]],
                    "wrong successor answer")
            following.append((note, client, signal))
            model_resolution_worker.check_offer(wait, note, offer, prediction)
            status, application = "Applied", result
        case _:
            raise ValueError("invalid successor result")
    pending_query_worker.package(base, wait, run, read, *(writer for writer, _, _ in original + following))
    # A pair can be internally consistent even if both copies of a signer
    # were changed. Optional independent block observations check attribution
    # only. The verified ModelPair remains necessary to identify the effect.
    checked = check_submissions(run, uri, original, following, inclusions, pair_inclusions)
    return dict(original=proof, decision=decision, successor=successor, status=status,
                application=application, report=second_report, late=delayed, note=note, offer=offer,
                checked_inclusions=checked, command=[])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
