"""Offline relay decision. The runner read and original deploy are preverified inputs.

The fixture represents the verified deploy as canonical JSON text. There is no
signing, signature verification, provider access or submission in this worker.
"""
import json
import sys

from experiments.gslt.task_changes import encode
from . import gslt, model_clients_worker, model_transcript_worker, pending_query_worker
from .probe import require


def recover(receipt, run, read, step, start, uri, records, prepared=None):
    """Return only the existing deploy text, and only for its still-pending winner."""
    match receipt:
        case {"details": [ref, record]}:
            require(ref == read and receipt == dict(run=run, kind="ModelReturn", effect=["Quiet"],
                                                    details=[read, record]), "wrong return read")
        case _:
            raise ValueError("missing return read")
    match record:
        case []:
            return {"status": "Missing"}
        case ["Applied", observed, note, delivery]:
            history = dict(receipt, kind="ModelTranscript", details=[read, [observed, note, delivery]])
            proof = model_transcript_worker.verify(history, run, read, step, records)
            require(proof["start"] == start, "different applied Start")
            return {"status": "Applied", "writer": proof["offer"][6]}
        case ["Pending", height, [[priority, through, claim] as assignment, base, wait]]:
            winner = model_clients_worker.check_assignment(priority, through, claim, height)
            require(winner and winner == start, "different pending Start")
        case _:
            raise ValueError("invalid return record")

    writers = [start]
    if prepared is not None:
        require(isinstance(prepared, str), "expected the original deploy")
        match json.loads(prepared):
            case {"signer": signer, "deploy": writer, "term": term}:
                require(signer == claim[0] and prepared == encode(
                    dict(signer=signer, deploy=writer, term=term)).decode(), "different prepared return")
                writers.append(writer)
            case _:
                raise ValueError("missing prepared return")
    # Check the live package and distinct writers even if no copy survived.
    pending_query_worker.package(base, wait, run, read, *writers)
    _, number, (_, store, (_, event, ask), _) = wait
    require(step == ask, "different pending Step")
    if prepared is None or not model_transcript_worker.matches(records, run, wait, start, assignment=assignment):
        return {"status": "Pending"}

    expected = gslt.Call(["AnswerModel", number, event, ask, store[1], start, ["Wants", "open_tasks"]])
    require(term == expected.term(run, uri), "different prepared return")
    return {"status": "Pending", "relay": prepared}


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
