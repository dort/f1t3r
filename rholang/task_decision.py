"""Keep the winning open_tasks decision through rollback. Offline only."""
import json
from pathlib import Path

from . import task_restore
from .probe import require


def initial():
    return [*task_restore.initial(), {}]


def install(run, keys):
    return add_decisions(task_restore.install(run, keys), run)


def add_decisions(source, run):
    # Keep both existing peeks and the authenticated envelope. Replace only
    # the final command arm, including the sole write of the successor.
    prefix, arm, rest = source.partition(f'            ["{run}", signal] =>')
    previous, end, suffix = rest.partition("            _ => Nil")
    require(arm and end and previous.count("cell!(") == 1 and previous.count("<- cell") == 1,
            "unexpected task route")
    start = "cell!(" + ", ".join(map(json.dumps, task_restore.initial())) + ")"
    require(prefix.count(start) == 1 and prefix.count(" <<- cell") == 2, "unexpected task cell")
    prefix = prefix.replace(start, start[:-1] + ", {})").replace(" <<- cell", ", _ <<- cell")
    routes = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
    return prefix + routes + end + suffix


def lookup(signal):
    return len(signal) == 2 and signal[0] == "Decision"


def transition(state, actor, signal, deploy, *, run, govern=task_restore.transition):
    facts, store, job, decisions = state
    ignored = "Ignored", state, ["Quiet"], []
    if lookup(signal):
        if actor != "runner":
            return ignored
        ticket = signal[1]
        record = decisions.get(ticket, []) if isinstance(ticket, str) else []
        return "Decision", state, ["Quiet"], [deploy, ticket, record]
    if (actor == "owner" and len(signal) == 4 and signal[0] == "Decide"
            and isinstance(signal[1], str) and signal[1] in decisions):
        record = decisions[signal[1]]
        if signal != record[0]:
            return ignored
        return "Recalled", state, ["Quiet"], record

    kind, after, effect, details = govern([facts, store, job], actor, signal, deploy, run=run)
    if kind in ("Adopted", "Kept"):
        record = [signal, deploy, kind, store[:2], after[1][:2]]
        decisions = {**decisions, signal[1]: record}
    return kind, [*after, decisions], effect, details


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
