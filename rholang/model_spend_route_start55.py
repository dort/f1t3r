"""Read the first debit at 55 and five sealed turns from a single runner peek."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_claim as claimed,
               model_spend_route_closed as closed, model_spend_route_input55 as intake,
               model_spend_route_winner as winner)
from .probe import require
from .protocol import run_id


class RouteStart55(intake.RouteInput55):
    def install(self, run, keys, *, preferred):
        return winner.install_winner(super().install(run, keys, preferred=preferred), run, pause_number=54)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteStart55"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred, pause_number=54)
        if view is None:
            return None
        return "RouteStart55", state, ["Quiet"], [deploy, view]


MODEL = RouteStart55(intake.MODEL.client, intake.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the grant at 24 even if later pages see 25. A read cannot authorize a call."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteStart55"])
    match view:
        case [*prior, [saved, claim, trail]] if len(prior) == 13:
            grant, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                expected_head=24, number=55, page=21)
        case _:
            raise ValueError("missing grant after Pause 54")
    return closed.rebuild(run, batch, heights, capacity, reader, prior[12], archive=prior[8:12],
                          pause52=prior[4:8], pause54=prior[:4], winner=(grant, frozen, trail), max_head=25)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
