"""Read a held or confirmed delivery at 57 together with six seals."""
from . import (model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result57 as result)
from .probe import require
from .protocol import run_id


class RouteSend57(result.RouteResult57):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        return receipt.install_after_result(source, run, number=57)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend57"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start57, pause56=True)
        if view is None:
            return None
        return "RouteSend57", state, ["Quiet"], [deploy, view]


MODEL = RouteSend57(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the live phase and pending input without inferring delivery or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend57"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 17:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[16], archive=prior[12:16],
                                  pause52=prior[8:12], pause54=prior[4:8], pause56=prior[:4], max_head=26,
                                  outcome=("Helper", saved, head, trail),
                                  delivery=(queued, receipt.delivery_check(queued, events)))
        case _:
            raise ValueError("missing delivery for question 57")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
