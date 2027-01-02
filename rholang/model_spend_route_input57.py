"""Read Hear or the open Ask at 57 together with six sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause56 as pause)
from .probe import require
from .protocol import run_id


class RouteInput57(pause.RoutePause56):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=56)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput57"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start55, pause_number=56)
        if view is None:
            return None
        return "RouteInput57", state, ["Quiet"], [deploy, view]


MODEL = RouteInput57(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first input at head 25 through outcome 26. An open prompt grants no call."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput57"])
    require(isinstance(view, list) and len(view) == 18 and isinstance(view[17], list), "missing input after Pause 56")
    return closed.rebuild(run, batch, heights, capacity, reader, view[16], archive=view[12:16],
                          pause52=view[8:12], pause54=view[4:8], pause56=view[:4], live=view[17], max_head=26)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
