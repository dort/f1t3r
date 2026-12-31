"""Check the new question after a repair, or read the finished history without a grant."""
from copy import deepcopy
import json

from experiments.gslt.task_changes import encode
from . import (model_body, model_clients, model_clients_worker, model_debits_worker, model_encoding_worker,
               model_fresh_release_worker, model_past, model_past_worker as worker, model_return_worker,
               pending_query_worker, query_start_worker, task_tool)
from .probe import require
from .protocol import check_receipt, run_id


def decision(store, base):
    revision, writer, (ticket, check, _, mode, _), _, _ = store
    return [["Decide", ticket, check, mode], writer, "Adopted", [revision - 1, base], [revision, writer]]


def previous_pair(run, batch, heights, *, capacity, walk, target=None):
    """Recheck both original winners under the nine-role installation."""
    return worker.cold_notes(run, batch, heights, capacity=capacity, target=target, joined=True,
                             walk=walk, clients=model_clients.CLIENTS)


def offer_witness(extra, *, at_head):
    """An unclaimed delivery requires the job from the same live snapshot."""
    match extra:
        case []:
            return None
        case [["Offered", _] as job] if at_head:
            return job
        case _:
            raise ValueError("missing or inconsistent repair delivery")


def repair_key(target):
    match target:
        case [int(pos), str(ask), str(winner)] if (type(pos) is int and 4 < pos < 2**63
                                                   and ask and winner and ask != winner):
            return [ask, winner]
    raise ValueError("invalid repair target")


def recover(run, batch, heights, *, capacity, walk=None, target=None):
    """Read the repair at the head or at [position, Step, Start].

    Supply only a verified cold_notes walk for the preceding pair. A stop
    in the new lesson retains that pair but rereads all three new pages.
    An empty delivery means Offered at the first peek. It grants no send.
    """
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    saved = {} if walk is None else walk
    require(type(saved) is dict, "invalid saved Past walk")
    read = model_past.verified_reader(batch, heights)
    target = [] if target is None else target
    key = [] if target == [] else repair_key(target)
    reply, ref = read(["RepairLink", target])
    match reply:
        case {"details": [_, [at, count, [[str(step), str(start)], _] as current,
                              ["OwnerConfirmed", send, _, _] as confirmation, first, second, _, *extra] as link]}:
            require(type(count) is int and 4 < count < 2**63 and type(at) is int and at == heights[-1][2],
                    "invalid repair head")
        case _:
            raise ValueError("missing repair link")
    position = target[0] if target else count
    require(position <= count, "repair beyond head")
    job = offer_witness(extra, at_head=position == count)
    check_receipt(reply, dict(run=run, kind="RepairLink", effect=["Quiet"], details=[ref, [*link[:6], target, *extra]]))
    if saved:
        require(type(saved.get("head")) is int and saved["head"] <= count
                and type(saved.get("height")) is int and saved["height"] <= at, "stale repair lookup")
    pin = [position - 1, step, start]
    old, earlier = previous_pair(run, batch, heights, capacity=capacity, target=pin, walk=saved)
    require(saved["head"] >= count and old["delivery"][1] == send, "different preceding grant")
    original = old["context"][1]
    check_receipt({"first": first}, {"first": decision(original, old["base"])})
    writers = [ref]

    def expand(context, n, value, prediction):
        return expand_history(run, read, saved, old, writers, context, n,
                              confirmation=confirmation, outcomes=[(value, prediction)])

    new = worker.checked_note(run, ref, at, position, key, current, capacity, expand,
                              clients=model_clients.CLIENTS, job=job)
    store = new["context"][1]
    check_receipt({"second": second}, {"second": decision(store, new["base"])})
    require(old["delivery"][2] <= new["through"] - model_clients.WINDOW, "send after the next Ask")
    writers.extend([new["base"], *store[2][:3], new["event"], *new["key"], new["note"], *new["delivery"][1:2]])
    check_writers(run, saved, old, earlier, writers)
    return new, old, earlier


def live_start(before, batch, *, capacity):
    """Rebuild one open question. A completed walk confers no right to send."""
    def expand(run, ref, observed, opened):
        (_, through, _, _), base, (_, (_, n), context) = opened
        heights = [[ref, "QueryAttempt", observed]]
        # On this copy the first revised Ask is 29 at checkpoint 10.
        # Each Pause advances the checkpoint once and the counter twice.
        # One extra Ask without a Pause can also belong to an earlier,
        # completed input. The offset alone cannot select a grant.
        _, store, _, rows = context
        if store[0] == 4 and len(rows) == 2 and n == 2 * model_past.cursor_fields(rows[1])[0] + 10:
            history = _release(run, batch, heights, capacity, opening=(ref, opened))
        else:
            history = prompt(run, batch, heights, capacity, base, through, context, n, [ref])
        return history, heights[-1][2]

    return worker.checked_start(before, expand, clients=model_clients.CLIENTS, capacity=capacity)


