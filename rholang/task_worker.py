"""Read one verified observation. This process neither signs nor runs a tool."""
import json
import sys


def decision(receipt, run, read, comparison):
    """Recover a historical choice by proposal and check IDs. Never suggest a retry."""
    ticket, check = comparison
    details = receipt.get("details") if isinstance(receipt, dict) else None
    if (receipt != dict(run=run, kind="Decision", effect=["Quiet"], details=details)
            or not isinstance(details, list) or len(details) != 3 or details[:2] != [read, ticket]):
        raise ValueError("need the matching settled decision read")
    ids = [ticket, check, read]
    record = details[2]
    match record:
        case []:
            result = ["Unknown", ticket, check]
        case [["Decide", ref, tested, mode], writer, kind, [revision, base], [version, active]]:
            if ((ref, tested) != (ticket, check) or type(revision) is not int or revision < 0
                    or type(version) is not int or (base == "genesis") != (revision == 0)):
                raise ValueError("wrong comparison or revision")
            ids.extend([writer, base])
            if mode == "Keep":
                valid = (kind, version, active) == ("Kept", revision, base)
            else:
                modes = ("Extend",) if revision == 0 else ("Augment", "Replace")
                valid = mode in modes and (kind, version, active) == ("Adopted", revision + 1, writer)
            if not valid:
                raise ValueError("inconsistent owner decision")
            result = ["Decided", record]
        case _:
            raise ValueError("malformed decision")
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("missing or repeated decision writer")
    return result


def refresh(receipt, run, read, cached):
    """Only the verified read supplies the cursor and base. The cache is diagnostic."""
    if (receipt["kind"] != "Refreshed" or receipt["run"] != run or receipt["effect"] != ["Quiet"]
            or len(receipt["details"]) != 3 or receipt["details"][0] != read):
        raise ValueError("need the matching settled refresh")
    _, counter, store = receipt["details"]
    revision, base, current, fallback, rows = store
    ticket, check, origin, mode, _ = current
    # An activation writes its own manifest. Rollback writes a new base
    # but keeps the original Extend manifest and drops the fallback.
    if type(revision) is not int or revision < 1:
        raise ValueError("invalid task revision")
    writers = [ticket, check, origin, read]
    if fallback:
        if (revision < 2 or mode not in ("Augment", "Replace") or len(fallback) != 5
                or fallback[3] != "Extend"):
            raise ValueError("inconsistent fallback")
        writers.extend(fallback[:3])
    elif mode != "Extend" or revision == 2:
        raise ValueError("missing fallback")
    if not fallback and revision > 1:
        writers.append(base)
    elif base != origin:
        raise ValueError("wrong activation writer")
    if not all(isinstance(w, str) and w for w in writers) or len(set(writers)) != len(writers):
        raise ValueError("missing or repeated task writer")
    same = None if cached is None else cached["run"] == run and cached["manifest"] == current
    return dict(run=run, counter=counter, revision=revision, base=base, origin=origin, manifest=current,
                fallback=fallback, rows=rows, same_manifest=same)


def delivery(job, facts, store, read, *, completed=None, buffered_by=None):
    phase, offer, *writers = job
    slot, route, event, question, number, base, note, value = offer
    _, turn, counter, (_, history), pending = facts
    _, entry, previous = history
    if ((slot, route) != ("send.0", "fixture") or not store[2] or store[1] != base
            or turn != ["Turn", ["Think"]] or pending != ["Ready"] or counter != ["At", ["Next", number]]
            or history[0] != "Add" or entry != ["Did", "open_tasks", value]
            or previous[:2] != ["Add", ["User", "query-send"]]
            or len(value) != 2 or value[0] != "Ids" or not isinstance(value[1], list)):
        raise ValueError("delivery does not match the current Note")
    identities = [event, question, base, note, *writers, read]
    if completed is not None:
        identities.append(completed)
    if buffered_by is not None:
        identities.append(buffered_by)
    if (len(writers) != {"Offered": 0, "Started": 1, "Held": 2}[phase]
            or not all(isinstance(i, str) and i for i in identities)
            or len(set(identities)) != len(identities)):
        raise ValueError("missing or repeated delivery writer")
    if phase == "Offered":
        return ["Start", offer]
    return ["AwaitOutcome", offer, *writers]


