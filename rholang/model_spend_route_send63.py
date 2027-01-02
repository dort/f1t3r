"""Read a held or confirmed delivery at 63 together with nine seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result63 as result)
from .probe import require
from .protocol import run_id


class RouteSend63(result.RouteResult63):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return receipt.install_after_result(source, run, number=63)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend63"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 29:
            view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start63, archive=True)
        if view is None:
            return None
        return "RouteSend63", state, ["Quiet"], [deploy, view]


MODEL = RouteSend63(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the live phase and pending input without inferring delivery or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend63"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 29:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[28], archive=prior[24:28],
                                  pause52=prior[20:24], pause54=prior[16:20], pause56=prior[12:16],
                                  pause58=prior[8:12], pause60=prior[4:8], pause62=prior[:4],
                                  outcome=("Helper", saved, head, trail), max_head=29,
                                  delivery=(queued, receipt.delivery_check(queued, events)))
        case _:
            raise ValueError("missing delivery for question 63")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
