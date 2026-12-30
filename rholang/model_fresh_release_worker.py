"""Audit a released question through NoReply, delivery or rollback. No dispatch."""
import json
import sys

from . import (model_body, model_buffered_reply, model_clients, model_clients_worker, model_counted,
               model_delayed_answer_worker, model_delivery_status, model_encoding_worker, model_flat,
               model_fresh_claim, model_fresh_reply, model_outage)
from .model_fresh_release import PAGE_SIZE
from .probe import require
from .protocol import check_receipt


def late_copy(late, start, lost, height):
    match late:
        case []:
            return None, None
        case [str(writer), at, body] if writer and type(at) is int:
            require(lost <= at <= height and body in model_body.reports(start), "wrong late answer")
            return writer, body
    raise ValueError("malformed late answer")


def released(receipt, run, read, target, *, paired=None):
    """The resolution must name precisely the immutable first debit."""
    match receipt:
        case {"details": [ref, [height, query, count, previous,
              [_, ["ModelReport", _, _, _], [], _] as entry, [str(owner), closed, command] as decision, late, phase]]}:
            require(receipt == dict(run=run, kind="ReleaseHistory", effect=["Quiet"], details=receipt["details"])
                    and ref == read and owner and type(closed) is int, "wrong release observation")
        case _:
            raise ValueError("missing resolution")
    history = dict(receipt, kind="ModelHistory", details=[ref, [height, query, count, previous, entry]])
    # Only the refusal copy derives the owner's target from the live report.
    # An empty selector can never yield a Released phase or propose a wake.
    if target == []:
        require(paired is None and isinstance(phase, list) and phase[:1] == ["Refused"],
                "expected a refusal after release")
        target = query
    else:
        require(isinstance(phase, list) and phase[:1] != ["Refused"], "expected a pinned release")
    old = model_flat.recover(receipt=history, run=run, read=read, target=target)
    require(target and old["spent"] == 1 and old["status"] == "NoReply" and old["at"] <= closed <= height,
            "wrong report for release")
    ask, start = old["key"]
    expected = ["SupersedeModel", ["Number", old["number"]], old["event"], ask, old["repair"],
                start, old["writer"], "owner"]
    check_receipt({"command": command}, {"command": expected})
    late_copy(late, start, old["at"], height)
    if paired is not None:
        check_pair(old, paired, phase)
        require(old["position"] < count, "missing successor position")
    elif phase == ["Archived"]:
        require(old["position"] < count, "head marked archived")
    else:
        require(phase and phase[0] in ("Released", "Ask", "Reported", "Refused", "Noted")
                and count == old["position"] + int(phase[0] in ("Reported", "Refused", "Noted")),
                "wrong release position")
    return old, decision, late, phase


def check_pair(old, target, phase):
    match phase:
        case ["Archived", step, [_, _, [_, start, _], _], _, _, _, _, _, ["helper", send, _],
              ["OwnerConfirmed", winner, str(hold), str(owner)]]:
            require(send == winner and hold and owner, "unrelated archived confirmation")
            check_receipt({"target": target}, {"target": [old["position"] + 1, step, start]})
        case _:
            raise ValueError("missing archived confirmation")


