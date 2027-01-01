"""Reconstruct both requests after a second NoReply or a Note. Neither reservation proves arrival."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_past_repair_worker as repair,
               model_past_worker as past, model_release_refusal, model_spend_audit as audit,
               model_spend_route as routed, model_spend_route_decision as decision, model_spend_route_fresh as fresh,
               model_spend_supersede_worker as supersede)
from .probe import require
from .protocol import run_id


def report_route(saved, number, event, step, version, fields):
    match fields:
        case ["clientA", _, [client, start, at], recipe] if client in routed.ROUTES:
            if saved == [start, number, event, step, [version, recipe, routed.ROUTES[client]], client, at]:
                return saved
    return []


READS = {"RouteRestart": "NoReply", "RouteNote": "Noted"}


class Restart(decision.Decided):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = "".join(last_batch.reader_route(
            run, kind, f'["{kind}"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            f'routeRestart!(facts, store, job, journal, index, "{target}", height, *result)')
            for kind, target in READS.items())
        prior = f'            ["{run}", ["RouteDecision"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("routeDecision, checkSpend,", "routeDecision, reportRoute, routeRestart, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route decision installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal not in (["RouteRestart"], ["RouteNote"]):
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        kind = signal[0]
        view = self.route_restart(state, run, height, target=READS[kind])
        if view is None:
            return None
        return kind, state, ["Quiet"], [deploy, view]

    def route_restart(self, state, run, height, *, target="NoReply"):
        count, _, records, _ = state[4]
        if count <= 4 or "Route" not in records:
            return []
        release = model_release_refusal.read_release(state[:8], run, target, height)
        match release:
            case None:
                return None
            case [_, [position, step, _], _, _,
                  [_, ["ModelReport", [fields, _, ["AwaitAnswer", number,
                    ["Context", _, ["Question", event, _], _]]], _, _], _, _], _, _,
                  [kind, ask, assignment, *rest]] if (target, kind, len(rest)) in (
                        ("NoReply", "Reported", 4), ("Noted", "Noted", 7)):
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
    return _recover(run, batch, heights, capacity, "RouteRestart")


def recover_note(run, batch, heights, *, capacity):
    """Observe the second answer and helper claim without granting delivery or another call."""
    return _recover(run, batch, heights, capacity, "RouteNote")


def _recover(run, batch, heights, capacity, command):
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), [command])
    at = heights[-1][2]
    first, frozen, latest, phase, writers = decision.released_report(run, reader, at, view, head=18)
    match command, phase:
        case "RouteRestart", ["Reported", str(step), fields, debit, _, _, _]:
            status = "Held"
        case "RouteNote", ["Noted", str(step), fields, debit, _, _, _, _, _, _]:
            status = "Noted"
        case _:
            raise ValueError("wrong second outcome")
    second = successor(first, step, fields, debit, view[1], writers, status)
    if status == "Held":
        repair.no_reply(second, writers, at, *phase[4:])
    else:
        # The same adopted program and rows ran at 38. The walk below
        # checks that answer against the recorded comparison and Pause.
        answer, _ = audit.prior_pair(run, reader, at, 18, 17, latest)
        supersede.checked_note(run, view[2][0], answer, second, writers)
        second["noted"] = phase[6]
    return expand_requests(run, batch, heights, capacity, first, second, frozen, fields, latest, writers)


def successor(first, step, fields, debit, reservation, writers, status):
    second = decision.check_grant(first, step, fields, debit, reservation, writers)
    require(second is not None, "missing successor grant")
    second.update(status=status, position=18, key=[step, second["start"]], spent=2, cap=2,
                  event=first["event"], repair=first["repair"], recipe=fields[3], observed=first["observed"])
    return second


def expand_requests(run, batch, heights, capacity, first, second, frozen, fields, latest, writers, *,
                    initial=18, min_head=18, max_head=18):
    """Both frozen requests use the same earlier Past, including after the next Pause."""
    step = second["key"][0]
    full = fresh.follow(run, batch, heights, capacity, frozen, latest, first["previous"], writers,
                        initial=initial, min_head=min_head, max_head=max_head)
    following = ["Context", full[1], ["Question", first["event"], step], full[3]]
    return dict(first=past.expanded_note(run, first, frozen[0][:3], first["recipe"], full, capacity),
                second=past.expanded_note(run, second, fields[:3], second["recipe"], following, capacity))


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