def unreported(run, batch, heights, *, capacity):
    """Recover a first debit before Note. Only the original live session can dispatch."""
    return _claim(run, batch, heights, capacity)


def held(run, batch, heights, *, capacity):
    """Recover the first NoReply at the initial peek, including any late evidence. No relay."""
    return _claim(run, batch, heights, capacity, held=True)


def first_debit(run, ref, at, position, previous, debit, frozen, writers, *, after_pair=False):
    """Same grant at Start, on hold and after release. Only its archive position changes from vacant to occupied."""
    match frozen:
        case [fields, base, ["AwaitAnswer", ["Number", n],
              ["Context", store, ["Question", event, step], [["User", "query-send"], cursor]] as context]]:
            pass
        case _:
            raise ValueError("missing frozen repair question")
    worker.number(n)
    worker.number(n + 1)
    assignment, recipe = model_encoding_worker.assignment(fields)
    priority, through, claim = assignment
    start = model_clients_worker.check_assignment(*assignment, at)
    require(priority == worker.A and start, "missing or unrelated model winner")
    writers.extend([ref, start])
    files = pending_query_worker.manifest(base, store, event, step, run, *writers)
    page = model_past.cursor_fields(cursor)[0]
    require(store[0] == 4 and position > 4 and
            (page == position or after_pair and page + 1 == position and n == 2 * page + 10),
            "wrong repair or checkpoint")
    key = [step, start]
    _, spent, cap, _, _ = model_debits_worker.check_debit(
        debit, ref, store[1], limit=2, position=position, key=key, source=event, previous=previous, through=through)
    require(spent == 1, "expected a first debit")
    proof = dict(number=n, event=event, key=key, previous=previous, client=claim[0], started=claim[2],
                 through=through, recipe=recipe, spent=spent, cap=cap, repair=store[1], provider=None, **files)
    return proof, assignment, base, context


def no_reply(proof, writers, at, report, lost, late):
    require(type(lost) is int and proof["started"] <= lost <= at, "invalid report height")
    writers.append(report)
    sender, _ = model_fresh_release_worker.late_copy(late, proof["key"][1], lost, at)
    if sender:
        writers.append(sender)
    proof.update(report=[report, lost, ["NoReply"]], late=late)


def _claim(run, batch, heights, capacity, *, writer=None, recheck=False, held=False):
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    kind = "RepairHold" if held else "RepairClaim"
    reply, ref = read([kind])
    # The reader can reuse its receipt buffer while we follow the pages.
    # Use one private copy for both reconstruction and the final comparison.
    match deepcopy(reply):
        case {"details": [_, [tag, at, count, previous, debit, frozen, *extra] as record]}:
            require(type(count) is int and 3 < count < 2**63 - 1 and type(at) is int and at == heights[-1][2],
                    "invalid repair claim position or height")
        case _:
            raise ValueError("missing held repair claim" if held else "missing unreported repair claim")
    check_receipt(reply, dict(run=run, kind=kind, effect=["Quiet"], details=[ref, record]))
    position = count if held else count + 1
    writers = [] if writer is None else [writer]
    proof, assignment, base, context = first_debit(
        run, ref, at, position, previous, debit, frozen, writers, after_pair=True)
    if held:
        require(tag == "Held" and len(extra) == 3 and not recheck and writer is None, "wrong hold evidence")
        no_reply(proof, writers, at, *extra)
    else:
        require(tag == "Unreported" and not extra, "wrong unreported claim")
    expanded = prompt(run, batch, heights, capacity, base, proof["through"], context, proof["number"], writers,
                      target=[position - 1, *previous], head=count, recheck=record if recheck else None,
                      require_successor=context[3][1][1] != position)
    proof.update(status=tag, observed=at, head=count)
    return worker.expanded_note(run, proof, assignment, proof["recipe"], expanded, capacity)


def released(run, batch, heights, *, capacity):
    """Read one release snapshot without a key. Neither recovered request is a dispatch grant."""
    return _release(run, batch, heights, capacity)


