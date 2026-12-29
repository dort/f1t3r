"""Compare a verified historical result with one independent fake-provider row."""
import json
import sys

from . import pending_query_worker, query_start_worker, task_tool


def verify(receipt, run, read, step, records):
    match receipt:
        case {"details": [_, result]}:
            expected = dict(run=run, kind="QueryResult", effect=["Quiet"], details=[read, result])
            if receipt != expected:
                raise ValueError("wrong result read")
            return check_result(result, run, read, step, records)
        case _:
            raise ValueError("no completed query established")


def check_result(result, run, read, step, records, *writers, matches=query_start_worker.matches):
    """Check an archived Note against the chosen fixture's independent exchange."""
    proof, wait = read_result(result, run, read, step, *writers)
    if not matches(records, run, wait, proof["start"]):
        raise ValueError("missing independent provider evidence")
    return proof


def read_result(result, run, read, step, *writers):
    """Check only the controller's record, including both bound programs."""
    match result:
        case ["Complete", start, base, ["Context", store, ["Question", event, ask], _] as context,
              ["send.0", "fixture", source, question, n, writer, note, value] as offer, prediction]:
            if source != event or ask != step or question != step:
                raise ValueError("wrong result read or question")
        case _:
            raise ValueError("no completed query established")

    # Rebuild the original request for comparison only. The live worker
    # must never see this historical context as an outstanding question.
    wait = ["AwaitAnswer", n, context]
    files = pending_query_worker.package(base, wait, run, read, start, note, *writers)
    if writer != store[1]:
        raise ValueError("wrong repair")
    rows = store[4]
    original = task_tool.select(files["rollback"][1][4][3], rows)
    revised = task_tool.select(files["candidate"][2][3], rows)
    expected = (original, revised) if store[2][3] == "Augment" else (revised, [])
    if (value, prediction) != expected:
        raise ValueError("offer or prediction disagrees with the bound programs")
    return dict(start=start, offer=offer, prediction=prediction,
                candidate=files["candidate"], rollback=files["rollback"]), wait


if __name__ == "__main__":
    print(json.dumps(verify(**json.load(sys.stdin))))
