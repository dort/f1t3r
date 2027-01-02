"""Recover the input journal and the actual outcome from a single first observation."""
import json
from pathlib import Path

from . import (check_replies, last_batch, model_body, model_clients, model_past, model_past_worker as past,
               model_spend_audit as audit, model_spend_route_answer as answer, model_spend_route_grant as grant,
               model_spend_route_input as intake, model_spend_route_next as following,
               model_spend_route_rest as rest, model_spend_route_sealed as sealed)
from .probe import require
from .protocol import run_id


def result_layer(*, snapshot=False, archive=False, number=None):
    """Check the live outcome against the grant at the requested depth."""
    layer = Path(__file__).with_suffix(".rho").read_text()
    grant = 'grant, ["Unreported", _, _, _, _, attempt], trail'
    bound = "> 1"
    if number is not None:
        # Each additional Rest contributes four fields before the grant.
        width, bound = {53: (9, "== 24"), 55: (13, "== 25"), 57: (17, "== 26"),
                        59: (21, "== 27"), 61: (25, "== 28"), 63: (29, "== 29"),
                        65: (33, "== 30"), 67: (37, "== 31"), 69: (41, "== 32")}[number]
        reader, replay = f"routeResult{number}", f"routeStart{number}"
        pattern = "[seal, " + "_, " * (width - 1) + f"[{grant}]]"
        receipt = f"result.slice(0, {width}) ++ [view.nth(0), saved, view.nth(1).nth(1), trail]"
    elif archive:
        reader, replay = "routeObservation", "routeReservation"
        pattern = f"[seal, _, _, _, _, [{grant}]]"
        receipt = "result.slice(0, 5) ++ [view.nth(0), saved, view.nth(1).nth(1), trail]"
    elif snapshot:
        # RouteWinner checks RouteGrant as well. Return its two seals once,
        # with the actual outcome in place of the private Unreported claim.
        reader, replay = "routeSnapshot", "routeWinner"
        pattern = f"[{grant}, [seal, _, _, _]]"
        receipt = "[view.nth(0), saved, view.nth(1).nth(1), trail, result.nth(3)]"
    else:
        reader, replay, receipt = "routeResult", "routeGrant", "view ++ [trail]"
        pattern = f"[{grant}, seal]"
    for key, value in (("READER", reader), ("REPLAY", replay), ("PATTERN", pattern), ("RECEIPT", receipt),
                       ("BOUND", bound)):
        require(layer.count(key) == 1, "unexpected outcome template")
        layer = layer.replace(key, value)
    for name, form in zip(("SPACED", "COMPACT"), model_body.reports("START_ID"), strict=True):
        layer = layer.replace(name, json.dumps(form).replace('"START_ID"', "start"))
    return layer


