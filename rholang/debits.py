"""Render NextTrial with one last admission ID per mode in the private allowance."""
from . import evidence, next_trial
from .probe import require


def installation(run, keys):
    """Keep the earlier signed terms available. No extra channel or writer."""
    term = next_trial.installation(run, keys)
    for count, old, new in (
        (1, "last allowance writer, units", "last allowance writer, units, latest debits by mode"),
        # Reviewed and Stale both reset the book, even on the same proposal.
        (2, "[identity, identity, []]", "[identity, identity, [], {}]"),
        # A refill changes the allowance writer but preserves the admissions.
        (1, "[epoch, writer, []]", "[epoch, writer, [], debits]"),
        (1, "[epoch, identity, units]", "[epoch, identity, units, debits]"),
        # The admission and its attribution are the same send. slotCheck
        # has already restricted mode to Keep, Augment or Replace.
        (1, "[epoch, writer, units]", "[epoch, writer, units, debits]"),
        (1, "[epoch, identity, tail]", "[epoch, identity, tail, debits.set(mode, identity)]"),
        # Report still checks the epoch. recordTrial already preserves
        # current.nth(2), including any later admission or refill.
        (1, "[epoch, _, _]", "[epoch, _, _, _]"),
    ):
        require(term.count(old) == count, "unexpected NextTrial allowance")
        term = term.replace(old, new)
    return term


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
