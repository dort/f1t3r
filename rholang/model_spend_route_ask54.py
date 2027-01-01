"""Recover the local Ask at 54, delivery of 53 and four preceding seals."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_send53 as send)
from .probe import require
from .protocol import run_id


class RouteAsk54(send.RouteSend53):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteAsk54", '["RouteAsk54"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeAsk54!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteSend53"]] =>'
        layer = following.following_layer(pause52=True)
        for old, new in (("routeSend53,", "routeSend53, routeAsk54,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteSend53 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk54"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_start53, pause52=True)
        if view is None:
            return None
        return "RouteAsk54", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk54(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first local writer even if Pause erases it before the next read."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk54"])
    match view:
        case [*prior, saved, head, step, trail] if len(prior) == 9:
            local, check = following.checked_local([saved, head, prior[8], step, trail], 54, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = closed.rebuild(run, batch, heights, capacity, reader, prior[8],
                                   archive=prior[4:8], pause52=prior[:4], max_head=25,
                                   outcome=("Helper", saved, head, trail), delivery=(pending, check))
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 53")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
