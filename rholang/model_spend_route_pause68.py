"""Join twelve sealed turns in one runner observation after Pause 68."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_ask68 as ask, model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


class RoutePause68(ask.RouteAsk68):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return closed.install_after_ask(source, run, number=68)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePause68"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.replay_start67, pause_number=68)
        if view is None:
            return None
        return "RoutePause68", state, ["Quiet"], [deploy, view]


MODEL = RoutePause68(ask.MODEL.client, ask.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the seal at head 31 and all ten overlaps before reading older pages."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePause68"])
    require(isinstance(view, list) and len(view) == 41, "missing sealed turn after Pause 68")
    return closed.rebuild(run, batch, heights, capacity, reader, view[40], archive=view[36:40],
                          pause52=view[32:36], pause54=view[28:32], pause56=view[24:28],
                          pause58=view[20:24], pause60=view[16:20], pause62=view[12:16],
                          pause64=view[8:12], pause66=view[4:8], pause68=view[:4], max_head=32)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
