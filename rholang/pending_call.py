"""A separate flat installation for recovering just the second local call."""
from pathlib import Path

from . import flat_adapter, flat_batch, last_batch
from .probe import require


def add_reader(source, run):
    route = f'            ["{run}", ["LastBatch"]] =>'
    require(source.count(route) == 1, "unexpected flat reader")
    body = Path(__file__).with_suffix(".rho").read_text().strip()
    reader = last_batch.reader_route(run, "PendingCall", '["PendingCall"]',
                                     "@facts, @store, @job, _, _ <<- cell", body)
    return source.replace(route, reader + route)


def install(run, keys):
    return add_reader(flat_batch.install(run, keys), run)


def read(state):
    facts, store, job, _, _ = state
    if job[:1] != ["NextCall"]:
        return []
    match job, facts, store:
        case (["NextCall", base, ticket, check, _],
              ["State", ["NoTurn"], ["At", counter], ["Past", list() as past], ["Tool", number, "open_tasks"]],
              [_, writer, _, _, _]) if past and writer == base and type(number) is int and counter == number + 1:
            match past[0]:
                case ["Did", "propose", [_, _, _, _, _, _] as first] if last_batch.matches_check(job, first):
                    return [number, ["Continue", base, ticket, check]]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    if signal != ["PendingCall"]:
        return flat_adapter.transition(state, actor, signal, deploy, run=run)
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []
    return "PendingCall", state, ["Quiet"], [deploy, read(state)]


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
