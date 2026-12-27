"""Repeat a pending MM2 comparison from a verified Inspect and independent service rows."""
import json
import sys

if not __package__:
    # Launched by the test harness in a fresh directory with isolated Python.
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rholang import learn_probe, learn_worker
from rholang.probe import require


def complete_rows(pages):
    """Check the service's coverage independently of the controller's history."""
    require(pages, "missing ledger pages")
    total = pages[0]["total"]
    rows = []
    for page in pages:
        require(page["total"] == total and page["offset"] == len(rows), "ledger page gap or overlap")
        require(page["rows"] or (total == 0 and len(pages) == 1), "empty ledger page")
        rows.extend(page["rows"])
    require(len(rows) == total, "incomplete ledger snapshot")
    return rows


def compare(*, run, deploy, ticket, receipt, pages, attest=False):
    """The transport verifies settlement. This worker cannot choose or submit a decision."""
    require(receipt["kind"] == "Observed" and receipt["run"] == run
            and receipt["details"][0] == deploy, "wrong Inspect")
    facts, _, pending = receipt["state"]
    require(len(pending) == 3 and learn_worker.plan(receipt) == ["Compare", ticket],
            "review no longer pending")
    require(pending[1] == receipt["details"][1], "different lesson")

    # The ledger supplies its own ordered snapshot. Reconstructing both
    # sides from Past would conceal lost or out-of-order service updates.
    rows = complete_rows(pages)
    latest = learn_worker.latest_rows(facts[3][1])
    expected = [[key, *latest[key]] for key in reversed(latest)]
    require(rows == expected, "ledger and controller history disagree")
    service = learn_probe.Ledger()
    for row in rows:
        service.update(*row)
    copies = learn_probe.trials(receipt["state"], service)
    result = dict(run=run, observation=deploy, ticket=ticket, copies=copies)
    if attest:
        from rholang import evidence, mm2
        from rholang.deploy import digest
        result["signal"] = evidence.report(receipt["state"], rows, service.answer(pending[1]), copies)
        result["source_sha256"] = digest(mm2.source(result["signal"][2][2]))
    return result


if __name__ == "__main__":
    print(json.dumps(compare(**json.load(sys.stdin))))
