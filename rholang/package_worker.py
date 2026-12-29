"""Compare this worker's two local files with one verified Inspect. No submission."""
import json
from pathlib import Path
import sys


def encode(term):
    return json.dumps(term, separators=(",", ":"), allow_nan=False).encode()


def inspect(receipt, run, read):
    if (receipt["kind"] != "Observed" or receipt["run"] != run or receipt["details"] != [read]
            or receipt["effect"] != ["Quiet"]):
        raise ValueError("need the matching settled inspection")
    facts, store, job = receipt["state"]
    match job:
        case ["Publication", base, ["Compared", ticket, check, _, draft, _] as comparison, reports]:
            pass
        case _:
            raise ValueError("no repair awaiting publication")
    revision, writer, current, fallback, _ = store
    if (type(revision) is not int or revision < 1 or writer != base or fallback
            or len(current) != 5 or current[3] != "Extend" or (revision == 1) != (base == current[2])
            or facts[1] != ["Turn", ["Rest"]] or facts[4] != ["Ready"]
            or facts[3][1][:2] != ["Add", ["Rested"]]
            or facts[3][1][2][:2] != ["Add", ["Did", "propose", comparison]]):
        raise ValueError("inconsistent publication")
    ids = [read, ticket, check, *current[:3], *report_writers(reports)]
    if revision > 1:
        ids.append(base)
    if not all(isinstance(ref, str) and ref for ref in ids) or len(set(ids)) != len(ids):
        raise ValueError("missing or repeated publication writer")
    return [base, ticket, check], draft, current, reports


def report_writers(reports):
    if not isinstance(reports, dict) or set(reports) != {"one", "two", "three"}:
        raise ValueError("inconsistent publication")
    for entry in reports.values():
        match entry:
            case ["Ready" | "Missing", ref]:
                yield ref
            case ["Unknown", []]:
                pass
            case _:
                raise ValueError("invalid worker report")


def verify(receipt, run, read, worker, root):
    scope, draft, current, reports = inspect(receipt, run, read)
    status, writer = reports[worker]
    missing = []
    for part, expected in (("candidate", [run, scope, draft]), ("rollback", [run, current])):
        try:
            if (root / part).read_bytes() == encode(expected):
                continue
        except OSError:
            # An unreadable part cannot support a statement of readiness.
            pass
        missing.append(part)
    command = []
    if missing and status == "Ready":
        command = ["Missing", *scope, writer]
    elif not missing and status != "Ready":
        command = ["Ready", *scope, writer, draft, current]
    return dict(scope=scope, reports=reports, missing=missing, command=command)


if __name__ == "__main__":
    print(json.dumps(verify(**json.load(sys.stdin), root=Path.cwd())))
