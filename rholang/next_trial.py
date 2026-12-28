"""Check which Attention histories survive one admission between count turns."""
from pathlib import Path

from . import carry, evidence, learn, linked, refill, trial_collection
from .probe import require


def installation(run, keys):
    term = carry.installation(run, keys)
    advice = Path(__file__).with_suffix(".rho").read_text()
    for old, new in (
        ("tryScripts, runTrial in {", "tryScripts, runTrial, pickTrial, suggestTrial in {"),
        ("    contract inspectBook(", advice + "\n    contract inspectBook("),
        ('["runner", ["Trials"]] =>', '["runner", ["NextTrial"]] => suggestTrial!(identity, *out)\n'
         '        ["runner", ["Trials"]] =>'),
        ('signal.nth(0) == "Trials"', 'signal.nth(0) == "Trials" or signal.nth(0) == "NextTrial"'),
    ):
        require(term.count(old) == 1, "unexpected Carry route")
        term = term.replace(old, new)
    return term


def interrupt(run, issue, expect, ledger, snapshot, *, tracked=False, expected_pair=linked.expected):
    """Compare both reads on the same book. Only the suggested job goes first."""
    private = refill.private_receipts(run, expect)
    wrong, _ = private("agent", ["NextTrial"], "Ignored")
    require(wrong["details"] == [], "non-runner received a suggestion")
    pairs = {}
    one = ["Unit"]
    for mode in learn.MODES:
        ticket = snapshot[2][0]
        grant = refill.fund(private, ticket, ticket, one)
        funded = refill.serial_book(snapshot, {}, [ticket, grant, one], tracked=tracked)
        control = refill.read_book(run, private, funded)
        command = refill.read_book(run, private, funded, saved_modes=pairs)
        require(control == ["Trial", ticket, "Keep", grant] and command == ["Trial", ticket, mode, grant],
                "unexpected choice on a fresh book")
        stored = private("runner", command, "Stored")
        slot = trial_collection.trial_slot(stored, ticket, mode, snapshot[0][2][1],
                                          "Attention", ledger.answer("Attention"),
                                          comparison=expected_pair(snapshot, mode), checked=True)
        writer = slot[0]
        # A delayed control targets a filled Keep in round one. Later
        # Keep is vacant, but its command still names the displaced grant.
        late = private("runner", control, "Ignored")
        reason = ["Duplicate", ticket, writer] if mode == "Keep" else ["Moved", writer]
        trial_collection.ignored(late, ticket, "Keep", reason, "wrong delayed trial check", checked=True)
        before = refill.serial_book(snapshot, {mode: slot}, [ticket, writer, []], tracked=tracked)
        snapshot, pairs = carry.resume_after_count(run, issue, expect, ledger, before, pairs, mode)

    ticket = snapshot[2][0]
    fresh = refill.serial_book(snapshot, {}, [ticket, ticket, []], tracked=tracked)
    wait = refill.read_book(run, private, fresh, saved_modes=pairs)
    require(wait == ["Wait", ticket, "Keep", ticket], "saved scripts displaced live trials")
    return snapshot, {mode: ["Reused", origin, writer] for mode, (origin, writer, _) in pairs.items()}


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