def released_first(run, ref, view):
    """The same first report and owner decision must survive the successor's Pause."""
    match view:
        case [at, target, count, previous,
              [step, ["ModelReport", frozen, report, lost], [], [["NoReply"], debit]],
              [owner, closed, command], late, _]:
            key = repair_key(target)
        case _:
            raise ValueError("missing repair report or release")
    writers = [owner]
    first, assignment, base, context = first_debit(run, ref, at, target[0], previous, debit, frozen, writers)
    require(key == first["key"] and step == key[0], "wrong released question")
    no_reply(first, writers, at, report, lost, late)
    require(type(closed) is int and lost <= closed <= at, "invalid release height")
    expected = ["SupersedeModel", ["Number", first["number"]], first["event"], step, first["repair"],
                key[1], report, "owner"]
    check_receipt({"command": command}, {"command": expected})
    return first, assignment, base, context, writers


def _release(run, batch, heights, capacity, *, opening=None):
    """A live client supplies a verified QueryAttempt and needs only its expanded context."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reply, ref = model_past.verified_reader(batch, heights)(["RepairRelease"])
    match deepcopy(reply):
        case {"details": [_, []]} if opening is not None:
            # No live release. Demand positive evidence of the completed
            # pair on this question's own chain of confirmed pages.
            check_receipt(reply, dict(run=run, kind="RepairRelease", effect=["Quiet"], details=[ref, []]))
            reader, ((_, through, _, _), base, (_, (_, n), context)) = opening
            return prompt(run, batch, heights, capacity, base, through, context, n, [reader, ref],
                          require_successor=True)
        case {"details": [_, [at, target, count, previous, _, [_, closed, _] as decision, _,
                              [status, *_] as phase] as view]}:
            repair_key(target)
            position = target[0]
            require(type(count) is int and count == position + int(status == "Reported") and count < 2**63
                    and type(at) is int and at == heights[-1][2], "invalid repair release head or height")
        case _:
            raise ValueError("missing live repair release")
    check_receipt(reply, dict(run=run, kind="RepairRelease", effect=["Quiet"], details=[ref, view]))
    first, assignment, base, context, writers = released_first(run, ref, view)
    n, event = first["number"], first["event"]
    debit = view[4][3][1]

    # The Ask advances the counter. Only Start can supply the second
    # assignment and spend the other unit. Neither writes a new Past.
    second = None
    match phase:
        case ["Released"]:
            pass
        case ["Ask", ask, fields, spent] | ["Reported", ask, fields, spent, _, _, _]:
            worker.number(n + 2)
            current, recipe = model_encoding_worker.assignment(fields)
            priority, through, claim = current
            start = model_clients_worker.check_assignment(*current, at)
            require(priority == worker.A and closed <= through - model_clients.WINDOW, "wrong successor Ask")
            writers.append(ask)
            second = dict(step=ask, number=n + 1, through=through, recipe=recipe, spent=1)
            if start:
                writers.append(start)
                second.update(key=[ask, start], client=claim[0], started=claim[2], spent=2, provider=None)
            if status == "Reported":
                require(start, "missing successor Start")
                no_reply(second, writers, at, *phase[4:])
            check_receipt({"spent": spent}, {"spent": [event, 2, 2, [ask, start], []] if start else debit})
        case _:
            raise ValueError("wrong release phase")

    if opening is not None:
        reader, opened = opening
        require(status == "Ask" and not claim, "no open question after release")
        question = ["Question", event, ask]
        wait = ["AwaitAnswer", ["Number", n + 1], ["Context", context[1], question, context[3]]]
        check_receipt({"opened": opened}, {"opened": [fields, base, wait]})
        writers.append(reader)
    expanded = prompt(run, batch, heights, capacity, base, first["through"], context, n, writers,
                      target=[position - 1, *previous], head=count)
    if opening is not None:
        return ["Context", expanded[1], question, expanded[3]]
    first = worker.expanded_note(run, first, assignment, first["recipe"], expanded, capacity)
    if second and second["spent"] == 2:
        following = ["Context", expanded[1], ["Question", event, ask], expanded[3]]
        second = worker.expanded_note(run, second, current, recipe, following, capacity)
    return dict(status=status, observed=at, head=count, target=target, first=first, decision=decision, second=second)


def saved_return(run, batch, heights, *, capacity, uri, records=None, prepared=None, submission=None):
    """Compare an independently verified fixture copy. Never prepare, sign or send one.

    Readiness for first publication comes from outside this walk. A final
    observation can rule out forwarding, but cannot reserve the live job.
    """
    writer = None
    if prepared is None:
        require(submission is None, "publication evidence without a copy")
    else:
        require(isinstance(prepared, str), "missing original deploy text")
        match json.loads(prepared):
            case {"deploy": str(identity)} if identity:
                writer = identity
            case _:
                raise ValueError("missing saved writer")
    ready = writer is not None and submission == {"ready": writer}
    has_log = records is not None and records != []
    proof = _claim(run, batch, heights, capacity, writer=writer, recheck=ready and has_log)
    step, start = proof["key"]
    proof["target"] = [proof["head"] + 1, step, start]
    reports = model_body.reports(start)
    if has_log:
        expected = dict(run=run, request_id=step, attempt=proof["number"] + 1,
                        payload=bytes.fromhex(proof["request_body"]))
        reports = [report for report in reports if query_start_worker.matches_bytes(
            records, expected, model_body.response_bytes(report), status=200)]
        require(len(reports) == 1, "different repair exchange")
        proof["provider"] = 200
    if writer is None:
        return proof
    prefix = ["AnswerModel", ["Number", proof["number"]], proof["event"], step,
              [proof["repair"], proof["recipe"]], start, ["Wants", "open_tasks"]]
    terms = (worker.command_term(run, uri, [*prefix, report]) for report in reports)
    require(any(prepared == encode(dict(signer=proof["client"], deploy=writer, term=term)).decode()
                for term in terms), "different saved return")
    if ready:
        if proof["provider"] == 200:
            proof["relay"] = prepared
    elif submission is not None:
        proof["submission"] = model_return_worker.observed_status(submission, writer)
    return proof


def latest(run, batch, heights, *, capacity, target=None):
    """Recover the revised Note at the head or at a saved claim's exact position and key."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    read = model_past.verified_reader(batch, heights)
    key = [] if target is None else repair_key(target)
    signal = ["RepairHead"] if target is None else ["RepairReturn", target]
    reply, ref = read(signal)
    match deepcopy(reply):
        case {"details": [_, [at, position, [[str(step), str(start)], _] as slot, adopted, *extra]]}:
            require(type(position) is int and 4 < position < 2**63, "invalid revised head")
        case _:
            raise ValueError("missing revised head")
    require(target is None or position == target[0], "wrong return position")
    check_receipt(reply, dict(run=run, kind=signal[0], effect=["Quiet"],
                              details=[ref, [heights[-1][2], position, slot, adopted, *extra]]))
    job = offer_witness(extra, at_head=True)
    proof, assignment, recipe = worker.checked_slot(run, ref, at, position, key, slot,
                                                    clients=model_clients.CLIENTS, job=job)
    store = proof["context"][1]
    require(store[0] == 4, "expected the revised tool")
    check_receipt({"adoption": adopted}, {"adoption": decision(store, proof["base"])})
    writers = [ref, proof["key"][1], proof["note"], *proof["delivery"][1:2]]
    expanded = prompt(run, batch, heights, capacity, proof["base"], proof["through"],
                      proof["context"], proof["number"], writers, target=[position - 1, step, start], head=position,
                      outcome=(proof["value"], proof["prediction"]))
    return worker.expanded_note(run, proof, assignment, recipe, expanded, capacity)


