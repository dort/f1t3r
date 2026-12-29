"""Reconstruct two published files from a verified idle read. No action or cached rows."""
import json
import sys

from . import task_tool


def recover(receipt, run, read):
    return unpack(observation(receipt, run, read, "IdlePackage"), run, read)


def observation(receipt, run, read, kind):
    match receipt:
        case {"details": [_, record]}:
            if receipt == dict(run=run, kind=kind, effect=["Quiet"], details=[read, record]):
                return record
    raise ValueError("wrong idle read")


def unpack(record, run, read, *, report_ids=()):
    match record:
        case [counter, revision, writer, mode, [base, ticket, check] as scope,
              draft, [_, _, origin, "Extend", original] as fallback]:
            pass
        case _:
            raise ValueError("no idle repair established")
    if (type(revision) is not int or revision < 2 or mode not in ("Augment", "Replace")
            or (revision == 2) != (base == origin)):
        raise ValueError("inconsistent repair")
    writers = [read, writer, ticket, check, *fallback[:3], *report_ids]
    if revision > 2:
        writers.append(base)
    if not all(isinstance(w, str) and w for w in writers) or len(set(writers)) != len(writers):
        raise ValueError("missing or repeated writer")
    number = counter
    while isinstance(number, list) and len(number) == 2 and number[0] == "Next":
        number = number[1]
    if number != ["Zero"]:
        raise ValueError("invalid question number")
    for tool in (draft, original):
        if (not isinstance(tool, list) or len(tool) != 4 or tool[:3] != ["open_tasks", "NoArgs", "Ids"]
                or not task_tool.legal(tool[3])):
            raise ValueError("invalid task definition")
    return dict(counter=counter, revision=revision, writer=writer, mode=mode,
                candidate=[run, scope, draft], rollback=[run, fallback])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
