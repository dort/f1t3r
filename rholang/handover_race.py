"""Unsigned six-role schedule. Compare the transfer itself with B's later read."""
from copy import deepcopy

from . import gslt, handover
from .activation_race import OPEN
from .probe import require
from .protocol import check_receipt


def quiet(run, kind, details):
    return dict(run=run, kind=kind, details=details, effect=["Quiet"])


def paired_returns(run, before, trial, move):
    """Possible receipts for A's last request and the owner's transfer, in queue order."""
    require(all(isinstance(ref, str) and ref for ref in (trial, move)) and trial != move,
            "missing or repeated handover ID")
    ticket = before[0][2][0]
    transferred = deepcopy(before)
    allowance = transferred[2]
    allowance[4] = ["B", move]

    def assigned():
        return quiet(run, "Assigned", [move, deepcopy(transferred)])

    refused = quiet(run, "Ignored", [])
    result = [["Ids", []], ["Quiet"]]
    complete = quiet(run, "Complete", [ticket, "Replace", trial, ["Matched", ticket], result])
    cases = {"Unspent": (refused, assigned())}
    allowance[1:3] = [trial, []]
    allowance[3]["Replace"] = trial
    # Keep this case distinguishable. Its reachability on a node is open.
    cases["Admitted"] = (complete, assigned())
    transferred[1]["Replace"] = [trial, result]
    cases["Stored"] = (complete, assigned())
    return cases


def check_stopped_pair(run, prefix, results, queues):
    """A surviving receipt must fit the book. It cannot replace a missing verdict."""
    prior, = prefix[-1]["raw"]["views"]["observer"]["receipts"]
    require(prior["kind"] == "Assignment", "missing pre-transfer read")
    choices = paired_returns(run, prior["details"][1], *(r["deploy"] for r in results))
    for index, item in enumerate(queues):
        if "receipt_kind" not in item:
            continue
        actual, = results[index]["views"]["observer"]["receipts"]
        expired = queues[1 - index]["state"] == "DEPLOY_STATE_EXPIRED"
        # Expired A cannot have spent. Expired transfer cannot have displaced A.
        possible = choices
        if expired:
            possible = ("Stored",) if index == 0 else ("Unspent",)
        require(any(actual == choices[key][index] for key in possible),
                "inconsistent surviving handover receipt")


def exercise(run, batch):
    """After installation, use the empty initial history and a known passing Open program."""
    def issue(actor, signal):
        pair, = batch([(actor, signal)])
        return pair

    reply, ticket = issue("agent", ["Propose", "genesis", "Open", OPEN])
    snapshot = [gslt.initial(), [], [ticket, "Open", OPEN]]
    check_receipt(reply, dict(quiet(run, "Reviewed", ["Passed", "Act", "Augment", "Replace"]), state=snapshot))
    slots, debits = {}, {}
    allowance = [ticket, ticket, [], debits, [[], ticket]]
    book = [snapshot, slots, allowance]

    def move(actor):
        reply, writer = issue("owner", ["Assign", ticket, allowance[4][1], actor])
        allowance[4] = [actor, writer]
        check_receipt(reply, quiet(run, "Assigned", [writer, book]))
        return writer

    def fund(count):
        base, units = allowance[1], ["Unit"] * count
        reply, writer = issue("owner", ["Fund", ticket, base, units])
        check_receipt(reply, quiet(run, "Funded", [ticket, base, writer, units]))
        allowance[1:3] = [writer, units]

    def read(actor, expected):
        reply, writer = issue(actor, ["Assignment", ticket])
        check_receipt(reply, quiet(run, "Assignment", [writer, expected]))
        return handover.resume(reply, writer, run, ticket, actor)

    first = move("A")
    fund(2)
    for mode in ("Keep", "Augment"):
        reply, writer = issue("A", ["Trial", ticket, mode, allowance[1], first])
        result = [["Ids", []], ["RunTool", ["Zero"], "Open"]]
        check_receipt(reply, quiet(run, "Stored", [ticket, mode, writer, ["Matched", ticket], result]))
        slots[mode], debits[mode] = [writer, result], writer
        allowance[1:3] = [writer, allowance[2][1:]]
    fund(1)
    old = read("A", book)
    require(old == ["Trial", ticket, "Replace", allowance[1], first], "wrong last trial")
    move("B")
    current = move("A")
    # Refuse the old assignment even though its signer and balance are current.
    for actor in ("A", "B", "runner", "helper"):
        reply, _ = issue(actor, old if actor == "A" else [*old[:-1], current])
        check_receipt(reply, quiet(run, "Ignored", []))
    command = read("A", book)
    require(command == [*old[:-1], current], "unexpected change across assignments")
    (outcome, trial), (transfer, owner) = batch([("A", command), ("owner", ["Assign", ticket, current, "B"])])
    cases = paired_returns(run, book, trial, owner)
    matches = [name for name, pair in cases.items() if pair == (outcome, transfer)]
    require(len(matches) == 1, "inconsistent transfer and trial")
    status, = matches
    after = cases["Stored"][1]["details"][1]
    if status == "Unspent":
        next_trial = read("B", transfer["details"][1])
        require(next_trial == [*command[:-1], owner], "wrong successor request")
        reply, trial = issue("B", next_trial)
        expected, settled = paired_returns(run, book, trial, owner)["Stored"]
        check_receipt(reply, expected)
        after = settled["details"][1]
    require(read("B", after) == ["Ready", ticket], "missing final result")
    return dict(ticket=ticket, transfer=owner, at_transfer=status, replace_writer=trial)
