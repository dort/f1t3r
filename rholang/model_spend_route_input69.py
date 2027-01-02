"""Read Hear or the open Ask at 69 together with twelve sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause68 as pause)
from .probe import require
from .protocol import run_id


class RouteInput69(pause.RoutePause68):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=68)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput69"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start67, pause_number=68)
        if view is None:
            return None
        return "RouteInput69", state, ["Quiet"], [deploy, view]


MODEL = RouteInput69(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the input observed at head 31 through outcome 32. Its private Rest grants no job."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput69"])
    require(isinstance(view, list) and len(view) == 42 and isinstance(view[-1], list), "missing input after Pause 68")
    return closed.rebuild(run, batch, heights, capacity, reader, view[40], archive=view[36:40],
                          pause52=view[32:36], pause54=view[28:32], pause56=view[24:28],
                          pause58=view[20:24], pause60=view[16:20], pause62=view[12:16],
                          pause64=view[8:12], pause66=view[4:8], pause68=view[:4], live=view[41], max_head=32)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
