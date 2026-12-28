"""Recover one action from a verified RowBook read. No draft evaluation or dispatch."""
import json
import sys


def resume(receipt, read, scope):
    match receipt:
        case {"details": [writer, [ticket, binding, program, dict() as book, action]]}:
            pass
        case _:
            raise ValueError("no evaluation")
    if (writer != read or binding != scope or not program or not ticket or not read or read == ticket
            or receipt != dict(run=scope[0], kind="RowBook", effect=["Quiet"], details=receipt["details"])
            or not book.keys() <= set(scope[-1])):
        raise ValueError("wrong evaluation or observation")

    # A later counterexample cannot fill a gap. A batch may have written
    # two entries, and the writer closing the gap need not own the witness.
    prefix = set()
    for key in scope[-1]:
        if key not in book:
            if action == ["Resume", key]:
                return ["CheckRows", ticket, [key]]
            raise ValueError("missing earlier check")
        source, result = book[key]
        if not source or source in (ticket, read):
            raise ValueError("missing or reused writer")
        prefix.add(source)
        if result == ["Agreed"]:
            continue
        match result, action:
            case ["Witness", row, _, _, _, _], ["Teach", chosen, closing] if row == key == chosen and closing in prefix:
                return ["Teach", ticket, closing, source, result]
        raise ValueError("wrong lesson")
    match action:
        case ["Covered", closing] if closing in prefix:
            return ["Covered", ticket, closing]
    raise ValueError("missing conclusion")


if __name__ == "__main__":
    print(json.dumps(resume(**json.load(sys.stdin))))
