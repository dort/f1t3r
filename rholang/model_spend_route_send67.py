"""Read a held or confirmed delivery at 67 together with eleven seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result67 as result)
from .probe import require
from .protocol import run_id


class RouteSend67(result.RouteResult67):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return receipt.install_after_result(source, run, number=67)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend67"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 31:
            view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start67, archive=True)
        if view is None:
            return None
        return "RouteSend67", state, ["Quiet"], [deploy, view]


MODEL = RouteSend67(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the live phase and pending input without inferring delivery or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend67"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 37:
            return rebuild(run, batch, heights, capacity, reader, prior, saved, head, trail,
                           delivery=(queued, receipt.delivery_check(queued, events)), max_head=31)
        case _:
            raise ValueError("missing delivery for question 67")


def rebuild(run, batch, heights, capacity, reader, prior, saved, head, trail, *, delivery, max_head):
    """Both the receipt and the following Step carry the same eleven seals."""
    return closed.rebuild(run, batch, heights, capacity, reader, prior[36], archive=prior[32:36],
                          pause52=prior[28:32], pause54=prior[24:28], pause56=prior[20:24],
                          pause58=prior[16:20], pause60=prior[12:16], pause62=prior[8:12],
                          pause64=prior[4:8], pause66=prior[:4],
                          outcome=("Helper", saved, head, trail), max_head=max_head,
                          delivery=delivery)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
