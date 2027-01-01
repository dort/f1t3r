"""Audit the open or claimed successor of 43 using the existing RouteDecision and RoutePair."""
from . import (model_body, model_clients, model_fresh_release_worker, model_past, model_past_worker as past,
               model_release_spend_worker as spend, model_spend_audit as audit,
               model_spend_route_decision as decision, model_spend_route_hold as hold,
               model_spend_route_restart as restart)
from .probe import require
from .protocol import check_receipt, run_id


def recover(run, batch, heights, *, capacity):
    """Pin 43 and 44 at the first read. Later reads supply only the missing history."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteDecision"])
    at = heights[-1][2]
    match view:
        case [saved, live, [[_, _, _, previous, entry, [_, _, _] as release, late,
              ["Ask", str(step), fields, debit] as phase] as report, prior]]:
            current, frozen = hold.routed_report(run, reader, at, previous, entry, saved, position=19)
        case _:
            raise ValueError("missing resumed question at 19")
    check_receipt(dict(header=report[:3]), dict(header=[at, [19, *current["key"]], 19]))
    writers = [reader, *spend.resolution(run, [reader], at, previous, entry, release, late)]
    current.update(status="Released", decision=release, late=late, report=[*entry[1][2:], ["NoReply"]])
    following = decision.successor(phase, current, saved, live, writers)
    following.update(observed=at, event=current["event"], asked=fields[1] - model_clients.WINDOW,
                     assignment=fields[:3], recipe=fields[3], debit=debit)

    proof, full = expand_history(run, batch, heights, capacity, reader, at, prior, frozen, previous, writers)
    proof["current"] = past.expanded_note(run, current, frozen[0][:3], current["recipe"], full, capacity)
    if following["status"] == "Unreported":
        context = ["Context", full[1], ["Question", current["event"], step], full[3]]
        following.update(key=debit[3], spent=2, cap=2, destination="Unknown")
        following = past.expanded_note(run, following, fields[:3], fields[3], context, capacity)
    return dict(proof, successor=following)


def expand_history(run, batch, heights, capacity, reader, at, prior, frozen, previous, writers, *, head=19, max_head=20):
    """Join archived 41 to its Pause and both private reservations before rebuilding 43."""
    read = model_past.verified_reader(batch, heights)
    answer, confirmation = audit.prior_pair(run, reader, at, head, 19, prior)
    cursor = frozen[2][2][3][1]
    page, rows = audit.last_pause(run, read, cursor)
    chunk = spend.confirmed_page(run, frozen, prior, answer, confirmation, rows, page, writers, grant=previous)
    ref, pair = audit.checked_read(run, read, ["RoutePair", 18])
    writers.append(ref)
    observed = heights[-1][2]
    first, second, original, earlier, count = sealed_pair(
        run, reader, at, prior, answer, observed, pair, writers, max_head=max_head)
    proof = restart.expand_requests(run, batch, heights, capacity, first, second, original, answer[1],
                                    earlier, writers, initial=count, min_head=count, max_head=max_head)
    full = [*frozen[2][2][:3], [["User", "query-send"], *chunk, *proof["second"]["context"][3][1:]]]
    return proof, full


def sealed_pair(run, reader, at, prior, answer, observed, pair, writers, *, max_head=20):
    """Join by the full report and Note. Only the old late slot may fill between reads."""
    match pair:
        case [saved, [_, _, count, reservation, slot], [[_, _, _, _, _, _, late, _] as repeated, earlier]]:
            require(type(count) is int and prior[2] <= count <= max_head, "wrong pair head")
        case _:
            raise ValueError("missing sealed reservations")
    first, original = hold.routed_report(run, reader, at, prior[3], prior[4], saved)
    first.update(status="Released", decision=prior[5], late=prior[6], report=[*prior[4][1][2:], ["NoReply"]])
    if late != prior[6]:
        require(not prior[6] and late, "changed old late answer")
        sender, _ = model_fresh_release_worker.late_copy(late, first["key"][1], at, observed)
        writers.append(sender)
    step, fields, debit, offer, prediction, noted, body, delivery = answer
    _, base, (_, _, (_, store, _, past_rows)) = original
    context = ["Context", store, ["Question", first["event"], step], past_rows]
    note = ["ModelNote", fields, base, context, offer, prediction, noted]
    check_receipt(dict(header=pair[1][:3], slot=slot, repeated=repeated), dict(
        header=[observed, 18, count], slot=[first["key"], [step, note, delivery, [body, debit]]],
        repeated=[observed, prior[1], count, *prior[3:6], late, ["Archived"]]))
    # confirmed_page has already registered both writers and checked the
    # receipt. Check their reservation without counting the writers twice.
    second = restart.successor(first, step, fields, debit, reservation, [], "Archived")
    second.update(note=offer[6], noted=noted, delivery=delivery, delivery_status=prior[7][-1],
                  destination="Unknown", value=offer[7], prediction=prediction,
                  client_response=dict(status=200, body=model_body.response_bytes(body).hex()))
    previous, _ = audit.prior_pair(run, reader, observed, count, 17, earlier)
    require(isinstance(previous[3], list) and len(previous[3]) == 8, "missing prior offer")
    check_receipt(dict(result=offer[7], prediction=prediction),
                  dict(result=previous[3][7], prediction=previous[4]))
    return first, second, original, earlier, count
