"""Recover the first hold, owner release and successor on a separate F8 copy."""
import json
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_encoding, model_fresh_claim,
               model_fresh_outcome, model_fresh_release, model_outage, pending_query, task_send)
from .probe import require


def guard_release(source):
    """Share the runner's live checks and the agent's separate six-field wake."""
    contracts = Path(__file__).with_name("model_resume_release.rho").read_text()
    reader = Path(__file__).with_name("model_read_release.rho").read_text()
    reader = reader.replace("WINDOW", str(model_clients.WINDOW)).replace("RECIPE_OK", model_encoding.recipe_guard())
    report = '                    [_, ["ReportModel", _, _, _, _, _, _]] =>'
    for old, new in (
        ("RESUME_RELEASE", contracts.rstrip()),
        ("READ_RELEASE", reader.rstrip()),
        ("resolvedNote, ", "resolvedNote, readRelease, priorRelease, checkedRelease, checkedReport, "),
        ("liveStep, wakeStep,", "liveStep, releasedAttempt, resumeRelease, wakeStep,"),
        # The five-field wake after a known 402 keeps its own route.
        ('["Released" ...rest] => wakeStep!(actor, signal, identity, facts, store, job, height, *out)',
         '["Released" ...rest] => decline!(facts, store, job, *out)'),
        (report, '''                    ["agent", ["ResumeModel", _, _, _, _, _]] =>
                      resumeRelease!(actor, signal, *actual.toString(), facts, store, job, decisions.nth(0), height, *result)
''' + report),
    ):
        require(source.count(old) == 1, f"unexpected wake route near {old}")
        source = source.replace(old, new)
    return source


class ReleaseRefusal(model_fresh_release.FreshRelease):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("REFUSAL", json.dumps(model_outage.REFUSED)).replace("WINDOW", str(model_clients.WINDOW))
        layer = layer.replace("RECIPE_OK", model_encoding.recipe_guard())
        layer = layer.replace("RETIRING", self.client).replace("CUTOFF", str(self.cutoff))
        fresh = last_batch.reader_route(
            run, "ModelClaim", '["ModelClaim", buffer, pause]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "checkedFresh!(facts, store, job, journal, index, [], buffer, pause, height, *result)")
        pinned = f'            ["{run}", ["ModelClaim", step, start, buffer, pause]] =>'
        route = last_batch.reader_route(
            run, "ReleaseHistory", '["ReleaseHistory", []]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "refusedRelease!(facts, store, job, index, height, journal, *result)")
        generic = f'            ["{run}", ["ReleaseHistory", target]] =>'
        for old, new in (
            ("readFresh, readOutcome,", "readFresh, checkedFresh, checkedOutcome, readOutcome,"),
            (pinned, fresh + pinned),
            ("readFresh!(facts, store, job, journal, index, step, start, buffer, pause, height, *result)",
             "checkedFresh!(facts, store, job, journal, index, [step, start], buffer, pause, height, *result)"),
            ("readOutcome!(facts, store, job, decisions.nth(0), index, target, height, *result)",
             "checkedOutcome!(facts, store, job, decisions.nth(0), index, target, height, *result)"),
            ("resolvedNote, releasedDelivery,", "resolvedNote, refusedRelease, joinRefusal, releasedDelivery,"),
            ("resolvedNote!(facts, store, job, index, target, height, journal.nth(2), *result)",
             "readRelease!(facts, store, job, index, target, height, journal, *result)"),
            ("  contract entry(", layer + "\n  contract entry("),
            (generic, route + generic),
        ):
            require(source.count(old) == 1, f"unexpected release route near {old}")
            source = source.replace(old, new)
        source = guard_release(source)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) in (3, 5) and signal[0] == "ModelClaim":
            if actor != "runner":
                return "Ignored", state, ["Quiet"], []
            view = self.fresh_claim(state, run, signal[1:-2], *signal[-2:], height, preferred)
            return "ModelClaim", state, ["Quiet"], [deploy, view]
        if actor == "runner" and len(signal) == 2 and signal[0] == "ModelClaim":
            match state[2], state[4][3]:
                case ["Reported", _, _, _, _, _, ["NoReply"], _, _], [_, 1, _, _, _]:
                    view = first_hold(state, signal[1], height)
                    if view is None:
                        return None
                    return "ModelClaim", state, ["Quiet"], [deploy, view]
                case _ if signal[1] == []:
                    return "ModelClaim", state, ["Quiet"], [deploy, []]
        if actor == "runner" and len(signal) == 2 and signal[0] == "ReleaseHistory":
            view = refusal(state, run, height) if signal[1] == [] else read_release(state, run, signal[1], height)
            if view is None:
                return None
            return "ReleaseHistory", state, ["Quiet"], [deploy, view]
        if incomplete_release(state, actor, signal):
            return "Ignored", state, ["Quiet"], []
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)

    def fresh_claim(self, state, run, target, buffer, pause, height, preferred):
        """Reconstruct eligibility at the winning height, even after retirement."""
        *base, _, trail = state
        match state[2], trail, state[4]:
            case (["ModelJob", ["Question", _, step], priority, through, [client, start, called], recipe],
                  [_, _, ["Ask", send, _, _, _, followed, ["Pause", _, paused]]],
                  [count, [old, _], saved, _]):
                match saved.get(old):
                    case ["helper", sent, at] if sent == send and at <= followed:
                        pass
                    case _:
                        return []
            case _:
                return []
        asked = through - model_clients.WINDOW
        expected = "Spaced1" if asked < model_encoding.SWITCH else "Compact1"
        if preferred == self.client and called >= self.cutoff and through >= self.cutoff:
            preferred = "Either"
        if (target not in ([], [step, start]) or count <= 0 or start in saved or step in saved
                or not followed <= paused <= asked <= called <= height or recipe != expected
                or client not in model_clients.CLIENTS or (client == self.client and called >= self.cutoff)
                or priority != preferred or (priority not in (client, "Either") and called <= through)):
            return []
        return model_fresh_claim.snapshot([*base, trail], run, step, start, buffer, pause, height)


