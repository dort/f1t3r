"""Recover the outcome at 23 and three preceding seals without a saved Start."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_reservation as reservation,
               model_spend_route_result as result)
from .probe import require
from .protocol import run_id


class RouteObservation(reservation.RouteReservation):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteObservation", '["RouteObservation"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeObservation!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteReservation"]] =>'
        layer = result.result_layer(archive=True)
        for old, new in (("routeReservation,", "routeReservation, routeObservation,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteReservation installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteObservation"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_result(state, run, height, deploy, preferred, winner=self.replay_reservation)
        if view is None:
            return None
        # Keep the archive flat and replace the private claim with the live outcome.
        return "RouteObservation", state, ["Quiet"], [deploy, [*view[4], *view[:4]] if view else []]

    def replay_reservation(self, state, run, height, deploy, preferred):
        """Give RouteResult the grant, claim, journal and checked history in RouteWinner order."""
        replay = self.route_winner(state, run, height, deploy, preferred, archive=True)
        if not replay:
            return replay
        return [*replay[5], replay[:5]]


MODEL = RouteObservation(reservation.MODEL.client, reservation.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the outcome against the preceding seal before walking older pages."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteObservation"])
    match view:
        case [latest, repeated, local, evidence, prior, phase, saved, head, trail]:
            archive = [latest, repeated, local, evidence]
            return closed.rebuild(run, batch, heights, capacity, reader, prior, archive=archive,
                                  outcome=(phase, saved, head, trail), max_head=23)
        case _:
            raise ValueError("missing outcome after Start 51")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
