"""Recover the first answer after a sealed single-debit turn while its job is Offered."""
import json
from pathlib import Path

from . import (check_replies, last_batch, model_body, model_clients, model_flat, model_past,
               model_past_repair_worker as repair, model_past_worker as past, model_spend_audit as audit,
               model_spend_route as routed, model_spend_route_next as following,
               model_spend_route_paused as paused, model_spend_route_sealed as sealed)
from .probe import require
from .protocol import check_receipt, run_id


class RouteAnswer(following.RouteNext):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteAnswer", '["RouteAnswer"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeAnswer!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteNext"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        for name, form in zip(("SPACED", "COMPACT"), model_body.reports("START_ID"), strict=True):
            layer = layer.replace(name, json.dumps(form).replace('"START_ID"', "start"))
        for old, new in (("routeSealed, routeNext,", "routeSealed, routeNext, routeAnswer,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected next grant installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAnswer"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_answer(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteAnswer", state, ["Quiet"], [deploy, view]

    def route_answer(self, state, run, height, deploy, preferred):
        view = self.route_offer(state, run, height)
        if not view:
            return view
        grant, (_, count, (link, (_, record, _, (body, _))), _, _) = view
        start, (_, n), event, *_ = model_flat.pack(grant)
        if body not in model_body.reports(start):
            return []
        valid = paused.replay_paused(state[3], record)
        prior = self.route_sealed(state, run, count - 1, height, deploy, preferred)
        if not prior:
            return prior
        match model_flat.pack(prior):
            case [[checkpoint, _], [_, _, _, [first, ["Number", old], source, ask, _, _, _],
                  [_, [_, ["ModelNote", _, original, ["Context", previous, _, _], _, _, _],
                   ["helper", _, sent], _]]]]:
                pass
            case _:
                return []
        _, (_, through, _, _), base, (_, store, _, (_, cursor)), *_ = model_flat.pack(record)
        if (valid and cursor == checkpoint and link == [ask, first] and source != event and n == old + 2
                and base == original and store == previous and sent <= through - model_clients.WINDOW):
            return [*view, prior]
        return []


MODEL = RouteAnswer(following.MODEL.client, following.MODEL.cutoff)


def checked_answer(run, reader, at, grant, head, current, position, *, helper=False):
    """Check the first debit against either the live offer or its observed helper."""
    match head:
        case [_, _, slot, adopted, ["Offered", _] as job] if not helper:
            pass
        case [_, _, slot, adopted, (["Started", str()] | ["Held", str(), str()] |
                                    ["OwnerConfirmed", str(), str(), str()]) as phase] if helper:
            job = None
        case _:
            raise ValueError("missing helper phase" if helper else "missing offered answer")
    item, fields, recipe = past.checked_slot(run, reader, at, position, [], slot, clients=model_clients.CLIENTS, job=job)
    step, start = item["key"]
    route = routed.ROUTES[item["client"]]
    event, store = item["event"], current["context"][1]
    check_receipt(dict(header=head[:2], number=item["number"], grant=grant, adoption=adopted,
                       value=item["value"], prediction=item["prediction"]), dict(
        header=[at, position], number=current["number"] + 2,
        grant=[start, ["Number", item["number"]], event, step, [store[1], recipe, route], item["client"], item["started"]],
        adoption=repair.decision(store, current["base"]), value=current["value"], prediction=current["prediction"]))
    following.check_predecessor(current, item, item["base"], item["context"])
    item.update(observed=at, status="Offered", head=position, model_route=route, recipe=recipe, destination="Unknown")
    if helper:
        require(item["delivery"][1] == phase[1], "wrong helper writer")
        item.update(status=phase[0], delivery_status=phase)
    return item, fields, recipe


def checked_step(view, number, at, writers):
    """Check the local Ask against the confirmed delivery in the same observation."""
    match view:
        case [_, [_, _, [_, [_, _, ["helper", _, sent], _]], _, ["OwnerConfirmed", _, hold, owner]], _,
              [counter, job, [[kind, str(writer), a], ["Recorded", decision, b], ["Ask", str(step), c]] as events]]:
            check_receipt(dict(counter=counter), dict(counter=["Number", number]))
            require(all(type(h) is int for h in (sent, a, b, c)) and sent <= a <= b <= c <= at
                    and owner == decision, "inconsistent local Step chronology")
        case _:
            raise ValueError("missing local Step after confirmation")
    writers.append(step)
    if kind == "Buffered" and job == ["Buffered", [hold, writer, "query-send"], []]:
        writers.append(writer)
    else:
        require(kind == "Held" and job == [] and writer == hold, "inconsistent local Step input")
    return dict(number=number, observed=at, job=job, events=events)


def later_outcome(run, read, heights, kind, writers):
    """Follow explicit empty verdicts only as far as the installed readers allow."""
    offer_bound = None
    for name in ("RouteNext", "RouteAnswer", "RouteHelper", "RouteStep"):
        bound = heights[-1][2]
        reader, view = audit.checked_read(run, read, [name], allow_empty=name != kind)
        if view:
            if name == "RouteStep":
                local = checked_step(view, 48, heights[-1][2], writers)
                require(local["events"][-1][2] <= bound, "Step after empty RouteHelper")
                view = view[:3]
            return reader, name, view, offer_bound
        if name == "RouteAnswer":
            offer_bound = heights[-1][2]
        writers.append(reader)
    raise ValueError("missing later outcome")


def check_displacement(run, read, heights, item, grant, slot, writers, *, kind, local):
    """An empty Before needs a sealed delivery and a timely outcome at 21."""
    bound = heights[-1][2]
    reader, name, view, offer_bound = later_outcome(run, read, heights, kind, writers)
    at = heights[-1][2]
    match view:
        case [reservation, outcome, [[cursor, rows],
              [_, _, _, _, [_, [_, _, ["helper", sender, sent] as delivery, _]]] as history]]:
            pass
        case _:
            raise ValueError("missing sealed delivery for 45")
    if item["delivery"]:
        check_receipt(dict(delivery=delivery), dict(delivery=item["delivery"]))
    else:
        require(type(sent) is int and item["observed"] <= sent <= bound, "delivery outside displacement interval")
    previous, (step, record, _, body) = slot
    check_receipt(dict(history=history), dict(history=[
        at, 20, 21, grant, [previous, [step, record, delivery, body]]]))
    chunk, tail = repair.checked_page(cursor, rows, 4, reader, writers)
    check_receipt(dict(tail=tail), dict(tail=item["context"][3][-1]))
    prior = dict(item, delivery=delivery, checkpoint=cursor)
    repair.check_delivery(run, chunk, record[4], prior, writers)
    if item["delivery"]:
        # The later page must extend the first phase. Register its writers
        # once, even if the original read already named both owner commands.
        phase = item["delivery_status"]
        confirmed = [sender, *chunk[1][2][2:]]
        check_receipt(dict(writers=confirmed[:len(phase) - 1]), dict(writers=phase[1:]))
    check_outcome(run, reader, at, name, reservation, outcome, prior, writers, offer_bound, bound,
                  earliest_ask=item["observed"], pinned_event=local["job"][1][1] if local and local["job"] else None)
    writers.append(sender)


def check_outcome(run, reader, at, name, reservation, outcome, prior, writers, offer_bound, bound, *,
                  earliest_ask=None, earliest_outcome=None, pinned_event=None, opening=None, pinned_grant=None):
    """Check the change at 21 against the last known head of 20 and the first evidence of 21."""
    if name != "RouteNext":
        later, _, _ = checked_answer(run, reader, at, reservation, outcome, prior, 21,
                                     helper=offer_bound is not None)
        require(later["at"] <= bound, "Note after empty Before")
        when = later["at"]
        writers.append(later["note"])
        if offer_bound is not None:
            require(later["delivery"][2] <= offer_bound, "helper after empty RouteAnswer")
            writers.extend(later["delivery_status"][1:])
    else:
        later, frozen = following.checked_hold(run, reader, at, reservation, outcome, writers, position=21)
        require(later["report"][1] <= bound, "report after empty Before")
        when = later["report"][1]
        following.check_predecessor(prior, later, frozen[1], frozen[2][2])
    check_successor(later, writers, when, earliest_ask=earliest_ask, earliest_outcome=earliest_outcome,
                    pinned_event=pinned_event, opening=opening, pinned_grant=pinned_grant)
    if pinned_grant is None:
        writers.append(later["key"][1])


def check_successor(later, writers, when, *, earliest_ask, earliest_outcome, pinned_event, opening=None,
                    pinned_grant=None):
    require(earliest_outcome is None or earliest_outcome <= when, "outcome predates last observation of 20")
    require(earliest_ask is None or earliest_ask <= later["through"] - model_clients.WINDOW,
            "later Ask predates first observation")
    # Register each writer once, even when the earlier peek already
    # witnessed the event (Buffer or Event) or the open Step itself.
    if pinned_event is None:
        writers.append(later["event"])
    else:
        require(later["event"] == pinned_event, "later question skipped the buffered input or observed Event")
    if pinned_grant is not None:
        # A live debit fixes the winner even if no outcome was visible yet.
        keys = ("key", "through", "recipe", "client", "started", "model_route")
        check_receipt({k: later[k] for k in keys}, {k: pinned_grant[k] for k in keys})
    elif opening is None:
        writers.append(later["key"][0])
    else:
        require(opening["observed"] <= later["started"], "Start predates the open Ask observation")
        check_receipt(dict(step=later["key"][0], through=later["through"], recipe=later["recipe"]),
                      dict(step=opening["step"], through=opening["assignment"][1], recipe=opening["recipe"]))


def recover(run, batch, heights, *, capacity):
    """Observe the offer once. Follow the immutable history even if a helper wins later."""
    return recover_at(run, batch, heights, capacity, "RouteAnswer")


def recover_at(run, batch, heights, capacity, kind):
    require(kind in ("RouteAnswer", "RouteHelper", "RouteStep"), "unexpected answer reader")
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, [kind])
    at = heights[-1][2]
    extra = []
    local = None
    if kind == "RouteStep":
        local = checked_step(view, 46, at, extra)
        view = view[:3]
    match view:
        case [grant, head, previous]:
            current, assignment, chunk, writers = sealed.checked_seal(run, reader, at, previous)
            require(current["head"] == 20, "wrong offer head")
        case _:
            raise ValueError("missing offered answer")
    item, fields, recipe = checked_answer(run, reader, at, grant, head, current, 20, helper=kind != "RouteAnswer")
    slot = head[2]
    event, (step, start) = item["event"], item["key"]
    pin = [20, step, start]
    ref, path = audit.checked_read(run, read, ["ReleaseHistory", "Before", pin], allow_empty=True)
    writers.extend([event, step, start, item["note"], ref, *extra])
    count = 20
    if path == []:
        check_displacement(run, read, heights, item, grant, slot, writers, kind=kind, local=local)
        count = 21
        ref, path = audit.checked_read(run, read, ["ReleaseHistory", "Continue", count, pin])
        writers.append(ref)
    elif item["delivery"]:
        writers.extend(item["delivery_status"][1:])
    prior = following.checked_via(path, current, previous[1][4])
    proof = sealed.rebuild(run, batch, heights, capacity, current, assignment, writers, ref, prior,
                           head=count, max_head=21)
    if local:
        proof["local"] = local
    return following.expand_next(run, proof, item, fields, recipe, item["context"], chunk, capacity)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
