"""F8 on a separate FreshOutcome copy. A release neither spends nor refunds a unit."""
import json
from pathlib import Path

from . import (check_replies, flat_batch, last_batch, model_allowance, model_body, model_clients,
               model_delivery_status, model_encoding, model_fresh_outcome, model_outage, model_refusal, model_reopen)
from .probe import require


# Stop before starting another delivery. Its adjacent report, if any,
# stays on the same page, so a page reads at most PAGE_SIZE + 1 slots
# after the initial pin or the repeated boundary slot.
PAGE_SIZE = 5


class FreshRelease(model_fresh_outcome.FreshOutcome):
    @staticmethod
    def initial():
        *state, trail = model_fresh_outcome.FreshOutcome.initial()
        return [*state, [], trail]

    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        # The original guard also occurs in resolveStep on this copy.
        valid = model_encoding.answer_guard(source[:source.index("  contract resolveStep(")])
        source, routes, wake = model_reopen.routes(source, valid, self.controller.limit, first=True)
        delayed = Path(__file__).with_name("model_delayed_answer.rho").read_text()
        save = delayed[delayed.index("  contract putResolution("):delayed.index("  // One snapshot")]
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = (layer.replace("REFUSAL", json.dumps(model_outage.REFUSED))
                 .replace("DELAY", str(model_refusal.DELAY)).replace("WINDOW", str(model_clients.WINDOW))
                 .replace("PAGE_SIZE", str(PAGE_SIZE)))

        def reader(pattern, contract, arguments):
            return last_batch.reader_route(
                run, "ReleaseHistory", f'["ReleaseHistory", {pattern}]',
                "@facts, @store, @job, @journal <<- cell & @index <<- archive",
                f"{contract}!(facts, store, job, index, {arguments}, height, journal.nth(2), *result)")

        # Match the literal tags before the general two-target arm.
        readers = (reader("target", "resolvedNote", "target")
                   + reader('"Before", anchor', "releaseBefore", "anchor, 0, false")
                   + reader('"Held", anchor', "heldBefore", "anchor")
                   + reader('"Continue", minimum, cursor', "releaseBefore", "cursor, minimum, true")
                   + reader("target, nextNote", "releasedDelivery", "target, nextNote"))
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            ("readOutcome, resolveStep,", "readOutcome, resolveStep, linkStep, putResolution, "
             "readSuccessor, reportedAgain, trackDelivery, afterDelivery, answeredAgain, releasePhase, "
             "resolvedNote, releasedDelivery, releaseBefore, heldBefore, priorDelivery, priorRefusal, archivedPair,"),
            ("[{}, []]) |", "[{}, [], []]) |"),
            ("new result, progress in {", "new result, progress, tracked in {"),
            ("for (@records <- updated; @trail <- progress) {",
             """trackDelivery!(decisions.nth(2), kind, *actual.toString(), height, *tracked) |
                    for (@records <- updated; @trail <- progress; @steps <- tracked) {"""),
            ("[records, trail])", "[records, trail, steps])"),
            ("resolveStep!(actor, signal, identity, facts, store, job, height, *out)\n",
             "linkStep!(actor, signal, identity, facts, store, job, height, *out)\n" + wake),
            ("  contract entry(", save + routes + "\n" + layer + "\n  contract entry("),
            (history, readers + history),
        ):
            require(source.count(old) == 1, f"unexpected held job route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        return self._transition(state, actor, signal, deploy, run, height, preferred, model_delivery_status.snapshot)

    def _transition(self, state, actor, signal, deploy, run, height, preferred, read_prior):
        # The inherited transition and its readers share the seven original fields.
        *base, steps, trail = state
        original = [*base, trail]
        continuing = len(signal) == 4 and signal[:2] == ["ReleaseHistory", "Continue"]
        if continuing or (len(signal) in (2, 3) and signal[0] == "ReleaseHistory"):
            if actor != "runner":
                return "Ignored", state, ["Quiet"], []
            if continuing:
                view = before_head(original, run, signal[3], height, steps, read_prior, minimum=signal[2])
            elif len(signal) == 2:
                view = snapshot(original, run, signal[1], height, steps)
            elif signal[1] == "Before":
                view = before_head(original, run, signal[2], height, steps, read_prior)
            elif signal[1] == "Held":
                view = held_before(original, run, signal[2], height, steps, read_prior)
            else:
                view = snapshot(original, run, signal[1], height, steps)
                delivery = model_delivery_status.snapshot(base, run, signal[2], height)
                view = archived(view, delivery)
            if view is None:
                return None
            return "ReleaseHistory", state, ["Quiet"], [deploy, view]
        result = self.advance(original, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None:
            return None
        kind, after, effect, details = result
        # Only changes to the live GSLT facts, job or store advance or
        # displace the delivery path. The old late slot is independent.
        if after[:3] != state[:3]:
            if kind == "Held":
                steps = [[deploy, height]]
            elif (kind, len(steps)) in (("Recorded", 1), ("Ask", 2)):
                steps = [*steps, [deploy, height]]
            else:
                steps = []
        return kind, [*after[:-1], steps, after[-1]], effect, details

    def advance(self, state, actor, signal, deploy, *, run, height, preferred):
        facts, store, job, decisions, index, slots, trail = state
        count, head, evidence, budget = index
        ignored = "Ignored", state, ["Quiet"], []

        def save(start, resolution, kind, after, waiting, details):
            updated = [count, head, {**evidence, start: resolution}, budget]
            return kind, [after, store, waiting, decisions, updated, slots, trail], ["Quiet"], details

        match signal:
            case ["AnswerModel", _, _, _, _, str(start), _, body] if start in evidence:
                match evidence[start]:
                    case ["Superseded", [_, closed, command] as decision, [], [client, through, recipe] as assignment]:
                        _, n, event, ask, repair, winner, _, _ = command
                        expected = "Spaced1" if through - model_clients.WINDOW < model_encoding.SWITCH else "Compact1"
                        if (client == actor and winner == start and closed <= height and recipe == expected
                                and signal[:-1] == ["AnswerModel", n, event, ask, [repair, recipe], start,
                                                   ["Wants", "open_tasks"]] and body in model_body.reports(start)):
                            late = [deploy, height, body]
                            return save(start, ["Superseded", decision, late, assignment],
                                        "LateAnswer", facts, job, late)
                return ignored

        match job:
            case ["Reported", event, ask, start, report, lost, ["NoReply"], assignment, late] if actor == "owner":
                if (facts[4][:1] == ["Model"] and height >= lost and start not in evidence
                        and head == [ask, start] and budget == [event, 1, 2, head, []]
                        and signal == ["SupersedeModel", facts[4][1], event, ask, store[1], start, report, "owner"]):
                    decision = [deploy, height, signal]
                    rest = ["State", ["Turn", ["Rest"]], *facts[2:4], ["Ready"]]
                    released = ["Released", event, ask, start, report, deploy]
                    return save(start, ["Superseded", decision, late, assignment], "Superseded", rest, released, decision)
            case ["Released", event, ask, start, report, owner]:
                if actor == "agent" and signal == ["ResumeModel", *job[1:]]:
                    match evidence.get(start):
                        case ["Superseded", [writer, at, cmd], _, _]:
                            if (writer == owner and height >= at and head == [ask, start]
                                    and budget == [event, 1, 2, head, []] and facts[1] == ["Turn", ["Rest"]]
                                    and facts[4] == ["Ready"] and facts[2] == ["At", ["Next", cmd[1]]]
                                    and cmd == ["SupersedeModel", cmd[1], event, ask, store[1], start, report, "owner"]):
                                awake = ["State", ["Turn", ["Think"]], *facts[2:]]
                                resumed = [awake, store, ["Request", event], *state[3:]]
                                return super().transition(resumed, actor, ["Step"], deploy, run=run,
                                                          height=height, preferred=preferred)
                    return ignored
                recall = (actor == "owner" and len(signal) == 4 and signal[0] == "Decide"
                          and isinstance(signal[1], str) and signal[1] in decisions)
                if not (recall or signal in (["Inspect"], ["Refresh"], ["QueryAttempt"])
                        or signal[:1] in (["Decision"], ["ModelTranscript"], ["ModelHistory"],
                                          ["ModelClaim"], ["BufferedTurn"], ["DeliveryStatus"])):
                    return ignored
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def held_before(state, run, target, height, steps, read_prior):
    """A live first-debit hold can anchor a search without serving as a refusal."""
    facts, store, job, _, (count, key, saved, budget), slots, _ = state
    match job:
        case ["Reported", event, ask, start, report, at, ["NoReply"], _, late]:
            if (count <= 2 or target != [count, ask, start] or key != [ask, start] or start in saved
                    or budget != [event, 1, 2, key, []] or at > height):
                return []
        case _:
            return []
    if count not in slots:
        return None
    if not model_fresh_outcome.matches_hold(state, ask):
        return []
    _, previous, (_, (fields, _, (_, number, context)), _, _), _ = slots[count]
    called = fields[2][2]
    if (len(previous) != 2 or called > at or context[1] != store
            or facts != ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", context[3]], ["Model", number]]):
        return []
    page = prior_delivery(state, run, count - 1, *previous, called, height, steps, [], read_prior)
    return ["Held", report, at, late, page] if page else page


def before_head(state, run, target, height, steps, read_prior, *, minimum=None):
    """Pin the first head, then reread the last slot under a nondecreasing count."""
    index, slots = state[4:6]
    count, key = index[:2]
    match target:
        case [int(position), str(), str()] if type(position) is int and position > 2 and len(key) == 2:
            if minimum is None:
                if target != [count, *key]:
                    return []
            elif type(minimum) is not int or not position < minimum <= count:
                return []
        case _:
            return []
    path = []
    try:
        head = model_allowance.lookup(index, slots, target)
        match head:
            case [[step, start], [writer, ["ModelNote", [_, _, [_, winner, until], _], _,
                  ["Context", _, ["Question", event, ask], _], [_, _, _, _, _, _, _, _], _, at], _,
                  [["HTTP", "200", _, sender, _, _], debit]]] if sender == winner:
                first_allowed = True
            case [[step, start], [writer, ["ModelReport", [[_, _, [_, winner, until], _], _,
                  ["AwaitAnswer", _, ["Context", _, ["Question", event, ask], _]]], _, at],
                  [], [body, debit]]] if body in (model_outage.REFUSED, ["NoReply"]):
                first_allowed = body == model_outage.REFUSED
            case _:
                return []
        if [writer, winner] != target[1:] or ask != writer or not until <= at <= height:
            return []
        position -= 1
        if debit == [event, 1, 2, target[1:], []]:
            if not first_allowed:
                return []
        else:
            if minimum is not None:
                return []
            refusal = prior_refusal(index, slots, position, [step, start], head[1])
            if not refusal:
                return []
            path.append(refusal)
            step, start = refusal[1]
            until = refusal[2][2][2]
            position -= 1
    except KeyError:
        return None
    return prior_delivery(state, run, position, step, start, until, height, steps, path, read_prior)


def prior_delivery(state, run, position, step, start, until, height, steps, path, read_prior):
    index, slots = state[4:6]
    count = index[0]
    while position > 1:
        if len(path) >= PAGE_SIZE:
            return ["TooFar", height, count, path]
        target = [position, step, start]
        delivery = read_prior(state[:6], run, target, height)
        match delivery:
            case [_, _, _, [old, first] as link,
                  [writer, ["ModelNote", [_, _, [_, grant, called], _] as fields, base,
                   ["Context", store, ["Question", event, ask], past], offer, prediction, noted],
                   ["helper", send, sent] as claim, [["HTTP", "200", _, winner, _, _], debit] as result],
                  ["OwnerConfirmed", sender, _, _] as status]:
                if not (step == writer == ask and start == grant == winner and send == sender
                        and called <= noted <= sent <= until):
                    return []
            case None:
                return None
            case _:
                return []
        if debit == [event, 2, 2, [step, start], []]:
            release = snapshot(state, run, [position - 1, old, first], height, steps)
            pair = archived(release, delivery)
            return ["Via", path, pair] if path and pair else pair
        path.append([target, link, fields, base, store, event, len(flat_batch.encode(past, counters=False)),
                     offer, prediction, noted, claim, result, status])
        if debit != [event, 1, 2, [step, start], []]:
            try:
                refusal = prior_refusal(index, slots, position - 1, link, delivery[4])
            except KeyError:
                return None
            if not refusal:
                return []
            path.append(refusal)
            old, first = refusal[1]
            called = refusal[2][2][2]
            position -= 1
        step, start, until = old, first, called
        position -= 1
    return []


def prior_refusal(index, slots, position, link, outcome):
    """Use the debit frozen at Start, before a second 402 could extend the live summary."""
    ask, record, _, (_, debit) = outcome
    match record:
        case (["ModelNote", fields, base, context, [_, _, _, _, number, _, _, _], _, _]
              | ["ModelReport", [fields, base, ["AwaitAnswer", number, context]], _, _]):
            _, store, (_, event, _), past = context
        case _:
            return []
    match debit:
        case [_, 2, 2, _, [1, [key, _, _] as first, last]] if position > 2 and key == link and first == last:
            pass
        case _:
            return []
    target = [position, *link]
    match model_allowance.lookup(index, slots, target):
        case [[_, _] as previous, [step, ["ModelReport", [[_, _, [_, start, called], _] as assignment,
              origin, ["AwaitAnswer", n, context]], writer, at], [], [body, spent]]]:
            endpoint = [link, writer, at]
            asked = fields[1] - model_clients.WINDOW
            if ([step, start] == link and body == model_outage.REFUSED and origin == base
                    and context == ["Context", store, ["Question", event, step], past]
                    and number == ["Next", n] and spent == [event, 1, 2, link, []]
                    and debit == [event, 2, 2, [ask, fields[2][1]], [1, endpoint, endpoint]] and called <= at
                    and at + model_refusal.DELAY <= asked <= fields[2][2]):
                return [target, previous, assignment, n, writer, at, body, spent]
    return []


def archived(release, delivery):
    """Both private lookups use the same index. The live repair can have changed."""
    if release is None or delivery is None:
        return None
    match release, delivery:
        case ([height, [position, ask, first], _, _, entry, _, _, ["Archived"]],
              [_, [slot, step, grant], _, previous,
               [writer, ["ModelNote", [_, _, [_, start, called], _] as fields, base, context,
                         ["send.0", "fixture", _, _, _, _, _, _] as offer, prediction, noted],
                ["helper", send, sent] as claim, [["HTTP", "200", _, winner, _, _] as body, debit]],
               ["OwnerConfirmed", sender, _, _] as status]):
            _, origin, (_, n, (_, store, (_, event, _), past)) = entry[1][1]
            if (slot == position + 1 and previous == [ask, first] and writer == step and grant == start == winner
                    and base == origin and context == ["Context", store, ["Question", event, step], past]
                    and offer[2:6] == [event, step, ["Next", n], store[1]] and send == sender
                    and debit == [event, 2, 2, [step, start], []] and called <= noted <= sent <= height):
                phase = ["Archived", step, fields, debit, offer, prediction, noted, body, claim, status]
                return [*release[:-1], phase]
    return []


def answered(state, run, previous, event, base, original, past, n, height, steps):
    """Link the next private Note to the release through the first local Ask."""
    facts, store, job, _, index, _, _ = state
    view = model_delivery_status.snapshot(state[:6], run, [], height)
    if not view:
        return view
    match view:
        case [_, _, _, link, [step, ["ModelNote", [_, _, [_, start, called], _] as fields,
              origin, context, ["send.0", "fixture", _, _, _, _, _, value] as offer,
              prediction, noted], delivery, [["HTTP", "200", _, winner, _, _] as body, debit]], status]:
            key = [step, start]
            expected = ["Context", original, ["Question", event, step], past]
            number = ["Next", ["Next", n]]
            history = ["Add", ["Did", "open_tasks", value], past]
            if not (link == previous and origin == base and store == original and context == expected
                    and offer[2:6] == [event, step, ["Next", n], store[1]] and start == winner
                    and index[1] == key and debit == index[3] == [event, 2, 2, key, []]
                    and called <= noted <= height):
                return []
            match status, steps:
                case (["Offered"] | ["Started", _]), []:
                    pass
                case ["Held", _, hold], [[writer, _]] if hold == writer and job[0] == "Held":
                    pass
                case ["OwnerConfirmed", send, hold, decision], [[first, _], [second, _], *rest]:
                    if job or (hold, decision) != (first, second) or len(rest) > 1:
                        return []
                    statement = ["OwnerConfirmed", ["Accepted", run, offer, send], hold, decision]
                    history = ["Add", ["Did", "send.0", statement], history]
                case _:
                    return []
            times = [noted, *delivery[2:], *(at for _, at in steps), height]
            if times != sorted(times):
                return []
            if len(steps) == 3:
                after = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", history], ["Model", number]]
            else:
                after = ["State", ["Turn", ["Think"]], ["At", number], ["Past", history], ["Ready"]]
            if facts == after:
                return ["Noted", step, fields, debit, offer, prediction, noted, body, delivery, steps]
    return []


def snapshot(state, run, target, height, steps):
    """Use the immutable report to reconstruct the only acceptable owner target."""
    facts, store, job, _, index, slots, _ = state
    count, head, evidence, budget = index
    if not target:
        return []
    try:
        found = model_allowance.lookup(index, slots, target)
    except KeyError:
        return None
    match found:
        case [previous, [step, ["ModelReport", [[_, through, [client, start, _], recipe], base,
              ["AwaitAnswer", n, ["Context", original, ["Question", event, ask], past]]], report, lost],
              [], [["NoReply"], debit]] as entry]:
            if (target[1:] != [ask, start] or step != ask or debit != [event, 1, 2, [ask, start], []]):
                return []
        case _:
            return []
    match evidence.get(start):
        case ["Superseded", [owner, at, command] as decision, late, assignment]:
            if (not lost <= at <= height or assignment != [client, through, recipe]
                    or command != ["SupersedeModel", n, event, ask, original[1], start, report, "owner"]):
                return []
        case _:
            return []
    if target[0] + 1 == count and job[:1] == ["Reported"] and job[6] == ["NoReply"]:
        if count not in slots:
            return None
        if (store != original or facts[3:] != [["Past", past], ["Model", ["Next", n]]]
                or not model_fresh_outcome.matches_hold(state, job[2])):
            return []
        key, prior, (_, (fields, origin, wait), writer, lost), _ = slots[count]
        expected = ["AwaitAnswer", ["Next", n], ["Context", original, ["Question", event, key[0]], past]]
        if prior != target[1:] or budget != [event, 2, 2, key, []] or origin != base or wait != expected:
            return []
        phase = ["Reported", key[0], fields, budget, writer, lost, job[-1]]
    elif target[0] + 1 == count and (job[:1] in (["Offered"], ["Started"], ["Held"]) or not job and steps):
        phase = answered(state, run, target[1:], event, base, original, past, n, height, steps)
        if not phase:
            return phase
    elif target[0] < count:
        phase = ["Archived"]
    elif head != target[1:] or store != original or facts[3] != ["Past", past]:
        return []
    elif (job == ["Released", event, ask, start, report, owner] and budget == debit
          and facts == ["State", ["Turn", ["Rest"]], ["At", ["Next", n]], facts[3], ["Ready"]]):
        phase = ["Released"]
    elif (job[:1] == ["ModelJob"] and job[1][:2] == ["Question", event] and facts[4] == ["Model", ["Next", n]]):
        step, claim = job[1][2], job[4]
        if budget != ([event, 2, 2, [step, claim[1]], []] if claim else debit):
            return []
        phase = ["Ask", step, job[2:], budget]
    else:
        return []
    return [height, target, count, previous, entry, decision, late, phase]


if __name__ == "__main__":
    print(FreshRelease("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
