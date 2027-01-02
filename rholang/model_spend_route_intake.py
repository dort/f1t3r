"""Check the current input and preceding sealed turns in a single runner observation."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_closed as closed)
from .probe import require
from .protocol import run_id


def install_intake(source, run, *, archive=False, pause52=False, pause54=False, pause56=False):
    """Use the same projection with the private Rest reader for each depth."""
    if pause56:
        name, reader, parent, replay = "RouteInput57", "routeInput57", "RoutePause56", "routePause56"
        depth, history = "six", "[seal, _, [_, _, events]" + ", _" * 14 + "]"
    elif pause54:
        name, reader, parent, replay = "RouteInput55", "routeInput55", "RoutePause54", "routePause54"
        depth, history = "five", "[seal, _, [_, _, events], _, _, _, _, _, _, _, _, _, _]"
    elif pause52:
        name, reader, parent, replay = "RouteInput53", "routeInput53", "RoutePause52", "routePause52"
        depth, history = "four", "[seal, _, [_, _, events], _, _, _, _, _, _]"
    elif archive:
        name, reader, parent, replay = "RouteOpening", "routeOpening", "RouteArchive", "routeArchive"
        depth, history = "three", "[seal, _, [_, _, events], _, _]"
    else:
        name, reader, parent, replay = "RouteIntake", "routeIntake", "RouteClosed", "routeClosed"
        depth, history = "two", "[seal, _, [_, _, events], _]"
    # Append one field for the longer histories to avoid another level of nesting.
    result = ("prior ++ [[facts, request, evidence, attempt, extra]]" if archive or pause52 or pause54 or pause56 else
              "[prior, [facts, request, evidence, attempt, extra]]")
    layer = Path(__file__).with_suffix(".rho").read_text()
    require(layer.count("RESULT") == 2, "expected replies with and without a recorded Pause")
    layer = layer.replace("RESULT", result)
    for key, value in (("DEPTH", depth), ("READER", reader), ("REPLAY", replay), ("HISTORY", history)):
        require(layer.count(key) == 1, "unexpected intake template")
        layer = layer.replace(key, value)
    route = last_batch.reader_route(
        run, name, f'["{name}"]',
        "@facts, @store, @job, @journal <<- cell & @index <<- archive",
        f"{reader}!(facts, store, job, journal, index, height, *result)")
    prior = f'            ["{run}", ["{parent}"]] =>'
    for old, new in ((f"{replay},", f"{replay}, {reader},"),
                     ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
        require(source.count(old) == 1, f"unexpected {parent} installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


class RouteIntake(closed.RouteClosed):
    def install(self, run, keys, *, preferred):
        return install_intake(super().install(run, keys, preferred=preferred), run)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteIntake"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteIntake", state, ["Quiet"], [deploy, view]

    def route_intake(self, state, run, height, deploy, preferred, *, winner=None,
                     pause52=False, pause54=False, pause56=False):
        live = self.route_input(state, run, height, deploy, preferred)
        if not live:
            return live
        facts, request, evidence, attempt, seal, *extra = live
        # RouteInput verified the User row, the Step (if present) and
        # the active journal. Event leaves an older result in the cell.
        counter, limit = (state[6][5], state[6][2]) if attempt else (facts[2], height)
        prior = self.prior_rest(state, run, height, deploy, preferred, counter, limit, evidence, seal,
                                winner=winner, pause52=pause52, pause54=pause54, pause56=pause56)
        if not prior:
            return prior
        current = [facts, request, evidence, attempt, extra]
        return [*prior, current] if winner is not None else [prior, current]

    def prior_rest(self, state, run, height, deploy, preferred, counter, limit, evidence, seal, *,
                   winner=None, pause52=False, pause54=False, pause56=False):
        """Check the Rest immediately before this input, including any surviving Pause height."""
        facts = state[0]
        before = ["State", ["Turn", ["Rest"]], counter, ["Past", facts[3][1][2]], ["Ready"]]
        if evidence:
            pending, trail = ["Buffered", evidence[0], []], [evidence[0], evidence[1][:4], []]
        else:
            pending, trail = [], state[7]
        copy = [before, state[1], pending, *state[3:6], [], trail, *state[8:]]
        pause = 56 if pause56 else 54 if pause54 else 52 if pause52 else None
        prior = self.route_closed(copy, run, height, deploy, preferred, winner=winner, pause_number=pause)
        if not prior:
            return prior
        events = prior[2][2]
        if prior[0] != seal or (events and events[-1][2] > limit):
            return []
        return prior


MODEL = RouteIntake(closed.MODEL.client, closed.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Recover the five archived requests and any open prompt. No Start is implied."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteIntake"])
    require(isinstance(view, list) and len(view) == 2 and isinstance(view[1], list), "missing input after Pause 48")
    return closed.rebuild(run, batch, heights, capacity, reader, view[0], live=view[1])


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
