"""Check a displaced seal against one later snapshot, even after the next Pause."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_spend_audit as audit,
               model_spend_route_answer as answer, model_spend_route_next as following,
               model_spend_route_rest as rest, model_spend_route_sealed as sealed)
from .probe import require
from .protocol import check_receipt


class RouteChange(rest.RouteRest):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteChange", '["RouteChange"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeChange!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteRest"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeStep, routeRest,", "routeStep, routeRest, routeChange,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteRest installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteChange"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_change(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteChange", state, ["Quiet"], [deploy, view]

    def route_change(self, state, run, height, deploy, preferred):
        facts, _, job = state[:3]
        match facts[1], job:
            case _, ["Reported", *_]:
                phase, selected = "Held", self.route_next
            case _, ["Offered", _]:
                phase, selected = "Offered", self.route_answer
            case ["NoTurn"], _:
                phase, selected = "Step", self.route_step
            case ["Turn", ["Rest"]], _:
                phase, selected = "Rest", self.route_rest
            case _:
                phase, selected = "Helper", self.route_helper
        view = selected(state, run, height, deploy, preferred)
        if not view:
            return view
        if phase != "Rest":
            return [phase, view]
        ((_, rows), (_, count, *_)), _ = view
        # Restore the rows inside the new page only for the earlier
        # checkpoint lookup. The archive remains the one we peeked.
        before = [*facts[:3], ["Past", rows], facts[4]]
        previous = self.route_sealed([before, *state[1:]], run, count - 1, height, deploy, preferred)
        if not previous:
            return previous
        return [phase, view, previous]


MODEL = RouteChange(rest.MODEL.client, rest.MODEL.cutoff)


def checked_change(run, read, heights, item, view, writers, bound, **limits):
    """The later Note or report must explain the change. The later helper may have won since."""
    reader, changed = audit.checked_read(run, read, ["RouteChange"])
    at = heights[-1][2]
    match changed:
        case ["Rest", [latest, journal], repeated]:
            later, _, _, added = sealed.checked_seal(run, reader, at, latest, position=21, max_head=21)
            if limits.get("pinned_grant") is not None:
                # The first observation already registered the Start.
                # check_successor compares both writers with that observation.
                added.remove(later["key"][1])
            writers.extend(added)
            rest.check_rest(later, journal, writers)
            following.check_predecessor(item, later, later["base"], later["context"])
            check_receipt(dict(value=later["value"], prediction=later["prediction"]),
                          dict(value=item["value"], prediction=item["prediction"]))
            require(later["at"] <= bound, "sealed Note after observed change")
            answer.check_successor(later, writers, later["at"], **limits)
        case [("Held" | "Offered" | "Helper" | "Step") as phase, [grant, outcome, repeated, *extra] as live]:
            writers.append(reader)
            if phase == "Step":
                answer.checked_step(live, 48, at, writers)
            else:
                require(not extra, "unexpected local Step")
            name = "RouteNext" if phase == "Held" else "RouteAnswer"
            helper = at if phase in ("Helper", "Step") else None
            answer.check_outcome(run, reader, at, name, grant, outcome, item, writers, helper, bound, **limits)
        case _:
            raise ValueError("missing change at 21")
    check_receipt(dict(seal=repeated), dict(seal=[view[0], [at, 20, 21, *view[1][3:]]]))


def recover(run, batch, heights, *, capacity):
    return rest.reconstruct(run, batch, heights, capacity, rest=True, change=checked_change)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
