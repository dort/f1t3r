"""Recover the local Ask at 60, delivery of 59 and seven preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_send59 as send)
from .probe import require
from .protocol import run_id


class RouteAsk60(send.RouteSend59):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return following.install_after_send(source, run, number=60)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk60"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_start59, pause58=True)
        if view is None:
            return None
        return "RouteAsk60", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk60(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Pin the Step before Pause. Only subsequent history reads can see head 28."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk60"])
    match view:
        case [*prior, saved, head, step, trail] if len(prior) == 21:
            local, check = following.checked_local([saved, head, prior[20], step, trail], 60, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = closed.rebuild(run, batch, heights, capacity, reader, prior[20], archive=prior[16:20],
                                   pause52=prior[12:16], pause54=prior[8:12], pause56=prior[4:8],
                                   pause58=prior[:4], max_head=28,
                                   outcome=("Helper", saved, head, trail), delivery=(pending, check))
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 59")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
