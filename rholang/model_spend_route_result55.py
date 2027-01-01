"""Recover outcome 25 with the input at 55 and all five preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_result as result,
               model_spend_route_start55 as started)
from .probe import require
from .protocol import run_id


class RouteResult55(started.RouteStart55):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return result.install_after_start(source, run, pause54=True)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteResult55"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 25:
            view = self.route_result(state, run, height, deploy, preferred, winner=self.replay_start55)
            if view is None:
                return None
        return "RouteResult55", state, ["Quiet"], [deploy, [*view[4], *view[:4]] if view else []]

    def replay_start55(self, state, run, height, deploy, preferred):
        """Pass the private grant to RouteResult with its checked Pause 54 prefix."""
        replay = self.route_winner(state, run, height, deploy, preferred, pause54=True)
        return [*replay[13], replay[:13]] if replay else replay


MODEL = RouteResult55(started.MODEL.client, started.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the first outcome while verifying history at head 25."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteResult55"])
    match view:
        case [*prior, phase, saved, head, trail] if len(prior) == 13:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[12], archive=prior[8:12],
                                  pause52=prior[4:8], pause54=prior[:4],
                                  outcome=(phase, saved, head, trail), max_head=25)
        case _:
            raise ValueError("missing outcome after Start 55")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
