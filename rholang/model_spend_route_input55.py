"""Read the input at 55 and all five sealed turns from the same runner peek."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause54 as pause)
from .probe import require
from .protocol import run_id


class RouteInput55(pause.RoutePause54):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=54)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput55"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start53, pause_number=54)
        if view is None:
            return None
        return "RouteInput55", state, ["Quiet"], [deploy, view]


MODEL = RouteInput55(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Rebuild the surviving input and optional open prompt without issuing a Start."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput55"])
    require(isinstance(view, list) and len(view) == 14 and isinstance(view[13], list), "missing input after Pause 54")
    return closed.rebuild(run, batch, heights, capacity, reader, view[12], archive=view[8:12],
                          pause52=view[4:8], pause54=view[:4], live=view[13], max_head=25)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
