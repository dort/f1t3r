"""Read the local Ask at 70, confirmed delivery at 69 and twelve preceding seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_following as following, model_spend_route_send69 as send)
from .probe import require
from .protocol import run_id


class RouteAsk70(send.RouteSend69):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return following.install_after_send(source, run, number=70)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteAsk70"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred, winner=self.replay_start69, pause68=True)
        if view is None:
            return None
        return "RouteAsk70", state, ["Quiet"], [deploy, view]


MODEL = RouteAsk70(send.MODEL.client, send.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first Step even if Pause erases its writer while reading older pages."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteAsk70"])
    match view:
        case [*prior, saved, head, step, trail] if len(prior) == 41:
            local, check = following.checked_local([saved, head, prior[-1], step, trail], 70, heights[-1][2])
            pending = local["job"][1] if local["job"] else []
            proof = send.rebuild(run, batch, heights, capacity, reader, prior, saved, head, trail,
                                 delivery=(pending, check), max_head=33)
            return dict(proof, local=local)
        case _:
            raise ValueError("missing local Ask after delivery of 69")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
