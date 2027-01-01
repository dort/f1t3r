"""Recover outcome 24 with the input at 53 and all four preceding seals."""
from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed, model_spend_route_result as result,
               model_spend_route_start53 as started)
from .probe import require
from .protocol import run_id


class RouteResult53(started.RouteStart53):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteResult53", '["RouteResult53"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeResult53!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteStart53"]] =>'
        layer = result.result_layer(pause52=True)
        for old, new in (("routeStart53,", "routeStart53, routeResult53,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteStart53 installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteResult53"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = []
        if state[4][0] == 24:
            view = self.route_result(state, run, height, deploy, preferred, winner=self.replay_start53)
            if view is None:
                return None
        return "RouteResult53", state, ["Quiet"], [deploy, [*view[4], *view[:4]] if view else []]

    def replay_start53(self, state, run, height, deploy, preferred):
        """Pass the private grant to RouteResult with its checked Pause 52 prefix."""
        replay = self.route_winner(state, run, height, deploy, preferred, pause52=True)
        return [*replay[9], replay[:9]] if replay else replay


MODEL = RouteResult53(started.MODEL.client, started.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Retain the first outcome while verifying history at head 24."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteResult53"])
    match view:
        case [*prior, phase, saved, head, trail] if len(prior) == 9:
            return closed.rebuild(run, batch, heights, capacity, reader, prior[8], archive=prior[4:8],
                                  pause52=prior[:4], outcome=(phase, saved, head, trail), max_head=24)
        case _:
            raise ValueError("missing outcome after Start 53")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
