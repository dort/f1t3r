"""Recover five sealed turns from one runner observation after Pause 54."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_ask54 as ask, model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


class RoutePause54(ask.RouteAsk54):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RoutePause54", '["RoutePause54"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routePause54!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteAsk54"]] =>'
        layer = closed.closed_layer(pause54=True)
        for old, new in (("routeAsk54,", "routeAsk54, routePause54,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteAsk54 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePause54"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.replay_start53, pause54=True)
        if view is None:
            return None
        return "RoutePause54", state, ["Quiet"], [deploy, view]


MODEL = RoutePause54(ask.MODEL.client, ask.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the live seal at 24 and all three overlaps with the private history."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePause54"])
    require(isinstance(view, list) and len(view) == 13, "missing sealed turn after Pause 54")
    return closed.rebuild(run, batch, heights, capacity, reader, view[12], archive=view[8:12],
                          pause52=view[4:8], pause54=view[:4], max_head=25)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
