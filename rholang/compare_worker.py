"""Repeat a pending MM2 comparison from a verified Inspect and independent service rows."""
import json
import sys

if not __package__:
    # Launched by the test harness in a fresh directory with isolated Python.
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rholang import learn_probe, learn_worker
from rholang.probe import require


def compare(*, run, deploy, ticket, receipt, rows):
    """The transport verifies settlement. This worker cannot choose or submit a decision."""
    require(receipt["kind"] == "Observed" and receipt["run"] == run
            and receipt["details"][0] == deploy, "wrong Inspect")
    facts, _, pending = receipt["state"]
    require(len(pending) == 3 and learn_worker.plan(receipt) == ["Compare", ticket],
            "review no longer pending")
    require(pending[1] == receipt["details"][1], "different lesson")

    # The ledger supplies its own ordered snapshot. Reconstructing both
    # sides from Past would conceal lost or out-of-order service updates.
    latest = learn_worker.latest_rows(facts[3][1])
    expected = [[key, *latest[key]] for key in reversed(latest)]
    require(rows == expected, "ledger and controller history disagree")
    service = learn_probe.Ledger()
    for row in rows:
        service.update(*row)
    return dict(run=run, observation=deploy, ticket=ticket,
                copies=learn_probe.trials(receipt["state"], service))


if __name__ == "__main__":
    print(json.dumps(compare(**json.load(sys.stdin))))
