"""Read the first debit at 57 and six sealed turns from a single runner peek."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_claim as claimed,
               model_spend_route_closed as closed, model_spend_route_input57 as intake,
               model_spend_route_winner as winner)
from .probe import require
from .protocol import run_id


class RouteStart57(intake.RouteInput57):
    def install(self, run, keys, *, preferred):
        return winner.install_winner(super().install(run, keys, preferred=preferred), run, pause_number=56)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteStart57"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred, pause_number=56)
        if view is None:
            return None
        return "RouteStart57", state, ["Quiet"], [deploy, view]


MODEL = RouteStart57(intake.MODEL.client, intake.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the grant at 25 even if later pages see 26. A read cannot authorize a call."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteStart57"])
    match view:
        case [*prior, [saved, claim, trail]] if len(prior) == 17:
            grant, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                expected_head=25, number=57, page=22)
        case _:
            raise ValueError("missing grant after Pause 56")
    return closed.rebuild(run, batch, heights, capacity, reader, prior[16], archive=prior[12:16],
                          pause52=prior[8:12], pause54=prior[4:8], pause56=prior[:4],
                          winner=(grant, frozen, trail), max_head=26)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
