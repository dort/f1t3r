"""Cold Start for 38, recovery and saved answer checks after a release. No signing or dispatch."""
from copy import deepcopy

from . import (model_body, model_clients, model_clients_worker, model_encoding_worker, model_fresh_release_worker,
               model_past, model_past_repair_worker as repair, model_past_worker as past,
               model_release_spend_worker as spend, model_spend_audit as audit, model_spend_page)
from .probe import require
from .protocol import check_receipt, run_id


def linked(run, batch, heights, *, completed):
    """Pin report 15 from the head. Its late evidence is as of the second observation."""
    read = model_past.verified_reader(batch, heights)
    reader, head = audit.checked_read(run, read, ["ModelHistory", []])
    at = heights[-1][2]
    count = 16 if completed else 15
    match head:
        case [_, _, _, [_, _] as link, entry]:
            check_receipt({"head": head[:3]}, {"head": [at, [], count]})
        case _:
            raise ValueError("missing Spend head")
    if completed:
        pin = [15, *link]
        repair.repair_key(pin)
    else:
        pin = spend.first_report(run, reader, at, 15, link, entry)
    ref, view = audit.checked_read(run, read, ["SpendPrior", pin])
    writers = [reader, ref]
    release, prior, answer, confirmed = checked_pair(run, ref, heights[-1][2], count, view, writers)
    check_receipt({"pin": release[1]}, {"pin": pin})
    if not completed:
        check_receipt({"report": release[3:5]}, {"report": head[3:]})
    return release, prior, answer, confirmed, writers, entry


def checked_pair(run, ref, observed, count, view, writers):
    """The released report at 15 and the preceding delivery share one archive snapshot."""
    match view:
        case [[_, _, _, previous, report, [_, _, _] as decision, late, _] as release, prior]:
            target = spend.first_report(run, ref, observed, 15, previous, report)
            check_receipt({"header": release[:3]}, {"header": [observed, target, count]})
        case _:
            raise ValueError("missing linked Spend releases")
    writers.extend(spend.resolution(run, writers, observed, previous, report, decision, late))
    answer, confirmed = audit.prior_pair(run, ref, observed, count, 15, prior)
    return release, prior, answer, confirmed


def expand(run, batch, heights, capacity, release, prior, answer, confirmed, writers):
    """The two attempts share all Pause rows. Only the question writer changes."""
    frozen = release[4][1][1]
    match frozen:
        case [_, _, ["AwaitAnswer", ["Number", 37], ["Context", _, _, [_, cursor]]]]:
            require(model_past.cursor_fields(cursor)[0] == 13, "wrong Spend checkpoint")
        case _:
            raise ValueError("expected the released question at 37")
    reader, rows = audit.last_pause(run, model_past.verified_reader(batch, heights), cursor)
    return spend.confirmed_context(run, batch, heights, capacity, frozen, prior, answer,
                                   confirmed, rows, reader, writers, grant=release[3])


def live_start(before, batch, *, capacity):
    """Only the live successor, with its own winning receipt and confirmation, can issue a request."""
    before = deepcopy(before)

    def rebuild(run, reader, at, opened):
        heights = [[reader, "QueryAttempt", at]]
        release, prior, answer, confirmed, writers, _ = linked(run, batch, heights, completed=False)
        debit = release[4][3][1]
        _, base, (_, _, (_, store, (_, event, _), rows)) = release[4][1][1]
        fields, _, (_, _, (_, _, question, _)) = opened
        require(release[5][1] <= fields[1] - model_clients.WINDOW, "wake before release")
        check_receipt(dict(phase=release[-1], opened=opened), dict(
            phase=["Ask", question[2], fields, debit],
            opened=[fields, base, ["AwaitAnswer", ["Number", 38],
                                   ["Context", store, ["Question", event, question[2]], rows]]]))
        writers.extend([reader, question[2]])
        pages = model_spend_page.guard_pages(before, batch)
        full = expand(run, pages, heights, capacity, release, prior, answer, confirmed, writers)
        return ["Context", store, question, full[3]], heights[-1][2]

    return past.checked_start(before, rebuild, clients=model_clients.CLIENTS, capacity=capacity)


