"""Recover the last two-call question and results from one runner peek. Offline only."""
import json
from pathlib import Path

from . import task_batch
from .probe import require


def initial():
    return [*task_batch.initial(), []]


def reader_route(run, kind, signal, peek, call):
    return '''            ["RUN_ID", PAGE_SIGNAL] => {
              for (@actor <- role) {
                if (actor == "runner") {
                  for (PEEK) {
                    new result in {
                      READ_CALL |
                      for (@record <- result) {
                        reply!({"run": "RUN_ID", "kind": "READ_KIND", "effect": ["Quiet"],
                                "details": [*actual.toString(), record]})
                      }
                    }
                  }
                } else {
                  reply!({"run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []})
                }
              }
            }
'''.replace("RUN_ID", run).replace("PAGE_SIGNAL", signal).replace("READ_KIND", kind).replace(
        "PEEK", peek).replace("READ_CALL", call)


def install(run, keys, *, retain=False):
    # Keep the original term identical for replay. Only the completed
    # record changes. The outstanding job always takes precedence.
    if retain:
        storage, snapshot, names = "saved_batch.rho", "after", "saveBatch"
        completed = "out!(saved)"
    else:
        storage, snapshot, names = "last_batch.rho", "facts", "saveBatch, findBatch"
        completed = """{
        if (saved == []) { out!([]) }
        else { findBatch!(facts.nth(3).nth(1), saved, *out) }
      }"""
    contracts = Path(__file__).with_name(storage).read_text()
    reader = reader_route(run, "LastBatch", '["LastBatch"]', "@facts, @store, @job, _, @saved <<- cell",
                          "readBatch!(facts, store, job, saved, *result)")
    return render(run, keys, contracts, names, snapshot, completed, reader)


def render(run, keys, contracts, names, snapshot, completed, reader):
    source = task_batch.install(run, keys)
    shared = Path(__file__).with_name("read_batch.rho").read_text()
    require(shared.count("COMPLETED_BATCH") == 1, "unexpected batch reader")
    contracts += shared.replace("COMPLETED_BATCH", completed)
    # Preserve the previous installation byte for byte for replay.
    # Each reader projects the same five-field cell.
    require(source.count(" <<- cell") == 3, "unexpected task readers")
    source = source.replace(" <<- cell", ", _ <<- cell")
    start = "cell!(" + ", ".join(map(json.dumps, task_batch.initial())) + ")"
    entry = "  contract entry("
    route = f'            ["{run}", ["Decision", ticket]] =>'
    for old, new in (
        (start, start[:-1] + ", [])"),
        ("govern, published,", f"govern, {names}, readBatch, published,"),
        (entry, contracts + entry),
        (route, reader + route),
        ("@decisions <- cell", "@decisions, @saved <- cell"),
        ("new info, role, updated in {", "new info, role, updated, retained in {"),
        ("for (@records <- updated) {",
         f"""saveBatch!(kind, {snapshot}, store, job, *actual.toString(), saved, *retained) |
                    for (@records <- updated; @last <- retained) {{"""),
        ("cell!(after, chosen, waiting, records)", "cell!(after, chosen, waiting, records, last)"),
    ):
        require(source.count(old) == 1, "unexpected task batch route")
        source = source.replace(old, new)
    return source


def lookup(signal):
    return signal == ["LastBatch"] or task_batch.lookup(signal)


def matches_check(job, result):
    _, _, ticket, check, waiting = job
    kind, ref, tested, *_ = result
    expected = result if kind == "Compared" else ["Lesson", ticket]
    return kind in ("Compared", "Revise") and (ref, tested, waiting) == (ticket, check, expected)


def recover(facts, store, job, saved, *, retain=False):
    _, turn, counter, (_, history), pending = facts
    if job[:1] in (["Batch"], ["NextCall"]):
        if (turn != ["NoTurn"] or len(pending) != 3 or pending[0] != "Tool"
                or counter != ["At", ["Next", pending[1]]] or len(job) < 2 or job[1] != store[1]):
            return ["Incomplete"]
        match job, pending[2], history:
            case ["Batch", _, testing], "propose", _:
                return ["Check", pending[1], store, history, testing, []]
            case (["NextCall", _, _, _, _], "open_tasks",
                  ["Add", ["Did", "propose", [_, _, _, _, _, _] as result], prior]):
                if matches_check(job, result):
                    return ["Continue", pending[1], store, prior, result, []]
        return ["Incomplete"]
    if retain or not saved:
        return saved
    return find_batch(history, saved)[0]


def find_batch(history, saved):
    """Return the answer and number of findBatch invocations on this value."""
    number, offered, ticket, check, writer = saved
    calls = 1
    while True:
        match history:
            case ["Add", ["Did", "open_tasks", value],
                  ["Add", ["Did", "propose", [_, ref, tested, _, _, _] as result], prior]]:
                if (ref, tested) == (ticket, check):
                    return ["Complete", number, offered, prior, result, [writer, value]], calls
                break
            case ["Add", _, history]:
                calls += 1
            case _:
                break
    return ["Incomplete"], calls


def save_batch(after, store, job, writer):
    match after:
        case ["State", ["Turn", ["Think"]], ["At", ["Next", number]],
              ["Past", ["Add", ["Did", "open_tasks", value],
                        ["Add", ["Did", "propose", [_, _, _, _, _, _] as result], prior]]], ["Ready"]]:
            if job[1] == store[1] and matches_check(job, result):
                return ["Complete", number, store, prior, result, [writer, value]]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run, retain=False):
    facts, store, job, _, saved = state
    if signal == ["LastBatch"]:
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        return "LastBatch", state, ["Quiet"], [deploy, recover(facts, store, job, saved, retain=retain)]

    kind, after, effect, details = task_batch.transition(state[:4], actor, signal, deploy, run=run)
    if kind == "Note" and job[:1] == ["NextCall"]:
        if retain:
            saved = save_batch(after[0], store, job, deploy)
        else:
            saved = [facts[4][1], store, job[2], job[3], deploy]
    return kind, [*after, saved], effect, details


if __name__ == "__main__":
    import argparse
    from .evidence import KEYS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved-batch", action="store_true", help="keep the completed question with its results")
    print(install("0" * 32, KEYS, retain=parser.parse_args().saved_batch), end="")