def separate_note(run, uri, old, original, release_height, delivery):
    """The first read already counted the Note. Either read can come first."""
    read, target = delivery["read"], delivery["target"]
    receipt = model_delivery_status.observation(delivery["result"], run, uri, read, target, "DeliveryStatus")
    match receipt:
        case {"details": [ref, [height, query, count, previous,
              [step, ["ModelNote", fields, base, context, offer, prediction, at], claim, [body, debit]], status]]}:
            require(ref == read and receipt == dict(run=run, kind="DeliveryStatus", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong historical delivery read")
            require(type(count) is int and count > old["position"], "missing delivery position")
            require(type(at) is int and at <= release_height, "release read predates its successor Note")
        case _:
            raise ValueError("missing delivery record")
    expected = ["Context", original[1], ["Question", old["event"], step], original[3]]
    check_receipt(dict(query=query, previous=previous, base=base, context=context),
                  dict(query=target, previous=old["key"], base=old["base"], context=expected))
    phase = ["Archived", step, fields, debit, offer, prediction, at, body, claim, status]
    check_pair(old, target, phase)
    return height, phase


def check_note(run, read, old, phase, height, context, current):
    """Check the compressed Note with the existing program, response and delivery validators."""
    _, step, fields, _, offer, prediction, at, body, delivery, _ = phase
    require(isinstance(offer, list) and offer[4:5] == [["Number", current["number"]]],
            "wrong successor number")
    # successor checked the debit against the release. The generic
    # two-debit reader requires a 402. Reuse the underlying Note check.
    position = old["position"] + 1
    target = [position, *current["key"]]
    record = ["ModelNote", fields, old["base"], context, offer, prediction, at]
    entry = [step, record, delivery, body]
    receipt = dict(run=run, kind="ModelHistory", effect=["Quiet"],
                   details=[read, [height, target, position, old["key"], entry]])
    proof = model_counted.recover(receipt=receipt, run=run, read=read, target=target)
    require(proof["request_body"] == current["request_body"], "wrong successor question")
    return proof


def continuation(run, offer, delivery, steps, height):
    """Rebuild the exact owner submissions. A statement cannot supply a destination row."""
    require(isinstance(steps, list) and len(steps) <= 3 and (delivery or not steps),
            "invalid delivery path")
    if not delivery:
        return ["Offered"], [], []
    _, send, sent = delivery
    writers, times = [send], [sent]
    for pair in steps:
        match pair:
            case [str(writer), at] if writer and type(at) is int and times[-1] <= at <= height:
                writers.append(writer)
                times.append(at)
            case _:
                raise ValueError("invalid delivery writer or height")
    phase = "Started" if not steps else "Held" if len(steps) == 1 else "OwnerConfirmed"
    status = [phase, *writers[:3]]
    commands, _ = model_delivery_status.delivery_terms(run, offer, status)
    following = []
    if len(steps) == 3:
        commands.append((writers[3], "agent", ["Step"]))
        following = ["Ask", ["Number", offer[4][1] + 1], *steps[2]]
    return status, following, list(zip(times, commands, strict=True))


def successor(run, read, old, decision, phase, height):
    """Rebuild the later request from the unchanged Past and repair checked in Rholang."""
    owner, closed, _ = decision
    wake = ["ResumeModel", old["event"], *old["key"], old["writer"], owner]
    match phase:
        case ["Released"]:
            return [], None, wake
        case (["Ask", str(step), fields, debit]
              | ["Reported", str(step), fields, debit, _, _, _]
              | ["Refused", str(step), fields, debit, _, _, _, _]
              | ["Noted" | "Archived", str(step), fields, debit, _, _, _, _, _, _]) if step:
            assignment, recipe = model_encoding_worker.assignment(fields)
            _, through, claim = assignment
            start = model_clients_worker.check_assignment(*assignment, height)
            asked = through - model_clients.WINDOW
            require(closed <= asked, "Ask before owner release")
        case _:
            raise ValueError("need a current release or the following Ask")
    key = [step, start] if start else old["key"]
    check_receipt({"debit": debit}, {"debit": [old["event"], 2 if start else 1, 2, key, []]})
    actions = [(asked, (step, "agent", wake))]
    if not start:
        require(phase[0] == "Ask", "report without a second Start")
        return actions, None, []
    client, _, at = claim
    number = old["number"] + 1
    n = ["Number", number]
    event = old["event"]
    refs = [n, event, step, [old["repair"], recipe]]
    actions.append((at, (start, client, ["StartModel", *refs])))
    context = ["Context", old["context"][1], ["Question", event, step], old["context"][3]]
    wait = model_counted.convert(["AwaitAnswer", n, context], expand=True)
    request = model_encoding_worker.reconstruct(run, wait, assignment, recipe)
    current = dict(key=key, client=client, number=number, request_body=request["payload"].hex())
    if phase[0] == "Refused":
        report, when, refusal, summary = phase[4:]
        require(isinstance(report, str) and report and type(when) is int and at <= when <= height,
                "wrong refusal writer or height")
        endpoint = [key, report, when]
        check_receipt(dict(body=refusal, summary=summary),
                      dict(body=model_outage.REFUSED, summary=[1, endpoint, endpoint]))
        actions.append((when, (report, client, ["ReportModel", *refs, start, refusal])))
        current.update(report=report, status="Refused", response=refusal[2], remaining=0)
    elif phase[0] == "Reported":
        report, lost, late = phase[4:]
        require(isinstance(report, str) and report and type(lost) is int and at <= lost <= height,
                "wrong second report")
        actions.append((lost, (report, client, ["ReportModel", *refs, start, ["NoReply"]])))
        writer, body = late_copy(late, start, lost, height)
        if writer:
            answer = ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]
            actions.append((late[1], (writer, client, answer)))
        current.update(report=report, answer=writer, response=model_body.response_bytes(body).hex() if body else None)
    elif phase[0] in ("Noted", "Archived"):
        proof = check_note(run, read, old, phase, height, context, current)
        offer, _, noted, body, delivery, steps = phase[4:]
        answer = ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]
        actions.append((noted, (proof["note"], client, answer)))
        if phase[0] == "Archived":
            # Past preserves the owner IDs, but neither their heights
            # nor the following Step writer. Verify the actual terms.
            status, following = steps, None
            terms, _ = model_delivery_status.delivery_terms(run, offer, status)
            actions.extend(zip((delivery[2], None, None), terms, strict=True))
        else:
            status, following, path = continuation(run, offer, delivery, steps, height)
            actions.extend(path)
        current.update(answer=proof["note"], response=proof["client_response"]["body"],
                       value=proof["value"], delivery=delivery, status=status, following=following,
                       destination="Unknown")
    return actions, current, []


