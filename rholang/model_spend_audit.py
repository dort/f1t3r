"""Recover an already spent grant on the two Spend fixtures. No dispatch or replay authority."""
from copy import deepcopy

from . import (model_clients, model_clients_worker, model_encoding_worker, model_past,
               model_past_repair_worker as repair, model_past_worker as past, model_release_spend_worker as spend)
from .probe import require
from .protocol import check_receipt, run_id


def attempt(run, read, heights):
    """QueryAttempt retains the previous key in a report but omits it from a live claim."""
    reply, reader = read(["QueryAttempt"])
    at = heights[-1][2]
    match deepcopy(reply):
        case {"details": [_, _, [_, _, _] as frozen]}:
            report, observed, previous = [], frozen, []
        case {"details": [_, _, [_, [[_, _] as previous, [_, ["ModelReport", frozen, writer, lost], _, _]],
                                  _, _] as observed]}:
            report = [writer, lost]
        case _:
            raise ValueError("missing spent question")
    check_receipt(reply, dict(run=run, kind="QueryAttempt", effect=["Quiet"], details=[reader, at, observed]))
    match frozen:
        case [fields, _, ["AwaitAnswer", ["Number", n], ["Context", [4, _, _, _, _],
              ["Question", event, step], [["User", "query-send"], cursor]]]]:
            require(past.number(n) in (35, 37), "expected the two Spend fixtures")
        case _:
            raise ValueError("missing revised question")
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, at)
    require(assignment[0] == past.A and start, "need a spent grant")
    client, _, started = assignment[2]
    key = [step, start]
    # These two fixtures have equal offsets from twice the page number.
    # Both the question and the debit must subsequently match the archive.
    spent = 2 if n == 35 else 1
    position = n - model_past.cursor_fields(cursor)[0] - 9
    require(position == (14 if spent == 2 else 15), "wrong Spend checkpoint")
    repair.repair_key([position, *key])
    expected = [event, spent, 2, key, []]
    if report:
        repair.repair_key([position - 1, *previous])
        require(type(lost) is int and started <= lost <= at, "wrong report height")
        check_receipt({"attempt": observed}, {"attempt": [
            ["Reported", event, step, start, writer, lost, ["NoReply"]],
            [previous, [step, ["ModelReport", frozen, writer, lost], [], ["NoReply"]]], position, expected]})
    proof = dict(number=n, event=event, key=key, client=client, started=started, recipe=recipe,
                 attempt_at=at, head=position if report else position - 1, spent=spent, provider=None,
                 status="Held" if report else "Unreported")
    return reader, frozen, proof, report, previous


def prior_note(peek, writers, proof, frozen, joined):
    """The original installation has two reads. The separate copy also supplies the private confirmation."""
    step = proof["key"][0]
    head = proof["head"]
    if joined:
        ref, at, view = peek(["SpendConfirmation"])
        match view:
            case [claim, slot, ["OwnerConfirmed", _, _, _] as confirmed]:
                pass
            case _:
                raise ValueError("missing confirmation for the previous grant")
    else:
        ref, at, claim = peek(["ModelClaim", step])
        confirmed = None
    writers.append(ref)
    match claim:
        case ["Unreported", _, _, [_, _] as previous, _, _]:
            check_receipt({"claim": claim}, {"claim": [
                "Unreported", at, head, previous, [proof["event"], 1, 2, proof["key"], []], frozen]})
        case _:
            raise ValueError("missing first grant")
    target = [head, *previous]
    repair.repair_key(target)
    if not joined:
        ref, at, history = peek(["ModelHistory", target])
        writers.append(ref)
        require(isinstance(history, list), "missing previous Note")
        check_receipt({"header": history[:3]}, {"header": [at, target, head]})
        slot = history[3:]
    match slot:
        case [[_, _] as prior, [ask, ["ModelNote", assigned, origin, context, offer,
              prediction, noted], delivery, [body, debit]]]:
            answer = [ask, assigned, debit, offer, prediction, noted, body, delivery]
            return previous, prior, origin, context, answer, confirmed
    raise ValueError("missing previous Note")


