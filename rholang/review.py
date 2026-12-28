"""Resume a settled MM2 comparison or approval from one coherent controller read."""
from pathlib import Path

from . import adoptions, compare_worker, evidence, learn, trial_collection
from .deploy import digest
from .probe import require


def installation(run, keys, *, recorded_hash=None):
    term = adoptions.installation(run, keys)
    reader = Path(__file__).with_suffix(".rho").read_text()
    current = _render(term, reader)
    if recorded_hash is None or recorded_hash == digest(current):
        return current
    # Replay only. The original Review took the cell before peeking at the book.
    old = Path(__file__).with_name("replay") / "review_e382b3a.rho"
    original = _render(term, old.read_text())
    require(digest(original) == recorded_hash, "unknown signed term for Review installation")
    return original


def _render(term, reader):
    for old, new in (
        ("runSamples, restore in {", "runSamples, restore, readReview in {"),
        ("    contract inspectBook(", reader + "\n    contract inspectBook("),
        ('["runner", ["Trials"]] =>',
         '["runner", ["Review"]] => readReview!(identity, *out)\n        ["runner", ["Trials"]] =>'),
        ('signal.nth(0) == "Trials"', 'signal.nth(0) == "Trials" or signal.nth(0) == "Review"'),
    ):
        require(term.count(old) == 1, "unexpected Adoptions route")
        term = term.replace(old, new)
    return term


def observe(run, expect, book, proof):
    """The adapter audits the entire receipt. Only that receipt reaches the replacement."""
    view, read = expect("runner", ["Review"], "Review")
    require(view == dict(run=run, kind="Review", effect=["Quiet"], details=[read, book, proof]),
            "wrong review book or proof")
    return trial_collection.worker_request(dict(receipt=view, read=read, run=run), review=True)


def activation(action, ledger):
    """Read the independent service after recovering the decision, even if the answer looks unchanged."""
    require(len(action) == 6 and action[0] == "CheckLedger", "no recovered approval")
    rows = compare_worker.complete_rows(ledger.pages(1))
    return ["Activate", action[4], evidence.BUILD, rows]


def authorize(run, expect, book, report, ledger):
    """Interrupt each handoff. The fixture owner alone supplies the Replace choice."""
    snapshot, _, (epoch, _, _, _) = book
    facts, active, pending = snapshot
    ticket, _, delta = pending
    before = observe(run, expect, book, [])
    require(before == ["Unreported", ticket, epoch, "Ready"], "unexpected report before comparison")
    compared, writer = expect("runner", report, "Compared")
    proof = [writer, report[2], []]
    require(compared["state"] == [facts, active, ["Compared", pending, *proof]], "wrong stored comparison")
    waiting = observe(run, expect, book, proof)
    require(waiting == ["AwaitOwner", ticket, epoch, writer, learn.program(active) + delta],
            "lost pending comparison")
    decide = ["Decide", waiting[1], "Replace", waiting[3], waiting[4]]
    authorized, decision = expect("owner", decide, "Authorized")
    proof = [writer, report[2], [decision, "Replace"]]
    require(authorized["state"] == [facts, active, ["Compared", pending, *proof]], "wrong owner decision")
    approved = observe(run, expect, book, proof)
    require(approved == ["CheckLedger", ticket, epoch, writer, decision, "Replace"], "lost approval")
    command = activation(approved, ledger)
    require(command[3] == report[2][3], "changed ledger after approval")
    return decide, command


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
