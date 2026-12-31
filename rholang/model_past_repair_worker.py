"""Check the new question after a repair, or read the finished history without a grant."""
from . import model_clients, model_past, model_past_worker as worker, task_tool
from .probe import require
from .protocol import check_receipt, run_id


def decision(store, base):
    revision, writer, (ticket, check, _, mode, _), _, _ = store
    return [["Decide", ticket, check, mode], writer, "Adopted", [revision - 1, base], [revision, writer]]


def previous_pair(run, batch, heights, *, capacity, walk, target=None):
    """Recheck both original winners under the nine-role installation."""
    return worker.cold_notes(run, batch, heights, capacity=capacity, target=target, joined=True,
                             walk=walk, clients=model_clients.CLIENTS)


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
    match target:
        case []:
            key = []
        case [int(pos), str(ask), str(winner)] if (type(pos) is int and 4 < pos < 2**63
                                                   and ask and winner and ask != winner):
            key = [ask, winner]
        case _:
            raise ValueError("invalid repair target")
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
    # The live job is an additional witness only before the helper Start.
    # Never infer an offer by dropping a historical delivery.
    match extra:
        case []:
            job = None
        case [["Offered", _] as job] if position == count:
            pass
        case _:
            raise ValueError("missing or inconsistent repair delivery")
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
                              confirmation=confirmation, outcome=(value, prediction))

    new = worker.checked_note(run, ref, at, position, key, current, capacity, expand,
                              clients=model_clients.CLIENTS, job=job)
    store = new["context"][1]
    check_receipt({"second": second}, {"second": decision(store, new["base"])})
    require(old["delivery"][2] <= new["through"] - model_clients.WINDOW, "send after the next Ask")
    writers.extend([new["base"], *store[2][:3], new["event"], *new["key"], new["note"], *new["delivery"][1:2]])
    check_writers(run, saved, old, earlier, writers)
    return new, old, earlier


def live_start(before, batch, *, capacity):
    """Rebuild an open question under the original repair or after the second lesson."""
    def expand(run, ref, observed, opened):
        (_, through, _, _), base, (_, (_, n), context) = opened
        _, store, (_, event, step), rows = context
        require(len(rows) == 2, "expected one lesson checkpoint")
        heights = [[ref, "QueryAttempt", observed]]
        saved = {}
        old, earlier = previous_pair(run, batch, heights, capacity=capacity, walk=saved)
        require(old["delivery"][2] <= through - model_clients.WINDOW, "send after the next Ask")
        writers = [ref, event, step]
        if store[0] == 2:
            require(base == old["base"], "different original base")
        else:
            writers.extend([base, *store[2][:3]])
        read = model_past.verified_reader(batch, heights)
        expanded = expand_history(run, read, saved, old, writers, context, n)
        check_writers(run, saved, old, earlier, writers)
        return expanded, heights[-1][2]

    return worker.checked_start(before, expand, clients=model_clients.CLIENTS, capacity=capacity)


def check_writers(run, saved, old, earlier, writers):
    # The Extend manifest is shared by both repairs, so count it only once.
    pages = {}
    for reader, receipt, _ in saved["pages"]:
        cursor, rows = receipt["details"][1]
        pages[cursor[1]] = [cursor, rows]
        writers.append(reader)
    worker.check_turns(run, pages, old, earlier, [*saved["lookups"], *writers])


def expand_history(run, read, saved, old, writers, context, n, *, confirmation=None, outcome=None):
    """Verify a delivery page, plus the local query and lesson only after the change."""
    original = old["context"][1]
    _, (_, (_, _, _, old_context, offer, _, _), _, _) = saved["slots"][0]
    last = old_context[3][-1]

    def page(cursor, length):
        pos, total, writer = model_past.cursor_fields(cursor)
        result, reader = read(["PastPage", cursor])
        match result:
            case {"details": [_, [_, list() as rows]]} if len(rows) == length + 1:
                check_receipt(result, dict(run=run, kind="PastPage", effect=["Quiet"], details=[reader, [cursor, rows]]))
            case _:
                raise ValueError("incomplete repair page")
        before, size, _ = model_past.cursor_fields(rows[-1])
        require(pos == before + 1 and total == size + length, "discontinuous repair pages")
        writers.extend((reader, writer))
        return rows[:-1], rows[-1]

    _, store, _, (user, cursor) = context
    match store:
        case [2, *_] if outcome is None:
            check_receipt({"store": store}, {"store": original})
            require(n == old["number"] + 2, "unexpected original question")
            lesson, local, prior = [], [], cursor
        case [4, _, [ticket, test, _, mode, ["open_tasks", "NoArgs", "Ids", program]], fallback, data]:
            require(mode in ("Augment", "Replace") and task_tool.legal(program)
                    and fallback == original[3] and data == original[4] + [["D", "open"]]
                    and n == old["number"] + 7, "unexpected repair or question")
            lesson, previous = page(cursor, 4)
            local, prior = page(previous, 3)
        case _:
            raise ValueError("missing second repair")
    delivery, tail = page(prior, 4)
    # Before Start use the statement on the delivery page. After Note,
    # RepairLink also supplies the private confirmation for comparison.
    match delivery[1]:
        case ["Did", "send.0", ["OwnerConfirmed", _, hold, owner]]:
            writers.extend((hold, owner))
        case _:
            raise ValueError("missing previous confirmation")
    send = old["delivery"][1]
    if confirmation is not None:
        check_receipt({"statement": confirmation}, {"statement": ["OwnerConfirmed", send, hold, owner]})
    confirmed = ["Did", "send.0", ["OwnerConfirmed", ["Accepted", run, offer, send], hold, owner]]
    check_receipt({"tail": tail, "rows": delivery}, {"tail": last, "rows": [
        ["Rested"], confirmed, ["Did", "open_tasks", old["value"]], ["User", "query-send"]]})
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
    if outcome is not None:
        require([mode, *outcome] in report, "different selected answer or prediction")
    return history
