"""Handover with a recoverable record of unsuccessful private trial returns."""
from pathlib import Path

from . import handover
from .probe import require


def installation(run, keys):
    """Retain Handover's private return gate and successful slot write."""
    term = handover.installation(run, keys)
    native = Path(__file__).with_suffix(".rho").read_text()
    call = "noteReturn!(current, ticket, mode, identity, result, *out)"
    for old, new in (
        ("slotCheck, recordTrial,", "slotCheck, recordTrial, noteReturn,"),
        ('book!(current) | out!("Diverged", [ticket, mode, identity, branch, discrepancy])', call),
        ('book!(current) |\n                    out!("Ignored", [ticket, mode, identity, ["Unverified", ticket], []])',
         call),
        ("An empty slot with an\n    // admission is unresolved, even after a transfer and another refill.",
         "An admission blocks\n    // another spend, including after an unsuccessful return."),
        ("    // Recheck after the copy returns.", native + "\n    // Recheck after the copy returns."),
    ):
        require(term.count(old) == 1, "unexpected Handover collector")
        term = term.replace(old, new)
    return term


def check_return(snapshot, mode, result):
    """Check the private witness envelope. Only a verified book attests the computation."""
    if result == ["Unverified"]:
        return
    _, active, proposal = snapshot
    rules = active if mode == "Keep" else active + [[*proposal, mode]]
    match result:
        case ["Witness", "Waiting" | "Delivered",
              ["Witness", [step, *_], [_, _, expected, [], _, _] as want, [_, _, _, _, _, _] as got]]:
            require(proposal[1] == "Attention" and step in ("Hear", "Ask", "Call", "Result", "Pause")
                    and expected == rules and want != got, "unrelated trial witness")
        case _:
            raise ValueError("invalid trial return")


def resume(receipt, read, run, ticket, actor):
    """Return evidence for every unfinished mode without making a comparison or retry."""
    observed, (snapshot, slots, allowance) = receipt["details"]
    epoch, writer, units, debits, mandate = allowance
    require(isinstance(slots, dict) and isinstance(debits, dict), "invalid trial book")
    admissions, returns = {}, {}
    for mode, entry in debits.items():
        if isinstance(entry, list):
            require(len(entry) == 2 and mode not in slots, "conflicting trial return")
            entry, result = entry
            check_return(snapshot, mode, result)
            returns[mode] = result
        require(isinstance(entry, str) and entry, "invalid admission ID")
        admissions[mode] = entry

    # The original worker still checks the assignment, all the writers,
    # the balance and the completed slots on this same observation.
    book = [snapshot, slots, [epoch, writer, units, admissions, mandate]]
    action = handover.resume(dict(receipt, details=[observed, book]), read, run, ticket, actor)
    if action[0] != "Check":
        require(not returns, "return without an unmatched admission")
        return action
    require(all(not slot for _, _, slot in action[3]), "slot from another admission")
    if not returns:
        return action
    return ["Outcomes", ticket, epoch,
            [[mode, identity, returns.get(mode, [])] for mode, identity, _ in action[3]]]


if __name__ == "__main__":
    print(installation("0" * 32, handover.KEYS), end="")