def install_after_start(source, run, *, number):
    """Add the outcome peek beside the corresponding private Start reader."""
    name, reader = f"RouteResult{number}", f"routeResult{number}"
    route = last_batch.reader_route(
        run, name, f'["{name}"]',
        "@facts, @store, @job, @journal <<- cell & @index <<- archive",
        f"{reader}!(facts, store, job, journal, index, height, *result)")
    prior = f'            ["{run}", ["RouteStart{number}"]] =>'
    layer = result_layer(number=number)
    for old, new in ((f"routeStart{number},", f"routeStart{number}, {reader},"),
                     ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
        require(source.count(old) == 1, f"unexpected RouteStart{number} installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


class RouteResult(grant.RouteGrant):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteResult", '["RouteResult"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeResult!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteGrant"]] =>'
        layer = result_layer()
        for old, new in (("routeInput, routeGrant,", "routeInput, routeGrant, routeResult,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteGrant installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteResult"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_result(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteResult", state, ["Quiet"], [deploy, view]

    def route_result(self, state, run, height, deploy, preferred, *, winner=None):
        _, _, job, _, index, _, marker = state[:7]
        if index[0] <= 1 or marker != []:
            return []
        match job, index[2].get("Send"):
            case (["Reported", *_] | ["Offered", _], []) | (["Started", _, _], ["helper", _, _]):
                pass
            case _:
                return []
        view = self.route_change(state, run, height, deploy, preferred)
        if not view:
            return view
        match view:
            case ["Held", [saved, ["Held", _, lost, ["Recorded", _, _, previous,
                  [_, ["ModelReport", frozen, _, _], [], [_, debit]]], late], _]]:
                match late:
                    case []:
                        pass
                    case [_, at, body] if lost <= at <= height and body in model_body.reports(saved[0]):
                        pass
                    case _:
                        return []
            case [phase, [_, [_, _, [previous, [_, ["ModelNote", fields, base, context, offer, _, _],
                  _, [_, debit]]], _, [kind, _]], _]] if (phase, kind) in (("Offered", "Offered"), ("Helper", "Started")):
                frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
            case _:
                return []
        return self.replay_grant(state, run, height, deploy, preferred, view, previous, debit, frozen,
                                 winner=winner)

    def replay_grant(self, state, run, height, deploy, preferred, view, previous, debit, frozen, *, winner=None):
        """Check the first debit against the original outcome and the preceding seal."""
        facts, store, _, decisions, index = state[:5]
        phase, (saved, outcome, seal) = view
        match frozen:
            case [[_, _, _, _] as fields, _, ["AwaitAnswer", number, ["Context", _, question, rows]]]:
                pass
            case _:
                return []
        page, (_, position, count, old, slot) = seal
        if count != index[0] or position != count - 1 or debit != index[3] or index[1] != debit[3]:
            return []
        # Only the private replay uses the preceding helper. No second
        # lookup of the changing head and no inferred "Unreported" reply.
        prefix = [position, previous, dict(index[2], Send=slot[1][2]), debit]
        before = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", rows], ["Model", number]]
        # NoReply preserves the actual pending question. Do not let the
        # replay silently repair a different live turn or an old resolution.
        if saved[0] in index[2] or (phase == "Held" and facts != before):
            return []
        copy = [before, store, ["ModelJob", question, *fields], decisions, prefix, *state[5:]]
        check = winner if winner is not None else self.route_grant
        replay = check(copy, run, height, deploy, preferred)
        if not replay:
            return replay
        reservation, claim, trail, prior = replay
        checked = prior[0] if winner is not None else prior
        if reservation != saved or claim[5] != frozen or checked != [page, [height, position, position, old, slot]]:
            return []
        if winner is not None:
            return [phase, saved, outcome, trail, prior]
        return [*view, trail]


MODEL = RouteResult(grant.MODEL.client, grant.MODEL.cutoff)


def recover(run, batch, heights, *, capacity):
    """The first reply fixes the outcome and the journal before any historical reads."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteResult"])
    return rebuild(run, batch, heights, capacity, reader, view)


def checked_outcome(run, reader, at, phase, saved, outcome, previous, writers, *, position, delivery=None):
    """Check the actual head and register the report, late answer, Note or helper writers."""
    require(phase in ("Held", "Offered", "Helper"), "unexpected outcome phase")
    if phase == "Held":
        item, frozen = following.checked_hold(run, reader, at, saved, outcome, writers, position=position)
        frozen_fields, base, (_, _, context) = frozen
        following.check_predecessor(previous, item, base, context)
        assignment = frozen_fields[:3]
    else:
        item, assignment, _ = answer.checked_answer(
            run, reader, at, saved, outcome, previous, position, helper=phase == "Helper")
        context = item["context"]
        writers.append(item["note"])
        if delivery is not None:
            delivery(item, writers)
        elif phase == "Helper":
            require(item["status"] == "Started", "expected first helper claim")
            writers.append(item["delivery"][1])
    return item, assignment, context


def rebuild(run, batch, heights, capacity, reader, view, *, delivery=None, max_head=21):
    """Follow the first outcome through the immutable history, keeping its input evidence."""
    at = heights[-1][2]
    match view:
        case [("Held" | "Offered" | "Helper") as phase, [saved, outcome, seal], trail]:
            previous, fields, chunk, writers = sealed.checked_seal(run, reader, at, seal, position=20, max_head=21)
            require(previous["head"] == 21, "missing successor to Pause 46")
        case _:
            raise ValueError("missing result for question 47")
    item, assignment, context = checked_outcome(run, reader, at, phase, saved, outcome, previous, writers,
                                                position=21, delivery=delivery)
    writers.extend([previous["event"], previous["key"][0], *item["key"]])
    opening = dict(asked=item["through"] - model_clients.WINDOW, step=item["key"][0])
    if item.get("pending_input"):
        require(trail == ["Unknown"], "Buffer replaced the previous input journal")
        writers.append(item["event"])
    else:
        intake.check_trail(trail, item["event"], previous, opening, writers)
    proof = rest.follow(run, batch, heights, capacity, previous, fields, seal, writers, change=None, max_head=max_head)
    full = [*context[:3], [context[3][0], *chunk, *proof["next"]["context"][3][1:]]]
    proof["result"] = past.expanded_note(run, dict(item, buffer=trail), assignment, item["recipe"], full, capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
