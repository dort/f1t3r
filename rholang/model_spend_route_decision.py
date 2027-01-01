"""Read the original route after release, even when the next Start changed the live one."""
from pathlib import Path
from textwrap import dedent, indent

from . import (check_replies, last_batch, model_clients, model_clients_worker, model_encoding_worker,
               model_past, model_past_worker as past, model_release_refusal, model_release_spend_worker as spend,
               model_spend_audit as audit, model_spend_route as routed, model_spend_route_fresh as fresh,
               model_spend_route_hold as hold)
from .probe import require
from .protocol import check_receipt, run_id


class Decided(hold.Held):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteDecision", '["RouteDecision"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeDecision!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteHold"]] =>'
        # Move the original match intact. All earlier installations retain their original text.
        original = Path(__file__).with_name("model_spend_supersede.rho").read_text()
        body = original[original.index("        match release {"):original.rindex("\n      }")]
        layer = Path(__file__).with_suffix(".rho").read_text().replace("PRIOR_MATCH", indent(dedent(body), "    "))
        for old, new in ((original, ""), (Path(fresh.__file__).with_suffix(".rho").read_text(), ""),
                         ("routeHold, checkSpend,", "routeHold, withPrior, routeDecision, checkSpend,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected route hold installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteDecision"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_decision(state, run, height)
        if view is None:
            return None
        return "RouteDecision", state, ["Quiet"], [deploy, view]

    def route_decision(self, state, run, height):
        match state[4]:
            case [count, [step, start], records, _] if count > 3 and start in records and "Route" in records:
                live = records["Route"]
            case _:
                return []
        if count not in state[5].get("routes", {}):
            return None
        saved = state[5]["routes"][count]
        release = model_release_refusal.read_release(state[:8], run, [count, step, start], height)
        result = self.with_prior(state, run, release, height)
        if not result:
            return result
        match result:
            case [[_, _, _, _, [_, ["ModelReport", [["clientA", _, [client, _, called], recipe],
                   _, ["AwaitAnswer", number, ["Context", _, ["Question", event, _], _]]],
                   _, _], _, _], _, _, phase], _] if client in routed.ROUTES:
                repair = state[1][1]
            case _:
                return []
        if saved != [start, number, event, step, [repair, recipe, routed.ROUTES[client]], client, called]:
            return []
        match phase:
            case ["Released"] | ["Ask", _, ["clientA", _, [], _], _]:
                expected = saved
            case ["Ask", ask, ["clientA", _, [who, winner, at], encoding], _] if who in routed.ROUTES:
                if ask == step or winner == start or at > height:
                    return []
                expected = [winner, ["Next", number], event, ask, [repair, encoding, routed.ROUTES[who]], who, at]
            case _:
                return []
        return [saved, live, result] if live == expected else []


MODEL = Decided(hold.MODEL.client, hold.MODEL.cutoff)


def successor(phase, proof, saved, live, writers):
    """Only a live Ask can be open. A report must name a winning grant."""
    match phase:
        case ["Released"]:
            check_receipt(dict(live=live), dict(live=saved))
            return None
        case ["Ask", str(step), fields, debit]:
            grant = check_grant(proof, step, fields, debit, live, writers)
            if grant is not None:
                return dict(grant, status="Unreported", step=step)
            check_receipt(dict(live=live, debit=debit), dict(
                live=saved, debit=[proof["event"], 1, 2, proof["key"], []]))
            return dict(status="Open", number=proof["number"] + 1, step=step)
        case _:
            raise ValueError("wrong phase at the released head")


def check_grant(proof, step, fields, debit, live, writers):
    """Check the successor's own assignment, reservation and debit against the earlier release."""
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, proof["observed"])
    require(assignment[0] == past.A and proof["decision"][1] <= assignment[1] - model_clients.WINDOW,
            "unrelated successor Ask")
    writers.append(step)
    event = proof["event"]
    if not start:
        return None
    writers.append(start)
    client, _, at = assignment[2]
    route = routed.ROUTES[client]
    number = proof["number"] + 1
    check_receipt(dict(live=live, debit=debit), dict(
        live=[start, ["Number", number], event, step, [proof["repair"], recipe, route], client, at],
        debit=[event, 2, 2, [step, start], []]))
    return dict(number=number, start=start, client=client,
                model_route=route, started=at, provider=None)


def released_report(run, reader, observed, view, *, head):
    """The report at 17 has the same release evidence on either side of a second NoReply."""
    match view:
        case [saved, _, [[at, target, count, previous, entry, [_, _, _] as decision, late, phase], latest]]:
            proof, frozen = hold.routed_report(run, reader, observed, previous, entry, saved)
        case _:
            raise ValueError("missing release at 17")
    check_receipt(dict(header=[at, target, count]), dict(header=[observed, [17, *proof["key"]], head]))
    writers = [reader]
    writers.extend(spend.resolution(run, writers, observed, previous, entry, decision, late))
    proof.update(status="Released", report=[*entry[1][2:], ["NoReply"]], decision=decision, late=late)
    return proof, frozen, latest, phase, writers


def recover(run, batch, heights, *, capacity):
    """Reconstruct only the released request. The successor is evidence at the same peek."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteDecision"])
    proof, frozen, latest, phase, writers = released_report(run, reader, heights[-1][2], view, head=17)
    proof["successor"] = successor(phase, proof, view[0], view[1], writers)
    full = fresh.follow(run, batch, heights, capacity, frozen, latest, proof["previous"], writers, max_head=18)
    return past.expanded_note(run, proof, frozen[0][:3], proof["recipe"], full, capacity)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
