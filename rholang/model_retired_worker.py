"""Check a retired grant against a verified read and the installed boundary."""
import json
import sys

from . import model_outage_worker, pending_query_worker
from .model_retirement import Retirement
from .probe import require


def recover(receipt, run, read, step, start, records, client, cutoff, *, by_start=False):
    Retirement(client, cutoff)
    require(type(by_start) is bool, "invalid closure selection")
    match receipt:
        case {"details": [ref, height, [[priority, through, claim, ["Retired", boundary, decision, late]],
                                        base, wait]]}:
            require(type(boundary) is int and boundary == cutoff, "wrong cutoff")
        case _:
            raise ValueError("missing retirement")
    reports = []
    if by_start:
        match decision:
            case [_, _, _, []]:
                pass
            case [_, at, _, [_, lost, ["NoReply"]] as report]:
                require(type(at) is int and type(lost) is int and lost <= at, "report after closure")
                reports.append(report)
            case _:
                raise ValueError("missing closure observation")
    prior = dict(receipt, details=[ref, height, [[priority, through, claim, *reports], base, wait]])
    view = model_outage_worker.recover(prior, run, read, step, start, records)
    require(claim[0] == client and claim[2] < cutoff <= height, "wrong holder or height")
    _, n, (_, store, (_, event, _), _) = wait
    refs = [n, event, step, store[1], start]
    writers = [start, *view["report"][:1]]
    expected = (["CloseRetired", *refs, client] if by_start else
                ["SupersedeModel", *refs, ["Retired", client], "owner"])
    match decision, late:
        case [], []:
            pass
        case [writer, at, command, *extra], _:
            require(type(at) is int and cutoff <= at <= height and command == expected
                    and len(extra) == int(by_start), "wrong closure")
            writers.append(writer)
            if late != []:
                match late:
                    case [answer, when, signer, signal]:
                        require(type(when) is int and at <= when <= height and signer == client
                                and signal == ["AnswerModel", *refs, ["Wants", "open_tasks"]]
                                and view["provider"] != 402, "wrong late answer")
                        writers.append(answer)
                    case _:
                        raise ValueError("invalid late evidence")
        case _:
            raise ValueError("missing closure")
    pending_query_worker.package(base, wait, run, read, *writers)
    return dict(view, retirement=cutoff, decision=decision, late=late)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
