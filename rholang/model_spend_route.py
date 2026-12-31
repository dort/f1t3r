"""Separate SpendOutcome installation with one fixed fake destination per signer."""
from contextlib import closing
from types import MappingProxyType

from . import check_replies, model_clients, model_spend_outcome as original, model_spend_supersede_worker as worker
from .probe import require

# Public fixture identifiers include a generation. No endpoint or key in a command.
ROUTES = MappingProxyType({"clientA": "East1", "clientB": "West1"})


class Routed(original.Outcome):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        # Keep the five-part command so entry still performs checkSpend.
        # Compare the complete last field before reserveModel takes archive.
        guard = " or\n                     ".join(
            f'(actor == "{role}" and signal == ["StartModel", n, input, ask, [store.nth(1), recipe, "{route}"]])'
            for role, route in ROUTES.items())
        for old, new in (
            (self.start_guard, f"({guard})"),
            ("[identity, n, input, ask, [store.nth(1), recipe], actor, height], *out)",
             "[identity, n, input, ask, signal.nth(4), actor, height], *out)"),
        ):
            require(source.count(old) == 1, "unexpected SpendOutcome reservation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal[:1] == ["StartModel"]:
            match signal:
                case [_, number, event, step, [repair, recipe, route]] if actor in ROUTES and route == ROUTES[actor]:
                    signal = ["StartModel", number, event, step, [repair, recipe]]
                case _:
                    return "Ignored", state, ["Quiet"], []
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None or result[0] != "ModelStarted":
            return result
        kind, won, effect, details = result
        return kind, won, effect, [*details[:4], [*details[4], ROUTES[actor]], *details[5:]]


MODEL = Routed(original.MODEL.client, original.MODEL.cutoff)


def live_start(before, batch, *, capacity, current_route):
    """Check the local route before Start 38 and again before yielding the one mock exchange."""
    yield from on_route(before, worker.live_start(before, batch, capacity=capacity), current_route)


def on_route(before, session, current_route):
    """Bind a cold session to its own fixed destination across the walk and settlement."""
    client = before["client"]
    require(client in ROUTES and current_route() == ROUTES[client], "wrong route before Start")
    route = ROUTES[client]
    with closing(session) as live:
        *prefix, version = next(live)
        require(current_route() == route, "route changed during recovery")
        own, receipt, after = yield [*prefix, [*version, route]]
        # Check the route before projecting the receipt for the original
        # worker, which checks the entire win, question and fresh confirmation.
        match receipt:
            case {"details": [writer, number, event, step, [repair, recipe, target], holder, at]} if target == route:
                original_details = [writer, number, event, step, [repair, recipe], holder, at]
            case _:
                raise ValueError("missing or foreign route in Start receipt")
        request = live.send((own, dict(receipt, details=original_details), after))
        require(current_route() == route, "route changed after Start")
        response = yield route, request
        yield live.send(response)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
