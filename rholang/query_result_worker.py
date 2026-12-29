"""Compare a verified historical result with one independent fake-provider row."""
import json
import sys

from . import pending_query_worker, query_start_worker, task_tool


def verify(receipt, run, read, step, records):
    match receipt:
        case {"details": [ref, ["Complete", start, base,
                               ["Context", store, ["Question", event, ask], _] as context,
                               ["send.0", "fixture", source, question, n, writer, note, value] as offer,
                               prediction]]}:
            expected = dict(run=run, kind="QueryResult", effect=["Quiet"], details=receipt["details"])
            if receipt != expected or ref != read or source != event or ask != step or question != step:
                raise ValueError("wrong result read or question")
        case _:
            raise ValueError("no completed query established")

    # Rebuild the original request for comparison only. The live worker
    # must never see this historical context as an outstanding question.
    wait = ["AwaitAnswer", n, context]
    files = pending_query_worker.package(base, wait, run, read, start, note)
    if writer != store[1] or not query_start_worker.matches(records, run, wait, start):
        raise ValueError("wrong repair or missing independent provider evidence")
    rows = store[4]
    original = task_tool.select(files["rollback"][1][4][3], rows)
    revised = task_tool.select(files["candidate"][2][3], rows)
    expected = (original, revised) if store[2][3] == "Augment" else (revised, [])
    if (value, prediction) != expected:
        raise ValueError("offer or prediction disagrees with the bound programs")
    return dict(start=start, offer=offer, prediction=prediction,
                candidate=files["candidate"], rollback=files["rollback"])


if __name__ == "__main__":
    print(json.dumps(verify(**json.load(sys.stdin))))
