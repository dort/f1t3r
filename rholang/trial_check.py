"""Render a separate TrialTurn installation with explicit trial and cancellation evidence."""
from pathlib import Path

from .probe import require


def extend(collector):
    # Keep the original collector available for replay of earlier runs.
    before, start, rest = collector.partition("    // Compute from an immutable snapshot.")
    _, end, after = rest.partition("    // Separate observation for a replacement.")
    require(start and end, "missing collector boundary")
    collector = before + Path(__file__).with_suffix(".rho").read_text() + "\n" + end + after
    for original, replacement in (
        ("route, publish in {", "route, publish, slotCheck, recordTrial, changeBook in {"),
        ("""if (replacement == "unchanged") { ready!(true) }
                else { for (_ <- book) { book!(replacement) | ready!(true) } }""",
         "changeBook!(replacement, kind, details, *ready)"),
        ("for (_ <- ready)", "for (@reported <- ready)"),
        ('"effect": effect, "details": details', '"effect": effect, "details": reported'),
    ):
        require(collector.count(original) == 1, "unexpected trial route")
        collector = collector.replace(original, replacement)
    return collector


if __name__ == "__main__":
    from . import evidence, trial_collection
    print(trial_collection.install("0" * 32, evidence.KEYS, checked=True), end="")
