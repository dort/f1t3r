"""Read an interrupted pair and the next repair. No authority to send or repeat."""
from . import model_clients, model_past, model_past_worker as worker, task_tool
from .probe import require
from .protocol import check_receipt, run_id


def decision(store, base):
    revision, writer, (ticket, check, _, mode, _), _, _ = store
    return [["Decide", ticket, check, mode], writer, "Adopted", [revision - 1, base], [revision, writer]]


def recover(run, batch, heights, *, capacity, walk=None, target=None):
    """Read the repair at the head or at [position, Step, Start].

    Supply only a verified cold_notes walk for the preceding pair. A stop
    in the new lesson retains that pair but rereads all three new pages.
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
                              ["OwnerConfirmed", send, hold, owner], first, second, _] as link]}:
            require(type(count) is int and 4 < count < 2**63 and type(at) is int and at == heights[-1][2],
                    "invalid repair head")
        case _:
            raise ValueError("missing repair link")
    check_receipt(reply, dict(run=run, kind="RepairLink", effect=["Quiet"], details=[ref, [*link[:-1], target]]))
    position = target[0] if target else count
    require(position <= count, "repair beyond head")
    if saved:
        require(type(saved.get("head")) is int and saved["head"] <= count
                and type(saved.get("height")) is int and saved["height"] <= at, "stale repair lookup")
    pin = [position - 1, step, start]
    old, earlier = worker.cold_notes(run, batch, heights, capacity=capacity, target=pin, joined=True, walk=saved)
    require(saved["head"] >= count and old["delivery"][1] == send, "different preceding grant")
    original = old["context"][1]
    check_receipt({"first": first}, {"first": decision(original, old["base"])})
    _, (_, (_, _, _, old_context, offer, _, _), _, _) = saved["slots"][0]
    last = old_context[3][-1]
    # The Note omits its own confirmation. Check that next page against
    # both the historical offer and the independently recorded statement.
    confirmed = ["Did", "send.0", ["OwnerConfirmed", ["Accepted", run, offer, send], hold, owner]]
    writers = [ref, hold, owner]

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

    def expand(context, n, value, prediction):
        _, store, _, (user, cursor) = context
        match store:
            case [4, _, [ticket, test, _, mode, ["open_tasks", "NoArgs", "Ids", program]], fallback, data]:
                require(mode in ("Augment", "Replace") and task_tool.legal(program)
                        and fallback == original[3] and data == original[4] + [["D", "open"]]
                        and n == old["number"] + 7, "unexpected repair or question")
            case _:
                raise ValueError("missing second repair")
        lesson, previous = page(cursor, 4)
        local, prior = page(previous, 3)
        delivery, tail = page(prior, 4)
        check_receipt({"tail": tail, "rows": delivery}, {"tail": last, "rows": [
            ["Rested"], confirmed, ["Did", "open_tasks", old["value"]], ["User", "query-send"]]})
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
        require([mode, value, prediction] in report, "different selected answer or prediction")
        return [*context[:3], [user, *lesson, *local, *delivery, *old["context"][3][1:]]]

    new = worker.checked_note(run, ref, at, position, key, current, capacity, expand)
    store = new["context"][1]
    check_receipt({"second": second}, {"second": decision(store, new["base"])})
    require(old["delivery"][2] <= new["through"] - model_clients.WINDOW, "send after the next Ask")
    # Include the new readers and authors in the earlier uniqueness check.
    # The Extend manifest is shared by both repairs, so count it only once.
    writers.extend([new["base"], *store[2][:3], new["event"], *new["key"], new["note"], new["delivery"][1]])
    pages = {}
    for reader, receipt, _ in saved["pages"]:
        cursor, rows = receipt["details"][1]
        pages[cursor[1]] = [cursor, rows]
        writers.append(reader)
    worker.check_turns(run, pages, old, earlier, [*saved["lookups"], *writers])
    return new, old, earlier
