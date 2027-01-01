"""Audit the first live outcome for a new input and the sealed pair before it."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_past,
               model_past_repair_worker as repair, model_past_worker as past, model_release_spend_worker as spend,
               model_spend_audit as audit, model_spend_route as routed, model_spend_route_paused as paused,
               model_spend_route_started as started)
from .probe import require
from .protocol import check_receipt, run_id


class RouteOutcome(started.Started):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteOutcome", '["RouteOutcome"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeOutcome!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteStarted"]] =>'
        layer = Path(__file__).with_suffix(".rho").read_text()
        for old, new in (("beforeAsk, routeStarted,", "beforeAsk, routeStarted, routeOutcome, outcomePrefix,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected started route installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteOutcome"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_outcome(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteOutcome", state, ["Quiet"], [deploy, view]

    def route_outcome(self, state, run, height, deploy, preferred):
        job, decisions = state[2:4]
        match job:
            case ["Offered", _]:
                view = self.route_offer(state, run, height)
                if not view:
                    return view
                _, head = view
                record = head[2][1][1]
                if not paused.replay_paused(decisions, record):
                    return []
                _, fields, base, context, offer, _, _ = record
                frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            case ["Reported", *_]:
                view = self.route_hold(state, run, height)
                if not view:
                    return view
                _, at, count, slot, late, _ = view
                head = [at, count, slot, ["Held", late]]
                frozen = slot[1][1][1]
            case _:
                return []
        return self.outcome_prefix(state, run, height, deploy, preferred, head, frozen)

    def outcome_prefix(self, state, run, height, deploy, preferred, head, frozen):
        _, store, _, decisions, index, slots = state[:6]
        match head[2], frozen:
            case ([[old, first], [_, _, [], [_, debit]]],
                  [fields, _, ["AwaitAnswer", number, ["Context", _, question, rows]]]) \
                    if index[0] > 6 and debit == index[3]:
                pass
            case _:
                return []
        try:
            prior = model_allowance.lookup(index, slots, [index[0] - 1, old, first])
        except KeyError:
            return None
        match prior:
            case [_, [_, _, ["helper", _, _] as delivery, _]]:
                pass
            case _:
                return []
        # Only the projection uses the sealed helper. Keep the current
        # reservation and the original answers to any older releases.
        prefix = [index[0] - 1, [old, first], dict(index[2], Send=delivery), debit]
        before = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", rows], ["Model", number]]
        replay = [before, store, ["ModelJob", question, *fields], decisions, prefix, *state[5:]]
        result = self.route_started(replay, run, height, deploy, preferred)
        if not result:
            return result
        return [result[0], head, *result[2:]] if result[1][5] == frozen else []


MODEL = RouteOutcome(started.MODEL.client, started.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """Recover the three requests from a single initial observation at 19. No dispatch."""
    return recover_at(run, batch, heights, capacity, "RouteOutcome")


def recover_at(run, batch, heights, capacity, command):
    """The first read fixes the phase. The two readers share the same predecessor and prompt."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    require(command in ("RouteOutcome", "RouteAfter"), "unexpected outcome reader")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), [command])
    at = heights[-1][2]
    writers = []
    match view:
        case [saved, [_, _, slot, adopted, job], *history]:
            match command, job:
                case "RouteOutcome", ["Offered", _]:
                    live = job
                case "RouteAfter", ["Started", _, _]:
                    live = None
                case _:
                    raise ValueError("unexpected helper phase")
            current, assignment, recipe = past.checked_slot(
                run, reader, at, 19, [], slot, clients=model_clients.CLIENTS, job=live)
            if live is None:
                sender = current["delivery"][1]
                check_receipt(dict(job=job), dict(job=["Started", slot[1][1][4], sender]))
                writers.append(sender)
            context, base = current["context"], current["base"]
            check_receipt(dict(adoption=adopted), dict(adoption=repair.decision(context[1], base)))
            frozen = [[*assignment, recipe], base, ["AwaitAnswer", ["Number", current["number"]], context]]
            writers.append(current["note"])
            current.update(status=job[0], recipe=recipe)
        case [saved, [_, _, [previous, entry], phase], *history]:
            match command, phase:
                case "RouteOutcome", ["Held", late]:
                    decision = None
                case "RouteAfter", ["Released", [_, _, _] as decision, late]:
                    pass
                case _:
                    raise ValueError("unexpected report phase")
            _, step, start = spend.first_report(run, reader, at, 19, previous, entry)
            _, frozen, writer, lost = entry[1]
            (_, through, (client, _, called), recipe), _, (_, (_, n), (_, store, (_, event, _), _)) = frozen
            current = dict(status=phase[0], number=n, event=event, key=[step, start], previous=previous,
                           repair=store[1], recipe=recipe, client=client, through=through, started=called,
                           position=19, spent=1, cap=2, provider=None)
            if decision is None:
                repair.no_reply(current, writers, at, writer, lost, late)
            else:
                # recover_prompt already includes the model Start among the writers.
                owner, _, report, *sender = spend.resolution(run, [reader], at, previous, entry, decision, late)
                writers.extend([owner, report, *sender])
                current.update(report=[writer, lost, ["NoReply"]], decision=decision, late=late)
        case _:
            raise ValueError("missing live outcome")
    route = routed.ROUTES[current["client"]]
    step, start = current["key"]
    check_receipt(dict(header=view[1][:2], number=current["number"], saved=saved),
                  dict(header=[at, 19], number=43,
                       saved=[start, ["Number", 43], current["event"], step,
                              [current["repair"], current["recipe"], route], current["client"], current["started"]]))
    current.update(observed=at, head=19, model_route=route, destination="Unknown")
    proof = started.rebuild(run, batch, heights, reader, current, frozen, history, capacity=capacity,
                            outcome_writers=writers, max_head=20 if command == "RouteAfter" else 19)
    if "note" in current:
        # Same adopted task and same ledger rows as 41, independently
        # checked against the prior pair while walking the frozen pages.
        second = proof["second"]
        check_receipt(dict(value=current["value"], prediction=current["prediction"]),
                      dict(value=second["value"], prediction=second["prediction"]))
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
