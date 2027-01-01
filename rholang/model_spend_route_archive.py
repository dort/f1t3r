"""Recover three sealed turns after Pause 50, including the journals still in the cell."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_local as local)
from .probe import require
from .protocol import run_id


class RouteArchive(local.RouteLocal):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteArchive", '["RouteArchive"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeArchive!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteLocal"]] =>'
        layer = closed.closed_layer(archive=True)
        for old, new in (("routeTransit, routeLocal,", "routeTransit, routeLocal, routeArchive,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteLocal installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteArchive"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.route_winner)
        if view is None:
            return None
        return "RouteArchive", state, ["Quiet"], [deploy, view]


MODEL = RouteArchive(local.MODEL.client, local.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Only the first peek can identify the surviving Step, Pause and Buffer writers."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteArchive"])
    require(isinstance(view, list) and len(view) == 5, "missing sealed turn after Pause 50")
    return closed.rebuild(run, batch, heights, capacity, reader, view[4], archive=view[:4], max_head=23)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
