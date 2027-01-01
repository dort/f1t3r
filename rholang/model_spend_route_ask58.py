"""Recover the local Ask at 58, delivery of 57 and six preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_send57 as send)
from .probe import require
from .protocol import run_id


class RouteAsk58(send.RouteSend57):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return following.install_after_send(source, run, number=58)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk58"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_start57, pause56=True)
        if view is None:
            return None
        return "RouteAsk58", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk58(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first local writer even if Pause erases it before the next read."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk58"])
    match view:
        case [*prior, saved, head, step, trail] if len(prior) == 17:
            local, check = following.checked_local([saved, head, prior[16], step, trail], 58, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = closed.rebuild(run, batch, heights, capacity, reader, prior[16],
                                   archive=prior[12:16], pause52=prior[8:12], pause54=prior[4:8],
                                   pause56=prior[:4], max_head=27,
                                   outcome=("Helper", saved, head, trail), delivery=(pending, check))
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 57")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
