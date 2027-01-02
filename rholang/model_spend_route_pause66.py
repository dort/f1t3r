"""Join eleven sealed turns in one runner observation after Pause 66."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_ask66 as ask, model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


class RoutePause66(ask.RouteAsk66):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return closed.install_after_ask(source, run, number=66)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePause66"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.replay_start65, pause_number=66)
        if view is None:
            return None
        return "RoutePause66", state, ["Quiet"], [deploy, view]


MODEL = RoutePause66(ask.MODEL.client, ask.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the seal at head 30 and all nine overlaps before reading older pages."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePause66"])
    require(isinstance(view, list) and len(view) == 37, "missing sealed turn after Pause 66")
    return closed.rebuild(run, batch, heights, capacity, reader, view[36], archive=view[32:36],
                          pause52=view[28:32], pause54=view[24:28], pause56=view[20:24],
                          pause58=view[16:20], pause60=view[12:16], pause62=view[8:12],
                          pause64=view[4:8], pause66=view[:4], max_head=31)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
