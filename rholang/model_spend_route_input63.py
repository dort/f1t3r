"""Read Hear or the open Ask at 63 together with nine sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause62 as pause)
from .probe import require
from .protocol import run_id


class RouteInput63(pause.RoutePause62):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=62)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput63"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start61, pause_number=62)
        if view is None:
            return None
        return "RouteInput63", state, ["Quiet"], [deploy, view]


MODEL = RouteInput63(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first input at head 28 through outcome 29. An open Ask grants no call."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput63"])
    require(isinstance(view, list) and len(view) == 30 and isinstance(view[-1], list), "missing input after Pause 62")
    return closed.rebuild(run, batch, heights, capacity, reader, view[28], archive=view[24:28],
                          pause52=view[20:24], pause54=view[16:20], pause56=view[12:16],
                          pause58=view[8:12], pause60=view[4:8], pause62=view[:4], live=view[29], max_head=29)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
