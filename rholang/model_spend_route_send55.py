"""Read a held or confirmed delivery at 55 together with five seals."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result55 as result)
from .probe import require
from .protocol import run_id


class RouteSend55(result.RouteResult55):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteSend55", '["RouteSend55"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeSend55!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteResult55"]] =>'
        layer = receipt.receipt_layer(pause54=True)
        for old, new in (("routeResult55,", "routeResult55, routeSend55,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteResult55 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend55"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start55, pause54=True)
        if view is None:
            return None
        return "RouteSend55", state, ["Quiet"], [deploy, view]


MODEL = RouteSend55(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the live phase and pending input without inferring delivery or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend55"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 13:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[12], archive=prior[8:12],
                                  pause52=prior[4:8], pause54=prior[:4], max_head=25,
                                  outcome=("Helper", saved, head, trail),
                                  delivery=(queued, receipt.delivery_check(queued, events)))
        case _:
            raise ValueError("missing delivery for question 55")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
