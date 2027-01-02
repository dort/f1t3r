"""Read the last sealed first-debit turn after its live confirmation has cleared."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_flat, model_past,
               model_past_repair_worker as repair, model_past_worker as past,
               model_release_spend_worker as spend, model_spend_audit as audit, model_spend_route as routed,
               model_spend_route_after as after, model_spend_route_history as history,
               model_spend_route_paused as paused, model_spend_route_resume as resume)
from .probe import require
from .protocol import check_receipt, run_id


class Sealed(after.RouteAfter):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteSealed", '["RouteSealed", position]',
            "@facts, _, _, @journal <<- cell & @index <<- archive",
            "routeSealed!(facts.nth(3).nth(1), journal.nth(0), index, position, height, *result)")
        prior = f'            ["{run}", ["RouteAfter"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        for old, new in (("outcomePrefix, routeAfter,", "outcomePrefix, routeAfter, routeSealed,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteAfter installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "RouteSealed":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_sealed(state, run, signal[1], height, deploy, preferred)
        if view is None:
            return None
        return "RouteSealed", state, ["Quiet"], [deploy, view]

    def route_sealed(self, state, run, position, height, deploy, preferred):
        rows = model_flat.pack(state[0])[3][1]
        if not rows or type(position) is not int or not 0 < position <= state[4][0]:
            return []
        page = super().transition(state, "runner", ["PastPage", rows[-1]], deploy,
                                  run=run, height=height, preferred=preferred)
        view = history.historical(state[4], state[5], position, height)
        if page is None or view is None:
            return None
        loaded = page[3][1]
        match model_flat.pack(loaded), model_flat.pack(view):
            case ([["Checkpoint", current, total, _], [["Rested"],
                   ["Did", "send.0", ["OwnerConfirmed", accepted, _, _]] as row,
                   ["Did", "open_tasks", result], ["User", "query-send"], ["Checkpoint", prior, size, _] as tail]],
                  [_, _, _, _, [_, [_, ["ModelNote", _, _, ["Context", _, _, original],
                   ["send.0", "fixture", _, _, _, _, note, value] as offer, _, noted],
                   ["helper", winner, sent], [_, [_, 1, 2, _, []]]]]]):
                if (current == prior + 1 and total == size + 4 and result == value
                        and original == [["User", "query-send"], tail] and noted <= sent <= height
                        and accepted == ["Accepted", run, offer, winner]):
                    try:
                        saved = state[8][note, winner]
                    except KeyError:
                        return None
                    if model_flat.pack(saved) == row and paused.replay_paused(state[3], view[4][1][1]):
                        return [loaded, view]
        return []


MODEL = Sealed(after.MODEL.client, after.MODEL.cutoff)


def check_new_head(run, read, heights, current, cursor, writers):
    """An empty Before cannot identify its cause. Require the new report independently."""
    bound = heights[-1][2]
    ref, view = audit.checked_read(run, read, ["ModelHistory", []])
    match view:
        case [_, _, _, previous, entry]:
            at = heights[-1][2]
            check_receipt(dict(header=view[:4]), dict(header=[at, [], 20, current["key"]]))
        case _:
            raise ValueError("missing new head")
    pin = spend.first_report(run, ref, at, 20, previous, entry)
    _, (_, (fields, base, (_, number, context)), author, lost), _, _ = entry
    event = context[2][1]
    require(current["delivery"][2] <= fields[1] - model_clients.WINDOW and lost <= bound
            and (current["head"] == 20 or current["observed"] <= lost), "report outside the observed change")
    check_receipt(dict(base=base, number=number, context=context), dict(
        base=current["base"], number=["Number", 45],
        context=["Context", current["context"][1], ["Question", event, pin[1]], [["User", "query-send"], cursor]]))
    writers.extend([ref, event, *pin[1:], author])
    return dict(observed=at, pin=pin, report=[author, lost, ["NoReply"]])


def checked_seal(run, reader, at, view, *, position=19, max_head=20):
    """Check one of the nine single-debit turns following the release at 17."""
    require(position in (19, 20, 21, 22, 23, 24, 25, 26, 27), "unexpected sealed position")
    number = 43 + 2 * (position - 19)
    match view:
        case [[cursor, rows], [_, _, head, saved, slot] as history_view] if type(head) is int and position <= head <= max_head:
            check_receipt(dict(header=history_view[:2]), dict(header=[at, position]))
        case _:
            raise ValueError(f"missing sealed Note at {position}")
    current, assignment, recipe = past.checked_slot(run, reader, at, position, [], slot, clients=model_clients.CLIENTS)
    step, start = current["key"]
    route = routed.ROUTES[current["client"]]
    writers = [start, current["note"], current["delivery"][1]]
    chunk, tail = repair.checked_page(cursor, rows, 4, reader, writers)
    check_receipt(dict(number=current["number"], past=current["context"][3], saved=saved), dict(
        number=number, past=[["User", "query-send"], tail],
        saved=[start, ["Number", number], current["event"], step, [current["repair"], recipe, route],
               current["client"], current["started"]]))
    repair.check_delivery(run, chunk, slot[1][1][4], current, writers)
    phase = ["OwnerConfirmed", current["delivery"][1], *chunk[1][2][2:]]
    current.update(status="Archived", observed=at, head=head, checkpoint=cursor, delivery_status=phase,
                   model_route=route, recipe=recipe, destination="Unknown")

    return current, assignment, chunk, writers


def recover(run, batch, heights, *, capacity):
    """Rebuild 40, 41 and 43. Observe displacement only when needed to continue from 19."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteSealed", 19])
    at = heights[-1][2]
    current, assignment, _, writers = checked_seal(run, reader, at, view)
    head, cursor = current["head"], current["checkpoint"]
    pin = [19, *current["key"]]
    # If the first peek already saw 20, Before can only answer empty.
    # Otherwise only its explicit empty verdict permits a continuation.
    displaced, prior = None, []
    if head == 19:
        ref, prior = audit.checked_read(run, read, ["ReleaseHistory", "Before", pin], allow_empty=True)
        writers.append(ref)
    if prior == []:
        displaced = check_new_head(run, read, heights, current, cursor, writers)
        ref, prior = audit.checked_read(run, read, ["ReleaseHistory", "Continue", 20, pin])
        writers.append(ref)
    proof = rebuild(run, batch, heights, capacity, current, assignment, writers, ref, prior, head=20 if displaced else 19)
    return dict(proof, displaced=displaced)


def rebuild(run, batch, heights, capacity, current, assignment, writers, ref, prior, *, head, max_head=20):
    """Use the verified release at 17 to expand the archived Note at 19."""
    recipe = current["recipe"]
    frozen = [[*assignment, recipe], current["base"], ["AwaitAnswer", ["Number", 43], current["context"]]]
    proof, full = resume.expand_history(run, batch, heights, capacity, ref, heights[-1][2], prior,
                                        frozen, current["previous"], writers, head=head, max_head=max_head)
    second = proof["second"]
    check_receipt(dict(result=current["value"], prediction=current["prediction"]),
                  dict(result=second["value"], prediction=second["prediction"]))
    proof["current"] = past.expanded_note(run, current, assignment, recipe, full, capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
