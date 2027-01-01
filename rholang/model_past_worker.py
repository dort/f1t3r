"""A byte-limited reader for the four-slot ModelPast script. No signing or dispatch."""
from copy import deepcopy
import json
import re

from . import (bound, gslt, model_allowance_worker, model_body, model_clients, model_clients_worker,
               model_counted, model_debits_worker, model_encoding_worker, model_history_worker,
               model_past, model_window, pending_query_worker, task_tool)
from .probe import require
from .protocol import check_receipt, run_id

A = model_window.A
CUTOFF = model_past.MODEL.cutoff


def number(n):
    require(type(n) is int and 0 <= n < 2**63, "invalid flat number")
    return n


def command_term(run, uri, signal):
    """Check the same closed literal alphabet without expanding a number into a tree."""
    if signal[:1] == ["RouteWalk"]:
        require(len(signal) == 2, "expected a head or archive key")
        model_counted.command_term(run, uri, ["ModelHistory", signal[1]])
        return bound.invoke(uri, [run_id(run), signal])
    if signal[:1] in (["RouteHistory"], ["RoutePair"], ["RouteRelease"], ["RouteSealed"]):
        require(len(signal) == 2 and type(signal[1]) is int and 0 < signal[1] < 2**63,
                "expected a positive route position")
        return bound.invoke(uri, [run_id(run), signal])
    if signal[:1] == ["SpendPage"]:
        match signal:
            case ["SpendPage", [["Number", n], str(event), str(step), [str(repair), str(recipe)]],
                  (["RepairPage", _, _] | ["PastPair" | "PastPage", _]) as page]:
                number(n)
                gslt.Call([event, step, repair, recipe]).term(run, uri)
                command_term(run, uri, page)
                return bound.invoke(uri, [run_id(run), signal])
        raise ValueError("expected an Ask and a historical page")
    if signal[:1] in (["RepairReturn"], ["SpendPrior"]):
        require(len(signal) == 2 and signal[1] != [], "expected an archive position and both writers")
        model_counted.command_term(run, uri, ["ModelHistory", signal[1]])
        return bound.invoke(uri, [run_id(run), signal])
    if signal[:1] == ["RepairPage"]:
        require(len(signal) == 3, "expected a checkpoint and a Note target")
        model_counted.command_term(run, uri, ["PastPage", signal[1]])
        model_counted.command_term(run, uri, ["ModelHistory", signal[2]])
        return bound.invoke(uri, [run_id(run), signal])
    if signal[:1] in (["PastPage"], ["ModelHistory"], ["ReleaseHistory"], ["PastPair"], ["RepairLink"]):
        return model_counted.command_term(run, uri, signal)

    def literals(item):
        if not isinstance(item, list):
            return item
        if item[:1] == ["Number"]:
            require(len(item) == 2, "malformed counter")
            return ["Number", str(number(item[1]))]
        require(item[:1] not in (["Next"], ["Zero"]), "unexpected unary number")
        return [literals(part) for part in item]

    gslt.Call(literals(signal)).term(run, uri)
    return bound.invoke(uri, [run_id(run), signal])


def wire(value, separators, capacity):
    """Only the shallow fixture grammar recurses. Write the two unbounded spines in order."""
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    comma, colon = separators
    data = bytearray()

    def write(text, times=1):
        # All string literals, including the embedded prompt, use ASCII escapes.
        require(len(data) + len(text) * times <= capacity, "request exceeds reader capacity")
        data.extend(text.encode("ascii") * times)

    def emit(item):
        if isinstance(item, dict):
            write("{")
            for i, (key, val) in enumerate(item.items()):
                if i:
                    write(comma)
                emit(key)
                write(colon)
                emit(val)
            write("}")
        elif isinstance(item, list):
            match item:
                case ["Number", n]:
                    write('["Next"' + comma, number(n))
                    write('["Zero"]')
                    write("]", n)
                case ["Context", store, question, list() as rows]:
                    write('["Context"' + comma)
                    emit(store)
                    write(comma)
                    emit(question)
                    write(comma)
                    for row in rows:
                        require(isinstance(row, list) and row and row[0] in ("User", "Did", "Nagged", "Rested"),
                                "invalid Past row")
                        write('["Add"' + comma)
                        emit(row)
                        write(comma)
                    write('["Nil"]')
                    write("]", len(rows) + 1)
                case ["Next" | "Zero" | "Number" | "Nil" | "Add" | "Checkpoint", *_]:
                    raise ValueError("unresolved or malformed request term")
                case _:
                    write("[")
                    for i, part in enumerate(item):
                        if i:
                            write(comma)
                        emit(part)
                    write("]")
        else:
            require(type(item) in (str, int), "invalid request literal")
            write(json.dumps(item, ensure_ascii=True))

    emit(value)
    return bytes(data)


