"""Read the input at 53 and all four sealed turns from the same runner peek."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause52 as pause)
from .probe import require
from .protocol import run_id


class RouteInput53(pause.RoutePause52):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=52)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput53"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_reservation, pause_number=52)
        if view is None:
            return None
        return "RouteInput53", state, ["Quiet"], [deploy, view]


MODEL = RouteInput53(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Rebuild the surviving input and optional open prompt without issuing a Start."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput53"])
    require(isinstance(view, list) and len(view) == 10 and isinstance(view[9], list), "missing input after Pause 52")
    return closed.rebuild(run, batch, heights, capacity, reader, view[8], archive=view[4:8],
                          pause52=view[:4], live=view[9], max_head=24)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
