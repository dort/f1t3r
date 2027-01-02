"""Recover outcome 27 with the input at 59 and all seven preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_result as result,
               model_spend_route_start59 as started)
from .probe import require
from .protocol import run_id


class RouteResult59(started.RouteStart59):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return result.install_after_start(source, run, number=59)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteResult59"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 27:
            view = self.route_result(state, run, height, deploy, preferred, winner=self.replay_start59)
            if view is None:
                return None
        return "RouteResult59", state, ["Quiet"], [deploy, [*view[4], *view[:4]] if view else []]

    def replay_start59(self, state, run, height, deploy, preferred):
        """Pass the private grant to RouteResult with its checked Pause 58 prefix."""
        replay = self.route_winner(state, run, height, deploy, preferred, pause_number=58)
        return [*replay[-1], replay[:-1]] if replay else replay


MODEL = RouteResult59(started.MODEL.client, started.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the first outcome while verifying history at head 27."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteResult59"])
    match view:
        case [*prior, phase, saved, head, trail] if len(prior) == 21:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[20], archive=prior[16:20],
                                  pause52=prior[12:16], pause54=prior[8:12], pause56=prior[4:8],
                                  pause58=prior[:4], outcome=(phase, saved, head, trail), max_head=27)
        case _:
            raise ValueError("missing outcome after Start 59")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