def model_terms(proof):
    """Reconstruct the two submissions behind one immutable slot for comparison with blocks."""
    step, start = proof["key"]
    client = proof["client"]
    refs = [["Number", proof["number"]], proof["event"], step, [proof["repair"], proof["recipe"]]]
    if proof["status"] == "Answered":
        body = model_body.pack(start, bytes.fromhex(proof["client_response"]["body"]))
        outcome = ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]
    else:
        outcome = ["ReportModel", *refs, start, proof["report"][2]]
    return [(start, client, ["StartModel", *refs]), (proof["writer"], client, outcome)]


def head_lookup(run, uri, head, pages=()):
    """Derive each runner command from the head and every previous checked page."""
    match head:
        case {"read": read, "result": result} if len(head) == 2:
            receipt = model_delivery_status.observation(result, run, uri, read, [], "ModelHistory")
        case _:
            raise ValueError("need the head observation")
    proof = model_flat.recover(receipt=receipt, run=run, read=read, target=[])
    require(proof["position"] >= 3, "need an earlier pair")
    height, _, count, _, entry = receipt["details"][1]
    # Keep the flat suffix alongside the proof of the frozen wire request.
    # A second debit has a verified summary. follow_path still requires
    # the actual first 402, even when the second outcome is unknown.
    if proof["status"] == "Answered":
        rows = entry[1][3][3]
    else:
        require(proof["status"] in ("Refused", "NoReply"), "unknown report")
        rows = entry[1][1][2][2][3]
    held = proof["status"] == "NoReply" and proof["spent"] == 1
    command = ["ReleaseHistory", "Held" if held else "Before", [count, *proof["key"]]]
    writers = [read, proof["event"], *proof["key"], proof["writer"], *entry[2][1:2]]
    newer = dict(proof, height=height, rows=rows, writers=writers, repairs=sorted(repair_writers(proof)),
                 path_terms=model_terms(proof))
    require(isinstance(pages, (list, tuple)), "invalid history pages")
    for page in pages:
        match page:
            case {"read": read, "result": result} if len(page) == 2:
                receipt, late = read_page(result, run, uri, read, command, newer)
            case _:
                raise ValueError("need a complete page observation")
        match receipt:
            case {"details": [ref, ["TooFar", height, observed, list() as path]]}:
                require(receipt == dict(run=run, kind="ReleaseHistory", effect=["Quiet"], details=receipt["details"])
                        and ref == read and type(height) is int and height >= newer["height"]
                        and len(path) >= PAGE_SIZE, "wrong page receipt")
                count = page_count(command, observed)
            case _:
                raise ValueError("missing continuation")
        newer = follow_path(run, read, height, count, newer, path, late)
        require(newer["position"] > 2, "no preceding pair")
        newer["writers"].append(read)
        command = ["ReleaseHistory", "Continue", count, [newer["position"], *newer["key"]]]
    return command, newer


