"""Recover the first debit at 53 and four sealed turns from one runner peek."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_claim as claimed,
               model_spend_route_closed as closed, model_spend_route_input53 as intake,
               model_spend_route_winner as winner)
from .probe import require
from .protocol import run_id


class RouteStart53(intake.RouteInput53):
    def install(self, run, keys, *, preferred):
        return winner.install_winner(super().install(run, keys, preferred=preferred), run, pause_number=52)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteStart53"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred, pause_number=52)
        if view is None:
            return None
        return "RouteStart53", state, ["Quiet"], [deploy, view]


MODEL = RouteStart53(intake.MODEL.client, intake.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Rebuild the eight requests, leaving arrival and delivery to independent logs."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteStart53"])
    match view:
        case [*prior, [saved, claim, trail]] if len(prior) == 9:
            grant, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                expected_head=23, number=53, page=20)
        case _:
            raise ValueError("missing grant after Pause 52")
    return closed.rebuild(run, batch, heights, capacity, reader, prior[8], archive=prior[4:8],
                          pause52=prior[:4], winner=(grant, frozen, trail), max_head=24)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
