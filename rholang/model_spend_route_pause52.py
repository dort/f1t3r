"""Recover four sealed turns from one runner observation after Pause 52."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_ask52 as ask, model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


class RoutePause52(ask.RouteAsk52):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return closed.install_after_ask(source, run, number=52)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RoutePause52"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred, winner=self.replay_reservation, pause_number=52)
        if view is None:
            return None
        return "RoutePause52", state, ["Quiet"], [deploy, view]


MODEL = RoutePause52(ask.MODEL.client, ask.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the live seal at 23 and both overlaps with the private history."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RoutePause52"])
    require(isinstance(view, list) and len(view) == 9, "missing sealed turn after Pause 52")
    return closed.rebuild(run, batch, heights, capacity, reader, view[8], archive=view[4:8],
                          pause52=view[:4], max_head=24)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
