"""Render Carry with an optional read-only suggestion for a replacement runner."""
from pathlib import Path

from . import carry, evidence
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


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
