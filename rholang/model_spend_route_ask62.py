"""Recover the local Ask at 62, delivery of 61 and eight preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_following as following,
               model_spend_route_send61 as send)
from .probe import require
from .protocol import run_id


class RouteAsk62(send.RouteSend61):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return following.install_after_send(source, run, number=62)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk62"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_start61, pause60=True)
        if view is None:
            return None
        return "RouteAsk62", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk62(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Pin the Step before Pause. Only subsequent history reads can see head 29."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk62"])
    match view:
        case [*prior, saved, head, step, trail] if len(prior) == 25:
            local, check = following.checked_local([saved, head, prior[24], step, trail], 62, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = closed.rebuild(run, batch, heights, capacity, reader, prior[24], archive=prior[20:24],
                                   pause52=prior[16:20], pause54=prior[12:16], pause56=prior[8:12],
                                   pause58=prior[4:8], pause60=prior[:4], max_head=29,
                                   outcome=("Helper", saved, head, trail), delivery=(pending, check))
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 61")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
