"""Read one verified PendingCall reply. No history, dispatch or decision authority."""
import json
import re
import sys


def resume(receipt, run, read):
    match receipt:
        case {"details": [writer, [number, ["Continue", base, ticket, check]]]}:
            pass
        case _:
            raise ValueError("no outstanding local call established")
    if (not isinstance(run, str) or not re.fullmatch("[0-9a-f]{32}", run) or writer != read
            or receipt != dict(run=run, kind="PendingCall", effect=["Quiet"], details=receipt["details"])
            or type(number) is not int or not 0 <= number < 2**63):
        raise ValueError("wrong read or question")
    writers = [read, base, ticket, check]
    if (not all(isinstance(w, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,192}", w) for w in writers)
            or len(set(writers)) != 4):
        raise ValueError("missing or repeated writer")
    return ["Continue", base, ticket, check]


if __name__ == "__main__":
    print(json.dumps(resume(**json.load(sys.stdin))))
