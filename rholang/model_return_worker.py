"""Offline relay decision from a verified runner read, deploy and publication evidence.

The fixture represents the verified deploy as canonical JSON text. There is no
signing, signature verification, provider access or submission in this worker.
"""
import json
import sys

from experiments.gslt.task_changes import encode
from . import activation_race, gslt, model_clients_worker, model_transcript_worker, pending_query_worker
from .probe import require


def observed_status(submission, writer):
    """A pending or expired deploy has no usable carrier block or receipt."""
    match submission:
        case {"views": {"observer": {"state": state}}} if state in ("DEPLOY_STATE_PENDING", "DEPLOY_STATE_EXPIRED"):
            status = dict(deploy=writer, state=state)
            require(submission == dict(deploy=writer, views=dict.fromkeys(activation_race.READERS, status)),
                    "inconsistent return verdicts")
            return status
        case _:
            raise ValueError("missing or unsupported return verdict")


def recover(receipt, run, read, step, start, uri, records, prepared=None, submission=None):
    """Return only the existing deploy text, and only for its still-pending winner."""
    match receipt:
        case {"details": [ref, record]}:
            require(ref == read and receipt == dict(run=run, kind="ModelReturn", effect=["Quiet"],
                                                    details=[read, record]), "wrong return read")
        case _:
            raise ValueError("missing return read")
    writers = [start]
    match record:
        case []:
            return {"status": "Missing"}
        case ["Applied", observed, note, delivery]:
            history = dict(receipt, kind="ModelTranscript", details=[read, [observed, note, delivery]])
            proof = model_transcript_worker.verify(history, run, read, step, records)
            require(proof["start"] == start, "different applied Start")
            decision = {"status": "Applied", "writer": proof["offer"][6]}
            if submission is None:
                return decision
            # Compare the original submission with the question as it stood
            # at Note, even after delivery, rollback or a change of jobs.
            assignment, base = note[1:3]
            if delivery:
                writers.append(delivery[1])
            wait = ["AwaitAnswer", proof["offer"][4], proof["context"]]
        case ["Pending", height, [[priority, through, claim] as assignment, base, wait]]:
            winner = model_clients_worker.check_assignment(priority, through, claim, height)
            require(winner and winner == start, "different pending Start")
            decision = {"status": "Pending"}
        case _:
            raise ValueError("invalid return record")

    if prepared is not None:
        require(isinstance(prepared, str), "expected the original deploy")
        match json.loads(prepared):
            case {"deploy": writer}:
                writers.append(writer)
            case _:
                raise ValueError("missing prepared return")
    pending_query_worker.package(base, wait, run, read, *writers)
    _, number, (_, store, (_, event, ask), _) = wait
    require(step == ask, "different pending Step")
    if prepared is None:
        require(submission is None, "verdict without a prepared return")
        return decision

    expected = gslt.Call(["AnswerModel", number, event, ask, store[1], start, ["Wants", "open_tasks"]])
    original = dict(signer=assignment[2][0], deploy=writer, term=expected.term(run, uri))
    require(prepared == encode(original).decode(), "different prepared return")

    # 'ready' is independent, positive fixture evidence for the first
    # forwarding. Neither a lost verdict nor an open job can supply it.
    if submission == {"ready": writer}:
        if decision["status"] == "Pending" and model_transcript_worker.matches(
                records, run, wait, start, assignment=assignment):
            decision["relay"] = prepared
    elif submission is not None:
        status = observed_status(submission, writer)
        require(status["state"] != "DEPLOY_STATE_EXPIRED" or decision.get("writer") != writer,
                "expired deploy cannot be the applied writer")
        decision["submission"] = status
    return decision


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