def interrupted(run, batch, heights, *, capacity):
    """Read both requests as of one peek. Neither a claim nor a report proves acceptance."""
    proof, _ = _successor(run, batch, heights, capacity, [], settled=False)
    return proof


def outcome(run, batch, heights, *, capacity):
    """Recover the decision while the successor is held or its delivery is still observable.

    Start without either verdict. The result describes the first joint
    peek only, even if the helper or a late writer acts during recovery.
    """
    proof, _ = _successor(run, batch, heights, capacity, [], settled=True)
    return proof


def _successor(run, batch, heights, capacity, writers, *, settled):
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    command = "SpendOutcome" if settled else "SpendInterrupted"
    ref, view = audit.checked_read(run, read, [command])
    return rebuild_successor(run, batch, heights, capacity, writers, ref, view, settled=settled)


def rebuild_successor(run, batch, heights, capacity, writers, ref, view, *, settled):
    """Check the pair from the first verified peek before walking the frozen pages."""
    at = heights[-1][2]
    match view:
        case [[*_, ["Ask", step, fields, debit]], _] if not settled:
            count, status = 15, "Unreported"
        case [[*_, ["Reported", step, fields, debit, writer, lost, late]], _]:
            count, status = 16, "Held"
        case [[*_, ["Noted", step, fields, debit, _, _, _, _, _, _]], _] if settled:
            count, status = 16, "Noted"
        case _:
            raise ValueError("unexpected successor phase")
    writers.append(ref)
    release, prior, answer, confirmed = checked_pair(run, ref, at, count, view, writers)
    _, _, _, _, original, decision, _, _ = release
    event, *_ = original[3][1]
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, at)
    require(start and assignment[0] == past.A and decision[1] <= assignment[1] - model_clients.WINDOW,
            "missing or unrelated successor grant")
    check_receipt({"debit": debit}, {"debit": [event, 2, 2, [step, start], []]})
    writers.extend([step, start])
    client, _, started = assignment[2]
    second = dict(number=38, key=[step, start], client=client, started=started, spent=2, provider=None,
                  status=status)
    if status == "Held":
        repair.no_reply(second, writers, at, writer, lost, late)
    elif status == "Noted":
        checked_note(run, release, answer, second, writers)
    full = expand(run, batch, heights, capacity, release, prior, answer, confirmed, writers)
    return requests(run, release, full, second, assignment, recipe, capacity), release


def checked_note(run, release, answer, second, writers):
    """The successor ran the same repaired query on the same rows as the prior confirmed Note."""
    at, _, _, _, original, _, _, phase = release
    _, _, _, _, offer, prediction, noted, body, delivery, steps = phase
    _, _, (_, _, (_, store, (_, event, _), _)) = original[1][1]
    step, start = second["key"]
    require(type(noted) is int and second["started"] <= noted <= at and body in model_body.reports(start),
            "wrong successor Note height or response")
    match offer:
        case [_, _, _, _, _, _, writer, value]:
            writers.append(writer)
        case _:
            raise ValueError("missing successor offer")
    check_receipt(dict(offer=offer, prediction=prediction), dict(
        offer=["send.0", "fixture", event, step, ["Number", second["number"]], store[1], writer, answer[3][-1]],
        prediction=answer[4]))
    match delivery:
        case []:
            pass
        case ["helper", _, sent] if type(sent) is int and noted <= sent <= at:
            pass
        case _:
            raise ValueError("invalid successor helper grant")
    status, following, path = model_fresh_release_worker.continuation(run, offer, delivery, steps, at)
    writers.extend(command[0] for _, command in path)
    second.update(note=writer, value=value, prediction=prediction, delivery=delivery,
                  delivery_status=status, following=following, destination="Unknown",
                  client_response=dict(status=200, body=model_body.response_bytes(body).hex()))


