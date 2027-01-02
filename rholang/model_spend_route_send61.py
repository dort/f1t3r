"""Read a held or confirmed delivery at 61 together with eight seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result61 as result)
from .probe import require
from .protocol import run_id


class RouteSend61(result.RouteResult61):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return receipt.install_after_result(source, run, number=61)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend61"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 28:
            view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start61, archive=True)
        if view is None:
            return None
        return "RouteSend61", state, ["Quiet"], [deploy, view]


MODEL = RouteSend61(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the live phase and pending input without inferring delivery or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend61"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 25:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[24], archive=prior[20:24],
                                  pause52=prior[16:20], pause54=prior[12:16], pause56=prior[8:12],
                                  pause58=prior[4:8], pause60=prior[:4], max_head=28,
                                  outcome=("Helper", saved, head, trail),
                                  delivery=(queued, receipt.delivery_check(queued, events)))
        case _:
            raise ValueError("missing delivery for question 61")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
