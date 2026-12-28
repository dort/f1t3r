"""Read one verified LastBatch receipt without a cache, journal or tool runtime."""
import json
import sys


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


def recover(receipt, run, read):
    match receipt:
        case {"kind": "LastBatch", "details": [writer, record]}:
            if (not isinstance(read, str) or not read or writer != read
                    or receipt != dict(kind="LastBatch", run=run, effect=["Quiet"], details=[read, record])):
                raise ValueError("wrong batch read")
        case _:
            raise ValueError("need the matching settled batch read")
    if record == []:
        return None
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
    writers = [proposal, tested, origin, read]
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
    print(json.dumps(recover(**json.load(sys.stdin))))