def saved_return(run, batch, heights, *, capacity, uri, records=None, prepared=None, submission=None):
    """Compare the saved AnswerModel for 38. Never reissue either request.

    The first observation pins both attempts. The final observation must
    still show the same released head and unreported second grant. A late
    answer to the first request can arrive independently during recovery.
    """
    records, submission = deepcopy((records, submission))
    writer = audit.saved_writer(prepared, submission)
    writers = [writer] if writer else []
    proof, release = _successor(run, batch, heights, capacity, writers, settled=False)
    second = proof["second"]
    require(second["status"] == "Unreported", "successor already reported")
    second["return_target"] = [release[2] + 1, *second["key"]]
    _, _, (_, _, _, recipe), _ = release[7]
    if not audit.publication_ready(run, uri, second, recipe, records, prepared, submission, writer):
        return proof

    at, current = audit.final_read(run, batch, heights, writers, ["SpendRecheck"])
    match current:
        case [_, _, _, _, _, _, late, _]:
            check_receipt({"release": current}, {"release": [at, *release[1:6], late, release[7]]})
        case _:
            raise ValueError("missing successor recheck")
    if late != release[6]:
        first = proof["first"]
        require(not release[6] and late, "changed earlier answer")
        sender, _ = model_fresh_release_worker.late_copy(late, first["key"][1], proof["observed"], at)
        require(sender not in writers and all(sender != ref for ref, _, _ in heights), "reused late writer")
    second.update(checked_at=at, relay=prepared)
    return proof


def recover(run, batch, heights, *, capacity):
    """Read the archived successor and its original report. A helper grant cannot establish delivery."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    release, prior, answer, confirmed, writers, entry = linked(run, batch, heights, completed=True)
    return rebuild_archived(run, batch, heights, capacity, release, prior, answer, confirmed,
                            writers, entry, note_observed=heights[-2][2])


def rebuild_archived(run, batch, heights, capacity, release, prior, answer, confirmed, writers, entry, *, note_observed):
    """Check Note 16 and expand the original prompt from its checked release, even after a new head."""
    _, _, _, _, report, decision, _, phase = release
    require(phase == ["Archived"], "expected an archived release")
    _, base, (_, _, (_, store, (_, event, _), rows)) = report[1][1]
    match entry:
        case [step, ["ModelNote", following, origin, context,
              ["send.0", "fixture", _, _, _, _, writer, value] as offer, prediction, noted],
              ["helper", sender, sent] as delivery, [body, spent]]:
            pass
        case _:
            raise ValueError("missing answered successor")
    assignment, recipe = model_encoding_worker.assignment(following)
    start = model_clients_worker.check_assignment(*assignment, noted)
    require(start and assignment[0] == past.A and decision[1] <= assignment[1] - model_clients.WINDOW
            and type(sent) is int and noted <= sent <= note_observed and body in model_body.reports(start),
            "wrong successor grant or response")
    question = ["Question", event, step]
    check_receipt(dict(base=origin, context=context, offer=offer, debit=spent), dict(
        base=base, context=["Context", store, question, rows],
        offer=["send.0", "fixture", event, step, ["Number", 38], store[1], writer, value],
        debit=[event, 2, 2, [step, start], []]))
    writers.extend([step, start, writer, sender])
    full = expand(run, batch, heights, capacity, release, prior, answer, confirmed, writers)
    # The preceding answer is now checked against the original MM2 lesson.
    check_receipt(dict(result=[value, prediction]), dict(result=[answer[3][-1], answer[4]]))
    second = dict(number=38, key=[step, start], client=assignment[2][0], note=writer, spent=2,
                  value=value, prediction=prediction, delivery=delivery, provider=None,
                  client_response=dict(status=200, body=model_body.response_bytes(body).hex()))
    return requests(run, release, full, second, assignment, recipe, capacity)


def requests(run, release, full, second, assignment, recipe, capacity):
    """Only the Step changes in the expanded context. Use each grant's own encoding."""
    at, target, _, _, report, decision, late, _ = release
    _, (_, (fields, _, _), reporter, lost), _, _ = report
    _, store, (_, event, _), rows = full
    question = ["Question", event, second["key"][0]]
    first = dict(number=37, key=target[1:], client=fields[2][0], report=[reporter, lost, ["NoReply"]],
                 spent=1, late=late, provider=None)
    return dict(observed=at, target=target, decision=decision, repair=store[1],
                first=past.expanded_note(run, first, fields[:3], fields[3], full, capacity),
                second=past.expanded_note(run, second, assignment, recipe,
                                          ["Context", store, question, rows], capacity))
