"""Recover the first debit on the new input together with both grants on the prior one."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_past_worker as past,
               model_spend_audit as audit, model_spend_confirmation, model_spend_route as routed,
               model_spend_route_asked as asked, model_spend_route_claim as claimed)
from .probe import require
from .protocol import check_receipt, run_id


class Started(asked.Asked):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteStarted", '["RouteStarted"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeStarted!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteAsked"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        for old, new in (("routeAsked, beforeAsk,", "routeAsked, beforeAsk, routeStarted,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected open question installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteStarted"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        result = self.route_started(state, run, height, deploy, preferred)
        if result is None:
            return None
        return "RouteStarted", state, ["Quiet"], [deploy, result]

    def route_started(self, state, run, height, deploy, preferred):
        facts, store, job, decisions, index, slots, witness = state[:7]
        records = index[2]
        match job, facts[4], witness:
            case (["ModelJob", ["Question", event, step], "clientA", through, [client, start, at], recipe],
                  ["Model", number], []) if client in routed.ROUTES:
                asked_at = through - model_clients.WINDOW
                saved = [start, number, event, step, [store[1], recipe, routed.ROUTES[client]], client, at]
                if (not 0 <= asked_at <= at <= height or (client != "clientA" and at <= through)
                        or records.get("Route") != saved):
                    return []
            case _:
                return []
        try:
            live = model_spend_confirmation.confirmation(state, run, height)
        except KeyError:
            return None
        if not live:
            return []
        claim, slot, _ = live
        _, _, _, _, _, [_, base, wait] = claim
        # Only this private replay sees a reconstructed ModelAsk. The
        # verified reply carries the live assignment and first debit.
        prior = [*index[:3], slot[1][3][1]]
        marker = ["ModelAsk", step, asked_at, ["Request", event], store[1], ["At", number]]
        opened = [facts, store, [*job[:4], [], recipe], decisions, prior, slots, marker, *state[7:]]
        view = self.route_asked(opened, run, height, deploy, preferred)
        if not view:
            return view
        if view[0] != [["clientA", through, [], recipe], base, wait]:
            return []
        return [saved, claim, *view[1:]]


MODEL = Started(asked.MODEL.client, asked.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Compare three reservations on one walk. Return bytes for audit only."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteStarted"])
    match view:
        case [saved, claim, *history]:
            current, frozen = claimed.first_debit(run, reader, heights[-1][2], saved, claim,
                                                  expected_head=18, number=43, page=15)
        case _:
            raise ValueError("missing started question")
    return rebuild(run, batch, heights, reader, current, frozen, history, capacity=capacity)


def rebuild(run, batch, heights, reader, current, frozen, history, *, capacity, outcome_writers=(), max_head=19):
    """The private prefix ends at 18, even when the initial peek already saw outcome 19."""
    proof = asked.recover_prompt(run, batch, heights, reader, [frozen, *history], capacity=capacity,
                                 winner=current["key"][1], extra_writers=outcome_writers,
                                 min_head=current["head"], max_head=max_head)
    check_receipt(dict(previous=current["previous"]), dict(previous=proof["second"]["key"]))
    prompt = proof.pop("asked")
    body = past.request(run, current["number"], prompt["step"], prompt["prompt"],
                        prompt["assignment"], prompt["recipe"], capacity)
    proof["current"] = dict(current, context=prompt["context"], request_body=body["payload"].hex())
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
