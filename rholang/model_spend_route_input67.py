"""Read Hear or the open Ask at 67 together with eleven sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_closed as closed,
               model_spend_route_intake as intake, model_spend_route_pause66 as pause)
from .probe import require
from .protocol import run_id


class RouteInput67(pause.RoutePause66):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, pause_number=66)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteInput67"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.replay_start65, pause_number=66)
        if view is None:
            return None
        return "RouteInput67", state, ["Quiet"], [deploy, view]


MODEL = RouteInput67(pause.MODEL.client, pause.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the input observed at head 30 through outcome 31. Its private Rest grants no job."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteInput67"])
    require(isinstance(view, list) and len(view) == 38 and isinstance(view[-1], list), "missing input after Pause 66")
    return closed.rebuild(run, batch, heights, capacity, reader, view[36], archive=view[32:36],
                          pause52=view[28:32], pause54=view[24:28], pause56=view[20:24],
                          pause58=view[16:20], pause60=view[12:16], pause62=view[8:12],
                          pause64=view[4:8], pause66=view[:4], live=view[37], max_head=31)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
