"""Recover the last two-call question and results from one runner peek. Offline only."""
import json
from pathlib import Path

from . import task_batch
from .probe import require


def initial():
    return [*task_batch.initial(), []]


def install(run, keys):
    source = task_batch.install(run, keys)
    contracts = Path(__file__).with_suffix(".rho").read_text()
    reader = '''            ["RUN_ID", ["LastBatch"]] => {
              for (@actor <- role) {
                if (actor == "runner") {
                  for (@facts, @store, @job, _, @saved <<- cell) {
                    new result in {
                      readBatch!(facts, store, job, saved, *result) |
                      for (@record <- result) {
                        reply!({"run": "RUN_ID", "kind": "LastBatch", "effect": ["Quiet"],
                                "details": [*actual.toString(), record]})
                      }
                    }
                  }
                } else {
                  reply!({"run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []})
                }
              }
            }
'''.replace("RUN_ID", run)
    # Preserve the previous installation byte for byte for replay. All four
    # readers observe the same five-field cell, each with its own projection.
    require(source.count(" <<- cell") == 3, "unexpected task readers")
    source = source.replace(" <<- cell", ", _ <<- cell")
    start = "cell!(" + ", ".join(map(json.dumps, task_batch.initial())) + ")"
    entry = "  contract entry("
    route = f'            ["{run}", ["Decision", ticket]] =>'
    for old, new in (
        (start, start[:-1] + ", [])"),
        ("govern, published,", "govern, saveBatch, findBatch, readBatch, published,"),
        (entry, contracts + entry),
        (route, reader + route),
        ("@decisions <- cell", "@decisions, @saved <- cell"),
        ("new info, role, updated in {", "new info, role, updated, retained in {"),
        ("for (@records <- updated) {",
         """saveBatch!(kind, facts, store, job, *actual.toString(), saved, *retained) |
                    for (@records <- updated; @last <- retained) {"""),
        ("cell!(after, chosen, waiting, records)", "cell!(after, chosen, waiting, records, last)"),
    ):
        require(source.count(old) == 1, "unexpected task batch route")
        source = source.replace(old, new)
    return source


def lookup(signal):
    return signal == ["LastBatch"] or task_batch.lookup(signal)


def recover(facts, store, job, saved):
    _, turn, counter, (_, history), pending = facts
    if job[:1] in (["Batch"], ["NextCall"]):
        if (turn != ["NoTurn"] or len(pending) != 3 or pending[0] != "Tool"
                or counter != ["At", ["Next", pending[1]]] or len(job) < 2 or job[1] != store[1]):
            return ["Incomplete"]
        match job, pending[2], history:
            case ["Batch", _, testing], "propose", _:
                return ["Check", pending[1], store, history, testing, []]
            case (["NextCall", _, ticket, check, waiting], "open_tasks",
                  ["Add", ["Did", "propose", [kind, ref, tested, _, _, _] as result], prior]):
                expected = result if kind == "Compared" else ["Lesson", ticket]
                if kind in ("Compared", "Revise") and (ref, tested, waiting) == (ticket, check, expected):
                    return ["Continue", pending[1], store, prior, result, []]
        return ["Incomplete"]
    if not saved:
        return []
    number, offered, ticket, check, writer = saved
    while history[0] == "Add":
        match history:
            case ["Add", ["Did", "open_tasks", value],
                  ["Add", ["Did", "propose", [_, ref, tested, _, _, _] as result], prior]]:
                if (ref, tested) == (ticket, check):
                    return ["Complete", number, offered, prior, result, [writer, value]]
                break
        history = history[2]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    facts, store, job, _, saved = state
    if signal == ["LastBatch"]:
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        return "LastBatch", state, ["Quiet"], [deploy, recover(facts, store, job, saved)]

    kind, after, effect, details = task_batch.transition(state[:4], actor, signal, deploy, run=run)
    if kind == "Note" and job[:1] == ["NextCall"]:
        saved = [facts[4][1], store, job[2], job[3], deploy]
    return kind, [*after, saved], effect, details


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