def recover(run, batch, heights, *, capacity, joined=False):
    """Read one historical request, starting with no pin, Pause cache or client observations."""
    run_id(run)
    require(type(joined) is bool, "unknown confirmation route")
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, frozen, proof, report, previous = attempt(run, read, heights)
    fields, base, (_, (_, n), (_, store, question, rows)) = frozen
    head, key, event = proof["head"], proof["key"], proof["event"]
    step, start = key
    writers = [reader, start]

    def peek(command):
        reply, ref = read(deepcopy(command))
        match deepcopy(reply):
            case {"details": [_, value]} if value:
                check_receipt(reply, dict(run=run, kind=command[0], effect=["Quiet"], details=[ref, value]))
                return ref, heights[-1][2], value
        raise ValueError(f"missing {command[0]} evidence")

    def pinned(target):
        repair.repair_key(target)
        ref, at, view = peek(["ReleaseHistory", target])
        writers.append(ref)
        match view:
            case [_, _, _, link, entry, [_, _, _], _, _]:
                observed = spend.first_report(run, ref, at, target[0], link, entry)
                check_receipt({"header": view[:3], "pin": observed}, {"header": [at, target, head], "pin": target})
                return view
        raise ValueError("missing owner release")

    if n == 35:
        if report:
            # The successor's NoReply moved the head. Its immutable link identifies the first report.
            release = pinned([head - 1, *previous])
            at, _, _, link, entry, decision, late, phase = release
            writers.extend(spend.resolution(run, writers, at, link, entry, decision, late))
            require(isinstance(phase, list) and len(phase) == 7, "missing second report")
            repair.no_reply(proof, writers, at, *report, phase[-1])
            expected = ["Reported", step, fields, [event, 2, 2, key, []], *report, phase[-1]]
        else:
            release, checked = spend.discover(run, batch, heights)
            writers.extend(checked)
            expected = ["Ask", step, fields, [event, 2, 2, key, []]]
        _, target, count, link, entry, (_, closed, _), _, phase = release
        (_, prior, _, _), origin, (_, (_, number), original) = entry[1][1]
        require(count == head and number + 1 == n and closed <= fields[1] - model_clients.WINDOW,
                "wrong debit or wake")
        check_receipt(dict(phase=phase, base=origin, context=original), dict(
            phase=expected, base=base, context=["Context", store, ["Question", event, target[1]], rows]))
        proof["confirmation"] = None  # No delivery of this successor.
        writers.append(step)
        full = repair.prompt(run, batch, heights, capacity, base, prior, original, number, writers,
                             target=[target[0] - 1, *link], head=head)
        expanded = ["Context", store, question, full[3]]
    else:
        if report:
            # QueryAttempt exposes the live budget. Independently check the immutable debit and fields.
            ref, at, history = peek(["ModelHistory", []])
            writers.append(ref)
            record = [step, ["ModelReport", frozen, *report], [], [["NoReply"], [event, 1, 2, key, []]]]
            check_receipt({"history": history}, {"history": [at, [], head, previous, record]})
            # Held checks the actual first debit and reads the sealed helper confirmation.
            ref, at, held = peek(["ReleaseHistory", "Held", [head, *key]])
            writers.append(ref)
            match held:
                case ["Held", _, _, late, [_, _, _, link, entry, [_, _, _], _,
                      ["Archived", *answer, ["OwnerConfirmed", _, _, _] as confirmed]] as release]:
                    check_receipt({"report": held[1:3]}, {"report": report})
                case _:
                    raise ValueError("missing prior confirmed pair")
            target = spend.first_report(run, ref, at, head - 2, link, entry)
            check_receipt({"header": release[:3]}, {"header": [at, target, head]})
            repair.no_reply(proof, writers, at, *report, late)
        else:
            previous, prior, origin, context, answer, confirmed = prior_note(peek, writers, proof, frozen, joined)
            release = pinned([head - 1, *prior])
            original = release[4][1][1][2][2]
            check_receipt(dict(phase=release[-1], context=context, base=origin), dict(
                phase=["Archived"], context=["Context", store, ["Question", original[2][1], answer[0]], original[3]],
                base=base))
        page_reader, _, page = peek(["PastPage", rows[1]])
        require(isinstance(page, list) and len(page) == 2, "missing last Pause")
        check_receipt({"cursor": page[0]}, {"cursor": rows[1]})
        expanded = spend.confirmed_context(run, batch, heights, capacity, frozen, release, answer,
                                           confirmed, page[1], page_reader, writers, grant=previous)
        proof["confirmation"] = "Pause" if confirmed is None else "PauseAndRecord"
    # At 37 this decision belongs to the prior input. Retain its actual target.
    proof.update(observed=release[0], target=release[1], decision=release[5])
    return past.expanded_note(run, proof, fields[:3], proof["recipe"], expanded, capacity)
