"""Recover the local Step at 50, the delivery of 49 and both preceding seals."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_transit as transit)
from .probe import require
from .protocol import run_id


class RouteLocal(transit.RouteTransit):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteLocal", '["RouteLocal"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeLocal!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteTransit"]] =>'
        layer = following.following_layer(local=True)
        for old, new in (("routeSnapshot, routeTransit,", "routeSnapshot, routeTransit, routeLocal,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteTransit installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteLocal"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.route_winner)
        if view is None:
            return None
        return "RouteLocal", state, ["Quiet"], [deploy, view]


MODEL = RouteLocal(transit.MODEL.client, transit.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """A later Pause or outcome cannot replace the Step observed by this runner."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteLocal"])
    local, check = following.checked_local(view, 50, heights[-1][2])
    saved, head, prior, _, trail = view
    pending = local["job"][1] if local["job"] else []
    proof = closed.rebuild(run, batch, heights, capacity, reader, prior,
                           outcome=("Helper", saved, head, trail), delivery=(pending, check), max_head=23)
    return dict(proof, local=local)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
