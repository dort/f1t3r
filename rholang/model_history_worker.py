"""Follow one verified history link without a client journal, provider log or grant."""
import json
import sys

from . import model_body_worker
from .probe import require


def recover(receipt, run, read, target):
    match receipt:
        case {"details": [ref, [height, lookup, previous, [step, note, delivery, report]]]}:
            require(ref == read and lookup == target and receipt == dict(
                run=run, kind="ModelHistory", effect=["Quiet"], details=receipt["details"]),
                "wrong history read")
        case _:
            raise ValueError("missing history entry")

    # Validate the original assignment, context, both programs and the body
    # before returning any bytes. Do not expose a live offer to a caller.
    transcript = dict(receipt, kind="ModelTranscript", details=[read, [height, note, delivery, report]])
    proof = model_body_worker.recover(transcript, run, read, step, [])
    start = proof["start"]
    require(target in ([], [step, start]), "different Step or Start")
    _, _, _, _, _, repair, writer, value = proof["offer"]
    if previous != []:
        match previous:
            case [str(old_step), str(old_start)] if old_step and old_start:
                ids = [read, step, start, writer, repair, old_step, old_start]
                require(len(set(ids)) == len(ids), "repeated history writer")
            case _:
                raise ValueError("invalid history link")
    return dict(key=[step, start], previous=previous, note=writer, repair=repair,
                client=proof["assignment"][2][0], delivery=delivery, value=value,
                prediction=proof["prediction"], request_body=proof["request_body"],
                client_response=proof["client_response"], provider=proof["provider"])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