def recorded(history, facts, store, run, read, *, buffered_by=None):
    """Check the statement against the preceding local Note after a lost reply."""
    _, (_, _, statement), previous = history
    tag, (status, source, offer, winner), hold, writer = statement
    if (tag, status, source) != ("OwnerConfirmed", "Accepted", run) or not writer:
        raise ValueError("wrong confirmation")
    prior = [*facts[:3], ["Past", previous], facts[4]]
    delivery(["Held", offer, winner, hold], prior, store, read, completed=writer, buffered_by=buffered_by)
    return ["Recorded", statement]


def inspect(receipt, run, read, records=None, *, correction=False):
    if (receipt["kind"] != "Observed" or receipt["run"] != run or receipt["details"] != [read]
            or receipt["effect"] != ["Quiet"]):
        raise ValueError("need the matching settled inspection")
    facts, store, job = receipt["state"]
    if job[:1] != ["Buffered"]:
        return next_action(facts, store, job, run, read, records)
    _, saved, inner = job
    hold, writer, event = saved
    lesson = correction and event == "include-waiting" and store[2] and not store[3]
    if not writer or (event not in ("query.1", "query.2") and not lesson):
        raise ValueError("invalid saved input")
    if inner:
        if len(inner) != 4 or inner[0] != "Held" or inner[3] != hold:
            raise ValueError("wrong hold for saved question")
    else:
        check_buffered_confirmation(facts, store, run, read, hold, writer)
    action = next_action(facts, store, inner, run, read, records, buffered_by=writer)
    if action[0] == "Idle":
        action = ["Resume", saved]
    return ["Buffered", saved, action]


def check_buffered_confirmation(facts, store, run, read, hold, writer):
    """Recover the original send even after more local queries in its turn."""
    def previous(number):
        if len(number) != 2 or number[0] != "Next":
            raise ValueError("missing question number")
        return number[1]

    _, turn, (_, counter), (_, history), pending = facts
    if turn == ["Turn", ["Rest"]]:
        if pending != ["Ready"] or history[:2] != ["Add", ["Rested"]]:
            raise ValueError("missing Pause")
        history = history[2]
        counter = previous(counter)
    elif pending[:1] == ["Model"]:
        if turn != ["NoTurn"] or counter != ["Next", pending[1]]:
            raise ValueError("wrong model question")
        counter = pending[1]
    elif turn != ["Turn", ["Think"]] or pending != ["Ready"]:
        raise ValueError("unexpected continuation")
    while history[0] == "Add" and history[1][:2] == ["Did", "open_tasks"]:
        history = history[2]
        counter = previous(counter)
    if history[0] != "Add" or history[1][:2] != ["Did", "send.0"]:
        raise ValueError("missing confirmation")
    original = ["State", ["Turn", ["Think"]], ["At", counter], ["Past", history], ["Ready"]]
    _, statement = recorded(history, original, store, run, read, buffered_by=writer)
    if statement[2] != hold:
        raise ValueError("wrong confirmation for saved question")


