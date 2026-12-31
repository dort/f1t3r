"""Separate F8 copy. Keep the cause of an open Ask until Start spends its unit."""
import json
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_flat, model_fresh_release,
               model_outage, model_refusal, model_repair_race, pending_query)
from .probe import require


class Spend(model_repair_race.RepairSends):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = (layer.replace("RUN_ID", run).replace("WINDOW", str(model_clients.WINDOW))
                 .replace("DELAY", str(model_refusal.DELAY))
                 .replace("REFUSAL", json.dumps(model_outage.REFUSED)))
        route = last_batch.reader_route(
            run, "SpendPast", '["SpendPast"]', "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "spendPast!(facts, store, job, journal, index, height, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        resume = '                    ["agent", ["ResumeModel", _, _, _, _, _]] =>'
        track = 'trackDelivery!(decisions.nth(2), kind, *actual.toString(), height, *tracked)'
        for old, new in (
            ("resumeRelease, wakeStep,", "resumeRelease, spendPast, checkSpend, wakeStep,"),
            (history, route + history),
            ("  contract entry(", layer + "\n  contract entry("),
            (resume, '''                    [_, ["StartModel", _, _, _, _]] => {
                      new ready in {
                        checkSpend!(facts, store, job, decisions, height, *ready) |
                        for (@valid <- ready) {
                          if (valid) { govern!(actor, signal, *actual.toString(), facts, store, job, height, *result) }
                          else { decline!(facts, store, job, *result) }
                        }
                      }
                    }
''' + resume),
            # At a model Ask no post-delivery steps are live. A rejected
            # Start or a late answer preserves this slot. ModelStarted clears it.
            (track, '''match [kind, waiting] {
                      ["Ask", ["ModelJob" ...rest]] =>
                        tracked!(["ModelAsk", *actual.toString(), height, job, store.nth(1), facts.nth(2)])
                      _ => ''' + track + '''
                    }'''),
        ):
            require(source.count(old) == 1, f"unexpected repair route near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal == ["SpendPast"]:
            if actor != "runner":
                return "Ignored", state, ["Quiet"], []
            view = fresh_past(state, run, height)
            if view is None:
                return None
            return "SpendPast", state, ["Quiet"], [deploy, view]
        if len(signal) == 5 and signal[0] == "StartModel" and not permits(state, height):
            return "Ignored", state, ["Quiet"], []
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is not None and result[0] == "Ask" and result[1][2][:1] == ["ModelJob"]:
            facts, store, job = state[:3]
            kind, after, effect, details = result
            witness = ["ModelAsk", deploy, height, job, store[1], facts[2]]
            return kind, [*after[:6], witness, *after[7:]], effect, details
        return result


def fresh_past(state, run, height):
    """Select the last confirmed pair only while a different input is open."""
    facts, store, job, decisions, index, slots, witness, trail, confirmations, pages = state
    count, key, _, budget = index
    match job, witness, budget:
        case (["ModelJob", question, "clientA", _, [], _], ["ModelAsk", _, at, ["Request", _], _, _],
              [_, 2, 2, grant, []]) if count > 5 and key == grant and store[0] == 4 and permits(state, height):
            base, wait = pending_query.read([facts, store, question, decisions])
        case _:
            return []
    match model_flat.pack(wait):
        case ["AwaitAnswer", ["Number", n], ["Context", _, _, [["User", "query-send"],
              ["Checkpoint", position, total, _] as cursor]]] if position > 0:
            pass
        case _:
            return []
    try:
        page = pages[position]
        slot = model_allowance.lookup(index, slots, [])
        match model_flat.pack(page), model_flat.pack(slot):
            case ([checkpoint, [["Rested"], ["Did", "send.0", ["OwnerConfirmed", accepted, hold, owner]] as row,
                   ["Did", "open_tasks", result], ["User", "query-send"], ["Checkpoint", prior, size, _] as tail]],
                  [[old, first], [_, ["ModelNote", _, origin, ["Context", original, _, past],
                   ["send.0", "fixture", _, _, ["Number", answered], _, note, value] as offer, _, _],
                   ["helper", winner, sent], [_, debit]]]):
                if not (checkpoint == cursor and position == prior + 1 and total == size + 4 and position <= count
                        and n == position + count + 10 and n == answered + 2
                        and sent <= at and origin == base and original == store and result == value and debit == budget
                        and past == [["User", "query-send"], tail] and accepted == ["Accepted", run, offer, winner]):
                    return []
            case _:
                return []
        saved = confirmations[note, winner]
    except KeyError:
        return None
    release = model_fresh_release.snapshot([*state[:6], trail], run, [count - 1, old, first], height, witness)
    if release is None:
        return None
    if model_flat.pack(saved) != row:
        return []
    delivery = [height, [count, *key], count, *slot, ["OwnerConfirmed", winner, hold, owner]]
    pair = model_fresh_release.archived(release, delivery)
    return [[job[2:], base, wait], page, pair] if pair else []


def permits(state, height):
    """Independent linked-state check. The original client and allowance guards still run."""
    facts, store, job, decisions, (_, head, saved, budget), _, witness, *_ = state
    match job, witness:
        case (["ModelJob", ["Question", event, step] as question, _, through, [], _],
              ["ModelAsk", writer, at, prior, repair, ["At", number]]):
            if (step != writer or at > height or through != at + model_clients.WINDOW or store[1] != repair
                    or facts[4] != ["Model", number] or len(pending_query.read([facts, store, question, decisions])) != 2):
                return False
        case _:
            return False
    match prior:
        case ["Request", source]:
            return source == event and (budget == [] or len(budget) == 5 and budget[0] != event)
        case ["Released", source, ask, start, report, owner]:
            match saved.get(start), number:
                case ["Superseded", [decision, closed, command], _, _], ["Next", n]:
                    return (source == event and ask != step and head == [ask, start]
                            and budget == [event, 1, 2, head, []] and decision == owner and closed <= at
                            and command == ["SupersedeModel", n, event, ask, repair, start, report, "owner"])
        case ["Reported", source, ask, start, report, lost, body] if body == model_outage.REFUSED:
            last = [[ask, start], report, lost]
            return (source == event and ask != step and lost + model_refusal.DELAY <= at
                    and head == [ask, start] and start not in saved and budget == [event, 1, 2, head, [1, last, last]])
    return False


MODEL = Spend("clientA", model_repair_race.MODEL.cutoff)


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
