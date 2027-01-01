"""Recover delivery 47 before Step, even if a new Buffer replaced its input journal."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_result as result)
from .probe import require
from .protocol import run_id


def receipt_layer(*, transit=False, archive=False, pause52=False, pause54=False):
    """Check the same live delivery at each depth of the private replay."""
    grant = 'grant, ["Unreported", _, _, _, _, attempt], trail'
    if pause54:
        reader, replay = "routeSend55", "routeStart55"
        pattern = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                   f"[initial, oldest, prior, _], [{grant}]]")
        intact = "result.slice(0, 13) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[initial, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif pause52:
        reader, replay = "routeSend53", "routeStart53"
        pattern = ("[seal, repeated, local, _, older, first, rest, _, "
                   f"[early, oldest, prior, _], [{grant}]]")
        intact = "result.slice(0, 9) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[early, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif archive:
        reader, replay = "routeSend", "routeReservation"
        pattern = f"[seal, repeated, local, _, [older, first, rest, _], [{grant}]]"
        intact = "result.slice(0, 5) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif transit:
        reader, replay = "routeTransit", "routeWinner"
        pattern = f"[{grant}, [seal, older, rest, _]]"
        intact = "[saved, view.nth(1), [trail, [], proof.nth(2)], result.nth(3)]"
        displaced = ('[saved, view.nth(1), [["Unknown"], queued, proof.nth(2)], '
                     '[seal, older, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    else:
        reader, replay = "routeReceipt", "routeGrant"
        pattern = f"[{grant}, seal]"
        intact = "view ++ [[trail, [], proof.nth(2)]]"
        displaced = 'view ++ [[["Unknown"], queued, proof.nth(2)]]'
    bound = "== 25" if pause54 else "== 24" if pause52 else "> 1"
    layer = Path(__file__).with_suffix(".rho").read_text()
    for key, value in (("READER", reader), ("REPLAY", replay), ("PATTERN", pattern),
                       ("INTACT", intact), ("DISPLACED", displaced), ("BOUND", bound)):
        require(layer.count(key) == 1, "unexpected delivery template")
        layer = layer.replace(key, value)
    return layer


class RouteReceipt(result.RouteResult):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteReceipt", '["RouteReceipt"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeReceipt!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteResult"]] =>'
        layer = receipt_layer()
        for old, new in (("routeGrant, routeResult,", "routeGrant, routeResult, routeReceipt,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteResult installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteReceipt"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_receipt(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteReceipt", state, ["Quiet"], [deploy, view]

    def route_receipt(self, state, run, height, deploy, preferred, *,
                      winner=None, archive=False, pause52=False, pause54=False):
        head = state[4][0]
        if head <= 1 or (pause52 and head != 24) or (pause54 and head != 25):
            return []
        view = self.route_helper(state, run, height, deploy, preferred)
        if not view:
            return view
        match view:
            case [saved, [_, count, [previous, [_, ["ModelNote", fields, base, context, offer, _, _],
                  ["helper", sender, sent], [_, debit]]], _, phase], [_, [_, _, head, _, _]]] if count == head:
                pass
            case _:
                return []
        match state[2], state[6], state[7]:
            case ["Held", _, _, _], [[hold, a]], trail:
                queued, events = [], [["Held", hold, a]]
            case [], [[hold, a], [owner, b]], trail:
                queued, events = [], [["Held", hold, a], ["Recorded", owner, b]]
            case ["Buffered", queued, _], [], [ref, events, []] if queued == ref:
                trail = []
            case _:
                return []
        if not valid_delivery(phase, sender, sent, height, saved[2], queued, events):
            return []
        # Only the old journal can be replayed. An empty prefix after
        # Buffer checks the request but proves nothing about Resume.
        copy = [*state[:6], [], trail, *state[8:]]
        frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        replay = self.replay_grant(copy, run, height, deploy, preferred, ["Helper", view],
                                   previous, debit, frozen, winner=winner)
        if not replay:
            return replay
        if winner is None:
            return [*view, [["Unknown"] if queued else replay[2], queued, events]]
        _, _, _, evidence, prior = replay
        journal = [["Unknown"] if queued else evidence, queued, events]
        history = archive or pause52 or pause54
        if queued:
            # The empty prefix was enough to check the bytes. It cannot
            # establish an Event at any input or an empty job at Rest.
            prior = displaced_history(prior) if history else displaced_turn(prior)
        return [*prior, saved, view[1], journal] if history else [saved, view[1], journal, prior]


MODEL = RouteReceipt(result.MODEL.client, result.MODEL.cutoff)


def displaced_history(history):
    """The oldest pair stays nested. Each subsequent turn contributes four fields."""
    turns = []
    for offset in range(0, len(history) - 1, 4):
        turns.extend(displaced_turn(history[offset:offset + 4]))
    return [*turns, displaced_turn(history[-1])]


def displaced_turn(turn):
    latest, older, rest, _ = turn[:4]
    return [latest, older, [rest[0], ["Unknown"], ["Unknown"]], ["Unknown"]]


def valid_delivery(phase, sender, sent, height, source, queued, events):
    match phase, events:
        case ["Held", winner, hold], [first]:
            limit = height
        case ["OwnerConfirmed", winner, hold, owner], [first, ["Recorded", writer, at]] \
                if writer == owner and type(at) is int and at <= height:
            limit = at
        case _:
            return False
    match first:
        case [kind, str(writer), at] if type(at) is int and sent <= at <= limit and winner == sender:
            return ((kind == "Held" and queued == [] and writer == hold)
                    or (kind == "Buffered" and queued == [hold, writer, "query-send"] and writer not in (hold, source)))
    return False


def recover(run, batch, heights, *, capacity):
    """Pin the helper phase and the surviving writers before any later reads."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteReceipt"])
    match view:
        case [_, _, _, [trail, queued, events]]:
            pass
        case _:
            raise ValueError("missing delivery for question 47")

    return result.rebuild(run, batch, heights, capacity, reader, ["Helper", view[:3], trail],
                          delivery=delivery_check(queued, events))


def delivery_check(queued, events):
    def check_delivery(item, writers):
        phase = item["delivery_status"]
        _, sender, sent = item["delivery"]
        require(valid_delivery(phase, sender, sent, item["observed"], item["event"], queued, events),
                "invalid delivery evidence")
        writers.extend(phase[1:])
        if queued:
            writers.append(queued[1])
        item.update(pending_input=queued, delivery_events=events)

    return check_delivery


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
