"""Read Hear or the open Ask at 59 together with seven sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause58 as pause)
from .probe import require
from .protocol import run_id


class RouteInput59(pause.RoutePause58):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=58)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput59"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start57, pause_number=58)
        if view is None:
            return None
        return "RouteInput59", state, ["Quiet"], [deploy, view]


MODEL = RouteInput59(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first input at head 26 through outcome 27. An open Ask grants no call."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput59"])
    require(isinstance(view, list) and len(view) == 22 and isinstance(view[21], list), "missing input after Pause 58")
    return closed.rebuild(run, batch, heights, capacity, reader, view[20], archive=view[16:20],
                          pause52=view[12:16], pause54=view[8:12], pause56=view[4:8],
                          pause58=view[:4], live=view[21], max_head=27)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
