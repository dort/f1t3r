"""F5. Read the files and selected mode of an idle MM2 repair on a separate copy."""
from pathlib import Path

from . import last_batch, task_package
from .probe import require
from .task_package import initial


def install(run, keys):
    source = task_package.install(run, keys)
    route = f'            ["{run}", ["Inspect"]] =>'
    require(source.count(route) == 1, "unexpected publication controller")
    reader = last_batch.reader_route(run, "IdlePackage", '["IdlePackage"]',
                                    "@facts, @store, @job, @decisions <<- cell",
                                    Path(__file__).with_suffix(".rho").read_text().strip())
    return source.replace(route, reader + route)


def read(state):
    facts, store, job, decisions = state
    match facts, store, job:
        case (["State", ["Turn", ["Rest"]], ["At", counter], _, ["Ready"]],
              [revision, writer, [ticket, check, owner, mode, draft],
               [created, tested, origin, "Extend", _] as fallback, _], []):
            pass
        case _:
            return []
    creation = [["Decide", created, tested, "Extend"], origin, "Adopted", [0, "genesis"], [1, origin]]
    if decisions.get(created) != creation or mode not in ("Augment", "Replace") or owner != writer:
        return ["Incomplete"]
    record = decisions.get(ticket)
    match record:
        case [_, _, "Adopted", [previous, base], _]:
            repair = [["Decide", ticket, check, mode], writer, "Adopted",
                      [revision - 1, base], [revision, writer]]
            if record == repair and previous >= 1 and (previous == 1) == (base == origin):
                return [counter, revision, writer, mode, [base, ticket, check], draft, fallback]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    if signal != ["IdlePackage"]:
        return task_package.transition(state, actor, signal, deploy, run=run)
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []
    return "IdlePackage", state, ["Quiet"], [deploy, read(state)]


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
