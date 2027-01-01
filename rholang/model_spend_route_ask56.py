"""Recover the local Ask at 56, delivery of 55 and five preceding seals."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_send55 as send)
from .probe import require
from .protocol import run_id


class RouteAsk56(send.RouteSend55):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteAsk56", '["RouteAsk56"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeAsk56!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteSend55"]] =>'
        layer = following.following_layer(pause54=True)
        for old, new in (("routeSend55,", "routeSend55, routeAsk56,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteSend55 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk56"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_start55, pause54=True)
        if view is None:
            return None
        return "RouteAsk56", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk56(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first local writer even if Pause erases it before the next read."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk56"])
    match view:
        case [*prior, saved, head, step, trail] if len(prior) == 13:
            local, check = following.checked_local([saved, head, prior[12], step, trail], 56, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = closed.rebuild(run, batch, heights, capacity, reader, prior[12],
                                   archive=prior[8:12], pause52=prior[4:8], pause54=prior[:4], max_head=26,
                                   outcome=("Helper", saved, head, trail), delivery=(pending, check))
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 55")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