def completed_pair(run, reader, at, head, pin, evidence, chunk, tail, store, base, n, through, writers):
    """Cross a two-debit delivery only via its report, never via a guessed page offset."""
    match evidence:
        case [_, [_, old, original], _, [_, _] as previous, _, [_, closed, _], _,
              ["Archived", ask, fields, spent,
               ["send.0", "fixture", _, _, _, _, note, value] as offer, prediction, noted, body,
               ["helper", winner, sent] as delivery, confirmed]]:
            pass
        case _:
            raise ValueError("missing confirmed successor")
    pos, step, start = pin
    check_receipt({"pair": evidence[:3]}, {"pair": [at, [pos - 1, old, original], head]})
    first, _, origin, context, history = released_first(run, reader, evidence)
    event = first["event"]
    require(first["number"] + 3 == n and origin == base, "unrelated first report")
    check_receipt({"context": context}, {"context": ["Context", store, ["Question", event, old],
                                                       [["User", "query-send"], tail]]})
    assignment, _ = model_encoding_worker.assignment(fields)
    require(assignment[0] == worker.A and closed <= assignment[1] - model_clients.WINDOW
            and model_clients_worker.check_assignment(*assignment, noted) == start and start
            and type(sent) is int and noted <= sent <= through - model_clients.WINDOW and sent <= at,
            "unrelated successor grant")
    require(ask == step and body in model_body.reports(start), "wrong successor response")
    check_receipt({"debit": spent, "offer": offer}, {
        "debit": [event, 2, 2, [step, start], []],
        "offer": ["send.0", "fixture", event, step, ["Number", n - 2], store[1], note, value]})
    check_delivery(run, chunk, offer, dict(delivery=delivery, value=value), writers, confirmed)
    # checked_page already counted the joint reader.
    history.remove(reader)
    writers.extend([*history, event, old, step, start, note, winner])
    return [pos - 2, *previous], first["through"], (value, prediction)


