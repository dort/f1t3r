"""Cold Start for 38 and a read-only comparison after its Pause. No signing or dispatch."""
from copy import deepcopy

from . import (model_body, model_clients, model_clients_worker, model_encoding_worker, model_past,
               model_past_repair_worker as repair, model_past_worker as past, model_release_spend_worker as spend,
               model_spend_audit as audit, model_spend_page)
from .probe import require
from .protocol import check_receipt, run_id


def linked(run, batch, heights, *, completed):
    """Pin report 15 from the head. Its late evidence is as of the second observation."""
    read = model_past.verified_reader(batch, heights)
    reader, head = audit.checked_read(run, read, ["ModelHistory", []])
    at = heights[-1][2]
    count = 16 if completed else 15
    match head:
        case [_, _, _, [_, _] as link, entry]:
            check_receipt({"head": head[:3]}, {"head": [at, [], count]})
        case _:
            raise ValueError("missing Spend head")
    if completed:
        pin = [15, *link]
        repair.repair_key(pin)
    else:
        pin = spend.first_report(run, reader, at, 15, link, entry)
    ref, view = audit.checked_read(run, read, ["SpendPrior", pin])
    observed = heights[-1][2]
    match view:
        case [[_, _, _, previous, report, [_, _, _] as decision, late, _] as release, prior]:
            target = spend.first_report(run, ref, observed, 15, previous, report)
            check_receipt(dict(header=release[:3], target=target), dict(header=[observed, pin, count], target=pin))
        case _:
            raise ValueError("missing linked Spend releases")
    if not completed:
        check_receipt({"report": [previous, report]}, {"report": head[3:]})
    writers = [reader, ref]
    writers.extend(spend.resolution(run, writers, observed, previous, report, decision, late))
    answer, confirmed = audit.prior_pair(run, ref, observed, count, 15, prior)
    return release, prior, answer, confirmed, writers, entry


def expand(run, batch, heights, capacity, release, prior, answer, confirmed, writers):
    """The two attempts share all Pause rows. Only the question writer changes."""
    frozen = release[4][1][1]
    match frozen:
        case [_, _, ["AwaitAnswer", ["Number", 37], ["Context", _, _, [_, cursor]]]]:
            require(model_past.cursor_fields(cursor)[0] == 13, "wrong Spend checkpoint")
        case _:
            raise ValueError("expected the released question at 37")
    reader, rows = audit.last_pause(run, model_past.verified_reader(batch, heights), cursor)
    return spend.confirmed_context(run, batch, heights, capacity, frozen, prior, answer,
                                   confirmed, rows, reader, writers, grant=release[3])


def live_start(before, batch, *, capacity):
    """Only the live successor, with its own winning receipt and confirmation, can issue a request."""
    before = deepcopy(before)

    def rebuild(run, reader, at, opened):
        heights = [[reader, "QueryAttempt", at]]
        release, prior, answer, confirmed, writers, _ = linked(run, batch, heights, completed=False)
        debit = release[4][3][1]
        _, base, (_, _, (_, store, (_, event, _), rows)) = release[4][1][1]
        fields, _, (_, _, (_, _, question, _)) = opened
        require(release[5][1] <= fields[1] - model_clients.WINDOW, "wake before release")
        check_receipt(dict(phase=release[-1], opened=opened), dict(
            phase=["Ask", question[2], fields, debit],
            opened=[fields, base, ["AwaitAnswer", ["Number", 38],
                                   ["Context", store, ["Question", event, question[2]], rows]]]))
        writers.extend([reader, question[2]])
        pages = model_spend_page.guard_pages(before, batch)
        full = expand(run, pages, heights, capacity, release, prior, answer, confirmed, writers)
        return ["Context", store, question, full[3]], heights[-1][2]

    return past.checked_start(before, rebuild, clients=model_clients.CLIENTS, capacity=capacity)


def recover(run, batch, heights, *, capacity):
    """Read the archived successor and its original report. A helper grant cannot establish delivery."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    release, prior, answer, confirmed, writers, entry = linked(run, batch, heights, completed=True)
    at, target, _, _, report, decision, late, phase = release
    require(phase == ["Archived"], "expected an archived release")
    _, (_, (fields, base, (_, _, (_, store, (_, event, _), rows))), reporter, lost), _, _ = report
    match entry:
        case [step, ["ModelNote", following, origin, context,
              ["send.0", "fixture", _, _, _, _, writer, value] as offer, prediction, noted],
              ["helper", sender, sent] as delivery, [body, spent]]:
            pass
        case _:
            raise ValueError("missing answered successor")
    assignment, recipe = model_encoding_worker.assignment(following)
    start = model_clients_worker.check_assignment(*assignment, noted)
    require(start and assignment[0] == past.A and decision[1] <= assignment[1] - model_clients.WINDOW
            and type(sent) is int and noted <= sent <= heights[-2][2] and body in model_body.reports(start),
            "wrong successor grant or response")
    question = ["Question", event, step]
    check_receipt(dict(base=origin, context=context, offer=offer, debit=spent), dict(
        base=base, context=["Context", store, question, rows],
        offer=["send.0", "fixture", event, step, ["Number", 38], store[1], writer, value],
        debit=[event, 2, 2, [step, start], []]))
    writers.extend([step, start, writer, sender])
    full = expand(run, batch, heights, capacity, release, prior, answer, confirmed, writers)
    # The preceding answer is now checked against the original MM2 lesson.
    check_receipt(dict(result=[value, prediction]), dict(result=[answer[3][-1], answer[4]]))
    first = dict(number=37, key=target[1:], client=fields[2][0], report=[reporter, lost, ["NoReply"]],
                 spent=1, late=late, provider=None)
    second = dict(number=38, key=[step, start], client=assignment[2][0], note=writer, spent=2,
                  value=value, prediction=prediction, delivery=delivery, provider=None,
                  client_response=dict(status=200, body=model_body.response_bytes(body).hex()))
    return dict(observed=at, target=target, decision=decision, repair=store[1],
                first=past.expanded_note(run, first, fields[:3], fields[3], full, capacity),
                second=past.expanded_note(run, second, assignment, recipe,
                                          ["Context", store, question, full[3]], capacity))
