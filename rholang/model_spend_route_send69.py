"""Read a held or confirmed delivery at 69 together with twelve seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result69 as result)
from .probe import require
from .protocol import run_id


class RouteSend69(result.RouteResult69):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return receipt.install_after_result(source, run, number=69)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend69"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 32:
            view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start69, archive=True)
        if view is None:
            return None
        return "RouteSend69", state, ["Quiet"], [deploy, view]


MODEL = RouteSend69(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the live phase and pending input without inferring delivery or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend69"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 41:
            return rebuild(run, batch, heights, capacity, reader, prior, saved, head, trail,
                           delivery=(queued, receipt.delivery_check(queued, events)), max_head=32)
        case _:
            raise ValueError("missing delivery for question 69")


def rebuild(run, batch, heights, capacity, reader, prior, saved, head, trail, *, delivery, max_head):
    """Check the same twelve seals before walking the older pages."""
    return closed.rebuild(run, batch, heights, capacity, reader, prior[40], archive=prior[36:40],
                          pause52=prior[32:36], pause54=prior[28:32], pause56=prior[24:28],
                          pause58=prior[20:24], pause60=prior[16:20], pause62=prior[12:16],
                          pause64=prior[8:12], pause66=prior[4:8], pause68=prior[:4],
                          outcome=("Helper", saved, head, trail), max_head=max_head,
                          delivery=delivery)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
