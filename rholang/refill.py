"""Interrupt two linked MM2 lessons at an explicit trial bound. No signing or dispatch."""
from pathlib import Path

from . import evidence, learn, linked, trial_collection
from .probe import require


def extend(collector):
    """Keep TrialCheck's slot verdicts, cancellation evidence and four-role Report gate."""
    before, start, rest = collector.partition("    // The caller has taken the book.")
    _, end, after = rest.partition("    // A separate peek could miss a competing writer.")
    require(start and end, "unexpected TrialCheck collector")
    copies = Path(linked.__file__).with_suffix(".rho").read_text()
    bounded = Path(__file__).with_suffix(".rho").read_text()
    collector = before + copies + "\n" + bounded + "\n" + end + after
    for old, new in (
        ("changeBook in {", "changeBook, walkCopy, branchCopy, linkedTrial, fund in {"),
        ("[[_, _, [ref, _, _]], slots] =>", "[[_, _, [ref, _, _]], slots, _] =>"),
        ('["runner", ["Trial", ticket, mode]] => collect!(ticket, mode, identity, *out)',
         '["runner", ["Trial", ticket, mode, base]] => collect!(ticket, mode, base, identity, *out)\n'
         '        ["owner", ["Fund", ticket, base, units]] => fund!(ticket, base, units, identity, *out)'),
        ('signal.nth(0) == "Trials")', 'signal.nth(0) == "Trials" or signal.nth(0) == "Fund")'),
        ("[snapshot, slots] =>", "[snapshot, slots, _] =>"),
    ):
        require(collector.count(old) == 1, "unexpected trial record or route")
        collector = collector.replace(old, new)
    # Reviewed and Stale both open an unfunded generation. Stale keeps the
    # proposal ID, so use the resetting deploy ID to invalidate old work.
    initial = "change!([[after, chosen, waiting], {}])"
    require(collector.count(initial) == 2, "unexpected review reset")
    return collector.replace(initial, "change!([[after, chosen, waiting], {}, [identity, identity, []]])")


def private_receipts(run, submit):
    """For book operations only. Never accept a change to the live agent."""
    def expect(role, signal, kind):
        reply, deploy = submit(role, signal, kind)
        require(reply == dict(run=run, kind=kind, effect=["Quiet"], details=reply["details"]),
                "unexpected live state or effect in trial receipt")
        return reply, deploy
    return expect


def fund(expect, ticket, base, units):
    reply, writer = expect("owner", ["Fund", ticket, base, units], "Funded")
    require(reply["details"] == [ticket, base, writer, units], "wrong trial grant")
    return writer


def serial_book(snapshot, slots, allowance, *, tracked):
    """In these serial schedules every admitted trial has already stored its slot."""
    if tracked:
        allowance = [*allowance, {mode: slot[0] for mode, slot in slots.items()}]
    return [snapshot, slots, allowance]


def read_book(run, expect, book, *, saved_modes=None):
    """Check a serial read against independently tracked slots, writers and priority."""
    suggested = saved_modes is not None
    tag = "NextTrial" if suggested else "Trials"
    reply, read = expect("runner", [tag], tag)
    details = [read, book]
    if suggested:
        vacant = [m for m in learn.MODES if book and m not in book[1]]
        missing = [m for m in vacant if m not in saved_modes]
        details.append((missing or vacant)[0] if vacant else [])
    require(reply["details"] == details, "wrong trial balance, surviving slots or suggestion")
    return trial_collection.resume(reply, read, run, funded=True, suggested=suggested,
                                   tracked=bool(book) and len(book[2]) == 4)


def bounded_trials(run, submit, snapshot, answer, *, stop=False, sources=None, epoch=None,
                   suggested=False, tracked=False, expected_pair=linked.expected, return_book=False):
    """Return the two writers retained through refill, or the full audited book for recovery."""
    facts, _, (ticket, goal, _) = snapshot
    if epoch is None:
        epoch = ticket
    slots = {}
    one = ["Unit"]
    two = one * 2
    expect = private_receipts(run, submit)

    def recover(writer, units):
        saved = (sources or {}) if suggested else None
        book = serial_book(snapshot, slots, [epoch, writer, units], tracked=tracked)
        return read_book(run, expect, book, saved_modes=saved)

    def finish(command, mode, writer, kind):
        require(command == ["Trial", ticket, mode, writer], "worker chose the wrong trial")
        pair = expect("runner", command, kind)
        comparison = expected_pair(snapshot, mode) if goal == "Attention" else None
        source = sources.get(mode) if sources else None
        slots[mode] = trial_collection.trial_slot(pair, ticket, mode, facts[2][1], goal, answer,
                                                  comparison=comparison, checked=True, source=source)
        return pair[1]

    first = fund(expect, ticket, epoch, two)
    keep = finish(recover(first, two), "Keep", first, "Stored")
    augment = finish(recover(keep, one), "Augment", keep, "Stored")
    # Force an over-budget request independently of the replacement's choice.
    denied = ["Trial", ticket, "Replace", augment]
    refusal, attempt = expect("runner", denied, "Unfunded")
    require(refusal["details"] == [ticket, "Replace", attempt, ["Empty", augment], []],
            "unrelated exhaustion receipt")
    wait = recover(augment, [])
    require(wait == ["Wait", ticket, "Replace", augment], "worker continued without resources")
    if stop:
        return serial_book(snapshot, slots, [epoch, augment, []], tracked=tracked)

    refill = ["Fund", ticket, wait[3], one]
    wrong, _ = expect("runner", refill, "Ignored")
    require(wrong["details"] == [], "runner changed the allowance")
    last = fund(expect, ticket, wait[3], one)
    late = expect("runner", denied, "Ignored")
    trial_collection.ignored(late, ticket, "Replace", ["Moved", last],
                             "late trial drew on the refill", checked=True)
    final = finish(recover(last, one), "Replace", last, "Complete")
    repeated, _ = expect("owner", refill, "Ignored")
    require(repeated["details"] == [], "replayed refill")
    require(recover(final, []) == ["Ready", ticket], "worker lost the completed review")
    if return_book:
        return serial_book(snapshot, slots, [epoch, final, []], tracked=tracked)
    return [keep, augment]


if __name__ == "__main__":
    print(trial_collection.install("0" * 32, evidence.KEYS, search=True, linked=True, pruned=True, refill=True),
          end="")