def read_page(result, run, uri, read, command, newer):
    receipt = model_delivery_status.observation(result, run, uri, read, command[1], command[0], *command[2:])
    if command[1] != "Held":
        return receipt, None
    match receipt:
        case {"details": [ref, ["Held", report, at, list() as late, page]]}:
            require(report == newer["writer"] and type(at) is int and at == newer["at"],
                    "different held report")
            return dict(receipt, details=[ref, page]), late
    raise ValueError("missing first-debit hold")


def page_count(command, observed):
    """Only the first read must still see the original head."""
    require(type(observed) is int and 0 < observed < 2**63, "invalid history count")
    if command[1] in ("Before", "Held"):
        require(observed == command[2][0], "changed initial head")
    else:
        require(observed >= command[2], "history count decreased")
    return observed


def repair_writers(proof):
    """The same repair can serve many Notes. Its writers cannot also submit turn commands."""
    _, _, active, fallback, _ = proof["context"][1]
    return {proof["base"], *active[:3], *fallback[:3]}


def linked_pair(run, uri, head, latest, pages=()):
    """Authenticate the full path before deriving either of the archived targets."""
    command, newer = head_lookup(run, uri, head, pages)
    read = latest["read"]
    receipt, late = read_page(latest["result"], run, uri, read, command, newer)
    path = []
    match receipt:
        case {"details": [ref, ["Via", [_, *_] as path, pair]]}:
            receipt = dict(receipt, details=[ref, pair])
    match receipt:
        case {"details": [_, [height, [position, str(), str()] as target, count, _, _, _, _, _]]}:
            require(type(height) is int and height >= newer["height"] and type(position) is int
                    and len(path) < PAGE_SIZE
                    and newer["position"] == position + 2 + len(path), "wrong history distance or height")
            page_count(command, count)
        case _:
            raise ValueError("missing linked pair")
    return receipt, target, follow_path(run, read, height, count, newer, path, late)


def follow_path(run, read, height, count, newer, path, late):
    """Each delivery consumes one row plus its adjacent 402 if it used the last unit."""
    writers, repairs = list(newer["writers"]), set(newer["repairs"])
    # A continuation repeats the cursor as its anchor. Count its two
    # submissions only on the page where we first verified that slot.
    terms = list(newer["path_terms"])
    # Only the first page observed this live hold. Later pages can
    # settle after a late answer or an owner decision changed the job.
    held = newer.get("held")
    if late is not None:
        writer, body = late_copy(late, newer["key"][1], newer["at"], height)
        if writer:
            writers.append(writer)
        held = dict(read=read, height=height, key=newer["key"], client=newer["client"], event=newer["event"],
                    report=newer["writer"], spent=newer["spent"], request_body=newer["request_body"],
                    answer=writer, response=model_body.response_bytes(body).hex() if body else None, provider=None)
    offset = 0
    # The initial head can itself be the Note or report after a refusal.
    while True:
        if newer["spent"] == 2:
            require(offset < len(path), "missing adjacent refusal")
            newer = preceding_refusal(run, read, height, count, newer, path[offset])
            terms.extend(model_terms(newer))
            writers.extend([*newer["key"], newer["writer"]])
            offset += 1
        if offset == len(path):
            break
        require(offset < PAGE_SIZE, "overlong history page")
        newer, confirmation = preceding_note(run, read, height, count, newer, path[offset])
        terms.extend(model_terms(newer))
        offset += 1
        repairs.update(repair_writers(newer))
        writers.extend([newer["event"], *newer["key"], newer["note"], *confirmation[1:]])
    require(repairs.isdisjoint([read, *writers]), "reused repair writer")
    require(len(set(writers)) == len(writers) and read not in writers, "reused history writer")
    return dict(newer, height=height, writers=writers, repairs=sorted(repairs), held=held, path_terms=terms)


def preceding_note(run, read, height, count, newer, row):
    """Rebuild a confirmed answer from the suffix of the next question, newest first."""
    match row:
        case [[_, str(step), str()] as key, link, fields, base, store, event, length, offer, prediction, at,
              ["helper", send, _] as delivery, result, ["OwnerConfirmed", sender, str(hold), str(owner)] as status]:
            require(type(length) is int and 0 <= length <= len(newer["rows"]) - 2 and sender == send
                    and hold and owner, "invalid intervening confirmation")
        case _:
            raise ValueError("missing intervening delivery")
    past = newer["rows"][len(newer["rows"]) - length:]
    context = ["Context", store, ["Question", event, step], past]
    record = ["ModelNote", fields, base, context, offer, prediction, at]
    view = [height, key, count, link, [step, record, delivery, result]]
    receipt = dict(run=run, kind="ModelHistory", effect=["Quiet"], details=[read, view])
    proof = model_flat.recover(receipt=receipt, run=run, read=read, target=newer["earlier"])
    check_confirmation(run, newer, offer, delivery, status, past)
    return dict(proof, rows=past), status


