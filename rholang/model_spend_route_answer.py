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


def recover(run, batch, heights, *, capacity):
    """Observe the offer once. Follow the immutable history even if a helper wins later."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteAnswer"])
    at = heights[-1][2]
    match view:
        case [grant, [_, _, slot, adopted, ["Offered", _] as job] as head, previous]:
            current, assignment, chunk, writers = sealed.checked_seal(run, reader, at, previous)
        case _:
            raise ValueError("missing offered answer")
    item, fields, recipe = past.checked_slot(run, reader, at, 20, [], slot, clients=model_clients.CLIENTS, job=job)
    step, start = item["key"]
    route = routed.ROUTES[item["client"]]
    event, store = item["event"], current["context"][1]
    check_receipt(dict(header=head[:2], head=current["head"], number=item["number"], grant=grant, adoption=adopted,
                       value=item["value"], prediction=item["prediction"]), dict(
        header=[at, 20], head=20, number=45,
        grant=[start, ["Number", 45], event, step, [store[1], recipe, route], item["client"], item["started"]],
        adoption=repair.decision(store, current["base"]), value=current["value"], prediction=current["prediction"]))
    following.check_predecessor(current, item, item["base"], item["context"])
    item.update(status="Offered", observed=at, head=20, model_route=route, recipe=recipe, destination="Unknown")
    ref, path = audit.checked_read(run, read, ["ReleaseHistory", "Before", [20, step, start]])
    writers.extend([event, step, start, item["note"], ref])
    prior = following.checked_via(path, current, previous[1][4])
    proof = sealed.rebuild(run, batch, heights, capacity, current, assignment, writers, ref, prior, head=20)
    return following.expand_next(run, proof, item, fields, recipe, item["context"], chunk, capacity)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
