"""Recover the first debit at 51 together with the three preceding sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_claim as claimed,
               model_spend_route_closed as closed, model_spend_route_opening as opening,
               model_spend_route_winner as winner)
from .probe import require
from .protocol import run_id


class RouteReservation(opening.RouteOpening):
    def install(self, run, keys, *, preferred):
        return winner.install_winner(super().install(run, keys, preferred=preferred), run, archive=True)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteReservation"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred, archive=True)
        if view is None:
            return None
        return "RouteReservation", state, ["Quiet"], [deploy, view]


MODEL = RouteReservation(opening.MODEL.client, opening.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Reconstruct seven requests as of the first peek. A grant alone cannot establish arrival."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteReservation"])
    match view:
        case [latest, repeated, local, evidence, prior, [saved, claim, trail]]:
            grant, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                expected_head=22, number=51, page=19)
        case _:
            raise ValueError("missing grant after Pause 50")
    return closed.rebuild(run, batch, heights, capacity, reader, prior, winner=(grant, frozen, trail),
                          archive=[latest, repeated, local, evidence], max_head=23)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
