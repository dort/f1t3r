"""Check an existing fixture return for first publication. No signing or dispatch."""
import json
import sys

from experiments.gslt.task_changes import encode
from . import model_counted, model_fresh_claim, model_return_worker
from .probe import require


def recover(snapshot, prepared=None, submission=None):
    """The verified copy and the observation of readiness come from outside the controller."""
    if prepared is None:
        require(submission is None, "publication evidence without a copy")
        return model_fresh_claim.recover(**snapshot)
    require(isinstance(prepared, str), "missing original deploy text")
    match json.loads(prepared):
        case {"deploy": str(writer)} if writer:
            pass
        case _:
            raise ValueError("missing saved writer")
    proof, refs, reports = model_fresh_claim.check_live(**snapshot, reserved=[writer])
    prefix = ["AnswerModel", *refs, proof["key"][1], ["Wants", "open_tasks"]]
    terms = (model_counted.command_term(snapshot["run"], snapshot["uri"], [*prefix, body]) for body in reports)
    require(any(prepared == encode(dict(signer=proof["client"], deploy=writer, term=term)).decode()
                for term in terms), "different saved return")
    if submission == {"ready": writer}:
        if proof["provider"] != "Unknown":
            proof["relay"] = prepared
    elif submission is not None:
        proof["submission"] = model_return_worker.observed_status(submission, writer)
    return proof


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
