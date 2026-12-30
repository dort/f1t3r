"""Recover a released pair from a live Ask, NoReply or 402 on a separate F8 copy."""
import json
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_encoding,
               model_fresh_release, model_outage, pending_query)
from .probe import require


class ReleaseRefusal(model_fresh_release.FreshRelease):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("REFUSAL", json.dumps(model_outage.REFUSED)).replace("WINDOW", str(model_clients.WINDOW))
        layer = layer.replace("RECIPE_OK", model_encoding.recipe_guard())
        route = last_batch.reader_route(
            run, "ReleaseHistory", '["ReleaseHistory", []]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "refusedRelease!(facts, store, job, index, height, journal.nth(2), *result)")
        generic = f'            ["{run}", ["ReleaseHistory", target]] =>'
        for old, new in (
            ("resolvedNote, releasedDelivery,",
             "resolvedNote, readRelease, checkedRelease, refusedRelease, joinRefusal, releasedDelivery,"),
            ("resolvedNote!(facts, store, job, index, target, height, journal.nth(2), *result)",
             "readRelease!(facts, store, job, index, target, height, journal, *result)"),
            ("  contract entry(", layer + "\n  contract entry("),
            (generic, route + generic),
        ):
            require(source.count(old) == 1, f"unexpected release route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if actor == "runner" and len(signal) == 2 and signal[0] == "ReleaseHistory":
            view = refusal(state, run, height) if signal[1] == [] else read_release(state, run, signal[1], height)
            if view is None:
                return None
            return "ReleaseHistory", state, ["Quiet"], [deploy, view]
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def read_release(state, run, target, height):
    """Check the live state whether the first key was supplied or recovered."""
    facts, store, job, decisions, index, slots, steps, trail = state
    count, key, saved, budget = index
    if target == "Ask":
        match key, job:
            case [old, first], ["ModelJob", ["Question", _, _], _, _, _, _] if first in saved:
                target = [count, old, first]
            case _:
                return []
    elif target == "NoReply":
        match job:
            case ["Reported", event, step, start, _, _, ["NoReply"], _, _]:
                if count <= 1 or key != [step, start] or budget != [event, 2, 2, key, []]:
                    return []
            case _:
                return []
        try:
            head = model_allowance.lookup(index, slots, [])
        except KeyError:
            return None
        match head:
            case [[old, first], _]:
                target = [count - 1, old, first]
            case _:
                return []
    release = model_fresh_release.snapshot([*state[:6], trail], run, target, height, steps)
    if release and release[-1][0] == "Ask":
        _, (_, (_, base, _), _, _), _, _ = release[4]
        _, step, (priority, through, claim, recipe), _ = release[-1]
        current = pending_query.read([facts, store, job[1], decisions])
        asked = through - model_clients.WINDOW
        expected = "Spaced1" if asked < model_encoding.SWITCH else "Compact1"
        if (len(current) != 2 or current[0] != base or step == target[1]
                or not release[5][1] <= asked <= height or recipe != expected):
            return []
        if claim:
            client, start, called = claim
            if (start in saved or not asked <= called <= height
                    or (priority not in (client, "Either") and called <= through)):
                return []
    elif release and release[-1][0] == "Reported":
        _, _, (_, through, (_, start, called), _), _, _, lost, _ = release[-1]
        number = facts[4][1]
        if (facts[:3] != ["State", ["NoTurn"], ["At", ["Next", number]]] or start in saved
                or not release[5][1] <= through - model_clients.WINDOW <= called <= lost <= height):
            return []
    return release


def refusal(state, run, height):
    """Compare the frozen reservation with the live summary after ReportModel."""
    facts, store, job, _, index, slots, steps, trail = state
    count, key, _, budget = index
    match job:
        case ["Reported", event, ask, start, report, at, body] if body == model_outage.REFUSED:
            endpoint = [key, report, at]
            if (count <= 1 or key != [ask, start] or at > height
                    or budget != [event, 2, 2, key, [1, endpoint, endpoint]]):
                return []
        case _:
            return []
    try:
        head = model_allowance.lookup(index, slots, [])
    except KeyError:
        return None
    match head:
        case [[old, first], [step, ["ModelReport", [[_, through, [_, winner, called], _] as fields,
              base, wait], writer, when], [], [outcome, debit]]]:
            asked = through - model_clients.WINDOW
            if (job != ["Reported", event, step, winner, writer, when, outcome]
                    or debit != [event, 2, 2, key, []] or not asked <= called <= at):
                return []
        case _:
            return []
    target = [count - 1, old, first]
    release = model_fresh_release.snapshot([*state[:6], trail], run, target, height, steps)
    if not release:
        return release
    _, origin, (_, number, (_, repair, (_, source, _), past)) = release[4][1][1]
    following = ["Next", number]
    if (release[-1] != ["Archived"] or release[5][1] > asked or (origin, repair, source) != (base, store, event)
            or wait != ["AwaitAnswer", following, ["Context", store, ["Question", event, ask], past]]
            or facts != ["State", ["Turn", ["Rest"]], ["At", ["Next", following]], ["Past", past], ["Ready"]]):
        return []
    return [*release[:-1], ["Refused", step, fields, debit, writer, when, outcome, budget[4]]]


if __name__ == "__main__":
    print(ReleaseRefusal("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
