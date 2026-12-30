"""Recover two file contents and an outstanding wait from a verified read. No dispatch."""
import json
import sys


def recover(receipt, run, read):
    match receipt:
        case {"details": [ref, [base, wait]]}:
            expected = dict(run=run, kind="PendingQuery", effect=["Quiet"], details=receipt["details"])
            if receipt != expected or ref != read:
                raise ValueError("wrong read")
            return package(base, wait, run, read)
        case _:
            raise ValueError("no outstanding query established")


def package(base, wait, run, read, *writers):
    match wait:
        case ["AwaitAnswer", n, ["Context", store, ["Question", event, step],
                                ["Add", ["User", "query-send"], _]]]:
            pass
        case _:
            raise ValueError("no outstanding query established")
    files = manifest(base, store, event, step, run, read, *writers)
    while isinstance(n, list) and len(n) == 2 and n[0] == "Next":
        n = n[1]
    if n != ["Zero"]:
        raise ValueError("invalid question number")
    return dict(wait=wait, **files)


def manifest(base, store, event, step, run, read, *writers):
    """Check both MM2 files and writer identities independently of counter representation."""
    match store:
        case [revision, writer, [ticket, check, owner, mode, draft],
              [_, _, origin, "Extend", _] as fallback, _]:
            if (type(revision) is not int or revision < 2 or writer != owner
                    or mode not in ("Augment", "Replace") or (revision == 2) != (base == origin)):
                raise ValueError("inconsistent repair")
        case _:
            raise ValueError("missing repair")
    ids = [read, event, step, ticket, check, writer, *fallback[:3], *writers]
    if revision > 2:
        ids.append(base)
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("missing or repeated writer")
    return dict(candidate=[run, [base, ticket, check], draft], rollback=[run, fallback])


if __name__ == "__main__":
    print(json.dumps(recover(**json.load(sys.stdin))))
