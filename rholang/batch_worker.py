"""Read verified task batch receipts without a cache, journal or tool runtime."""
import json
import sys

PAGE_WIDTH = 16


def question_number(history):
    """One question per Pause, proposal or standalone use. A send adds no Ask."""
    number = ["Zero"]
    while history != ["Nil"]:
        match history:
            case ["Add", ["User", _] | ["Did", "send.0", _], prior]:
                pass
            case ["Add", ["Did", "open_tasks", _], ["Add", ["Did", "propose", _], _] as prior]:
                pass  # Both calls belong to the proposal's question.
            case ["Add", ["Rested"] | ["Did", "propose" | "open_tasks", _], prior]:
                number = ["Next", number]
            case _:
                raise ValueError("invalid task history")
        history = prior
    return number


def checked(receipt, run, read, kind):
    match receipt:
        case {"details": [writer, record]}:
            if (not isinstance(read, str) or not read or writer != read
                    or receipt != dict(kind=kind, run=run, effect=["Quiet"], details=[read, record])):
                raise ValueError("wrong batch read")
            return record
        case _:
            raise ValueError("need the matching settled batch read")


def recover(receipt, run, read):
    record = checked(receipt, run, read, "LastBatch")
    if record == []:
        return None
    return view(record, [read])


def index_request(receipt, run, read, writer):
    """Only verified progress on this Note can suggest the next index command."""
    if not isinstance(receipt, dict) or receipt.get("kind") not in ("LastBatch", "BatchPage"):
        raise ValueError("expected an index observation")
    match checked(receipt, run, read, receipt["kind"]):
        case ["Indexing", ref, str() as key] if (
            ref == writer and isinstance(writer, str) and writer and read != writer and
            key.isascii() and key.isdecimal() and (key == "0" or not key.startswith("0"))
        ):
            return ["IndexBatch", writer, key]
    raise ValueError("no matching index position")


def recover_pages(pages, run, writer):
    """Resume from a verified prefix or a pinned reread of page zero."""
    if not pages or not isinstance(writer, str) or not writer:
        raise ValueError("missing pages or writer")
    entries, reads = [], set()
    more = True
    for index, part in enumerate(pages):
        if not more:
            raise ValueError("page after end")
        match part:
            case [read, dict() as receipt]:
                pass
            case _:
                raise ValueError("invalid page observation")
        kind = "LastBatch" if index == 0 and receipt.get("kind") == "LastBatch" else "BatchPage"
        if receipt.get("kind") == "SavePage":
            kind = "SavePage"
        record = checked(receipt, run, read, kind)
        if read == writer or read in reads:
            raise ValueError("repeated page writer")
        reads.add(read)
        match record:
            case ["Displaced", ref, key, current] if ref == writer and key == str(index) and current != writer:
                raise ValueError("batch writer displaced")
            case [("Page" | "Slice") as form, ref, key, limit, metadata, list() as items] if (
                ref == writer and key == str(index)
            ):
                pass
            case _:
                raise ValueError("wrong batch page")
        if index == 0:
            layout, total = form, limit
        if form != layout or (kind == "SavePage" and form != "Slice") or not 0 < len(items) <= PAGE_WIDTH:
            raise ValueError("invalid page form or size")
        if form == "Page":
            if type(limit) is not int or limit != total or index >= limit:
                raise ValueError("invalid page count")
            more = index + 1 < limit
        else:
            if limit not in ("More", "End"):
                raise ValueError("invalid slice ending")
            more = limit == "More"
        if more and len(items) != PAGE_WIDTH:
            raise ValueError("short interior page")
        if index == 0:
            match metadata:
                case [depth, store, first, [note, _] as second] if note == writer:
                    pass
                case _:
                    raise ValueError("wrong batch header")
        elif metadata != []:
            raise ValueError("changed batch header")
        entries.extend(items)
    if more:
        return dict(next_page=["BatchPage", writer, str(len(pages))])
    if type(depth) is not int or not 0 <= depth <= len(entries):
        raise ValueError("invalid question depth")
    history, number = ["Nil"], ["Zero"]
    for item in reversed(entries):
        # In this task controller Hear starts the history or follows Pause.
        # A splice can preserve the question count but break this adjacency.
        if not isinstance(item, list) or (item[:1] == ["User"]) != (history == ["Nil"] or history[1] == ["Rested"]):
            raise ValueError("broken task turn boundary")
        history = ["Add", item, history]
    for _ in range(depth):
        number = ["Next", number]
    return view(["Complete", number, store, history, first, second], reads)


def view(record, reads):
    match record:
        case [phase, number, [revision, base, [proposal, tested, origin, "Extend", tool], [], rows] as store,
              prior, first, second]:
            pass
        case _:
            raise ValueError("incomplete batch")
    # Only the protected open-only definition can be offered in a batch.
    if (type(revision) is not int or revision < 1 or revision % 2 != 1 or (revision == 1) != (base == origin)
            or tool != ["open_tasks", "NoArgs", "Ids", [["Include", [["Status", "open"]]]]]
            or number != question_number(prior) or prior == ["Nil"]):
        raise ValueError("wrong offered tool or question")
    initial = [["A", "open"], ["B", "done"], ["C", "waiting"]]
    if rows not in (initial, initial + [["D", "open"]]) or (revision == 1 and rows != initial):
        raise ValueError("invalid offered rows")
    writers = [proposal, tested, origin, *reads]
    if base != origin:
        writers.append(base)
    match phase, first, second:
        case "Check", ["Testing", ticket, parent, draft], []:
            action = ["Check", ticket]
        case ("Continue" | "Complete"), ["Compared" | "Revise", ticket, check, parent, draft, _], list():
            writers.append(check)
            expected = ["Ids", [key for key, status in rows if status == "open"]]
            if phase == "Continue" and second == []:
                action = ["Continue", base, ticket, check]
            elif phase == "Complete" and len(second) == 2 and second[1] == expected:
                writers.append(second[0])
                action = None  # A historical answer gives no authority to advance the live turn.
            else:
                raise ValueError("wrong second result")
        case _:
            raise ValueError("wrong batch phase")
    if not isinstance(draft, list) or len(draft) != 4 or draft[:3] != tool[:3]:
        raise ValueError("wrong proposed tool")
    writers.append(ticket)
    if parent != []:
        writers.append(parent)
        previous = prior[2] if prior[1][:2] == ["Did", "open_tasks"] else prior
        match previous:
            case ["Add", ["Did", "propose", ["Revise", ref, check_id, _, _, _]], _] if ref == parent:
                writers.append(check_id)
            case _:
                raise ValueError("lost the rejected draft")
    elif prior[1] != ["User", "include-waiting"]:
        raise ValueError("missing the lesson")
    if not all(isinstance(i, str) and i for i in writers) or len(set(writers)) != len(writers):
        raise ValueError("missing or repeated batch writer")
    offer = ["AskModel", number, ["Context", store, ["Lesson", parent], prior]]
    answer = ["Answer", number, ["Batch", ["Define", base, parent, draft], ["Wants", "open_tasks"]]]
    return dict(offer=offer, answer=answer, first=first, second=second, action=action)


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    if "pages" in payload:
        worker = recover_pages
    elif "writer" in payload:
        worker = index_request
    else:
        worker = recover
    print(json.dumps(worker(**payload)))
