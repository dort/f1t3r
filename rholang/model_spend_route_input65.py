"""Read Hear or the open Ask at 65 together with ten sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause64 as pause)
from .probe import require
from .protocol import run_id


class RouteInput65(pause.RoutePause64):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=64)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput65"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start63, pause_number=64)
        if view is None:
            return None
        return "RouteInput65", state, ["Quiet"], [deploy, view]


MODEL = RouteInput65(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the input observed at head 29 through outcome 30. Its private Rest grants no job."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput65"])
    require(isinstance(view, list) and len(view) == 34 and isinstance(view[-1], list), "missing input after Pause 64")
    return closed.rebuild(run, batch, heights, capacity, reader, view[32], archive=view[28:32],
                          pause52=view[24:28], pause54=view[20:24], pause56=view[16:20],
                          pause58=view[12:16], pause60=view[8:12], pause62=view[4:8],
                          pause64=view[:4], live=view[33], max_head=30)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