def prompt(run, batch, heights, capacity, base, through, context, n, writers, *,
           target=None, head=0, outcome=None, recheck=None, require_successor=False):
    """Follow later confirmed turns back to the comparison, then the two original Notes."""
    _, store, (_, event, step), rows = context
    require(len(rows) == 2, "expected one lesson checkpoint")
    writers.extend([event, step])
    saved = {}
    read = model_past.verified_reader(batch, heights)
    lesson, prefix = None, []
    results = [] if outcome is None else [outcome]
    # The archive may advance during recovery. It cannot predate the
    # observed report or Note, even when looking up the previous key.
    count = head
    if store[0] == 4:
        writers.extend([base, *store[2][:3]])
        cursor = rows[1]
        while True:
            position, _, _ = model_past.cursor_fields(cursor)
            reply, reader = read(["RepairPage", cursor, target or []])
            match reply:
                case {"details": [_, [_, head, [pos, str(ask), str(start)] as pin,
                                      [_, page], [kind, evidence]]]}:
                    require(type(head) is int and count <= head < 2**63 and type(pos) is int
                            and 3 < pos <= head and position in (pos, pos + 1),
                            "invalid repair page position")
                case _:
                    raise ValueError("missing repair page")
            count = head
            at = heights[-1][2]
            expected = target if target else [head, ask, start]
            check_receipt(reply, dict(run=run, kind="RepairPage", effect=["Quiet"],
                                      details=[reader, [at, head, expected, [cursor, page], [kind, evidence]]]))
            chunk, tail = checked_page(cursor, page, 4, reader, writers)
            if kind == "Successor":
                require(position == pos, "misplaced completed release")
                require_successor = False
                target, through, outcome = completed_pair(
                    run, reader, at, head, pin, evidence, chunk, tail, store, base, n, through, writers)
                results.append(outcome)
                prefix.extend(chunk)
                cursor, n = tail, n - 3
                continue
            if kind == "Lesson":
                require(position == pos + 1 and not require_successor, "missing completed release")
                check_receipt({"adoption": evidence}, {"adoption": decision(store, base)})
                lesson, target = (chunk, tail), pin
                break
            require(kind == "Delivery", "unknown repair page")
            slot = evidence
            proof, _, _ = worker.checked_slot(run, reader, at, pos, pin[1:], slot, clients=model_clients.CLIENTS)
            require(proof["number"] + 2 == n and proof["base"] == base
                    and proof["delivery"][2] <= through - model_clients.WINDOW, "unrelated revised turn")
            check_receipt({"store": proof["context"][1], "tail": proof["context"][3][1]},
                          {"store": store, "tail": tail})
            offer = slot[1][1][4]
            check_delivery(run, chunk, offer, proof, writers)
            writers.extend([proof["event"], *proof["key"], proof["note"], proof["delivery"][1]])
            # Every answer and prediction must match the original comparison.
            results.append((proof["value"], proof["prediction"]))
            prefix.extend(chunk)
            target, cursor, n, through = proof["earlier"], tail, proof["number"], proof["through"]
    else:
        require(store[0] == 2 and outcome is None, "expected a repaired question")
    old, earlier = previous_pair(run, batch, heights, capacity=capacity, walk=saved, target=target)
    require(saved["head"] >= count and old["delivery"][2] <= through - model_clients.WINDOW,
            "send after the next Ask or stale archive")
    if not lesson:
        require(base == old["base"], "different original base")
    expanded = expand_history(run, read, saved, old, writers, context, n, lesson_page=lesson, outcomes=results)
    if recheck is not None:
        tag, _, position, previous, debit, live = recheck
        again, reader = read(["RepairReturn", [position + 1, *debit[3]]])
        current = [tag, heights[-1][2], position, previous, debit, live]
        check_receipt(again, dict(run=run, kind="RepairReturn", effect=["Quiet"], details=[reader, current]))
        writers.append(reader)
    check_writers(run, saved, old, earlier, writers)
    expanded[3][1:1] = prefix
    return expanded


