"""Preserve each model reservation beside the immutable outcome on a separate Spend copy."""
from copy import deepcopy
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_past,
               model_past_repair_worker as repair_worker, model_spend_audit as audit, model_spend_route as routed,
               model_spend_route_record as record, model_spend_supersede_worker as worker)
from .probe import require
from .protocol import check_receipt, run_id


class History(record.Recorded):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteHistory", '["RouteHistory", position]', "@index <<- archive",
            "routeHistory!(index, position, height, *result)")
        prior = f'            ["{run}", ["SpendRoute"]] =>'
        save = '@[*notes, pair]!([key, index.nth(1), record, [body, index.nth(3)]]) |'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (
            ("notes, sends, confirmations,", "notes, sends, routes, confirmations,"),
            (save, save + '\n          @[*routes, pair]!(index.nth(2).get("Route")) |'),
            ("spendRoute, checkSpend,", "spendRoute, routeHistory, checkSpend,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (prior, route + prior),
        ):
            require(source.count(old) == 1, "unexpected route record installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) == 2 and signal[0] == "RouteHistory":
            if actor != "runner":
                return "Ignored", state, ["Quiet"], []
            view = historical(state[4], state[5], signal[1], height)
            if view is None:
                return None
            return "RouteHistory", state, ["Quiet"], [deploy, view]
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None or result[1][4][0] == state[4][0]:
            return result
        kind, after, effect, details = result
        count, _, saved, _ = state[4]
        slots = after[5]
        routes = slots.get("routes", {})
        require(after[4][0] == count + 1 and count + 1 not in routes, "duplicate route position")
        slots = {**slots, "routes": {**routes, count + 1: deepcopy(saved["Route"])}}
        return kind, [*after[:5], slots, *after[6:]], effect, details


def historical(index, slots, position, height):
    """A missing private send, Note or route suspends the peek. A mismatch returns empty."""
    if type(position) is not int or not 0 < position <= index[0]:
        return []
    try:
        details = slots["routes"][position]
        match details:
            case [start, number, event, step, [repair, recipe, route], client, at]:
                slot = model_allowance.lookup(index, slots, [position, step, start])
            case _:
                return []
    except KeyError:
        return None
    match slot:
        case [_, [ask, ["ModelNote", [_, _, claim, encoding], _, ["Context", [_, base, _, _, _], question, _],
              ["send.0", "fixture", source, writer, n, version, _, _], _, noted], _, [_, [input_id, used, 2, key, []]]]]:
            if (client in model_clients.CLIENTS and routed.ROUTES[client] == route and claim == [client, start, at]
                    and encoding == recipe and question == ["Question", event, step] and base == repair == version
                    and ask == step == writer and source == event == input_id and n == number
                    and at <= noted <= height and used in (1, 2) and key == [step, start]):
                return [height, position, index[0], details, slot]
    return []


MODEL = History(record.MODEL.client, record.MODEL.cutoff)


def checked_note(view, observed):
    """Check Note 16's reservation and extract its link to the report at 15."""
    match view:
        case [_, _, count, saved, [[old, first], [step, ["ModelNote", [_, _, [client, start, at], recipe],
              _, ["Context", [_, repair, _, _, _], ["Question", event, _], _], _, _, _], _, _] as entry]] \
                if client in model_clients.CLIENTS:
            route = routed.ROUTES[client]
            require(type(count) is int and 16 <= count < 2**63, "missing historical position")
            expected = [start, ["Number", 38], event, step, [repair, recipe, route], client, at]
            check_receipt(dict(header=view[:2], saved=saved), dict(header=[observed, 16], saved=expected))
        case _:
            raise ValueError("missing historical reservation")
    pin = [15, old, first]
    repair_worker.repair_key(pin)
    return count, pin, entry, route, at


def recover(run, batch, heights, *, capacity):
    """Audit the fixture's archived Note 16, without a Step, Start or saved client receipt."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, view = audit.checked_read(run, read, ["RouteHistory", 16])
    count, pin, entry, route, at = checked_note(view, heights[-1][2])
    ref, pair = audit.checked_read(run, read, ["SpendPrior", pin])
    # A newer Note may settle between these reads. Only the release and
    # its previous pair share the second height. Never substitute a new head.
    match pair:
        case [[_, _, current, *_], _] if type(current) is int and count <= current < 2**63:
            pass
        case _:
            raise ValueError("regressed route history")
    writers = [reader, ref]
    release, prior, answer, confirmed = worker.checked_pair(run, ref, heights[-1][2], current, pair, writers)
    check_receipt(dict(pin=release[1]), dict(pin=pin))
    proof = worker.rebuild_archived(run, batch, heights, capacity, release, prior, answer, confirmed,
                                    writers, entry, note_observed=view[0])
    proof["second"].update(started=at, model_route=route, route_observed=view[0])
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