def request(run, n, step, prompt, assignment, recipe, capacity):
    start = assignment[2][1]
    body = dict(model="fake", messages=[{"role": "user", "content": prompt}],
                metadata=dict(run=run, start=start, number=["Number", n], assignment=assignment))
    payload = wire(body, model_encoding_worker.SEPARATORS[recipe], capacity)
    return dict(run=run, attempt=n + 1, request_id=step, payload=payload)


def live_start(before, pages, *, capacity):
    """The four-slot serial fixture permits only A and one four-row page per turn."""
    def expand(run, read, observed, opened):
        _, _, (_, (_, n), context) = opened
        tail = context[3][1:]
        if n in (7, 8):
            require(len(tail) == 11, "missing initial history")
        else:
            require(len(tail) == 1, "expected the previous Pause")
            pos, count, _ = model_past.cursor_fields(tail[0])
            require(n == 2 * pos + 8 and count == 4 * pos + 11, "unrelated Pause")
        return model_past.expand(context, pages), observed

    return checked_start(before, expand, clients=(A,), capacity=capacity)


def checked_start(before, expand, *, clients, capacity):
    """Require the fixture's verified pages, the original win and a new read for one question."""
    match deepcopy(before):
        case {"run": run, "read": read, "client": client, "records": [],
              "receipt": {"details": [ref, observed, [fields, base, ["AwaitAnswer", ["Number", n],
                  ["Context", store, ["Question", event, step] as question,
                   [["User", "query-send"], *_] as past]]] as opened]} as receipt}:
            require(client in clients and read == ref, "wrong reader or client")
        case _:
            raise ValueError("missing open question")
    check_receipt(receipt, dict(run=run_id(run), kind="QueryAttempt", effect=["Quiet"], details=[read, observed, opened]))
    number(n)
    number(n + 1)
    assignment, recipe = model_encoding_worker.assignment(fields)
    priority, through, _ = assignment
    require(not model_clients_worker.check_assignment(*assignment, observed) and priority == A and observed < CUTOFF
            and (client == priority or observed > through),
            "no open priority grant")
    pending_query_worker.manifest(base, store, event, step, run, read)
    expanded, ready = expand(run, read, observed, opened)
    # Freeze the verified prompt before yielding. Losing or changing a
    # cached page while awaiting settlement cannot change the request.
    prompt = wire(expanded, (", ", ": "), capacity).decode("ascii")
    # The closed command alphabet accepts at most 192 unescaped ASCII
    # characters per writer. The lookup and winning height are below CUTOFF.
    request(run, n, step, prompt, [priority, through, [client, "f" * 192, CUTOFF - 1]], recipe, capacity)
    signal = ["StartModel", ["Number", n], event, step, [store[1], recipe]]
    own, won, after = yield deepcopy(signal)
    require(isinstance(own, str) and re.fullmatch(r"[A-Za-z0-9. _-]{1,192}", own), "invalid Start writer")
    match after:
        case {"run": session, "read": other, "client": reader, "records": [],
              "receipt": {"details": [_, height, [[_, _, [_, _, at], _], _, _]]} as confirmed}:
            require(session == run and reader == client and read not in (own, other)
                    and type(at) is int and type(height) is int and observed <= ready <= at <= height < CUTOFF,
                    "unconfirmed grant")
        case _:
            raise ValueError("missing confirmation")
    pending_query_worker.manifest(base, store, event, step, run, other, own)
    confirmed_fields = [priority, through, [client, own, at], recipe]
    check_receipt(confirmed, dict(run=run, kind="QueryAttempt", effect=["Quiet"],
                                  details=[other, height, [confirmed_fields, base, opened[2]]]))
    facts = ["State", ["NoTurn"], ["At", ["Number", n + 1]], ["Past", past], ["Model", ["Number", n]]]
    check_receipt(won, dict(run=run, kind="ModelStarted", effect=["Quiet"],
                            state=[facts, store, ["ModelJob", question, *confirmed_fields]],
                            details=[own, *signal[1:], client, at]))
    status, data = yield request(run, n, step, prompt, confirmed_fields[:3], recipe, capacity)
    require(type(status) is int and status == 200, "expected a scripted success")
    answer = model_body.pack(own, data)
    require(answer in model_body.reports(own), "wrong fixture response")
    yield ["AnswerModel", *signal[1:], own, ["Wants", "open_tasks"], answer]


