"""Advance Pruned one MM2 candidate at a time, with an independently checked receipt per step."""
from itertools import combinations
import json
from pathlib import Path

from . import evidence, gslt, learn, mm2, recover, search, trial_collection
from .deploy import digest
from .probe import require


def installation(run, keys, *, recorded_hash=None):
    """Keep the installed checker, trial collector and authenticated entry of Pruned."""
    source = Path(__file__).with_suffix(".rho").read_text()
    current = _render(run, keys, source)
    if recorded_hash is None or digest(current) == recorded_hash:
        return current
    # Replay only. The first Cursor lacked defaults while Advance held the cell.
    before, start, tail = source.partition("    new samples,")
    _, end, after = tail.partition("      // A new witness")
    require(start and end, "unexpected Cursor template")
    old = Path(__file__).with_name("replay") / "cursor_6db02a0.rho"
    original = _render(run, keys, before + old.read_text() + "\n" + end + after)
    require(digest(original) == recorded_hash, "unknown signed term for Cursor installation")
    return original


def _render(run, keys, source):
    term = trial_collection.install(run, keys, search=True, linked=True, pruned=True)
    initial = json.dumps(gslt.initial())
    for old, new in (
        (f"cell!({initial}, [], [])", f'cell!({initial}, [], [], ["genesis", [], []])'),
        ("@progress <- cell", "@progress, @prior <- cell"),
        ("cell!(after, chosen, waiting)", "saveCursor!(kind, signal, identity, prior, after, chosen, waiting)"),
    ):
        require(term.count(old) == 1, "unexpected Pruned cell")
        term = term.replace(old, new)
    route = "    contract route("
    entry = "      contract entry("
    prefix, tail = term.split(route)
    commands, draft = tail.split("    // Draft only reads")
    auth, suffix = draft.split(entry)[1].rsplit("\n    }", 1)
    template = search.render(source, run, pruned=True)
    return prefix + (template.rstrip().replace("      ROUTE", route + commands.rstrip())
                     .replace("      AUTHENTICATED_ENTRY", entry + auth)) + suffix


def programs(goal):
    """The auditor uses combinations. The controller walks the remaining fields."""
    options = search.field_options(goal)
    for test in options["required"]:
        yield [[goal, [test]]]
    for pair in combinations(options["required"], 2):
        yield [[goal, list(pair)]]
    for left, right in combinations(options["either"], 2):
        yield [[goal, [left]], [goal, [right]]]


class Audit:
    """Replay retains the prior writer and candidate order. Each worker gets just its read."""

    def __init__(self, run, writer, goal):
        self.run = run
        self.revised(writer)
        self.candidates = programs(goal)

    def revised(self, writer):
        self.writer = writer
        self.suggestion = None

    def read(self, expect, state, parent, goal):
        _, active, progress = state
        rows = [recover.SEED[1:], *(progress[1].values() if progress else ())]
        while True:
            kind = "Drafted" if self.suggestion else "Searching"
            view, read = expect("agent", ["Draft"], kind)
            details = [read, self.writer]
            if self.suggestion:
                details.append(self.suggestion)
            require(view["state"] == state and view["details"] == details, "wrong saved search")
            action = trial_collection.isolated_worker("cursor_worker.py", dict(run=self.run, read=read, receipt=view))
            if self.suggestion:
                require(action == self.suggestion, "lost suggestion")
                return action
            require(action == ["Advance", self.writer], "lost search writer")
            delta = next(self.candidates, None)
            require(delta is not None, "exhausted search")
            program = learn.program(active) + delta
            fits = all(((goal, "Yes") in mm2.derive(program, s, d)) == (label == "Yes")
                       for s, d, label in rows)
            result, writer = expect("agent", action, "Tried")
            require(result["state"] == state and result["details"] == [writer, delta, "Fits" if fits else "Miss"],
                    "wrong candidate or fit")
            self.writer = writer
            if fits:
                self.suggestion = ["Propose", parent, goal, delta]
            else:
                # A delayed second copy must not consume the following candidate.
                late, _ = expect("agent", action, "Ignored")
                require(late["state"] == state, "delayed Advance changed the lesson")


if __name__ == "__main__":
    print(installation("0" * 32, evidence.KEYS), end="")
