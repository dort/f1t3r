"""One runner peek during a query-send on an adopted MM2 repair. Offline only."""
from pathlib import Path

from . import last_batch, task_package
from .probe import require


def install(run, keys):
    source = task_package.install(run, keys)
    route = f'            ["{run}", ["Decision", ticket]] =>'
    require(source.count(route) == 1, "unexpected publication controller")
    reader = last_batch.reader_route(run, "PendingQuery", '["PendingQuery"]',
                                     "@facts, @store, @job, @decisions <<- cell",
                                     Path(__file__).with_suffix(".rho").read_text().strip())
    return source.replace(route, reader + route)


def read(state):
    facts, store, job, decisions = state
    match job, facts, store:
        case (["Question", _, _],
              ["State", ["NoTurn"], ["At", ["Next", number]],
               ["Past", ["Add", ["User", "query-send"], _] as past], ["Model", n]],
              [revision, writer, [ticket, check, owner, mode, _], [_, _, origin, "Extend", _], _]):
            record = decisions.get(ticket)
            match record:
                case [_, _, "Adopted", [previous, base], _]:
                    expected = [["Decide", ticket, check, mode], writer, "Adopted",
                                [revision - 1, base], [revision, writer]]
                    if (number == n and owner == writer and mode in ("Augment", "Replace")
                            and record == expected and previous >= 1 and (previous == 1) == (base == origin)):
                        return [base, ["AwaitAnswer", n, ["Context", store, job, past]]]
            return ["Incomplete"]
        case _:
            return []


def transition(state, actor, signal, deploy, *, run):
    if signal != ["PendingQuery"]:
        return task_package.transition(state, actor, signal, deploy, run=run)
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []
    return "PendingQuery", state, ["Quiet"], [deploy, read(state)]


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
