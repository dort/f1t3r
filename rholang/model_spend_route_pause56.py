"""Recover six sealed turns from one runner observation after Pause 56."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_ask56 as ask, model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


class RoutePause56(ask.RouteAsk56):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RoutePause56", '["RoutePause56"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routePause56!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteAsk56"]] =>'
        layer = closed.closed_layer(pause56=True)
        for old, new in (("routeAsk56,", "routeAsk56, routePause56,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteAsk56 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePause56"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.replay_start55, pause56=True)
        if view is None:
            return None
        return "RoutePause56", state, ["Quiet"], [deploy, view]


MODEL = RoutePause56(ask.MODEL.client, ask.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the live seal at 25 and all four overlaps with the private history."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePause56"])
    require(isinstance(view, list) and len(view) == 17, "missing sealed turn after Pause 56")
    return closed.rebuild(run, batch, heights, capacity, reader, view[16], archive=view[12:16],
                          pause52=view[8:12], pause54=view[4:8], pause56=view[:4], max_head=26)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