def preceding_refusal(run, read, height, count, answer, row):
    """The original request shares its store and Past with the next question only."""
    match row:
        case [[_, str(step), str()] as key, link, fields, number, writer, at, body, debit]:
            context = ["Context", answer["context"][1], ["Question", answer["event"], step], answer["rows"]]
            attempt = [fields, answer["base"], ["AwaitAnswer", number, context]]
            entry = [step, ["ModelReport", attempt, writer, at], [], [body, debit]]
        case _:
            raise ValueError("missing refusal record")
    receipt = dict(run=run, kind="ModelHistory", effect=["Quiet"], details=[read, [height, key, count, link, entry]])
    first = model_flat.recover(receipt=receipt, run=run, read=read, target=answer["earlier"])
    require(first["status"] == "Refused" and first["spent"] == 1 and first["number"] + 1 == answer["number"]
            and answer["prior"][1] == [first["key"], first["writer"], first["at"]], "different first refusal")
    return dict(first, rows=answer["rows"])


def check_confirmation(run, newer, offer, delivery, status, past):
    """The new question must already contain this exact answer and owner statement."""
    _, send, at = delivery
    _, _, hold, owner = status
    require(at <= newer["through"] - model_clients.WINDOW and offer[4][1] < newer["number"],
            "head predates the confirmed answer")
    statement = ["OwnerConfirmed", ["Accepted", run, offer, send], hold, owner]
    suffix = [["Did", "send.0", statement], ["Did", "open_tasks", offer[7]], *past]
    check_receipt({"suffix": newer["rows"][-len(suffix):]}, {"suffix": suffix})


def lost_refusal(rows, answer):
    """Select the 402 byte check for a missing answer. Only the independent log can supply the status."""
    return answer is None and len(rows) == 1 and rows[0][1].get("status") == 402


