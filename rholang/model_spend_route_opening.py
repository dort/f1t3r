"""Recover input 51 and its optional open Ask from the same peek as three sealed turns."""
from . import (model_clients, model_past, model_spend_audit as audit, model_spend_route_archive as archive,
               model_spend_route_closed as closed, model_spend_route_intake as intake)
from .probe import require
from .protocol import run_id


class RouteOpening(archive.RouteArchive):
    def install(self, run, keys, *, preferred):
        return intake.install_intake(super().install(run, keys, preferred=preferred), run, archive=True)

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteOpening"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_intake(state, run, height, deploy, preferred, winner=self.route_winner)
        if view is None:
            return None
        return "RouteOpening", state, ["Quiet"], [deploy, view]


MODEL = RouteOpening(archive.MODEL.client, archive.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Check the journal that survived Pause 50 before expanding the new prompt."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteOpening"])
    match view:
        case [latest, repeated, local, trail, prior, list(live)]:
            return closed.rebuild(run, batch, heights, capacity, reader, prior, live=live,
                                  archive=[latest, repeated, local, trail], max_head=23)
        case _:
            raise ValueError("missing input after Pause 50")


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
