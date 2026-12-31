"""Cold comparison on Spend using two existing runner commands. No signing or dispatch."""
from copy import deepcopy

from . import (model_clients, model_clients_worker, model_encoding_worker, model_fresh_release_worker,
               model_past, model_past_repair_worker as repair, model_past_worker as past, pending_query_worker)
from .probe import require
from .protocol import check_receipt, run_id


def discover(run, batch, heights):
    """Pin an immutable first NoReply. Only the second peek observes its resolution."""
    run_id(run)
    read = model_past.verified_reader(batch, heights)
    reply, reader = read(["ModelHistory", []])
    # Keep our own copy before allowing the reader to reuse its buffers.
    match deepcopy(reply):
        case {"details": [_, [_, [], count, [str(), str()] as previous,
              [str(step), ["ModelReport", [[past.A, _, [_, str(start), _], _] as fields, base,
               ["AwaitAnswer", ["Number", n], ["Context", store, ["Question", event, ask],
                [["User", "query-send"], cursor]]]], report, lost], [], [["NoReply"], debit]] as entry]]}:
            pass
        case _:
            raise ValueError("missing first NoReply at head")
    height = heights[-1][2]
    check_receipt(reply, dict(run=run, kind="ModelHistory", effect=["Quiet"],
                              details=[reader, [height, [], count, previous, entry]]))
    target = [count, step, start]
    key = repair.repair_key(target)
    page = model_past.cursor_fields(cursor)[0]
    require(step == ask and 4 < page <= count and past.number(n) == page + count + 9, "wrong report position")
    pending_query_worker.manifest(base, store, event, step, run, reader, start, report, *previous)
    require(store[0] == 4 and type(lost) is int and lost <= height, "wrong repair or report height")
    assignment, _ = model_encoding_worker.assignment(fields)
    require(model_clients_worker.check_assignment(*assignment, lost) == start, "wrong first grant")
    check_receipt({"debit": debit}, {"debit": [event, 1, 2, key, []]})

    reply, ref = read(["ReleaseHistory", deepcopy(target)])
    match deepcopy(reply):
        case {"details": [_, [_, _, _, _, _, [str(owner), closed, _], late, phase] as view]}:
            pass
        case _:
            raise ValueError("missing pinned release")
    at = heights[-1][2]
    require(type(closed) is int and lost <= closed <= at, "invalid closure height")
    decision = [owner, closed, ["SupersedeModel", ["Number", n], event, step, store[1], start, report, "owner"]]
    check_receipt(reply, dict(run=run, kind="ReleaseHistory", effect=["Quiet"],
                              details=[ref, [at, target, count, previous, entry, decision, late, phase]]))
    sender, _ = model_fresh_release_worker.late_copy(late, start, lost, at)
    writers = [reader, ref, owner, start, report]
    if sender:
        writers.append(sender)
    pending_query_worker.manifest(base, store, event, step, run, *writers, *previous)
    return view, writers


def live_start(before, batch, *, capacity):
    """A released Ask only. Check the earlier completed turn before proposing Start."""
    def expand(run, reader, observed, opened):
        heights = [[reader, "QueryAttempt", observed]]
        view, writers = discover(run, batch, heights)
        _, _, head, previous, entry, (_, closed, _), _, phase = view
        (_, through, _, _), base, (_, (_, n), context) = entry[1][1]
        debit = entry[3][1]
        _, store, (_, event, _), rows = context
        fields, _, (_, _, (_, _, question, _)) = opened
        step = question[2]
        require(closed <= fields[1] - model_clients.WINDOW, "wake before release")
        check_receipt({"phase": phase, "opened": opened}, {
            "phase": ["Ask", step, fields, debit],
            "opened": [fields, base, ["AwaitAnswer", ["Number", n + 1],
                                     ["Context", store, ["Question", event, step], rows]]]})
        writers.extend([reader, step])
        full = repair.prompt(run, batch, heights, capacity, base, through, context, n, writers,
                             target=[head - 1, *previous], head=head)
        return ["Context", store, question, full[3]], heights[-1][2]

    return past.checked_start(before, expand, clients=model_clients.CLIENTS, capacity=capacity)