def check_lesson(store, rows):
    """This serial copy starts with the first Replace lesson, still visible on page one."""
    match store, rows[-11:]:
        case ([2, _, [ticket, check, _, "Replace", draft], [original, tested, _, "Extend", first], data],
              [["Rested"], revised, ["Did", "propose", ["Revise", str(failed), _, [], rejected, witness]],
               ["User", "include-waiting"], ["Rested"], _, _, _, ["Rested"], initial, ["User", "create"]]):
            pass
        case _:
            raise ValueError("expected the installed repair")
    require(data == [["A", "open"], ["B", "done"], ["C", "waiting"]], "different task rows")

    def compare(proposal, current, sample):
        match proposal:
            case ["open_tasks", "NoArgs", "Ids", program] if task_tool.legal(program):
                return task_tool.examine(program, current, sample)
            case _:
                raise ValueError("invalid task program")

    # Revise carries the failed proposal's ticket into the next comparison.
    require(failed and witness == ["Witness", "done", "No", "Yes"]
            and witness == compare(rejected, store[3], data), "wrong counterexample")
    for saved, ref, test, parent, proposal, report in (
        (initial, original, tested, [], first, compare(first, [], data[:2])),
        (revised, ticket, check, failed, draft, compare(draft, store[3], data)),
    ):
        expected = ["Compared", ref, test, parent, proposal, report]
        require(report[0] != "Witness" and saved == ["Did", "propose", expected], "different MM2 lesson")
    return task_tool.select(draft[3], data)


def flat_note(run, read, height, position, key, slot, pages, capacity, *, clients=(A,)):
    """Check a first-debit Note in a repeated turn. Return the linked proof with flat context."""
    def expand(context, n, value, prediction):
        pos, count, _ = model_past.cursor_fields(context[3][1])
        require(pos + 2 == position and count == 4 * pos + 11 and n == 2 * pos + 8,
                "wrong frozen checkpoint or number")
        expanded = model_past.expand(context, pages)
        require(prediction == [] and value == check_lesson(context[1], expanded[3]), "wrong MM2 answer")
        return expanded

    return checked_note(run, read, height, position, key, slot, capacity, expand, clients=clients)


def checked_note(run, read, height, position, key, slot, capacity, expand, *, clients=(A,), job=None):
    """Verify the shared claim and debit. Each schedule checks its own pages and MM2 lesson."""
    result, assignment, recipe = checked_slot(run, read, height, position, key, slot, clients=clients, job=job)
    expanded = expand(result["context"], result["number"], result["value"], result["prediction"])
    return expanded_note(run, result, assignment, recipe, expanded, capacity)


def expanded_note(run, result, assignment, recipe, expanded, capacity):
    prompt = wire(expanded, (", ", ": "), capacity).decode("ascii")
    payload = request(run, result["number"], result["key"][0], prompt, assignment, recipe, capacity)["payload"]
    return dict(result, context=expanded, request_body=payload.hex())


