"""Recover the fixed Attention tests after an outside change invalidates approval."""
from pathlib import Path

from . import activation_race as race, carry, compare_worker, delivery, evidence, refill, trial_collection
from .probe import require


def installation(run, keys):
    """Add one case to Delivery's private archive writer. Keep the original term for replay."""
    term = delivery.installation(run, keys)
    arm = Path(__file__).with_suffix(".rho").read_text()
    default = "        // Stale, Kept, Retired, Adopted and Hear during Open discard everything."
    note = "Only Hear can save a script pair."
    require(term.count(default) == term.count(note) == 1, "unexpected archive writer")
    term = term.replace(note, "Hear and Stale can save a script pair.")
    return term.replace(default, arm + "        // All other changes discard the archive.")


def recover_report(run, trials, read, inspect, ledger, *, grouped=False):
    """Recover the epoch from a settled book, without the earlier Stale receipt or job."""
    action = trial_collection.resume(trials, read, run, funded=True, tracked=True, grouped=grouped)
    require(action[0] == "Ready", "incomplete or disputed trial evidence")
    snapshot, slots, (epoch, _, _, _) = trials["details"][1]
    require(snapshot[2][1] == "Attention", "expected the Attention review")
    report = race.comparison(run, ledger, inspect, snapshot)
    for mode, (_, result) in slots.items():
        require(result[0] == report[2][4] and result[2] == delivery.expected(snapshot, mode),
                "slot differs from the fresh comparison or installed scripts")
    return [*report, epoch]


def reopen(run, expect, inspect, ledger, book, report, decide, activate):
    """Exercise a reset with the same proposal, live snapshot and eventual report body."""
    snapshot, slots, (_, writer, _, _) = book
    _, active, (ticket, goal, delta) = snapshot
    answer = ledger.answer(goal)
    # C was delivered. Moving only its due date leaves both the order and answer unchanged.
    ledger.update("C", "Delivered", "Later")
    changed = compare_worker.complete_rows(ledger.pages(1))
    require(changed != activate[3] and ledger.answer(goal) == answer, "missing deadline change")
    stale, reset = expect("runner", [*activate[:3], changed], "Stale")
    require(stale["state"] == snapshot and stale["details"] == [], "wrong review after Stale")

    private = refill.private_receipts(run, expect)
    pairs = {mode: [ticket, first, result[2]] for mode, (first, result) in slots.items()}
    carry.scripts(private, [active, delta, pairs])
    empty = [snapshot, {}, [reset, reset, [], {}]]
    wait = refill.read_book(run, private, empty, saved_modes=pairs)
    require(wait == ["Wait", ticket, "Keep", reset], "resumed the previous allowance")
    late = private("runner", ["Trial", ticket, "Replace", writer], "Ignored")
    trial_collection.ignored(late, ticket, "Replace", ["Moved", reset], "old debit accepted", checked=True)
    for role, command in (("owner", decide), ("runner", activate), ("runner", [*report[:3], reset])):
        refused, _ = expect(role, command, "Ignored")
        require(refused["state"] == snapshot, "old authority or premature report survived reset")

    # The adapter withholds new grants while the independent service disagrees with Past.
    view, read = inspect()
    require(view["state"] == snapshot, "changed review at reset")
    try:
        compare_worker.compare(run=run, deploy=read, ticket=ticket, receipt=view, pages=ledger.pages(1))
    except ValueError as error:
        if str(error) != "ledger and controller history disagree":
            raise
    else:
        raise ValueError("accepted stale ledger history")

    # Reverse the synthetic change. Even identical rows cannot restore the old epoch.
    ledger.update("C", "Delivered", "Now")
    sources = {mode: ["Reused", *entry[:2]] for mode, entry in pairs.items()}
    current = refill.bounded_trials(run, expect, snapshot, answer, sources=sources, epoch=wait[3],
                                    suggested=True, tracked=True, expected_pair=delivery.expected,
                                    return_book=True)
    trials, read = private("runner", ["Trials"], "Trials")
    require(trials["details"] == [read, current], "changed book before report recovery")
    fresh = recover_report(run, trials, read, inspect, ledger)
    require(fresh == [*report[:3], reset], "comparison control changed more than the epoch")
    old, _ = expect("runner", report, "Ignored")
    require(old["state"] == snapshot, "accepted old report after new trials")
    decision, replacement = race.authorize(expect, inspect, snapshot, fresh)
    late, _ = expect("runner", activate, "Ignored")
    proof = ["Compared", snapshot[2], decision[3], fresh[2], [replacement[1], "Replace"]]
    require(late["state"] == [*snapshot[:2], proof], "old activation displaced new evidence")
    rows = compare_worker.complete_rows(ledger.pages(1))
    require(rows == replacement[3], "changed ledger after second approval")
    return current, sources, [*replacement[:3], rows]


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
