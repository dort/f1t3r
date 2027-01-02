"""Read Hear or the open Ask at 61 together with eight sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause60 as pause)
from .probe import require
from .protocol import run_id


class RouteInput61(pause.RoutePause60):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=60)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput61"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start59, pause_number=60)
        if view is None:
            return None
        return "RouteInput61", state, ["Quiet"], [deploy, view]


MODEL = RouteInput61(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first input at head 27 through outcome 28. An open Ask grants no call."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput61"])
    require(isinstance(view, list) and len(view) == 26 and isinstance(view[25], list), "missing input after Pause 60")
    return closed.rebuild(run, batch, heights, capacity, reader, view[24], archive=view[20:24],
                          pause52=view[16:20], pause54=view[12:16], pause56=view[8:12],
                          pause58=view[4:8], pause60=view[:4], live=view[25], max_head=28)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
