"""Recover the local Ask at 52, delivery of 51 and three preceding seals."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_send as send)
from .probe import require
from .protocol import run_id


class RouteAsk52(send.RouteSend):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteAsk52", '["RouteAsk52"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeAsk52!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteSend"]] =>'
        layer = following.following_layer(archive=True)
        for old, new in (("routeSend,", "routeSend, routeAsk52,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteSend installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk52"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_reservation, archive=True)
        if view is None:
            return None
        return "RouteAsk52", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk52(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first local writer even if Pause erases it before the next read."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk52"])
    match view:
        case [latest, repeated, rest, evidence, prior, saved, head, step, trail]:
            local, check = following.checked_local([saved, head, prior, step, trail], 52, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = closed.rebuild(run, batch, heights, capacity, reader, prior,
                                   archive=[latest, repeated, rest, evidence], max_head=24,
                                   outcome=("Helper", saved, head, trail), delivery=(pending, check))
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 51")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
