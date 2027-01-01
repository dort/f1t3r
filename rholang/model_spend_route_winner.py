"""Check the winning first debit and the surviving journals after Start 49."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_claim as claimed, model_spend_route_closed as closed,
               model_spend_route_intake as intake)
from .probe import require
from .protocol import run_id


def install_winner(source, run, *, archive=False, pause52=False, pause54=False, pause56=False):
    """Keep the live grant check identical at each depth of the private Rest."""
    if pause56:
        name, reader, parent, replay = "RouteStart57", "routeStart57", "RouteInput57", "routePause56"
        history = "[seal, _, [_, _, events]" + ", _" * 14 + "]"
    elif pause54:
        name, reader, parent, replay = "RouteStart55", "routeStart55", "RouteInput55", "routePause54"
        history = "[seal, _, [_, _, events], _, _, _, _, _, _, _, _, _, _]"
    elif pause52:
        name, reader, parent, replay = "RouteStart53", "routeStart53", "RouteInput53", "routePause52"
        history = "[seal, _, [_, _, events], _, _, _, _, _, _]"
    elif archive:
        name, reader, parent, replay = "RouteReservation", "routeReservation", "RouteOpening", "routeArchive"
        history = "[seal, _, [_, _, events], _, _]"
    else:
        name, reader, parent, replay = "RouteWinner", "routeWinner", "RouteIntake", "routeClosed"
        history = "[seal, _, [_, _, events], _]"
    result = ("prior ++ [[saved, view.nth(1), trail]]" if archive or pause52 or pause54 or pause56 else
              "[saved, view.nth(1), trail, prior]")
    route = last_batch.reader_route(
        run, name, f'["{name}"]',
        "@facts, @store, @job, @journal <<- cell & @index <<- archive",
        f"{reader}!(facts, store, job, journal, index, height, *result)")
    prior = f'            ["{run}", ["{parent}"]] =>'
    layer = Path(__file__).with_suffix(".rho").read_text()
    for key, value in (("READER", reader), ("REPLAY", replay), ("HISTORY", history),
                       ("RESULT", result), ("WINDOW", str(model_clients.WINDOW))):
        require(layer.count(key) == (2 if key == "RESULT" else 1), "unexpected winner template")
        layer = layer.replace(key, value)
    parent_reader = "r" + parent[1:]
    for old, new in ((f"{parent_reader},", f"{parent_reader}, {reader},"),
                     ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
        require(source.count(old) == 1, f"unexpected {parent} installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


class RouteWinner(intake.RouteIntake):
    def install(self, run, keys, *, preferred):
        return install_winner(super().install(run, keys, preferred=preferred), run)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteWinner"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteWinner", state, ["Quiet"], [deploy, view]

    def route_winner(self, state, run, height, deploy, preferred, *, archive=False,
                     pause52=False, pause54=False, pause56=False):
        live = self.route_grant(state, run, height, deploy, preferred)
        if not live:
            return live
        saved, claim, trail, seal = live
        index = state[4]
        if saved[0] in index[2]:
            return []
        _, (_, _, _, old, (_, (_, _, _, (_, spent)))) = seal
        fields, _, (_, number, _) = claim[5]
        prior_index = [*index[:2], dict(index[2], Route=old), spent]
        copy = [*state[:4], prior_index, *state[5:]]
        # The private Rest checks the preceding winner one level down.
        if pause56:
            replay = self.replay_start55
        elif pause54:
            replay = self.replay_start53
        elif pause52:
            replay = self.replay_reservation
        else:
            replay = self.route_winner if archive else None
        prior = self.prior_rest(copy, run, height, deploy, preferred, ["At", number],
                                fields[1] - model_clients.WINDOW, trail, seal, winner=replay,
                                pause52=pause52, pause54=pause54, pause56=pause56)
        if not prior:
            return prior
        return [*prior, [saved, claim, trail]] if replay else [saved, claim, trail, prior]


MODEL = RouteWinner(intake.MODEL.client, intake.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Recover the spent request without inferring a provider arrival or authorizing a repeat."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteWinner"])
    match view:
        case [saved, claim, trail, prior]:
            grant, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                expected_head=21, number=49, page=18)
        case _:
            raise ValueError("missing grant after Pause 48")
    return closed.rebuild(run, batch, heights, capacity, reader, prior, winner=(grant, frozen, trail))


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
