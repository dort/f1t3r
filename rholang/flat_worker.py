"""Recover only the outstanding call of the flat repair fixture from one verified read."""
import json
import sys


def question_number(past):
    """Count the questions and check embedded send counters without rebuilding a unary term."""
    number = 0
    prior = ["Rested"]
    for entry in reversed(past):
        match entry:
            case ["User", str()] if prior == ["Rested"]:
                pass
            case _ if prior == ["Rested"]:
                raise ValueError("missing task input")
            case ["Did", "send.0", ["OwnerConfirmed", ["Accepted", source,
                  ["send.0", "fixture", _, _, asked, _, _, value], _], _, _]]:
                if (not isinstance(source, str) or not source or type(asked) is not int
                        or asked != number - 1 or prior != ["Did", "open_tasks", value]):
                    raise ValueError("wrong confirmed question")
            case ["Did", "open_tasks", _] if prior[:2] == ["Did", "propose"]:
                pass  # One Answer requested both results.
            case ["Rested"] | ["Did", "propose" | "open_tasks", _]:
                number += 1
            case _:
                raise ValueError("invalid task history")
        prior = entry
    return number


def resume(receipt, run, read):
    """A historical Slice, a missing verdict and an unfinished Check cannot authorize Continue."""
    match receipt:
        case {"details": [writer, ["Continue", number,
              [revision, base, [created, tested, origin, "Extend", tool], [], rows],
              list() as past, ["Compared", ticket, check, parent, draft, report], []]]}:
            pass
        case _:
            raise ValueError("missing pending repair")
    if (writer != read or receipt != dict(run=run, kind="LastBatch", effect=["Quiet"], details=receipt["details"])
            or type(number) is not int or number != question_number(past)):
        raise ValueError("wrong repair read or question")
    if (type(revision) is not int or revision != 3 or
            rows != [["A", "open"], ["B", "done"], ["C", "waiting"], ["D", "open"]]):
        raise ValueError("wrong rollback revision or rows")
    old, new = ["Ids", ["A", "D"]], ["Ids", ["A", "C", "D"]]
    match past[:3]:
        case [["Did", "open_tasks", ids], ["Did", "propose",
              ["Revise", rejected, witness, [], _, ["Witness", "done", "No", "Yes"]]],
              ["User", "include-waiting"]] if ids == old and rejected == parent:
            pass
        case _:
            raise ValueError("missing rejected draft or first batch result")
    writers = [created, tested, origin, base, parent, witness, ticket, check, read]
    if not all(isinstance(w, str) and w for w in writers) or len(set(writers)) != len(writers):
        raise ValueError("missing or repeated writer")
    original = ["Include", [["Status", "open"]]]
    waiting = ["Include", [["Status", "waiting"]]]
    if (tool != ["open_tasks", "NoArgs", "Ids", [original]]
            or draft != [*tool[:3], [original, waiting]]
            or report != [["Keep", old, []], ["Augment", old, new], ["Replace", new, []]]):
        raise ValueError("wrong repair comparison")
    return ["Continue", base, ticket, check]


if __name__ == "__main__":
    print(json.dumps(resume(**json.load(sys.stdin))))