def paired_action(job, store, history, turn, pending, read):
    """Check both identities in Past. Report the next step without choosing a draft."""
    match job:
        case ["Pair", base, ["Compared", ticket, tested, _, draft, _] as first, other]:
            if base != store[1] or not store[2] or store[3]:
                raise ValueError("wrong comparison base")
        case _:
            raise ValueError("missing first comparison")
    ids = [base, ticket, tested, read]
    match other:
        case ["Testing", ref, parent, alternative]:
            if turn != ["NoTurn"] or len(pending) != 3 or pending[0] != "Tool" or pending[2] != "propose":
                raise ValueError("no pending alternative")
            action = ["Check", ref]
        case ["Compared", ref, check, parent, alternative, _]:
            ids.append(check)
            action = None  # The ordinary Step or pending model question still applies.
            if turn == ["Turn", ["Rest"]]:
                if pending != ["Ready"] or history[:2] != ["Add", ["Rested"]]:
                    raise ValueError("missing Pause")
                action = ["Alternatives", [ticket, tested], [ref, check]]
                history = history[2]
            elif not ((turn == ["Turn", ["Think"]] and pending == ["Ready"])
                      or (turn == ["NoTurn"] and pending[:1] == ["Model"])):
                raise ValueError("unexpected comparison phase")
            if history[:2] != ["Add", ["Did", "propose", other]]:
                raise ValueError("wrong second comparison")
            history = history[2]
        case _:
            raise ValueError("missing alternative")
    ids.append(ref)
    if (parent != ticket or draft == alternative or history[:2] != ["Add", ["Did", "propose", first]]
            or not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids)):
        raise ValueError("inconsistent comparisons")
    return action


def batch_action(job, store, history, pending, read):
    if len(job) < 2 or not store[2] or store[3] or job[1] != store[1]:
        raise ValueError("wrong batch revision")
    match job, pending:
        case ["Batch", base, ["Testing", ticket, _, _]], ["Tool", _, "propose"]:
            writers = [read, base, ticket]
            action = ["Check", ticket]
        case ["NextCall", base, ticket, check, waiting], ["Tool", _, "open_tasks"]:
            writers = [read, base, ticket, check]
            match history:
                case ["Add", ["Did", "propose", [kind, ref, tested, _, _, _] as result], _]:
                    if (ref != ticket or tested != check or kind not in ("Compared", "Revise")
                            or waiting != (result if kind == "Compared" else ["Lesson", ticket])):
                        raise ValueError("wrong batch comparison")
                case _:
                    raise ValueError("missing batch comparison")
            action = ["Continue", base, ticket, check]
        case _:
            raise ValueError("wrong batch phase")
    if not all(isinstance(i, str) and i for i in writers) or len(set(writers)) != len(writers):
        raise ValueError("missing or repeated batch writer")
    return action


def next_action(facts, store, job, run, read, records, *, buffered_by=None):
    _, turn, (_, counter), (_, history), pending = facts
    revision, base, current, fallback, rows = store
    if job and job[0] in ("Batch", "NextCall"):
        if turn != ["NoTurn"] or len(pending) != 3 or counter != ["Next", pending[1]]:
            raise ValueError("wrong batch question")
        return batch_action(job, store, history, pending, read)
    if job[:1] == ["Pair"]:
        action = paired_action(job, store, history, turn, pending, read)
        if action is not None:
            return action
    if job and job[0] in ("Offered", "Started", "Held"):
        waiting = delivery(job, facts, store, read, buffered_by=buffered_by)
        if job[0] == "Offered" and records:
            raise ValueError("unexpected destination evidence before Start")
        if job[0] == "Held" and records == [["Accepted", run, job[1], job[2]]]:
            return ["ForOwner", ["Confirm", job[3], records]]
        return waiting
    if pending[0] == "Tool":
        if pending[2] != "propose" or len(job) != 4 or job[0] != "Testing":
            raise ValueError("no matching draft")
        return ["Check", job[1]]
    if pending[0] == "Model":
        # Recover the original offer for comparison. Never request another call.
        return ["AwaitAnswer", pending[1], ["Context", store, job, history]]
    if pending != ["Ready"]:
        raise ValueError("unknown obligation")
    if turn == ["Turn", ["Think"]]:
        if not job and history[0] == "Add" and history[1][:2] == ["Did", "send.0"]:
            return recorded(history, facts, store, run, read)
        return ["Step"]
    if turn != ["Turn", ["Rest"]]:
        raise ValueError("unknown turn")
    if job:
        if len(job) != 6 or job[0] != "Compared":
            raise ValueError("no matching comparison")
        return ["AwaitOwner", job[1], job[2]]
    return ["Idle", counter, revision, base, current, fallback, rows]


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    operation = decision if "comparison" in payload else refresh if "cached" in payload else inspect
    print(json.dumps(operation(**payload)))
