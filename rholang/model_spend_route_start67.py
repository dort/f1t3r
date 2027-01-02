"""Read the first debit at 67 and eleven sealed turns from one runner peek."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_claim as claimed,
               model_spend_route_closed as closed, model_spend_route_input67 as intake,
               model_spend_route_winner as winner)
from .probe import require
from .protocol import run_id


class RouteStart67(intake.RouteInput67):
    def install(self, run, keys, *, preferred):
        return winner.install_winner(super().install(run, keys, preferred=preferred), run, pause_number=66)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteStart67"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred, pause_number=66)
        if view is None:
            return None
        return "RouteStart67", state, ["Quiet"], [deploy, view]


MODEL = RouteStart67(intake.MODEL.client, intake.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the spent grant at head 30 through a concurrent report or Note at 31."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteStart67"])
    match view:
        case [*prior, [saved, claim, trail]] if len(prior) == 37:
            grant, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                expected_head=30, number=67, page=27)
        case _:
            raise ValueError("missing grant after Pause 66")
    return closed.rebuild(run, batch, heights, capacity, reader, prior[36], archive=prior[32:36],
                          pause52=prior[28:32], pause54=prior[24:28], pause56=prior[20:24],
                          pause58=prior[16:20], pause60=prior[12:16], pause62=prior[8:12],
                          pause64=prior[4:8], pause66=prior[:4], winner=(grant, frozen, trail), max_head=31)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
