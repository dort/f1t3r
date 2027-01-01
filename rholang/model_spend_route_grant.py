"""Recover the first grant and input journal together after a sealed single-debit turn."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_claim, model_clients, model_past,
               model_past_worker as past, model_spend_audit as audit, model_spend_route as routed,
               model_spend_route_change as change, model_spend_route_claim as claimed,
               model_spend_route_input as intake, model_spend_route_next as following,
               model_spend_route_rest as rest, model_spend_route_sealed as sealed)
from .probe import require
from .protocol import run_id


class RouteGrant(intake.RouteInput):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteGrant", '["RouteGrant"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeGrant!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteInput"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        for old, new in (("routeChange, routeInput,", "routeChange, routeInput, routeGrant,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteInput installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteGrant"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_grant(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteGrant", state, ["Quiet"], [deploy, view]

    def route_grant(self, state, run, height, deploy, preferred):
        facts, store, job, decisions, index, slots, marker = state[:7]
        match job, facts[4], marker:
            case (["ModelJob", ["Question", event, step], "clientA", through, [client, start, at], recipe],
                  ["Model", number], []) if client in routed.ROUTES:
                asked_at = through - model_clients.WINDOW
                saved = [start, number, event, step, [store[1], recipe, routed.ROUTES[client]], client, at]
                if (not 0 <= asked_at <= at <= height or (client != "clientA" and at <= through)
                        or index[2].get("Route") != saved or index[3] != [event, 1, 2, [step, start], []]):
                    return []
            case _:
                return []
        try:
            slot = model_allowance.lookup(index, slots, [])
        except KeyError:
            return None
        match slot:
            case [_, [old, _, _, [_, spent]]] if old != step:
                pass
            case _:
                return []
        claim = model_claim.snapshot(state[:6], step, height)
        match claim:
            case ["Unreported", _, _, _, _, [_, base, wait]]:
                pass
            case _:
                return []
        # Restore the debit only on a private copy. The live observation
        # must retain the winning assignment and the new first debit.
        prior = [*index[:3], spent]
        witness = ["ModelAsk", step, asked_at, ["Request", event], store[1], ["At", number]]
        opened = [facts, store, [*job[:4], [], recipe], decisions, prior, slots, witness, *state[7:]]
        view = self.route_input(opened, run, height, deploy, preferred)
        if not view:
            return view
        _, _, trail, attempt, seal = view
        if attempt != [["clientA", through, [], recipe], base, wait]:
            return []
        return [saved, claim, trail, seal]


MODEL = RouteGrant(intake.MODEL.client, intake.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Keep the observed grant even when an outcome advances the head during the walk."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteGrant"])
    at = heights[-1][2]
    match view:
        case [grant, claim, trail, seal]:
            live, frozen = claimed.first_debit(run, reader, at, grant, claim, expected_head=20, number=47, page=17)
        case _:
            raise ValueError("missing grant after Pause 46")
    item, fields, chunk, writers = sealed.checked_seal(run, reader, at, seal, position=20, max_head=20)
    assignment, base, (_, _, context) = frozen
    following.check_predecessor(item, live, base, context)
    writers.extend([item["event"], item["key"][0], *live["key"]])
    opening = dict(asked=live["through"] - model_clients.WINDOW, step=live["key"][0])
    intake.check_trail(trail, live["event"], item, opening, writers)
    proof = rest.follow(run, batch, heights, capacity, item, fields, seal, writers, change.checked_change,
                        earliest_ask=None, pinned_event=live["event"], pinned_grant=live)
    # Pause 46 already contains the User row that began 45.
    full = [*context[:3], [context[3][0], *chunk, *proof["next"]["context"][3][1:]]]
    proof["grant"] = past.expanded_note(run, dict(live, buffer=trail), assignment[:3], live["recipe"], full, capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
