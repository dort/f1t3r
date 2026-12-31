"""Cold clients for a released Ask and a fresh Ask on Spend. No signing or dispatch."""
from copy import deepcopy

from . import (model_body, model_clients, model_clients_worker, model_encoding_worker, model_fresh_release_worker,
               model_past, model_past_repair_worker as repair, model_past_worker as past, pending_query_worker)
from .probe import require
from .protocol import check_receipt, run_id


def first_report(run, reader, height, position, previous, entry):
    """The same immutable debit at the head or immediately behind its successor."""
    match previous, entry:
        case ([str(), str()], [str(step), ["ModelReport", [[past.A, _, [_, str(start), _], _] as fields, base,
              ["AwaitAnswer", ["Number", n], ["Context", store, ["Question", event, ask],
               [["User", "query-send"], cursor]]]], report, lost], [], [["NoReply"], debit]]):
            pass
        case _:
            raise ValueError("missing first NoReply")
    target = [position, step, start]
    key = repair.repair_key(target)
    page = model_past.cursor_fields(cursor)[0]
    require(step == ask and 4 < page <= position and past.number(n) == page + position + 9, "wrong report position")
    pending_query_worker.manifest(base, store, event, step, run, reader, start, report, *previous)
    require(store[0] == 4 and type(lost) is int and lost <= height, "wrong repair or report height")
    assignment, _ = model_encoding_worker.assignment(fields)
    require(model_clients_worker.check_assignment(*assignment, lost) == start, "wrong first grant")
    check_receipt({"debit": debit}, {"debit": [event, 1, 2, key, []]})
    return target


def resolution(run, readers, at, previous, entry, decision, late):
    step, (_, frozen, report, lost), _, _ = entry
    (_, _, (_, start, _), _), base, (_, number, (_, store, (_, event, _), _)) = frozen
    owner, closed, _ = decision
    require(type(closed) is int and lost <= closed <= at, "invalid closure height")
    command = ["SupersedeModel", number, event, step, store[1], start, report, "owner"]
    check_receipt({"decision": decision}, {"decision": [owner, closed, command]})
    sender, _ = model_fresh_release_worker.late_copy(late, start, lost, at)
    writers = [owner, start, report]
    if sender:
        writers.append(sender)
    pending_query_worker.manifest(base, store, event, step, run, *readers, *writers, *previous)
    return writers


def discover(run, batch, heights):
    """Pin an immutable first NoReply. Only the second peek observes its resolution."""
    run_id(run)
    read = model_past.verified_reader(batch, heights)
    reply, reader = read(["ModelHistory", []])
    # Keep our own copy before allowing the reader to reuse its buffers.
    match deepcopy(reply):
        case {"details": [_, [_, [], count, previous, entry]]}:
            pass
        case _:
            raise ValueError("missing first NoReply at head")
    height = heights[-1][2]
    check_receipt(reply, dict(run=run, kind="ModelHistory", effect=["Quiet"],
                              details=[reader, [height, [], count, previous, entry]]))
    target = first_report(run, reader, height, count, previous, entry)
    reply, ref = read(["ReleaseHistory", deepcopy(target)])
    match deepcopy(reply):
        case {"details": [_, [_, _, _, _, _, [_, _, _] as decision, late, phase] as view]}:
            pass
        case _:
            raise ValueError("missing pinned release")
    at = heights[-1][2]
    check_receipt(reply, dict(run=run, kind="ReleaseHistory", effect=["Quiet"],
                              details=[ref, [at, target, count, previous, entry, decision, late, phase]]))
    readers = [reader, ref]
    return view, readers + resolution(run, readers, at, previous, entry, decision, late)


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


