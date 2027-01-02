"""Recover the input to 47 and the local Ask at 48 from one observation."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_flat, model_past, model_spend_audit as audit,
               model_spend_route_answer as answer, model_spend_route_receipt as receipt,
               model_spend_route_result as result)
from .probe import require
from .protocol import run_id


def following_layer(*, local=False, archive=False, number=None):
    """All local Asks replay the same Step. Only the preceding delivery proof changes."""
    journal = '[input, _, [first, ["Recorded", owner, confirmed]]]'
    bound = "not (when > height)"
    if number is not None:
        # Each later Pause prepends two seals, its journal and the input
        # trail. Pass those fields through in order, including Unknown.
        turns = ("latest, repeated, local, evidence", "older, earlier, rest, source",
                 "early, middle, past, original")
        for n in range(number - 8, 50, -2):
            turns += (f"latest{n}, previous{n}, journal{n}, input{n}",)
        turns += ("initial, previous50, journal50, input50",)
        depth, head = {54: (2, 24), 56: (3, 25), 58: (4, 26), 60: (5, 27), 62: (6, 28),
                       64: (7, 29), 66: (8, 30), 68: (9, 31), 70: (10, 32)}[number]
        bound += f' and number == ["Number", {number}] and index.nth(0) == {head}'
        reader, replay = f"routeAsk{number}", f"routeSend{number - 1}"
        prefix = ", ".join((*turns[:depth], "prior, grant, head"))
        delivery = prefix + ", " + journal
    elif archive:
        bound += ' and number == ["Number", 52] and index.nth(0) == 23'
        reader, replay = "routeAsk52", "routeSend"
        prefix = "latest, repeated, local, evidence, prior, grant, head"
        delivery = f"{prefix}, {journal}"
    else:
        reader, replay = ("routeLocal", "routeTransit") if local else ("routeFollowing", "routeReceipt")
        prefix = "grant, head, seal"
        delivery = f"grant, head, {journal}, seal" if local else f"{prefix}, {journal}"
    layer = Path(__file__).with_suffix(".rho").read_text()
    for key, value in (("READER", reader), ("REPLAY", replay), ("DELIVERY", delivery),
                       ("PREFIX", prefix), ("BOUND", bound)):
        require(layer.count(key) == 1, "unexpected local Ask template")
        layer = layer.replace(key, value)
    return layer


def install_after_send(source, run, *, number):
    """Add one runner peek for the Step immediately after a confirmed delivery."""
    name, reader = f"RouteAsk{number}", f"routeAsk{number}"
    route = last_batch.reader_route(
        run, name, f'["{name}"]',
        "@facts, @store, @job, @journal <<- cell & @index <<- archive",
        f"{reader}!(facts, store, job, journal, index, height, *result)")
    prior = f'            ["{run}", ["RouteSend{number - 1}"]] =>'
    replay = f"routeSend{number - 1},"
    layer = following_layer(number=number)
    for old, new in ((replay, f"{replay} {reader},"),
                     ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
        require(source.count(old) == 1, f"unexpected RouteSend{number - 1} installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


class RouteFollowing(receipt.RouteReceipt):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteFollowing", '["RouteFollowing"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeFollowing!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteReceipt"]] =>'
        layer = following_layer()
        for old, new in (("routeResult, routeReceipt,", "routeResult, routeReceipt, routeFollowing,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteReceipt installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteFollowing"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_following(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteFollowing", state, ["Quiet"], [deploy, view]

    def route_following(self, state, run, height, deploy, preferred, *,
                        winner=None, archive=False, pause52=False, pause54=False, pause56=False, pause58=False,
                        pause60=False, pause62=False, pause64=False, pause66=False, pause68=False):
        facts, store, job = state[:3]
        match facts:
            case ["State", ["NoTurn"], _, ["Past", rows], ["Model", number]]:
                before = ["State", ["Turn", ["Think"]], ["At", number], ["Past", rows], ["Ready"]]
            case _:
                return []
        match job, state[6], state[7]:
            case [], [a, b, [step, at]], [ref, path, ["Ask", _, _, _, _, _]]:
                marker, trail = [a, b], [ref, path, []]
            case [], [a, b, [step, at]], trail:
                marker = [a, b]
            case ["Buffered", _, []], [], [ref, [a, b, ["Ask", step, at]], []]:
                marker, trail = [], [ref, [a, b], []]
            case _:
                return []
        # Replay the controller, including the independent result slot.
        # Merely deleting that slot would accept a different local writer.
        copy = [before, *state[1:6], marker, trail, *state[8:]]
        replay = super().transition(copy, "agent", ["Step"], step, run=run, height=at, preferred=preferred)
        if at > height or replay != ("Ask", state, ["AskModel", number, ["Context", store, [], rows]], []):
            return []
        if pause68 and (model_flat.pack(number) != ["Number", 70] or state[4][0] != 32):
            return []
        if pause66 and (model_flat.pack(number) != ["Number", 68] or state[4][0] != 31):
            return []
        if pause64 and (model_flat.pack(number) != ["Number", 66] or state[4][0] != 30):
            return []
        if pause62 and (model_flat.pack(number) != ["Number", 64] or state[4][0] != 29):
            return []
        if pause60 and (model_flat.pack(number) != ["Number", 62] or state[4][0] != 28):
            return []
        if pause58 and (model_flat.pack(number) != ["Number", 60] or state[4][0] != 27):
            return []
        if pause56 and (model_flat.pack(number) != ["Number", 58] or state[4][0] != 26):
            return []
        if pause54 and (model_flat.pack(number) != ["Number", 56] or state[4][0] != 25):
            return []
        if pause52 and (model_flat.pack(number) != ["Number", 54] or state[4][0] != 24):
            return []
        if archive and (model_flat.pack(number) != ["Number", 52] or state[4][0] != 23):
            return []
        # Each numbered reader has already checked its head. The
        # receipt must keep the entire prefix even after Buffer.
        history = (archive or pause52 or pause54 or pause56 or pause58 or pause60 or pause62 or
                   pause64 or pause66 or pause68)
        view = self.route_receipt(copy, run, height, deploy, preferred, winner=winner, archive=history)
        if not view:
            return view
        if winner is not None and not history:
            # RouteTransit carries the journal before the pair of seals.
            grant, head, journal, prior = view
            view = [grant, head, prior, journal]
        match view:
            case [*prefix, [source, _, [first, ["Recorded", _, confirmed] as recorded]]] if confirmed <= at:
                return [*prefix, [number, job, [first, recorded, ["Ask", step, at]]], source]
        return []


MODEL = RouteFollowing(receipt.MODEL.client, receipt.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep both writers pinned to the same reply even if Pause wins during recovery."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteFollowing"])
    local, delivery = checked_local(view, 48, heights[-1][2])
    proof = result.rebuild(run, batch, heights, capacity, reader, ["Helper", view[:3], view[4]],
                           delivery=delivery, max_head=22)
    return dict(proof, local=local)


def checked_local(view, number, at):
    """Pin the local writer and any Buffer writer alongside all earlier writers."""
    require(isinstance(view, list) and len(view) == 5, f"missing local Ask after delivery of {number - 1}")
    extra = []
    local = answer.checked_step(view[:4], number, at, extra)

    def delivery(item, writers):
        writers.extend([*item["delivery_status"][1:], *extra])
        item.update(pending_input=local["job"][1] if local["job"] else [], delivery_events=local["events"][:2])

    return local, delivery


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
