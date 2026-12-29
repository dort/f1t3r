"""Check the two independent fixture rows against a verified historical read."""
import json
import sys

from .query_result_worker import check_result


def verify(receipt, run, read, step, records, destination):
    match receipt:
        case {"details": [_, [result, send, hold, writer] as evidence]}:
            expected = dict(run=run, kind="QueryConfirmation", effect=["Quiet"], details=[read, evidence])
            if receipt != expected:
                raise ValueError("wrong confirmation read")
        case _:
            raise ValueError("no confirmed query established")
    proof = check_result(result, run, read, step, records, send, hold, writer)
    if destination != [["Accepted", run, proof["offer"], send]]:
        raise ValueError("missing or inconsistent destination evidence")
    return dict(**proof, send=send, hold=hold, confirmation=writer)


if __name__ == "__main__":
    print(json.dumps(verify(**json.load(sys.stdin))))