def checked_page(cursor, rows, length, reader, writers):
    pos, total, writer = model_past.cursor_fields(cursor)
    require(isinstance(rows, list) and len(rows) == length + 1, "incomplete repair page")
    before, size, _ = model_past.cursor_fields(rows[-1])
    require(pos == before + 1 and total == size + length, "discontinuous repair pages")
    writers.extend((reader, writer))
    return rows[:-1], rows[-1]


def check_delivery(run, delivery, offer, old, writers, confirmation=None):
    match delivery[1]:
        case ["Did", "send.0", ["OwnerConfirmed", _, hold, owner]]:
            writers.extend((hold, owner))
        case _:
            raise ValueError("missing previous confirmation")
    send = old["delivery"][1]
    if confirmation is not None:
        check_receipt({"statement": confirmation}, {"statement": ["OwnerConfirmed", send, hold, owner]})
    confirmed = ["Did", "send.0", ["OwnerConfirmed", ["Accepted", run, offer, send], hold, owner]]
    check_receipt({"rows": delivery}, {"rows": [
        ["Rested"], confirmed, ["Did", "open_tasks", old["value"]], ["User", "query-send"]]})


def check_writers(run, saved, old, earlier, writers):
    # The Extend manifest is shared by both repairs, so count it only once.
    pages = {}
    for reader, receipt, _ in saved["pages"]:
        cursor, rows = receipt["details"][1]
        pages[cursor[1]] = [cursor, rows]
        writers.append(reader)
    worker.check_turns(run, pages, old, earlier, [*saved["lookups"], *writers])


def expand_history(run, read, saved, old, writers, context, n, *,
                   confirmation=None, outcomes=(), lesson_page=None):
    """Verify a delivery page, plus the local query and lesson only after the change."""
    original = old["context"][1]
    _, (_, (_, _, _, old_context, offer, _, _), _, _) = saved["slots"][0]
    last = old_context[3][-1]

    def page(cursor, length):
        model_past.cursor_fields(cursor)
        result, reader = read(["PastPage", cursor])
        match result:
            case {"details": [_, [_, list() as rows]]} if len(rows) == length + 1:
                check_receipt(result, dict(run=run, kind="PastPage", effect=["Quiet"], details=[reader, [cursor, rows]]))
            case _:
                raise ValueError("incomplete repair page")
        return checked_page(cursor, rows, length, reader, writers)

    _, store, _, (user, cursor) = context
    match store:
        case [2, *_] if not outcomes:
            check_receipt({"store": store}, {"store": original})
            require(n == old["number"] + 2, "unexpected original question")
            lesson, local, prior = [], [], cursor
        case [4, _, [ticket, test, _, mode, ["open_tasks", "NoArgs", "Ids", program]], fallback, data]:
            require(mode in ("Augment", "Replace") and task_tool.legal(program)
                    and fallback == original[3] and data == original[4] + [["D", "open"]]
                    and n == old["number"] + 7, "unexpected repair or question")
            lesson, previous = lesson_page or page(cursor, 4)
            local, prior = page(previous, 3)
        case _:
            raise ValueError("missing second repair")
    delivery, tail = page(prior, 4)
    check_receipt({"tail": tail}, {"tail": last})
    check_delivery(run, delivery, offer, old, writers, confirmation)
    history = [*context[:3], [user, *lesson, *local, *delivery, *old["context"][3][1:]]]
    if not lesson:
        return history
    match lesson:
        case [["Rested"], result, ["Did", "propose", ["Revise", failed, checked, [],
              ["open_tasks", "NoArgs", "Ids", rejected], witness]], ["User", "include-waiting"]]:
            writers.extend((failed, checked))
        case _:
            raise ValueError("missing second lesson")
    require(task_tool.legal(rejected) and witness == ["Witness", "done", "No", "Yes"]
            and witness == task_tool.examine(rejected, fallback, data), "wrong second counterexample")
    report = task_tool.examine(program, fallback, data)
    require(report[0] != "Witness" and result == ["Did", "propose",
            ["Compared", ticket, test, failed, store[2][4], report]], "different second comparison")
    require(local == [["Rested"], ["Did", "open_tasks", report[0][1]], ["User", "query"]],
            "different rollback query")
    for outcome in outcomes:
        require([mode, *outcome] in report, "different selected answer or prediction")
    return history
