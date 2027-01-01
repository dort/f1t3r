"""Pin the hold or confirmation for 43 before a local Pause can clear DeliveryStatus."""
from . import (model_clients, model_past, model_past_worker as past, model_spend_audit as audit,
               model_spend_route as routed, model_spend_route_resume as resume)
from .probe import require
from .protocol import check_receipt, run_id


def recover(run, batch, heights, *, capacity):
    """The first read fixes delivery. The previous pair has its own later observation."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["DeliveryStatus", []])
    at = heights[-1][2]
    match view:
        case [_, _, _, previous, entry,
              (["Held", str(), str()] | ["OwnerConfirmed", str(), str(), str()]) as phase]:
            check_receipt(dict(header=view[:3]), dict(header=[at, [], 19]))
        case _:
            raise ValueError("missing hold or confirmation")
    slot = [previous, entry]
    current, assignment, recipe = past.checked_slot(run, reader, at, 19, [], slot, clients=model_clients.CLIENTS)
    step, start = current["key"]
    require(current["number"] == 43 and current["delivery"][1] == phase[1], "wrong helper grant")
    route = routed.ROUTES[current["client"]]
    current.update(observed=at, status=phase[0], delivery_status=phase, model_route=route,
                   recipe=recipe, destination="Unknown")
    grant = [start, ["Number", 43], current["event"], step, [current["repair"], recipe, route],
             current["client"], current["started"]]
    ref, history = audit.checked_read(run, read, ["RouteHistory", 19])
    check_receipt(dict(history=history), dict(history=[heights[-1][2], 19, 19, grant, slot]))
    before, prior = audit.checked_read(run, read, ["ReleaseHistory", "Before", [19, step, start]])
    writers = [reader, ref, before, start, current["note"], *phase[1:]]
    frozen = [[*assignment, recipe], current["base"], ["AwaitAnswer", ["Number", 43], current["context"]]]
    proof, full = resume.expand_history(run, batch, heights, capacity, before, heights[-1][2], prior,
                                        frozen, previous, writers)
    second = proof["second"]
    check_receipt(dict(result=current["value"], prediction=current["prediction"]),
                  dict(result=second["value"], prediction=second["prediction"]))
    proof["current"] = past.expanded_note(run, current, assignment, recipe, full, capacity)
    return proof