def first_hold(state, target, height):
    """Match the first NoReply to the live wait before any owner release."""
    facts, store, job, decisions, index, slots, *_ = state
    _, event, step, start, report, lost, _, _, late = job
    count, key, saved, budget = index
    if (target not in ([], step) or key != [step, start] or budget != [event, 1, 2, key, []]
            or start in saved or lost > height):
        return []
    try:
        head = model_allowance.lookup(index, slots, [])
    except KeyError:
        return None
    if not head or not model_fresh_outcome.matches_hold(state, step):
        return []
    _, (fields, base, wait), _, _ = head[1][1]
    priority, through, (client, _, called), recipe = fields
    asked = through - model_clients.WINDOW
    expected = "Spaced1" if asked < model_encoding.SWITCH else "Compact1"
    if (recipe != expected or not asked <= called <= lost
            or (priority not in (client, "Either") and called <= through)
            or pending_query.read([facts, store, ["Question", event, step], decisions]) != [base, wait]):
        return []
    return ["Held", report, lost, ["Recorded", height, count, *head], late]


def incomplete_release(state, actor, signal):
    return (actor == "agent" and len(signal) == 6 and signal[0] == "ResumeModel"
            and len(released_attempt(*state[:4])) != 2)


def released_attempt(facts, store, job, decisions):
    match job, facts:
        case (["Released", event, step, _, _, _],
              ["State", ["Turn", ["Rest"]], ["At", ["Next", number]], past, ["Ready"]]):
            before = ["State", ["NoTurn"], facts[2], past, ["Model", number]]
            return pending_query.read([before, store, ["Question", event, step], decisions])
    return []


