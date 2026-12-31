"""Audit spent grants and compare a saved first publication on Spend. No signing or dispatch."""
from copy import deepcopy
import json

from experiments.gslt.task_changes import encode
from . import (model_body, model_clients, model_clients_worker, model_encoding_worker, model_fresh_release_worker,
               model_past, model_past_repair_worker as repair, model_past_worker as past,
               model_release_spend_worker as spend, model_return_worker, query_start_worker)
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
            return claim, prior, origin, context, answer, confirmed
    raise ValueError("missing previous Note")


def checked_read(run, read, command, *, allow_empty=False):
    """Keep a private copy before the next lookup can reuse the receipt buffer."""
    reply, ref = read(deepcopy(command))
    match deepcopy(reply):
        case {"details": [_, value]} if value or (allow_empty and value == []):
            check_receipt(reply, dict(run=run, kind=command[0], effect=["Quiet"], details=[ref, value]))
            return ref, value
    raise ValueError(f"missing {command[0]} evidence")


def archived_pair(run, ref, at, command, release):
    """The report is two positions before the pinned debit, even after the head advances."""
    if isinstance(release, list) and len(release) == 8:
        count = model_fresh_release_worker.page_count(command, release[2])
        return prior_pair(run, ref, at, count, command[-1][0], release)
    raise ValueError("missing prior confirmed pair")


def prior_pair(run, ref, at, count, position, release):
    """Check both reads against one archive height, count and first-debit position."""
    match release:
        case [_, _, _, link, entry, [_, _, _], _,
              ["Archived", *answer, ["OwnerConfirmed", _, _, _] as confirmed]] if len(answer) == 8:
            target = spend.first_report(run, ref, at, position - 2, link, entry)
            check_receipt({"header": release[:3]}, {"header": [at, target, count]})
            return answer, confirmed
    raise ValueError("missing prior confirmed pair")


def last_pause(run, read, cursor):
    ref, page = checked_read(run, read, ["PastPage", cursor])
    require(isinstance(page, list) and len(page) == 2, "missing last Pause")
    check_receipt({"cursor": page[0]}, {"cursor": cursor})
    return ref, page[1]


