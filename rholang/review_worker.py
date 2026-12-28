"""Read the current MM2 comparison and owner choice. No signing, submission or service access."""
import json
import sys

if not __package__:
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rholang import delivery, evidence, learn, trial_worker
from rholang.probe import require


def check_ids(ids):
    require(all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids),
            "missing or repeated review ID")


def recover(receipt, read, run):
    """Given one verified Review, distinguish unfinished trials, a report and an approval."""
    require(isinstance(receipt, dict), "missing review observation")
    details = receipt.get("details")
    require(receipt == dict(run=run, kind="Review", effect=["Quiet"], details=details)
            and isinstance(read, str) and read and isinstance(details, list)
            and len(details) == 3 and details[0] == read, "wrong review observation")
    _, book, proof = details
    if book == []:
        require(proof == [], "proof without a review")
        return ["Idle"]
    match book:
        case [[["State", ["Turn", ["Rest"]], ["At", _], ["Past", _], ["Ready"]],
               list() as active, [ticket, goal, delta]] as snapshot,
              dict() as slots, [epoch, last, _, dict() as debits]]:
            pass
        case _:
            raise ValueError("malformed review book")
    require(len(active) < len(learn.TARGETS)
            and goal == learn.TARGETS[len(active)] and learn.legal(delta, goal), "wrong review snapshot")
    ids = [read, ticket]
    if epoch != ticket:
        ids.append(epoch)
    if active:
        parent, name, base, mode = active[0]
        require(name == "Open" and mode in ("Augment", "Replace") and learn.legal(base, name)
                and learn.example(base, name)[0] == "Passed", "wrong review parent")
        ids.append(parent)
    require(learn.example(learn.program(active) + delta, goal)[0] == "Passed", "invalid review program")
    check_ids(ids)
    action = trial_worker.book_action(book, read, funded=True, tracked=True, grouped=True)
    require(action[0] != "Unverified", "unverified trial evidence")
    if proof == []:
        # Even Ready needs a fresh comparison. Never issue a trial or a grant from this read.
        return ["Unreported", ticket, epoch, action[0]]

    require(action == ["Ready", ticket], "incomplete or disputed trial evidence")
    require(isinstance(proof, list) and len(proof) == 3, "invalid review proof")
    report, body, approval = proof
    require(evidence.matches(snapshot, body), "comparison differs from review")
    for mode, (_, result) in slots.items():
        require(result[0] == body[4] and (goal == "Open" or result[2] == delivery.expected(snapshot, mode)),
                "trial differs from comparison or scripts")
    # A grant can still be the latest allowance writer. Do not mistake it,
    # the Samples grant or any slot writer for the report or decision.
    writers = {last, *(slot[0] for slot in slots.values()), *debits.get("Samples", [])}
    ids.extend(writers)
    ids.append(report)
    if approval == []:
        result = ["AwaitOwner", ticket, epoch, report, body[2]]
    else:
        require(isinstance(approval, list) and len(approval) == 2 and approval[1] in ("Augment", "Replace"),
                "invalid approved mode")
        decision, mode = approval
        ids.append(decision)
        result = ["CheckLedger", ticket, epoch, report, decision, mode]
    check_ids(ids)
    return result


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
