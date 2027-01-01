"""Recover the hold or confirmation at 51 and three sealed turns in one observation."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_observation as observation,
               model_spend_route_receipt as receipt)
from .probe import require
from .protocol import run_id


class RouteSend(observation.RouteObservation):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteSend", '["RouteSend"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeSend!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteObservation"]] =>'
        layer = receipt.receipt_layer(archive=True)
        for old, new in (("routeObservation,", "routeObservation, routeSend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteObservation installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_reservation, archive=True)
        if view is None:
            return None
        return "RouteSend", state, ["Quiet"], [deploy, view]


MODEL = RouteSend(observation.MODEL.client, observation.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """A confirmation records the owner's statement. It cannot establish arrival."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend"])
    match view:
        case [latest, repeated, local, evidence, prior, saved, head, [trail, list(queued), events]]:
            return closed.rebuild(run, batch, heights, capacity, reader, prior,
                                  archive=[latest, repeated, local, evidence], max_head=23,
                                  outcome=("Helper", saved, head, trail),
                                  delivery=(queued, receipt.delivery_check(queued, events)))
        case _:
            raise ValueError("missing delivery for question 51")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