def read_release(state, run, target, height):
    """Check the live state whether the first key was supplied or recovered."""
    facts, store, job, decisions, index, slots, steps, trail = state
    count, key, saved, budget = index
    if target == "Released":
        match job:
            case ["Released", _, step, start, _, _] if key == [step, start] and start in saved:
                target = [count, step, start]
            case _:
                return []
    elif target == "Ask":
        match key, job:
            case [old, first], ["ModelJob", ["Question", _, _], _, _, _, _] if first in saved:
                target = [count, old, first]
            case _:
                return []
    elif target in ("NoReply", "Noted"):
        if count <= 1 or not budget or budget[1:] != [2, 2, key, []]:
            return []
        match target, job:
            case "NoReply", ["Reported", event, step, start, _, _, ["NoReply"], _, _]:
                if key != [step, start] or budget[0] != event:
                    return []
            case "Noted", (["Offered", _] | ["Started", _, _] | ["Held", _, _, _]):
                pass
            case "Noted", [] if steps:
                pass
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
    if release and release[-1] == ["Released"]:
        _, base, wait = release[4][1][1]
        if released_attempt(facts, store, job, decisions) != [base, wait]:
            return []
    elif release and release[-1][0] in ("Ask", "Noted"):
        _, (_, (_, base, wait), _, _), _, _ = release[4]
        phase, step, (priority, through, claim, recipe), _, *answer = release[-1]
        if phase == "Ask":
            before, question = facts, job[1]
        else:
            offer, prediction = answer[:2]
            number = ["Next", wait[1]]
            before = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", wait[2][3]], ["Model", number]]
            question = ["Question", offer[2], step]
        current = pending_query.read([before, store, question, decisions])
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
        if phase == "Noted":
            # Re-evaluate on the frozen question. Discard the private facts.
            kind, (after, chosen, waiting), effect, details = task_send.transition(
                [before, store, question], "helper", ["Answer", number, ["Wants", "open_tasks"]], offer[6])
            past = ["Add", ["Did", "open_tasks", offer[7]], before[3][1]]
            if (kind != "Note" or chosen != store or effect != ["Quiet"] or waiting != ["Offered", offer]
                    or after != ["State", ["Turn", ["Think"]], before[2], ["Past", past], ["Ready"]]
                    or details != [store[1], offer[7], prediction]):
                return []
    elif release and release[-1][0] == "Reported":
        return checked_report(facts, store, decisions, saved, release)
    return release


def checked_report(before, store, decisions, saved, release):
    """Rebuild the successor under the live adoption, even if both reports agree."""
    height, (_, old, _), _, _, entry, (_, closed, _), _, phase = release
    _, base, (_, number, (_, _, (_, event, _), past)) = entry[1][1]
    _, step, (priority, through, (client, start, called), recipe), _, _, at, *_ = phase
    asked = through - model_clients.WINDOW
    expected = "Spaced1" if asked < model_encoding.SWITCH else "Compact1"
    if (step == old or start in saved or recipe != expected or not closed <= asked <= called <= at <= height
            or (priority not in (client, "Either") and called <= through)):
        return []
    question = ["Question", event, step]
    wait = ["AwaitAnswer", ["Next", number], ["Context", store, question, past]]
    if pending_query.read([before, store, question, decisions]) != [base, wait]:
        return []
    return release


def refusal(state, run, height):
    """Compare the frozen reservation with the live summary after ReportModel."""
    facts, store, job, decisions, index, slots, steps, trail = state
    count, key, saved, budget = index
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
    if (release[-1] != ["Archived"] or (origin, repair, source) != (base, store, event)
            or wait != ["AwaitAnswer", following, ["Context", store, ["Question", event, ask], past]]
            or facts != ["State", ["Turn", ["Rest"]], ["At", ["Next", following]], ["Past", past], ["Ready"]]):
        return []
    before = ["State", ["NoTurn"], *facts[2:4], ["Model", following]]
    phase = ["Refused", step, fields, debit, writer, when, outcome, budget[4]]
    return checked_report(before, store, decisions, saved, [*release[:-1], phase])


if __name__ == "__main__":
    print(ReleaseRefusal("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
