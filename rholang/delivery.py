"""Exercise Attention before and after delivery of a promise that was already due."""
from pathlib import Path

from . import debits, evidence, linked
from .probe import require


def installation(run, keys):
    """Specialize only the copy inputs. The Debits installation remains available for replay."""
    term = debits.installation(run, keys)
    start = "    contract branchCopy("
    end = "    // Preserve the ordinary live-snapshot check."
    require(term.count(start) == term.count(end) == 1, "unexpected Linked script")
    before, rest = term.split(start)
    _, after = rest.split(end)
    return before + Path(__file__).with_suffix(".rho").read_text() + "\n" + end + after


def expected(snapshot, mode):
    """Derive both answers independently from the synthetic ledger."""
    return linked.expected(snapshot, mode, before_delivery=("Active", "Now"))


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