def answered(run, batch, heights, *, capacity, target=None):
    """Recover Note 15 at the head or by the saved return key. Delivery is as of the first read."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    key = [] if target is None else repair.repair_key(target)
    require(target is None or target[0] == 15, "wrong Spend return position")
    reader, head = checked_read(run, read, ["RepairReturn", target] if key else ["RepairHead"])
    match head:
        case [_, _, slot, adopted, *extra]:
            at = heights[-1][2]
            check_receipt({"head": head[:2]}, {"head": [at, 15]})
        case _:
            raise ValueError("missing Spend Note")
    proof, assignment, recipe = past.checked_slot(
        run, reader, at, 15, key, slot, clients=model_clients.CLIENTS, job=repair.offer_witness(extra, at_head=True))
    context, base = proof["context"], proof["base"]
    _, store, _, (_, cursor) = context
    require(proof["number"] == 37 and store[0] == 4 and model_past.cursor_fields(cursor)[0] == 13,
            "wrong Spend question or repair")
    check_receipt({"adoption": adopted}, {"adoption": repair.decision(store, base)})

    # Before requires the exact head. Only an explicit empty reply permits
    # one Continue, which must independently prove a strictly newer head.
    anchor = [proof["position"], *proof["key"]]
    command = ["ReleaseHistory", "Before", anchor]
    ref, release = checked_read(run, read, command, allow_empty=True)
    writers = [reader, ref, proof["key"][1], proof["note"], *proof["delivery"][1:2]]
    if release == []:
        command = ["ReleaseHistory", "Continue", anchor[0] + 1, anchor]
        ref, release = checked_read(run, read, command)
        writers.append(ref)
    answer, confirmed = archived_pair(run, ref, heights[-1][2], command, release)
    page_reader, rows = last_pause(run, read, cursor)
    frozen = [[*assignment, recipe], base, ["AwaitAnswer", ["Number", 37], context]]
    expanded = spend.confirmed_context(run, batch, heights, capacity, frozen, release, answer,
                                       confirmed, rows, page_reader, writers, grant=proof["previous"])
    # The earlier answer was checked against the same adopted program and rows.
    check_receipt({"result": [proof["value"], proof["prediction"]]}, {"result": [answer[3][-1], answer[4]]})
    return past.expanded_note(run, proof, assignment, recipe, expanded, capacity)


def recover(run, batch, heights, *, capacity, joined=False):
    """Read one historical request, starting with no pin, Pause cache or client observations."""
    proof, _ = _recover(run, batch, heights, capacity, joined, [])
    return proof


def _recover(run, batch, heights, capacity, joined, writers):
    """Retain the verified first grant separately for a possible last comparison."""
    run_id(run)
    require(type(joined) is bool, "unknown confirmation route")
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    reader, frozen, proof, report, previous = attempt(run, read, heights)
    fields, base, (_, (_, n), (_, store, question, rows)) = frozen
    head, key, event = proof["head"], proof["key"], proof["event"]
    step, start = key
    writers.extend((reader, start))
    claim = None

    def peek(command):
        ref, value = checked_read(run, read, command)
        return ref, heights[-1][2], value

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
            command = ["ReleaseHistory", "Held", [head, *key]]
            ref, at, held = peek(command)
            writers.append(ref)
            match held:
                case ["Held", _, _, late, release]:
                    check_receipt({"report": held[1:3]}, {"report": report})
                case _:
                    raise ValueError("missing prior confirmed pair")
            answer, confirmed = archived_pair(run, ref, at, command, release)
            repair.no_reply(proof, writers, at, *report, late)
        else:
            claim, prior, origin, context, answer, confirmed = prior_note(peek, writers, proof, frozen, joined)
            previous = claim[3]
            release = pinned([head - 1, *prior])
            original = release[4][1][1][2][2]
            check_receipt(dict(phase=release[-1], context=context, base=origin), dict(
                phase=["Archived"], context=["Context", store, ["Question", original[2][1], answer[0]], original[3]],
                base=base))
        page_reader, page = last_pause(run, read, rows[1])
        expanded = spend.confirmed_context(run, batch, heights, capacity, frozen, release, answer,
                                           confirmed, page, page_reader, writers, grant=previous)
        proof["confirmation"] = "Pause" if confirmed is None else "PauseAndRecord"
    # At 37 this decision belongs to the prior input. Retain its actual target.
    proof.update(observed=release[0], target=release[1], decision=release[5])
    return past.expanded_note(run, proof, fields[:3], proof["recipe"], expanded, capacity), claim


def saved_return(run, batch, heights, *, capacity, uri, records=None, prepared=None, submission=None):
    """Check a verified copy of the winner's original AnswerModel for 37.

    The caller supplies independent fixture evidence of readiness for this writer.
    Even the final ModelClaim cannot reserve the job against another outcome.
    """
    records, submission = deepcopy((records, submission))
    writer = saved_writer(prepared, submission)
    writers = [writer] if writer else []
    proof, claim = _recover(run, batch, heights, capacity, False, writers)
    require(claim is not None, "expected an unreported first grant for 37")
    step, start = proof["key"]
    # Keep target at 13, the earlier release. The pending answer has a different key.
    proof["return_target"] = [proof["head"] + 1, step, start]
    if publication_ready(run, uri, proof, proof["recipe"], records, prepared, submission, writer):
        at, current = final_read(run, batch, heights, writers, ["ModelClaim", step])
        check_receipt({"claim": current}, {"claim": ["Unreported", at, *claim[2:]]})
        proof.update(checked_at=at, relay=prepared)
    return proof


def saved_writer(prepared, submission):
    """Include the original writer in the history's distinctness checks."""
    if prepared is None:
        require(submission is None, "publication evidence without a copy")
        return None
    require(isinstance(prepared, str), "expected the original deploy text")
    match json.loads(prepared):
        case {"deploy": str(writer)} if writer:
            return writer
    raise ValueError("missing saved writer")


def publication_ready(run, uri, proof, recipe, records, prepared, submission, writer):
    """Check the exact exchange and original deploy. A fresh live read must still follow."""
    step, start = proof["key"]
    reports = model_body.reports(start)
    if records is not None and records != []:
        request = dict(run=run, request_id=step, attempt=proof["number"] + 1,
                       payload=bytes.fromhex(proof["request_body"]))
        reports = [body for body in reports if query_start_worker.matches_bytes(
            records, request, model_body.response_bytes(body), status=200)]
        require(len(reports) == 1, "different Spend exchange")
        proof["provider"] = 200
    if prepared is None:
        return False
    _, store, (_, event, _), _ = proof["context"]
    version = [store[1], recipe]
    prefix = ["AnswerModel", ["Number", proof["number"]], event, step, version, start,
              ["Wants", "open_tasks"]]
    terms = (past.command_term(run, uri, [*prefix, body]) for body in reports)
    require(any(prepared == encode(dict(signer=proof["client"], deploy=writer, term=term)).decode()
                for term in terms), "different saved return")
    if submission != {"ready": writer}:
        if submission is not None:
            proof["submission"] = model_return_worker.observed_status(submission, writer)
        return False
    return proof["provider"] == 200


def final_read(run, batch, heights, writers, command):
    read = model_past.verified_reader(batch, heights)
    ref, current = checked_read(run, read, command)
    require(isinstance(ref, str) and ref and ref not in writers
            and all(ref != earlier for earlier, _, _ in heights[:-1]), "reused final reader")
    return heights[-1][2], current
