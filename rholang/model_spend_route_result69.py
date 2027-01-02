"""Recover outcome 32 with the input at 69 and all twelve preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_result as result,
               model_spend_route_start69 as started)
from .probe import require
from .protocol import run_id


class RouteResult69(started.RouteStart69):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return result.install_after_start(source, run, number=69)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteResult69"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 32:
            view = self.route_result(state, run, height, deploy, preferred, winner=self.replay_start69)
            if view is None:
                return None
        return "RouteResult69", state, ["Quiet"], [deploy, [*view[4], *view[:4]] if view else []]

    def replay_start69(self, state, run, height, deploy, preferred):
        """Pass the private grant to RouteResult with its checked Pause 68 prefix."""
        replay = self.route_winner(state, run, height, deploy, preferred, pause_number=68)
        return [*replay[-1], replay[:-1]] if replay else replay


MODEL = RouteResult69(started.MODEL.client, started.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the first outcome while verifying history at head 32."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteResult69"])
    match view:
        case [*prior, phase, saved, head, trail] if len(prior) == 41:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[40], archive=prior[36:40],
                                  pause52=prior[32:36], pause54=prior[28:32], pause56=prior[24:28],
                                  pause58=prior[20:24], pause60=prior[16:20], pause62=prior[12:16],
                                  pause64=prior[8:12], pause66=prior[4:8], pause68=prior[:4],
                                  outcome=(phase, saved, head, trail), max_head=32)
        case _:
            raise ValueError("missing outcome after Start 69")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