def checked_slot(run, read, height, position, key, slot, *, clients, job=None):
    """Check an immutable Note without serializing its entire prompt during a longer walk."""
    match slot:
        case [previous, [step, ["ModelNote", fields, base,
              ["Context", store, ["Question", event, ask], [["User", "query-send"], _]] as context,
              ["send.0", "fixture", source, question, ["Number", n], repair, note, value] as offer,
              prediction, at] as record, delivery, [body, debit]]]:
            require(step == ask == question and source == event, "unrelated Note")
        case _:
            raise ValueError("missing completed model claim")
    require(type(at) is int and at <= height, "wrong Note height")
    match delivery:
        case [] if job is not None:
            check_receipt({"job": job}, {"job": ["Offered", offer]})
            senders = []
        case ["helper", send, sent] if job is None and type(sent) is int and at <= sent <= height:
            senders = [send]
        case _:
            raise ValueError("missing or inconsistent helper claim")
    assignment, recipe = model_encoding_worker.assignment(fields)
    start = model_clients_worker.check_assignment(*assignment, at)
    require(start and assignment[0] == A and assignment[2][0] in clients, "wrong model client")
    pending_query_worker.manifest(base, store, event, step, run, read, start, note, *senders)
    require(repair == store[1] and body in model_body.reports(start), "wrong repair or response")
    number(n)
    response = dict(status=200, body=model_body.response_bytes(body).hex())
    proof = dict(start=start, assignment=assignment, offer=offer, prediction=prediction, delivery=delivery,
                 request_body=None, client_response=response, provider=None)
    linked = model_history_worker.link(proof, read, key, step, previous)
    indexed = model_allowance_worker.link(dict(linked, recipe=recipe), position)
    result = model_debits_worker.with_debit(indexed, record, debit, read, 2)
    require(result["spent"] == 1, "expected a fresh input")
    return result, assignment, recipe


def check_turns(run, pages, current, prior, observations):
    """Check every sealed turn on this unchanged repair, including the link leaving the pair."""
    # The two slots supply two claims and one further Start ID. Earlier
    # confirmations carry the Step, Note and send writers, never the model Start.
    writers = [current["key"][1], current["note"], current["delivery"][1], prior["key"][1],
               prior["previous"][1], *observations[1:]]
    for position, (cursor, rows) in pages.items():
        match rows[1]:
            case ["Did", "send.0", ["OwnerConfirmed", ["Accepted", session,
                  ["send.0", "fixture", event, step, ["Number", n], repair, note, value], send], hold, owner]]:
                require(session == run and number(n) == 2 * position + 6 and repair == current["repair"]
                        and value == current["value"] and rows[2] == ["Did", "open_tasks", value],
                        "different sealed task result")
            case _:
                raise ValueError("missing confirmation in Past")
        if position == prior["position"] - 2:
            require(step == prior["previous"][0], "previous Step differs from Past")
        writers.extend((cursor[3], event, step, note, send, hold, owner))
    pending_query_worker.manifest(current["base"], current["context"][1], current["event"], current["key"][0],
                                  run, observations[0], *writers)


def resume_pages(walk, anchor, phase, count, latest, heights, begin, cursor, read):
    """Recheck one installation's verified prefix against a fresh pair of immutable slots."""
    # Only the archive head and observation times may advance. The same
    # two slots can come from PastPair or two ModelHistory calls.
    if walk:
        match walk:
            case {"head": int(head), "height": int(at), "lookups": list(ids), "pages": list(),
                  "confirmation": list(confirmation), **original}:
                check_receipt(original, anchor)
                require(ids and all(isinstance(ref, str) and ref for ref in ids), "missing archive readers")
                require(type(head) is int and anchor["target"][0] <= head <= count
                        and type(at) is int and 0 <= at <= heights[begin][2], "Past walk moved backwards")
                # ModelHistory lacks the private confirmation. Keep one seen
                # before the stop even if the replacement switches routes.
                if confirmation:
                    require(not phase or confirmation == phase, "different recorded confirmation")
                    phase = deepcopy(confirmation)
            case _:
                raise ValueError("invalid saved Past walk")
    else:
        walk.update(deepcopy(anchor), lookups=[], pages=[])
    # Do not let later appends or a change in the caller's cache alter
    # the prefix being checked. Count only new observations in heights.
    prefix = deepcopy(walk["pages"])
    earlier = list(walk["lookups"])
    walk["lookups"].extend(writer for writer, _, _ in heights[begin:])
    walk.update(head=latest, height=heights[-1][2], confirmation=deepcopy(phase))

    def save(observation):
        walk["pages"].append(deepcopy(observation))
        walk["height"] = heights[-1][2]

    pages = model_past.load_pages(anchor["run"], cursor, heights[begin][0], read, prefix=prefix, save=save)
    return pages, earlier + [writer for writer, _, _ in prefix], phase