def confirmed_page(run, opened, release, answer, confirmed, rows, ref, writers, *, grant=None):
    """Check one successor against its report and the actual Pause before following the next link."""
    at, target, _, previous, entry, decision, late, _ = release
    closed = decision[1]
    (_, through, _, _), base, (_, (_, n), (_, store, question, (_, cursor))) = opened
    match answer:
        case [step, fields, debit, ["send.0", "fixture", _, _, _, _, note, value] as offer,
              _, noted, body, ["helper", winner, sent] as delivery]:
            pass
        case _:
            raise ValueError("missing confirmed answer")
    writers.extend(resolution(run, [ref], at, previous, entry, decision, late))
    writers.extend(question[1:])
    chunk, tail = repair.checked_page(cursor, rows, 4, ref, writers)
    _, origin, (_, (_, old), context) = entry[1][1]
    event = context[2][1]
    require(base == origin and old + 3 == n and question[1] != event, "unrelated fresh Ask")
    check_receipt({"context": context}, {"context": ["Context", store, ["Question", event, target[1]],
                                                       [["User", "query-send"], tail]]})
    assignment, _ = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, noted)
    require(start and assignment[0] == past.A and closed <= assignment[1] - model_clients.WINDOW
            and type(sent) is int and noted <= sent <= through - model_clients.WINDOW
            and body in model_body.reports(start), "unrelated successor grant")
    if grant is not None:
        check_receipt({"grant": grant}, {"grant": [step, start]})
    check_receipt({"debit": debit, "offer": offer}, {
        "debit": [event, 2, 2, [step, start], []],
        "offer": ["send.0", "fixture", event, step, ["Number", n - 2], store[1], note, value]})
    repair.check_delivery(run, chunk, offer, dict(delivery=delivery, value=value), writers, confirmed)
    writers.extend([step, start, note, winner])
    return chunk


def confirmed_context(run, batch, heights, capacity, opened, release, answer, confirmed, rows, ref, writers,
                      *, grant=None):
    """Check the last Note against its report and the actual Pause, then follow the earlier pair."""
    chunk = confirmed_page(run, opened, release, answer, confirmed, rows, ref, writers, grant=grant)
    _, target, head, previous, entry, *_ = release
    (_, prior, _, _), base, (_, (_, old), context) = entry[1][1]
    _, store, question, _ = opened[2][2]
    value, prediction = answer[3][-1], answer[4]
    full = repair.prompt(run, batch, heights, capacity, base, prior, context, old, writers,
                         target=[target[0] - 1, *previous], head=head, outcome=(value, prediction))
    return ["Context", store, question, [full[3][0], *chunk, *full[3][1:]]]


def fresh_start(before, batch, *, capacity):
    """A fresh input after a confirmed successor. No live supersede is needed for this input."""
    def expand(run, reader, observed, opened):
        heights = [[reader, "QueryAttempt", observed]]
        reply, ref = model_past.verified_reader(batch, heights)(["SpendPast"])
        match deepcopy(reply):
            case {"details": [_, [_, [_, rows], [_, _, head, previous, entry, [_, _, _] as decision, late,
                  ["Archived", *answer, ["OwnerConfirmed", _, _, _] as confirmed] as phase]]]}:
                pass
            case _:
                raise ValueError("missing confirmed pair for fresh Ask")
        at = heights[-1][2]
        match opened:
            case [_, _, [_, [_, n], [_, _, _, [_, cursor]]]]:
                pass
            case _:
                raise ValueError("expected one fresh checkpoint")
        require(type(head) is int and head < 2**63 and n == model_past.cursor_fields(cursor)[0] + head + 10,
                "wrong head for fresh Ask")
        target = first_report(run, ref, at, head - 1, previous, entry)
        pair = [at, target, head, previous, entry, decision, late, phase]
        check_receipt(reply, dict(run=run, kind="SpendPast", effect=["Quiet"],
                                  details=[ref, [opened, [cursor, rows], pair]]))
        full = confirmed_context(run, batch, heights, capacity, opened, pair, answer, confirmed,
                                 rows, ref, [reader])
        return full, heights[-1][2]

    return past.checked_start(before, expand, clients=model_clients.CLIENTS, capacity=capacity)
