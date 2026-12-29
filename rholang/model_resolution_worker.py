"""Attribute one verified runner read. No signer, submission or provider access."""
import json
import sys

from . import model_outage_worker, pending_query_worker, task_tool
from .probe import require


def check_offer(wait, writer, offer, prediction):
    _, number, (_, store, (_, event, step), _) = wait
    # Re-evaluate the bound programs even when the independent log
    # is gone. The read alone cannot attest a provider acceptance.
    revised = task_tool.select(store[2][4][3], store[4])
    if store[2][3] == "Augment":
        value, expected = task_tool.select(store[3][4][3], store[4]), revised
    else:
        value, expected = revised, []
    require(offer == ["send.0", "fixture", event, step, number, store[1], writer, value]
            and prediction == expected, "wrong Note")


def recover(receipt, run, read, step, start, records):
    match receipt:
        case {"details": [ref, [height, [_, base, wait] as attempt, outcome]]}:
            require(ref == read and receipt == dict(run=run, kind="ModelResolution", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong resolution read")
        case _:
            raise ValueError("missing resolution")
    # Independently check the original claim, report and optional fake log.
    prior = dict(receipt, kind="QueryAttempt", details=[read, height, attempt])
    view = model_outage_worker.recover(prior, run, read, step, start, records)
    require(view["status"] == "NoReply", "missing NoReply")
    _, number, (_, store, (_, event, _), _) = wait
    client = view["assignment"][2][0]
    report, at, _ = view["report"]
    refs = [number, event, step, store[1], start]
    writers = [start, report]

    def record(writer, when):
        nonlocal at
        require(type(when) is int and at <= when <= height, "invalid resolution height")
        at = when
        writers.append(writer)

    writer, late, offer, delivery = None, [], [], []
    match outcome:
        case ["Held"]:
            pass
        case ["Superseded", [writer, closed, command], late]:
            record(writer, closed)
            require(command == ["SupersedeModel", *refs, report, "owner"], "wrong owner decision")
            match late:
                case []:
                    pass
                case [answer, arrived, actor, signal]:
                    # This slot records the client's command. Only an independent
                    # provider record can establish that the handler answered.
                    record(answer, arrived)
                    require(actor == client and signal == ["AnswerModel", *refs, ["Wants", "open_tasks"]],
                            "wrong late answer")
                case _:
                    raise ValueError("invalid late evidence")
        case ["Applied", ["send.0", "fixture", _, _, _, _, writer, _] as offer, prediction, noted, delivery]:
            record(writer, noted)
            match delivery:
                case []:
                    pass
                case ["helper", helper, claimed]:
                    record(helper, claimed)
                case _:
                    raise ValueError("invalid delivery")
            check_offer(wait, writer, offer, prediction)
        case _:
            raise ValueError("invalid resolution")
    pending_query_worker.package(base, wait, run, read, *writers)
    require(not (late or offer) or view["provider"] != 402, "conflicting provider response")
    return dict(view, status=outcome[0], writer=writer, late=late, offer=offer, delivery=delivery)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