def cold_notes(run, batch, heights, *, capacity, target=None, joined=False, walk=None, clients=(A,)):
    """Recover two Notes from settled reads. An optional dict retains progress across stops.

    Start with an empty dict. On restart supply its verified contents and
    the original target. Discard untrusted data and start over instead.
    """
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    require(walk is None or type(walk) is dict, "invalid saved Past walk")
    begin = len(heights)
    read = model_past.verified_reader(batch, heights)

    def lookup(kind, pin):
        reply, writer = read([kind, pin])
        match reply:
            case {"details": [_, [at, _, count, first, second]]}:
                require(type(count) is int and 4 <= count < 2**63, "expected two checkpointed Notes")
            case _:
                raise ValueError("missing Past history")
        check_receipt(reply, dict(run=run, kind=kind, effect=["Quiet"],
                                  details=[writer, [heights[-1][2], pin, count, first, second]]))
        return writer, at, count, first, second

    target = [] if target is None else target
    match target:
        case []:
            key = []
        case [int(position), str(step), str(start)] if (type(position) is int and 4 <= position < 2**63
                                                        and step and start and step != start):
            key = [step, start]
        case _:
            raise ValueError("invalid Note position")
    if joined:
        ref, at, count, newer, recorded = lookup("PastPair", target)
    else:
        ref, at, count, previous, entry = lookup("ModelHistory", target)
        newer = [previous, entry]
    position = target[0] if target else count
    require(position <= count, "position beyond the Note archive")
    match newer:
        case [[str(old), str(grant)], [str(step), ["ModelNote", [_, _, [_, str(start), _], _], _,
                                                   ["Context", _, _, [_, cursor]], _, _, _], _, _]]:
            require(old and grant and old != grant, "invalid previous key")
            require(key in ([], [step, start]) and step and start and step != start, "different Step or Start")
        case _:
            raise ValueError("missing checkpointed Note")
    pin = [position - 1, old, grant]
    if joined:
        match recorded:
            case [_, _, _, previous, entry, ["OwnerConfirmed", str(), str(), str()] as phase]:
                check_receipt({"record": recorded}, {"record": [at, pin, count, previous, entry, phase]})
                other, observed = ref, at
                latest = count
            case _:
                raise ValueError("missing preceding confirmation")
    else:
        other, observed, latest, previous, entry = lookup("ModelHistory", pin)
        require(latest >= count, "archive moved backwards")
        phase = []
    if walk is None:
        pages = model_past.load_pages(run, cursor, ref, read)
        earlier = []
    else:
        anchor = dict(run=run, target=[position, step, start], slots=[newer, [previous, entry]])
        pages, earlier, phase = resume_pages(walk, anchor, phase, count, latest, heights, begin, cursor, read)
    current = flat_note(run, ref, at, position, key, newer, pages, capacity, clients=clients)
    prior = flat_note(run, other, observed, position - 1, pin[1:], [previous, entry], pages, capacity, clients=clients)

    # The prompt names the older Step and Note but omits the model Start.
    # Check that Start in its slot and the send against the newer Ask.
    _, send, sent = prior["delivery"]
    require(sent <= current["through"] - model_clients.WINDOW, "older send after next Ask")
    check_turns(run, pages, current, prior, [writer for writer, _, _ in heights[begin:]] + earlier)
    page = pages[position - 2][1]
    _, accepted, hold, decision = page[1][2]
    check_receipt({"accepted": accepted}, {"accepted": ["Accepted", run, entry[1][4], send]})
    if phase:
        require(phase == ["OwnerConfirmed", send, hold, decision], "different recorded confirmation")
    require(page[4:] == entry[1][3][3][1:]
            and current["context"][1] == prior["context"][1] and current["base"] == prior["base"],
            "different frozen history or repair")
    return current, prior
