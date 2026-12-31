"""Keep the last winning model route with its debit on a separate Spend copy."""
from copy import deepcopy
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route as routed, model_spend_supersede_worker as worker)
from .probe import require
from .protocol import check_receipt, run_id


class Recorded(routed.Routed):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "SpendRoute", '["SpendRoute"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendRoute!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["SpendOutcome"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        # Like "Send", "Route" is outside the hex deploy ID namespace.
        reservation = "archive!([index.nth(0), index.nth(1), index.nth(2),"
        for old, new in (
            (reservation, reservation[:-1] + '.set("Route", details),'),
            ("spendOutcome, checkSpend,", "spendOutcome, spendRoute, checkSpend,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (prior, route + prior),
        ):
            require(source.count(old) == 1, "unexpected routed installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal == ["SpendRoute"]:
            if actor != "runner":
                return "Ignored", state, ["Quiet"], []
            view = self.record(state, run, height)
            if view is None:
                return None
            return "SpendRoute", state, ["Quiet"], [deploy, view]
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None or result[0] != "ModelStarted":
            return result
        kind, won, effect, details = result
        count, head, saved, debit = won[4]
        index = [count, head, {**saved, "Route": deepcopy(details)}, debit]
        return kind, [*won[:4], index, *won[5:]], effect, details

    def record(self, state, run, height):
        _, _, saved, budget = state[4]
        if "Route" not in saved:
            return []
        read = self.interrupted if state[2][:1] == ["ModelJob"] else self.outcome
        pair = read(state, run, height)
        if pair is None:
            return None
        match pair:
            case [[_, _, _, _, _, [_, _, ["SupersedeModel", n, event, _, repair, _, _, "owner"]], _,
                   [_, step, [_, _, [client, start, at], recipe], debit, *_]], _] if client in model_clients.CLIENTS:
                expected = [start, ["Next", n], event, step, [repair, recipe, routed.ROUTES[client]], client, at]
                if budget == debit == [event, 2, 2, [step, start], []] and saved["Route"] == expected:
                    return [saved["Route"], pair]
        return []


MODEL = Recorded(routed.MODEL.client, routed.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Reconstruct intent without a local route, model receipt or handler log."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    ref, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["SpendRoute"])
    match view:
        case [record, [[_, _, _, _, _, [_, _, ["SupersedeModel", ["Number", 37], event, _, repair, _, _, "owner"]],
                        _, [phase, step, [_, _, [client, start, at], recipe], *_]], _] as pair] if client in model_clients.CLIENTS:
            route = routed.ROUTES[client]
            check_receipt(dict(record=record), dict(
                record=[start, ["Number", 38], event, step, [repair, recipe, route], client, at]))
        case _:
            raise ValueError("missing routed reservation")
    proof, _ = worker.rebuild_successor(run, batch, heights, capacity, [], ref, pair, settled=phase != "Ask")
    proof["second"]["model_route"] = route
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
