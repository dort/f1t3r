"""Read the two routes of a released report and an archived Note on a separate Spend copy."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route as routed, model_spend_route_history as history,
               model_spend_supersede_worker as worker)
from .probe import require
from .protocol import check_receipt, run_id


class Paired(history.History):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RoutePair", '["RoutePair", position]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routePair!(facts, store, job, journal, index, position, height, *result)")
        prior = f'            ["{run}", ["RouteHistory", position]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        for old, new in (("routeHistory, checkSpend,", "routeHistory, routePair, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route history installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "RoutePair":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        result = self.pair(state, run, signal[1], height)
        if result is None:
            return None
        return "RoutePair", state, ["Quiet"], [deploy, result]

    def pair(self, state, run, position, height):
        if type(position) is not int or position <= 4:
            return []
        index, slots = state[4:6]
        view = history.historical(index, slots, position, height)
        match view:
            case None:
                return None
            case [_, _, _, [winner, number, event, step, [repair, _, _], _, _],
                  [[old, first], [_, ["ModelNote", [_, through, _, _], origin, context, _, _, noted],
                                  ["helper", _, sent], [_, [_, 2, 2, _, _]]]]] \
                    if old != step and first != winner and noted <= sent <= height:
                pass
            case _:
                return []
        records = self.prior(state, run, [position - 1, old, first], height)
        match records:
            case None:
                return None
            case [[_, _, _, _, [_, ["ModelReport", [[_, _, [client, _, at], recipe], base,
                   ["AwaitAnswer", n, ["Context", original, ["Question", source, _], past]]],
                   _, _], _, _], [_, closed, _], _, ["Archived"]], _] \
                    if (event == source and repair == original[1] and origin == base and
                        number == ["Next", n] and closed <= through - model_clients.WINDOW and
                        context == ["Context", original, ["Question", source, step], past]):
                try:
                    saved = slots["routes"][position - 1]
                except KeyError:
                    return None
                if client in model_clients.CLIENTS and saved == [
                        first, n, event, old, [repair, recipe, routed.ROUTES[client]], client, at]:
                    return [saved, view, records]
        return []


MODEL = Paired(history.MODEL.client, history.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Audit 37 and 38 without a client journal, a release key or either winning receipt."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    ref, result = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePair", 16])
    observed = heights[-1][2]
    match result:
        case [saved, view, records]:
            count, pin, entry, route, started = history.checked_note(view, observed)
        case _:
            raise ValueError("missing archived route pair")
    writers = [ref]
    release, prior, answer, confirmed = worker.checked_pair(run, ref, observed, count, records, writers)
    _, _, _, _, [step, [_, [fields, _, wait], _, _], _, _], _, _, _ = release
    _, _, (client, first, at), recipe = fields
    _, number, (_, store, (_, event, _), _) = wait
    original = routed.ROUTES[client]
    check_receipt(dict(pin=release[1], saved=saved), dict(
        pin=pin, saved=[first, number, event, step, [store[1], recipe, original], client, at]))
    proof = worker.rebuild_archived(run, batch, heights, capacity, release, prior, answer, confirmed,
                                    writers, entry, note_observed=observed)
    proof["first"].update(started=at, model_route=original, route_observed=observed)
    proof["second"].update(started=started, model_route=route, route_observed=observed)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
