"""Recover delivery at 53 and four sealed turns, even after Buffer 55."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_receipt as receipt,
               model_spend_route_result53 as result)
from .probe import require
from .protocol import run_id


class RouteSend53(result.RouteResult53):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteSend53", '["RouteSend53"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeSend53!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteResult53"]] =>'
        layer = receipt.receipt_layer(pause52=True)
        for old, new in (("routeResult53,", "routeResult53, routeSend53,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteResult53 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteSend53"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_receipt(state, run, height, deploy, preferred, winner=self.replay_start53, pause52=True)
        if view is None:
            return None
        return "RouteSend53", state, ["Quiet"], [deploy, view]


MODEL = RouteSend53(result.MODEL.client, result.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Pin the first delivery observation. Only an independent log can establish arrival."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteSend53"])
    match view:
        case [*prior, saved, head, [trail, list(queued), events]] if len(prior) == 9:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[8], archive=prior[4:8],
                                  pause52=prior[:4], outcome=("Helper", saved, head, trail), max_head=24,
                                  delivery=(queued, receipt.delivery_check(queued, events)))
        case _:
            raise ValueError("missing delivery for question 53")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
