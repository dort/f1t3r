"""Recover delivery 49 and both preceding seals from one runner observation."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_snapshot as snapshot)
from .probe import require
from .protocol import run_id


class RouteTransit(snapshot.RouteSnapshot):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteTransit", '["RouteTransit"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeTransit!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteSnapshot"]] =>'
        layer = receipt.receipt_layer(transit=True)
        for old, new in (("routeWinner, routeSnapshot,", "routeWinner, routeSnapshot, routeTransit,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteSnapshot installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteTransit"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_receipt(state, run, height, deploy, preferred, winner=self.route_winner)
        if view is None:
            return None
        return "RouteTransit", state, ["Quiet"], [deploy, view]


MODEL = RouteTransit(snapshot.MODEL.client, snapshot.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """A held or confirmed send is historical evidence. Arrival still needs a destination log."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteTransit"])
    match view:
        case [saved, head, [trail, list(queued), events], prior]:
            check = receipt.delivery_check(queued, events)
            return closed.rebuild(run, batch, heights, capacity, reader, prior,
                                  outcome=("Helper", saved, head, trail), delivery=(queued, check))
        case _:
            raise ValueError("missing delivery for question 49")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
