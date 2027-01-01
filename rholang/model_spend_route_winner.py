"""Check the winning first debit and the surviving journals after Start 49."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_spend_audit as audit,
               model_spend_route_claim as claimed, model_spend_route_closed as closed,
               model_spend_route_intake as intake)
from .probe import require
from .protocol import run_id


class RouteWinner(intake.RouteIntake):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteWinner", '["RouteWinner"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeWinner!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteIntake"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        for old, new in (("routeClosed, routeIntake,", "routeClosed, routeIntake, routeWinner,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteIntake installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteWinner"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_winner(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteWinner", state, ["Quiet"], [deploy, view]

    def route_winner(self, state, run, height, deploy, preferred):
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
        prior = self.prior_rest(copy, run, height, deploy, preferred, ["At", number],
                                fields[1] - model_clients.WINDOW, trail, seal)
        if not prior:
            return prior
        return [saved, claim, trail, prior]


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
