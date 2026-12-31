"""Observe a routed Note awaiting its helper. No authority to deliver or repeat."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_past_repair_worker as repair,
               model_past_worker as past, model_spend_audit as audit, model_spend_route_claim as claimed,
               model_spend_route_fresh as fresh, model_spend_route_history as history)
from .probe import require
from .protocol import check_receipt, run_id


class Offered(claimed.Claimed):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteOffer", '["RouteOffer"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeOffer!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteClaim"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeClaim, checkSpend,", "routeClaim, routeOffer, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route claim installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteOffer"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_offer(state, run, height)
        if view is None:
            return None
        return "RouteOffer", state, ["Quiet"], [deploy, view]

    def route_offer(self, state, run, height):
        if state[2][:1] != ["Offered"] or len(state[2]) != 2:
            return []
        index, slots = state[4:6]
        view = history.historical(index, slots, index[0], height)
        head = self.link(state, run, [], height, single_note=True)
        # Both private reads must answer, even if the other returned empty.
        if view is None or head is None:
            return None
        match view, head:
            case [_, _, _, saved, slot], [_, _, current, _, ["Offered", _]]:
                if saved == index[2].get("Route") and slot == current:
                    return [saved, head]
        return []


MODEL = Offered(claimed.MODEL.client, claimed.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Recover question 40 as of the joint peek. A helper may already have won since."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteOffer"])
    observed = heights[-1][2]
    match view:
        case [saved, [at, position, slot, adopted, ["Offered", _] as job]]:
            check_receipt(dict(header=[at, position]), dict(header=[observed, 17]))
        case _:
            raise ValueError("missing live offer")
    checked = past.checked_slot(run, reader, observed, 17, [], slot, clients=model_clients.CLIENTS, job=job)
    proof = checked[0]
    store = proof["context"][1]
    require(store[0] == 4, "wrong adopted repair")
    check_receipt(dict(adoption=adopted), dict(adoption=repair.decision(store, proof["base"])))
    result = fresh.rebuild(run, batch, heights, capacity, reader, saved, checked)
    return dict(result, observed_job="Offered")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
