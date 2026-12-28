"""Recover an idle open_tasks worker without transferring Past. Offline only."""
from pathlib import Path

from . import task_correction
from .probe import require
from .task_correction import initial


def install(run, keys):
    return add_refresh(task_correction.install(run, keys), run)


def add_refresh(source, run):
    route = f'            ["{run}", ["Inspect"]] =>'
    require(source.count(route) == 1, "unexpected task inspection route")
    read = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
    return source.replace(route, read + route)


def transition(state, actor, signal, deploy, *, run):
    if signal != ["Refresh"]:
        return task_correction.transition(state, actor, signal, deploy, run=run)
    facts, store, job = state
    if (actor == "runner" and facts[1] == ["Turn", ["Rest"]] and facts[4] == ["Ready"]
            and store[2] and not job):
        return "Refreshed", state, ["Quiet"], [deploy, facts[2][1], store]
    return "Ignored", state, ["Quiet"], []


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