def recover(run, uri, buffer, original, reply, latest, provider, destination, outage, *, delivery=None, head=None,
            pages=(), path_inclusions=None):
    """The host can supply either, both or neither of the two fresh provider rows."""
    match latest, provider, destination, outage:
        case ({"read": read, "result": result, "inclusions": dict() as later},
              [exchange, *extra], [first, [taken, accepted] as second, *more],
              {"stopped": stop, "restored": back, "observations": dict() as seen}):
            require(read not in later, "reused release read")
        case _:
            raise ValueError("need the pinned release and the two earlier deliveries")
    extra_reads = []
    require(not pages or head is not None, "continuation without a pinned head")
    require(path_inclusions is None or head is not None, "path evidence without a pinned head")
    if head is not None:
        require(delivery is None and set(latest) == {"read", "result", "inclusions"},
                "derive both targets from the linked reads")
        receipt, target, newer = linked_pair(run, uri, head, latest, pages)
        paired = newer["earlier"]
        extra_reads = newer["writers"]
        require(set(newer["repairs"]).isdisjoint([original["read"], reply["read"], *seen]),
                "repair writer reused by an earlier turn")
    else:
        target, paired = latest.get("target"), latest.get("paired")
        require(isinstance(target, list) and (len(target) == 3 or (not target and paired is None and delivery is None)),
                "missing release target")
        args = [] if paired is None else [paired]
        receipt = model_delivery_status.observation(result, run, uri, read, target, "ReleaseHistory", *args)
    if delivery is not None:
        require(paired is None and isinstance(delivery, dict) and set(delivery) == {"result", "read", "target"},
                "need one separate delivery read")
        extra_reads.append(delivery["read"])
    prior, earlier, pause = model_fresh_reply.check_prefix(
        run, uri, buffer, original, reply, exchange, first, second, outage, read, later, extra_reads=extra_reads)
    old, decision, late, phase = released(receipt, run, read, target, paired=paired)
    ask, start = old["key"]
    require(old["earlier"] == prior["targets"][1], "wrong predecessor")
    height, _, _, _, entry, *_ = receipt["details"][1]
    fields, base, (_, _, context) = entry[1][1]
    commands, refs = model_fresh_reply.check_question(
        prior, earlier, pause, accepted, old, ask, fields, base, context)
    commands.append((old["writer"], old["client"], ["ReportModel", *refs, start, ["NoReply"]]))
    note_read = read
    if delivery is not None:
        require(phase == ["Archived"], "expected an archived first report")
        height, phase = separate_note(run, uri, old, context, height, delivery)
        note_read = delivery["read"]
    actions, current, proposal = successor(run, note_read, old, decision, phase, height)
    if head is not None:
        check_confirmation(run, newer, phase[4], phase[8], phase[9], context[3])
    owner, closed, command = decision
    actions.insert(0, (closed, (owner, "owner", command)))
    writer, body = None, None
    if late:
        writer, at, body = late
        answer = ["AnswerModel", *refs, start, ["Wants", "open_tasks"], body]
        # A late write can straddle any transition, even during Held.
        # Preserve causal order among the other commands at equal heights.
        position = len(actions)
        for i, (when, (other, _, _)) in enumerate(actions):
            if when is None or when == at:
                match seen.get(writer), seen.get(other):
                    case [_, _, int(end)], [_, int(begin), _] if end < begin:
                        position = i
                        break
            elif when > at:
                position = i
                break
        actions.insert(position, (at, (writer, old["client"], answer)))
    commands.extend(action for _, action in actions)
    writers, timing = model_fresh_reply.check_writers(run, uri, original, reply, prior, later, commands, outage)

    # The original POST can still be in transit when the owner releases
    # the hold. Require increasing monitor times and check each exchange
    # against its own grant. Arrival time cannot establish dispatch time.
    rows = {ask: []}
    if current:
        rows[current["key"][0]] = []
    previous = taken
    for observation in extra:
        match observation:
            case [at, {"request_deploy_id": str(step)}] if type(at) is int and at > previous and step in rows:
                require(not rows[step], "duplicate provider row for one Step")
                rows[step].append(observation)
                previous = at
            case _:
                raise ValueError("unrelated or out of order provider row")
    first_402 = lost_refusal(rows[ask], writer)
    observed, reports = model_fresh_claim.check_exchange(
        run, old, rows[ask], taken, seen, stop, back, answer=writer, refused=first_402)
    require(body is None or body in reports, "different late bytes")
    if current:
        evidence = rows[current["key"][0]]
        # A lost 402 still leaves NoReply on the controller. Only a
        # reported refusal must have been observed before ReportModel.
        refused = phase[0] == "Refused"
        lost_402 = phase[0] == "Reported" and lost_refusal(evidence, current["answer"])
        current["provider"], reports = model_fresh_claim.check_exchange(
            run, current, evidence, taken, seen, stop, back, refused=refused or lost_402,
            answer=current["report"] if refused else current.get("answer"))
        if refused or lost_402:
            current["provider_status"] = 402 if evidence else None
        if current.get("answer"):
            require(current["response"] in [model_body.response_bytes(r).hex() for r in reports],
                    "different second response bytes")
    if more:
        match phase, more:
            case (["Noted" | "Archived", _, _, _, offer, _, _, _, ["helper", send, _], _],
                  [[at, row]]) if type(at) is int and at >= seen[send][2]:
                check_receipt({"row": row}, {"row": ["Accepted", run, offer, send]})
                current["destination"] = model_buffered_reply.window(at, stop, back)
            case _:
                raise ValueError("need one acceptance after the successor delivery Start")
    audit = dict(prior=prior, pause=pause, key=old["key"], event=old["event"], report=old["writer"],
                 client=old["client"], answer=writer, response=model_body.response_bytes(body).hex() if body else None,
                 decision=decision, phase=phase[0], proposal=proposal, writers=writers, timing=timing,
                 spent=2 if current else 1, provider=observed, successor=current)
    if first_402:
        audit["provider_status"] = 402
    if head is not None and newer["held"] is not None:
        audit["held"] = newer["held"]
    if path_inclusions is not None:
        audit["path_writers"] = model_delayed_answer_worker.check_terms(
            run, uri, path_inclusions, newer["path_terms"])
    return audit


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    if set(payload) in ({"run", "uri", "head"}, {"run", "uri", "head", "pages"}):
        print(json.dumps(head_lookup(**payload)[0]))
    else:
        print(json.dumps(recover(**payload)))
