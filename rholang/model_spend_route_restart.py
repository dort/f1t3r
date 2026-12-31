"""Reconstruct both requests from a second NoReply. Neither reservation proves arrival."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_past_repair_worker as repair,
               model_past_worker as past, model_release_refusal, model_spend_audit as audit,
               model_spend_route as routed, model_spend_route_decision as decision, model_spend_route_fresh as fresh)
from .probe import require
from .protocol import run_id


def report_route(saved, number, event, step, version, fields):
    match fields:
        case ["clientA", _, [client, start, at], recipe] if client in routed.ROUTES:
            if saved == [start, number, event, step, [version, recipe, routed.ROUTES[client]], client, at]:
                return saved
    return []


class Restart(decision.Decided):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteRestart", '["RouteRestart"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeRestart!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteDecision"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeDecision, checkSpend,", "routeDecision, reportRoute, routeRestart, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route decision installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteRestart"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_restart(state, run, height)
        if view is None:
            return None
        return "RouteRestart", state, ["Quiet"], [deploy, view]

    def route_restart(self, state, run, height):
        count, _, records, _ = state[4]
        if count <= 4 or "Route" not in records:
            return []
        release = model_release_refusal.read_release(state[:8], run, "NoReply", height)
        match release:
            case None:
                return None
            case [_, [position, step, _], _, _,
                  [_, ["ModelReport", [fields, _, ["AwaitAnswer", number,
                    ["Context", _, ["Question", event, _], _]]], _, _], _, _], _, _,
                  ["Reported", ask, assignment, _, _, _, _]]:
                version = state[1][1]
            case _:
                return []
        # All three lookups must return before any mismatch can give an empty reply.
        routes = state[5].get("routes", {})
        result = self.with_prior(state, run, release, height)
        if position not in routes or count not in routes or result is None:
            return None
        original = report_route(routes[position], number, event, step, version, fields)
        current = report_route(routes[count], ["Next", number], event, ask, version, assignment)
        if original and current and current == records["Route"] and result:
            return [original, current, result]
        return []


MODEL = Restart(decision.MODEL.client, decision.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the first observation of both late fields while following the shared Past."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteRestart"])
    at = heights[-1][2]
    first, frozen, latest, phase, writers = decision.released_report(run, reader, at, view, head=18)
    match phase:
        case ["Reported", str(step), fields, debit, report, lost, late]:
            second = decision.check_grant(first, step, fields, debit, view[1], writers)
        case _:
            raise ValueError("missing second NoReply")
    require(second is not None, "missing successor grant")
    second.update(status="Held", position=18, key=[step, second["start"]], spent=2, cap=2,
                  event=first["event"], repair=first["repair"], recipe=fields[3], observed=at)
    repair.no_reply(second, writers, at, report, lost, late)
    full = fresh.follow(run, batch, heights, capacity, frozen, latest, first["previous"], writers, initial=18)
    following = ["Context", full[1], ["Question", first["event"], step], full[3]]
    return dict(first=past.expanded_note(run, first, frozen[0][:3], first["recipe"], full, capacity),
                second=past.expanded_note(run, second, fields[:3], second["recipe"], following, capacity))


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
