"""Follow one verified history link without a client journal, provider log or grant."""
import json
import sys

from . import model_body_worker
from .probe import require


def indexed_receipt(result, run, uri, read, target):
    """Check the indexed lookup at the host's read deadline.

    The two peeks hold no cell. Absence alone cannot tell a missing
    private record from a missing index or incomplete receipt reads.
    """
    from . import activation_race, gslt, model_clients

    require(isinstance(result, dict) and result.get("deploy") == read
            and isinstance(result.get("views"), dict), "missing or unrelated history observation")
    term = gslt.Call(["ModelHistory", target]).term(run, uri)
    receipt = activation_race.agreed(
        result, model_clients.KEYS["runner"], term, run,
        missing_hint="The index may name a missing private Note. Check the index and receipt reads.")
    require(receipt.get("kind") == "ModelHistory" and receipt.get("effect") == ["Quiet"]
            and receipt.get("details", [])[:1] == [read], "wrong history read")
    return receipt


def unpack(receipt, run, read, target):
    match receipt:
        case {"details": [ref, [height, lookup, previous, [step, note, delivery, report]]]}:
            require(ref == read and lookup == target and receipt == dict(
                run=run, kind="ModelHistory", effect=["Quiet"], details=receipt["details"]),
                "wrong history read")
        case _:
            raise ValueError("missing history entry")

    transcript = dict(receipt, kind="ModelTranscript", details=[read, [height, note, delivery, report]])
    return transcript, step, previous


def link(proof, read, target, step, previous):
    """Return only historical evidence, omitting the live offer."""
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
                client=proof["assignment"][2][0], delivery=proof["delivery"], value=value,
                prediction=proof["prediction"], request_body=proof["request_body"],
                client_response=proof["client_response"], provider=proof["provider"])


def recover(receipt, run, read, target):
    transcript, step, previous = unpack(receipt, run, read, target)
    proof = model_body_worker.recover(transcript, run, read, step, [])
    return link(proof, read, target, step, previous)


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
