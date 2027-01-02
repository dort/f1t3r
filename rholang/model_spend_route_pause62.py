"""Recover nine sealed turns from one runner observation after Pause 62."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_ask62 as ask, model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


class RoutePause62(ask.RouteAsk62):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return closed.install_after_ask(source, run, number=62)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePause62"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.replay_start61, pause_number=62)
        if view is None:
            return None
        return "RoutePause62", state, ["Quiet"], [deploy, view]


MODEL = RoutePause62(ask.MODEL.client, ask.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the live seal at 28 and all seven overlaps with the private history."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePause62"])
    require(isinstance(view, list) and len(view) == 29, "missing sealed turn after Pause 62")
    return closed.rebuild(run, batch, heights, capacity, reader, view[28], archive=view[24:28],
                          pause52=view[20:24], pause54=view[16:20], pause56=view[12:16],
                          pause58=view[8:12], pause60=view[4:8], pause62=view[:4], max_head=29)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
