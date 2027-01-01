"""Bind outcome 22 to the surviving journals without a saved Start receipt."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_result as result,
               model_spend_route_winner as winner)
from .probe import require
from .protocol import run_id


class RouteSnapshot(winner.RouteWinner):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteSnapshot", '["RouteSnapshot"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeSnapshot!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteWinner"]] =>'
        layer = result.result_layer(snapshot=True)
        for old, new in (("routeIntake, routeWinner,", "routeIntake, routeWinner, routeSnapshot,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteWinner installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSnapshot"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_result(state, run, height, deploy, preferred, winner=self.route_winner)
        if view is None:
            return None
        return "RouteSnapshot", state, ["Quiet"], [deploy, view]


MODEL = RouteSnapshot(winner.MODEL.client, winner.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first outcome while walking the immutable pages. No dispatch or delivery."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSnapshot"])
    match view:
        case [phase, saved, head, trail, prior]:
            return closed.rebuild(run, batch, heights, capacity, reader, prior, outcome=(phase, saved, head, trail))
        case _:
            raise ValueError("missing outcome after Start 49")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
