"""Observe a routed first NoReply and any late bytes without authorizing a retry."""
from functools import partial
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_fresh_release,
               model_past, model_past_repair_worker as repair, model_past_worker as past,
               model_release_spend_worker as spend, model_spend_audit as audit, model_spend_route as routed,
               model_spend_route_fresh as fresh, model_spend_route_offer as offered, pending_query)
from .probe import require
from .protocol import check_receipt, run_id


class Held(offered.Offered):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteHold", '["RouteHold"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeHold!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteOffer"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeOffer, checkSpend,", "routeOffer, routeHold, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route offer installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteHold"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_hold(state, run, height)
        if view is None:
            return None
        return "RouteHold", state, ["Quiet"], [deploy, view]

    def route_hold(self, state, run, height):
        facts, store, job, decisions, index, slots = state[:6]
        count, key, records, debit = index
        match job:
            case ["Reported", event, step, start, report, lost, ["NoReply"], [client, through, recipe], late]:
                if (count <= 3 or key != [step, start] or debit != [event, 1, 2, key, []]
                        or start in records or lost > height):
                    return []
            case _:
                return []
        if count not in slots or count not in slots.get("routes", {}):
            return None
        slot = model_allowance.lookup(index, slots, [])
        saved = slots["routes"][count]
        live = pending_query.read([facts, store, ["Question", event, step], decisions])
        match saved, slot, live:
            case ([_, _, _, _, [_, _, _], _, called], [[old, first], entry], [base, wait]):
                if client not in routed.ROUTES or called > lost or saved != records.get("Route"):
                    return []
                fields = ["clientA", through, [client, start, called], recipe]
                if (saved != [start, wait[1], event, step, [store[1], recipe, routed.ROUTES[client]], client, called]
                        or entry != [step, ["ModelReport", [fields, base, wait], report, lost], [], [["NoReply"], debit]]):
                    return []
            case _:
                return []
        latest = model_fresh_release.prior_delivery(
            [*state[:6], state[7]], run, count - 1, old, first, called, height, state[6], [],
            partial(self.read_prior, state[8]))
        match latest:
            case None:
                return None
            case [_, [position, _, _], _, _, _, _, _, ["Archived", *_]] if position == count - 2:
                return [saved, height, count, slot, late, latest]
        return []


MODEL = Held(offered.MODEL.client, offered.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Reconstruct the held request at the first peek, even if a release follows."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteHold"])
    observed = heights[-1][2]
    match view:
        case [saved, at, count, [previous, entry], late, latest]:
            check_receipt(dict(header=[at, count]), dict(header=[observed, 17]))
        case _:
            raise ValueError("missing routed hold")
    proof, frozen = routed_report(run, reader, observed, previous, entry, saved)
    writers = [reader, proof["key"][1]]
    repair.no_reply(proof, writers, observed, *entry[1][2:], late)
    full = fresh.follow(run, batch, heights, capacity, frozen, latest, previous, writers)
    return past.expanded_note(run, dict(proof, status="Held"), frozen[0][:3], proof["recipe"], full, capacity)


def routed_report(run, reader, observed, previous, entry, saved, *, position=17):
    """The first debit and its reservation are immutable across a release."""
    expected = {17: 40, 19: 43, 20: 45, 21: 47, 22: 49, 23: 51, 24: 53,
                25: 55, 26: 57, 27: 59, 28: 61, 29: 63, 30: 65, 31: 67, 32: 69}.get(position)
    require(expected is not None, "unsupported routed report position")
    _, step, start = spend.first_report(run, reader, observed, position, previous, entry)
    frozen = entry[1][1]
    fields, _, (_, number, (_, store, (_, event, _), _)) = frozen
    _, through, (client, _, called), recipe = fields
    route = routed.ROUTES[client]
    check_receipt(dict(saved=saved, number=number), dict(
        saved=[start, number, event, step, [store[1], recipe, route], client, called], number=["Number", expected]))
    proof = dict(observed=observed, position=position, number=expected, event=event, key=[step, start],
                 previous=previous, client=client, started=called, through=through, recipe=recipe, repair=store[1],
                 spent=1, cap=2, model_route=route, provider=None, destination="Unknown")
    return proof, frozen


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
