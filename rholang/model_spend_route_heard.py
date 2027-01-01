"""Check Hear against the sealed pair without a saved archive position or Past cursor."""
from pathlib import Path

from . import (check_replies, gslt, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_paused as paused)
from .probe import require
from .protocol import check_receipt, run_id


class Heard(paused.Paused):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteHeard", '["RouteHeard"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeHeard!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RoutePaused"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routePaused, replayPaused,", "routePaused, replayPaused, routeHeard, heardBuffer,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected paused route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteHeard"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        result = self.route_heard(state, run, height, deploy, preferred)
        if result is None:
            return None
        return "RouteHeard", state, ["Quiet"], [deploy, result]

    def route_heard(self, state, run, height, deploy, preferred):
        facts, store, job = state[:3]
        match facts, job, state[4]:
            case (["State", ["Turn", ["Think"]], at, ["Past", ["Add", ["User", "query-send"],
                   ["Add", _, ["Nil"]] as tail]], ["Ready"]], ["Request", source],
                  [_, _, _, [previous, 2, 2, _, []]]) if source != previous:
                before = ["State", ["Turn", ["Rest"]], at, ["Past", tail], ["Ready"]]
            case _:
                return []
        step = gslt.reduce("agent", before, ["Event", "query-send"])
        history = self.route_paused([before, store, [], *state[3:]], run, height, deploy, preferred)
        if not history:
            return history
        if step != ["Hear", facts, ["Quiet"], []]:
            return []
        (cursor, rows), _, view, _ = history
        # The model uses linked rows. The sealed confirmation is the second row.
        hold, owner = rows[2][1][2][2:]
        sent = view[4][1][2][2]
        trail = state[7]
        match trail:
            case []:
                pass
            case [[_, old, _], [_, _, _, ["Pause", prior, _], _, ["Ask", _, _]], _] \
                    if old != source and prior != cursor[3]:
                trail = []
            case [[ref, event, "query-send"], [["Buffered", writer, a], ["Recorded", decision, b],
                  ["Ask", _, c], ["Pause", sealed, d], ["Hear", _, e]], []] \
                    if (ref == hold and event == writer == source and decision == owner and sealed == cursor[3]
                        and sent <= a <= b <= c <= d <= e <= height):
                pass
            case _:
                return []
        return [[facts, job, trail], *history]


MODEL = Heard(paused.MODEL.client, paused.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Recover the two prior grants and the observed input, never a Start for it."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteHeard"])
    return recover_input(run, batch, heights, reader, view, capacity=capacity)


def recover_input(run, batch, heights, reader, view, *, capacity, extra_writers=(), min_head=18, max_head=19):
    """Check the Hear prefix, including any later writers from the same observation."""
    at = heights[-1][2]
    match view:
        case [[facts, ["Request", str(source)], trail], [cursor, _], _, _, _]:
            check_receipt(dict(facts=facts), dict(facts=["State", ["Turn", ["Think"]], ["At", ["Number", 43]],
                                                       ["Past", [["User", "query-send"], cursor]], ["Ready"]]))
        case _:
            raise ValueError("missing input after Pause")
    writers = [source, *extra_writers]
    if trail != []:
        match trail:
            case [[hold, event, "query-send"], [["Buffered", writer, a], ["Recorded", decision, b],
                  ["Ask", local, c], ["Pause", sealed, d], ["Hear", resumed, e]], []]:
                writers.extend([local, resumed])
            case _:
                raise ValueError("invalid Buffer path")
    # A Note or report for 43 can append slot 19 before SpendPrior.
    # A replay from the outcome already saw 19 and cannot accept a regression.
    proof = paused.recover_pair(run, batch, heights, reader, view[1:], capacity=capacity,
                                extra_writers=writers, min_head=min_head, max_head=max_head)
    if trail != []:
        second = proof["second"]
        sent = second["delivery"][2]
        require(all(type(t) is int for t in (a, b, c, d, e)) and sent <= a <= b <= c <= d <= e <= at,
                "invalid Buffer heights")
        check_receipt(dict(events=[event, writer], writers=[hold, decision, sealed]),
                      dict(events=[source, source], writers=[*second["delivery_status"][2:], cursor[3]]))
    proof["heard"] = dict(observed=at, number=43, source=source, checkpoint=cursor, buffer=trail)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
